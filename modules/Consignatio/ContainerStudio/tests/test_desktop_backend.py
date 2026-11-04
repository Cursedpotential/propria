"""Transport and owner-lifecycle tests; native DB tests remain separately gated."""
import asyncio
import base64
import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from propria_containerkit.api import create_app
from propria_containerkit.desktop_sidecar import (PROTOCOL, MAX_REQUEST_BYTES, ProtocolError,
                                                 serve_stdio, validate_request)
from propria_containerkit.workspace_lock import EmbeddedWorkspaceLock, WorkspaceLocked
from propria_containerkit.workspace import SurrealWorkspace, WorkspaceUnavailable
from test_workspace import config, store, FakeSurreal


def test_second_embedded_owner_is_rejected_and_release_allows_reopen(tmp_path):
    a = EmbeddedWorkspaceLock(tmp_path / "engine")
    b = EmbeddedWorkspaceLock(tmp_path / "engine")
    a.acquire()
    a.acquire()  # idempotent for same owner
    with pytest.raises(WorkspaceLocked):
        b.acquire()
    a.release()
    assert a.path.exists(), 'Never unlink lockfile on release'
    b.acquire()
    b.release()


def test_lock_is_shared_across_independent_processes(tmp_path):
    code = '''from pathlib import Path
from propria_containerkit.workspace_lock import EmbeddedWorkspaceLock, WorkspaceLocked
import sys
try:
 with EmbeddedWorkspaceLock(Path(sys.argv[1])): print('owned')
except WorkspaceLocked:
 print('busy'); sys.exit(7)
'''
    db = tmp_path / 'engine'
    with EmbeddedWorkspaceLock(db):
        out = subprocess.run([sys.executable, '-c', code, str(db)], capture_output=True, text=True, timeout=15)
        assert out.returncode == 7 and 'busy' in out.stdout
    out = subprocess.run([sys.executable, '-c', code, str(db)], capture_output=True, text=True, timeout=15)
    assert out.returncode == 0 and 'owned' in out.stdout


def test_os_releases_lock_after_owner_process_exit(tmp_path):
    code = "from pathlib import Path; from propria_containerkit.workspace_lock import EmbeddedWorkspaceLock; import os,sys; l=EmbeddedWorkspaceLock(Path(sys.argv[1])); l.acquire(); os._exit(0)"
    db = tmp_path / 'engine'
    subprocess.run([sys.executable, '-c', code, str(db)], check=True, timeout=15)
    with EmbeddedWorkspaceLock(db) as lock:
        assert lock.held


def test_two_workspace_instances_do_not_open_same_embedded_path(tmp_path):
    a, _ = store(tmp_path)
    b, _ = store(tmp_path)
    with a:
        with pytest.raises(WorkspaceUnavailable, match='already in use'):
            b.connect()
    with b:
        assert b.runtime_status()['embedded_process_lock'] is True


def test_shutdown_releases_workspace_after_api_lifespan_error(tmp_path):
    ws, _ = store(tmp_path)
    app = create_app(config=config(tmp_path), workspace=ws)
    async def go():
        with pytest.raises(RuntimeError, match='simulated'):
            async with app.router.lifespan_context(app):
                assert ws.runtime_status()['connected']
                raise RuntimeError('simulated')
    asyncio.run(go())
    assert ws.runtime_status()['lifecycle'] == 'closed'
    assert not ws.runtime_status()['embedded_process_lock']


def test_failed_native_close_retains_owner_lock(tmp_path):
    class FailClose(FakeSurreal):
        def close(self): raise RuntimeError('test close failure')
    cfg = config(tmp_path)
    ws = SurrealWorkspace(cfg, client=FailClose(), record_factory=lambda t, k: t+':'+k)
    ws.connect()
    try:
        with pytest.raises(RuntimeError): ws.close()
        with pytest.raises(WorkspaceLocked): EmbeddedWorkspaceLock(cfg.embedded_path).acquire()
    finally:
        ws._client.close = lambda: None
        ws.close()


@pytest.mark.parametrize('frame', [
    {'id':'x','method':'GET','path':'https://example.com/'},
    {'id':'x','method':'GET','path':'/api/../secrets'},
    {'id':'x','method':'GET','path':'/api/%2e%2e/settings'},
    {'id':'x','method':'GET','path':'/docs'},
    {'id':'x','method':'DELETE','path':'/api/containers'},
    {'id':'x','method':'POST','path':'/api/settings','body':{}},
    {'id':'x','method':'GET','path':'/api/containers','headers':{'Authorization':'x'}},
    {'id':'x','method':'GET','path':'/api/containers','body':{}},
    {'id':True,'method':'GET','path':'/api/health'},
])
def test_desktop_blocks_unsupported_paths_and_operations(frame):
    with pytest.raises(ProtocolError): validate_request(frame)


