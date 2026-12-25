"""The file-host import and its accepted-message index use distinct queues."""

import asyncio
from types import SimpleNamespace

from server.api import message_progress, sms_routes


def test_sms_workflow_pins_existing_index_queue(monkeypatch):
    monkeypatch.setenv("PROPRIA_VAULT_WORKER_QUEUE", "fixture-vault")
    monkeypatch.setenv("PROPRIA_WORKSPACE_WORKFLOW_QUEUE", "fixture-index")
    captured = []

    async def execute(_name, payload, _wid, *, env, **_):
        captured.append((env["PROPRIA_WORKSPACE_WORKFLOW_QUEUE"], payload["message_index_queue"]))
        return {"ok": True}

    monkeypatch.setattr(sms_routes, "execute", execute)
    assert asyncio.run(sms_routes._workflow(sms_routes.NAMES["start_workflow"], {}, timeout=1)) == {"ok": True}
    assert captured == [("fixture-vault", "fixture-index")]


def test_native_submit_keeps_configured_index_route_out_of_source_identity(monkeypatch):
    monkeypatch.setenv("PROPRIA_WORKSPACE_WORKFLOW_QUEUE", "fixture-index-a")
    captured = []

    async def start(_name, payload, wid, *, env, **_):
        captured.append((wid, env["PROPRIA_WORKSPACE_WORKFLOW_QUEUE"], payload["message_index_queue"]))

    monkeypatch.setattr(message_progress.bridge, "start", start)
    request = SimpleNamespace(headers={"prefer": "respond-async"})
    payload = {"source_b2_version_id": "fixture-version", "native": {"format": "google_voice_html", "expected_count": 1}}
    names = {"process_workflow": "fixture-process"}
    assert asyncio.run(message_progress.submit(request, payload, "fixture-package", names, "fixture-vault")).status_code == 202
    monkeypatch.setenv("PROPRIA_WORKSPACE_WORKFLOW_QUEUE", "fixture-index-b")
    assert asyncio.run(message_progress.submit(request, payload, "fixture-package", names, "fixture-vault")).status_code == 202
    assert captured[0][0] == captured[1][0]
    assert captured[0][1:] == ("fixture-vault", "fixture-index-a")
    assert captured[1][1:] == ("fixture-vault", "fixture-index-b")
