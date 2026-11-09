"""Sign-in recovery and honest health (B1, 2026-11-09). Byline: Claude Code · Sonnet · 2026-11-09.

The re-sign-in itself needs a hosted SurrealDB that drops a session; it is proven live (see
docs/receipts/2026-11-09-b1-container-studio-login.md). These tests cover the pieces that run offline.
"""
from fastapi.testclient import TestClient

from propria_containerkit.api import create_app
from propria_containerkit.async_transport import AsyncSurrealBridge, _auth_lost
from test_workspace import config, store


def test_auth_lost_recognises_server_refusals_only():
    assert _auth_lost(RuntimeError('Anonymous access not allowed'))
    assert _auth_lost(RuntimeError('The session has expired'))
    assert not _auth_lost(RuntimeError('There was a problem with the database: parse error'))


def test_bridge_keeps_credentials_only_after_signin_and_never_for_embedded():
    bridge = AsyncSurrealBridge('surrealkv://x')
    assert bridge._credentials is None
    try:
        bridge.signin({'username': 'u', 'password': 'p'})
    except ValueError:
        pass
    assert bridge._credentials is None


def test_health_is_200_when_reads_work_and_503_when_a_read_fails(tmp_path):
    ws, fake = store(tmp_path)
    app = create_app(config=config(tmp_path), workspace=ws)
    with TestClient(app) as client:
        ok = client.get('/api/health')
        assert ok.status_code == 200 and ok.json()['status'] == 'ready'

        def refuse(_rid):
            raise RuntimeError('Anonymous access not allowed')
        fake.select = refuse
        bad = client.get('/api/health')
        assert bad.status_code == 503
        assert bad.json()['status'] == 'database_unreadable'
        assert 'Anonymous access not allowed' in bad.json()['error']