def test_desktop_roundtrip_same_api_and_database_closes(phone_files, tmp_path):
    ws, _ = store(tmp_path)
    app = create_app(config=config(tmp_path), workspace=ws, scan_roots={'phone':phone_files})
    frames = [
        {'id':'1','method':'GET','path':'/api/health'},
        {'id':'2','method':'POST','path':'/api/scans','body':{'root_id':'phone','provider':'phone'}},
        {'id':'3','method':'GET','path':'/api/packages'},
        {'id':'4','method':'GET','path':'/api/settings'},
        {'kind':'shutdown'},
    ]
    reader = io.BytesIO(b''.join(json.dumps(f).encode()+b'\n' for f in frames))
    writer = io.BytesIO()
    asyncio.run(serve_stdio(app, reader, writer))
    rows = [json.loads(line) for line in writer.getvalue().splitlines()]
    assert rows[0]['kind'] == 'ready' and rows[0]['protocol'] == PROTOCOL
    assert rows[-1]['kind'] == 'stopped'
    responses = {row['id']:json.loads(base64.b64decode(row['body_b64'])) for row in rows if row['kind']=='response'}
    assert responses['1']['status'] == 'ready'
    assert responses['2']['packages'] == 1
    assert len(responses['3']) == 1
    assert responses['4']['runtime']['connection_count_per_workspace'] == 1
    assert responses['4']['runtime']['application_uses_isolated_sessions'] is False
    assert ws.runtime_status()['lifecycle'] == 'closed'


def test_desktop_eof_and_oversized_frames_release_owner(tmp_path):
    for data in (b'', b'x'*(MAX_REQUEST_BYTES+2)):
        ws, _ = store(tmp_path)
        writer = io.BytesIO()
        asyncio.run(serve_stdio(create_app(config=config(tmp_path),workspace=ws),io.BytesIO(data),writer))
        rows = [json.loads(line) for line in writer.getvalue().splitlines()]
        assert rows[-1]['kind'] == 'stopped'
        assert not ws.runtime_status()['connected']
        if data: assert rows[1]['status'] == 413


def test_desktop_invalid_json_not_forwarded_and_next_request_works(tmp_path):
    ws, _ = store(tmp_path)
    reader = io.BytesIO(b'invalid\n'+json.dumps({'id':'ok','method':'GET','path':'/api/health'}).encode()+b'\n')
    writer = io.BytesIO()
    asyncio.run(serve_stdio(create_app(config=config(tmp_path), workspace=ws),reader,writer))
    rows = [json.loads(line) for line in writer.getvalue().splitlines()]
    assert rows[1]['status'] == 400
    assert rows[2]['status'] == 200


def test_private_protocol_downloads_issued_yaml_and_binary_zip(phone_files, tmp_path):
    from propria_containerkit.engine import discover
    from propria_containerkit.storage import LocalStorage
    import zipfile
    ws, _ = store(tmp_path)
    with ws:
        ws.save_report(discover(LocalStorage(phone_files), provider='phone'))
        pid = ws.list_packages()[0]['unit_id']
        cid = ws.list_containers()[0]['unit_id']
        ws.triage([pid], 'keep')
    app = create_app(config=config(tmp_path), workspace=ws, scan_roots={'phone':phone_files})
    frames = [
        {'id':'yaml','method':'GET','path':f'/api/packages/{pid}/manifest.yaml'},
        {'id':'zip','method':'GET','path':f'/api/containers/{cid}/sidecars.zip'},
        {'id':'settings','method':'GET','path':'/api/settings'},
    ]
    output = io.BytesIO()
    asyncio.run(serve_stdio(app,io.BytesIO(b''.join(json.dumps(x).encode()+b'\n' for x in frames)),output))
    rows = [json.loads(x) for x in output.getvalue().splitlines()]
    assert str(phone_files) in rows[0]['protected_paths']
    replies = {x['id']:x for x in rows if x['kind']=='response'}
    assert base64.b64decode(replies['yaml']['body_b64']).startswith(b'schema_version:')
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(replies['zip']['body_b64']))) as archive:
        assert '.propria/manifest.json' in archive.namelist()
    assert 'protected_paths' not in json.loads(base64.b64decode(replies['settings']['body_b64']))


def test_hosted_transport_capabilities_do_not_claim_session_manager(tmp_path):
    from propria_containerkit.workspace import WorkspaceConfig
    for url, expected in [('https://example.test',False),('wss://example.test/rpc',True)]:
        cfg = WorkspaceConfig(mode='hosted',url=url,data_dir=tmp_path)
        with SurrealWorkspace(cfg,client=FakeSurreal(),record_factory=lambda t,k:t+':'+k) as ws:
            status = ws.runtime_status()
            assert status['sdk_isolated_sessions_available'] is expected
            assert status['application_uses_isolated_sessions'] is False
            assert status['embedded_process_lock'] is False


def test_tauri_config_has_no_renderer_shell_or_filesystem_grants():
    root = Path(__file__).resolve().parents[1]
    cfg = json.loads((root/'web/src-tauri/tauri.conf.json').read_text())
    permissions = json.loads((root/'web/src-tauri/capabilities/desktop.json').read_text())['permissions']
    assert cfg['bundle']['externalBin'] == ['binaries/container-studio-core']
    assert 'allow-backend-request' in permissions
    assert not any(p.startswith(('shell:','fs:','sql:')) for p in permissions)
    assert cfg['app']['security']['csp'] and 'http://127.0.0.1:' not in cfg['app']['security']['csp']
    source = (root/'web/src-tauri/src/main.rs').read_text()
    assert source.index('tauri_plugin_single_instance::init') < source.index('DesktopBridge::start')


def test_no_new_database_engine_in_rust_and_sdk_pins_unchanged():
    import tomllib
    root = Path(__file__).resolve().parents[1]
    cargo = tomllib.loads((root/'web/src-tauri/Cargo.toml').read_text())
    py = tomllib.loads((root/'pyproject.toml').read_text())
    assert 'surrealdb' not in cargo['dependencies']
    assert 'surrealdb==3.0.0b10' in py['project']['optional-dependencies']['surreal']
    assert 'container-studio-desktop' in py['project']['scripts']
