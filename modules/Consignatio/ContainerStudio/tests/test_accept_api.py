"""Accept route (plan C4): stage the kept packages, hand the exact bundle to the host platform, never ack early.

The host Accept here is a plain function standing in for the Probata Platform API's AcceptService.import_bundle,
which is the interface the kit is given; the workspace, staging and acknowledgement are the real kit code.
"""
import hashlib, json
from fastapi import Request
from fastapi.testclient import TestClient
from test_workspace import store, config
from propria_containerkit.api import create_app
from propria_containerkit.workspace import digest_id


def _scan_and_keep(c):
    c.post('/api/scans', json={'root_id': 'phone', 'provider': 'phone'}).raise_for_status()
    pkg = c.get('/api/packages').json()[0]
    c.post('/api/triage', json={'package_ids': [pkg['unit_id']], 'action': 'keep'}).raise_for_status()
    return c.get('/api/containers').json()[0]['unit_id']


def _bind_workbench_subject(app):
    """Supply the request state that Workbench's authentication middleware sets in production."""
    @app.middleware('http')
    async def bind(request: Request, call_next):
        request.state.subject_uid = 'owner'
        return await call_next(request)


def test_accept_without_a_host_platform_names_the_desktop_path(phone_files, tmp_path):
    ws, _ = store(tmp_path)
    app = create_app(config=config(tmp_path), workspace=ws, scan_roots={'phone': phone_files})
    with TestClient(app) as c:
        cid = _scan_and_keep(c)
        response = c.post(f'/api/platform/accept/{cid}')
        assert response.status_code == 501 and 'PlatformPublisher' in response.json()['detail']


def test_accept_hands_the_exact_staged_bundle_and_is_idempotent_once_acknowledged(phone_files, tmp_path):
    ws, _ = store(tmp_path)
    calls = []

    async def host(bundle, bundle_hash, outbox_id, subject):
        calls.append((bundle_hash, outbox_id, subject))
        text = json.dumps(bundle, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
        assert hashlib.sha256(text.encode('utf-8')).hexdigest() == bundle_hash
        assert outbox_id == digest_id('outbox', bundle['container']['id'], bundle_hash)
        assert all(p['selection'] == 'keep' for p in bundle['packages'])
        return {'state': 'submitted', 'outbox_id': outbox_id, 'workflow_id': 'accept-' + outbox_id}

    app = create_app(config=config(tmp_path), workspace=ws, scan_roots={'phone': phone_files}, accept=host)
    _bind_workbench_subject(app)
    with TestClient(app) as c:
        cid = _scan_and_keep(c)
        first = c.post(f'/api/platform/accept/{cid}')
        assert first.status_code == 200 and first.json()['state'] == 'submitted'
        again = c.post(f'/api/platform/accept/{cid}', headers={'X-Propria-Subject': 'untrusted'})
        assert again.json()['staged']['outbox_id'] == first.json()['staged']['outbox_id']
        assert [x[2] for x in calls] == ['owner', 'owner'] and calls[0][:2] == calls[1][:2]
        # The host's workflow finishes: only an exact receipt acknowledges the outbox.
        digest, outbox_id, _ = calls[0]
        ws.acknowledge_outbox(outbox_id, {'bundle_hash': digest, 'platform_record_id': cid})
        done = c.post(f'/api/platform/accept/{cid}')
        assert done.json()['state'] == 'accepted' and done.json()['idempotent'] is True
        assert len(calls) == 2


def test_a_host_refusal_keeps_its_status_and_message(phone_files, tmp_path):
    ws, _ = store(tmp_path)

    class Refused(Exception):
        status = 503

    async def host(bundle, bundle_hash, outbox_id, subject):
        raise Refused('Set PROFFER_MATTER_ID to the matter UUID')

    app = create_app(config=config(tmp_path), workspace=ws, scan_roots={'phone': phone_files}, accept=host)
    _bind_workbench_subject(app)
    with TestClient(app) as c:
        cid = _scan_and_keep(c)
        response = c.post(f'/api/platform/accept/{cid}')
        assert response.status_code == 503 and 'PROFFER_MATTER_ID' in response.json()['detail']
        assert c.post('/api/platform/accept/ctr_unknown').status_code == 404
