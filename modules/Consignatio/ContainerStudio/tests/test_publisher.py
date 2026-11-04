from __future__ import annotations
import json
from pathlib import Path
import pytest

from propria_containerkit.api import create_app
from propria_containerkit.engine import discover
from propria_containerkit.publisher import PlatformPublisher, PlatformTarget
from propria_containerkit.storage import LocalStorage
from test_workspace import store, config


def test_platform_requires_explicit_approval_and_verified_ack(phone_files,tmp_path):
    ws,_=store(tmp_path)
    calls=[]
    def sender(request):
        calls.append(request)
        assert request.full_url=='https://approved.test/units/import'
        assert request.get_method()=='POST'
        assert request.get_header('Authorization')=='Bearer runtime-secret'
        body=json.loads(request.data)
        assert body['bundle']['contract']=='container-studio.unit/v1'
        return {'bundle_hash':body['bundle_hash'],'platform_record_id':'platform_unit:accepted_123','revision':'v1'}

    client=PlatformPublisher(PlatformTarget('https://approved.test/units/import',token='runtime-secret'),sender=sender)
    with ws:
        report=discover(LocalStorage(phone_files),provider='phone',keep=['+19062044529'])
        ws.save_report(report)
        stage=ws.stage_for_platform(report.containers[0].id)
        with pytest.raises(PermissionError):client.publish(ws,stage['outbox_id'])
        assert not calls
        ack=client.publish(ws,stage['outbox_id'],explicit=True)
        assert ack['state']=='acknowledged'
        assert len(calls)==1
        ack=client.publish(ws,stage['outbox_id'],explicit=True)
        assert ack['idempotent'] and len(calls)==1
        assert ws.list_outbox()[0]['state']=='acknowledged'


def test_platform_rejects_unverified_receipt_and_unsafe_url(phone_files,tmp_path):
    for url in ('http://remote.internal/units','https://user:pass@host.test/units','https://host.test/units?secret=1'):
        with pytest.raises(ValueError):PlatformTarget(url)
    ws,_=store(tmp_path)
    with ws:
        report=discover(LocalStorage(phone_files),provider='phone',keep=['+19062044529'])
        ws.save_report(report)
        stage=ws.stage_for_platform(report.containers[0].id)
        bad=PlatformPublisher(PlatformTarget('https://host.test/import'),sender=lambda _: {'bundle_hash':'WRONG','platform_record_id':'fake'})
        with pytest.raises(ValueError,match='hash'):bad.publish(ws,stage['outbox_id'],explicit=True)
        assert ws.list_outbox()[0]['state']=='pending'


def test_hosted_api_safe_database_status(phone_files,tmp_path):
    from fastapi.testclient import TestClient
    ws,_=store(tmp_path,'hosted')
    app=create_app(config=config(tmp_path,'hosted'),workspace=ws,scan_roots={'phone':phone_files})
    with TestClient(app) as client:
        s=client.get('/api/settings').json()
        assert s['database']['mode']=='hosted' and s['database']['endpoint']=='db.example.test'
        assert s['security']['browser_database_credentials'] is False
        assert s['database']['namespace']=='studio_test'


def test_source_and_embedded_db_never_cohabit(phone_files,tmp_path):
    from propria_containerkit.workspace import WorkspaceConfig
    cfg=WorkspaceConfig(mode='embedded',url='surrealkv://'+str(phone_files/'db'),data_dir=phone_files)
    with pytest.raises(ValueError,match='cannot be inside scanned'):
        create_app(config=cfg,scan_roots={'unsafe':phone_files})
