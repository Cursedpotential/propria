"""Check workspace secrets, open without a receipt, prepare needing one, and retry/readback."""

import asyncio
from pathlib import Path

import pytest
from fastapi import FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient

from casebible_index import surrealfs_api


@pytest.mark.parametrize(
    "kind", ["missing", "directory", "short", "large", "utf8", "symlink", "unreadable", "growing"]
)
def test_secret_read_fails_closed_without_exposing_file_content(monkeypatch, tmp_path, kind):
    """Malformed mounts, links, permission errors and growth produce a bounded safe 503."""
    path = tmp_path / "credential"
    if kind == "directory":
        path.mkdir()
    elif kind != "missing":
        data = b"s" * 40
        if kind == "short":
            data = b"s"
        elif kind == "large":
            data = b"s" * 4099
        elif kind == "utf8":
            data = b"\xff" * 40
        path.write_bytes(data)
    if kind == "symlink":
        link = tmp_path / "link"
        link.symlink_to(path)
        path = link
    if kind == "unreadable":

        def denied(*args, **kwargs):
            raise PermissionError("do not expose secret path or content")

        monkeypatch.setattr(surrealfs_api.os, "open", denied)
    if kind == "growing":
        original = Path.lstat

        def growing(self, *args, **kwargs):
            info = original(self, *args, **kwargs)
            if self == path:
                self.write_bytes(b"s" * 9000)
            return info

        monkeypatch.setattr(Path, "lstat", growing)
    monkeypatch.setenv("FIXTURE_SECRET", str(path))
    with pytest.raises(HTTPException) as error:
        surrealfs_api.workspace_secret("FIXTURE_SECRET")
    assert error.value.status_code == 503
    assert error.value.detail.startswith(
        "Workspace credentials are unavailable: set FIXTURE_SECRET"
    )


def test_open_needs_no_receipt_and_prepare_does(monkeypatch, tmp_path):
    """GET opens persisted pointers without a receipt; POST refuses to prepare without one."""
    password = tmp_path / "db-password"
    password.write_text("p" * 40)
    for key, value in {
        "PASSWORD_FILE": str(password),
        "ENDPOINT": "ws://127.0.0.1:1/rpc",
        "NAMESPACE": "intake",
        "DATABASE": "fixture",
        "USERNAME": "writer",
    }.items():
        monkeypatch.setenv("PROPRIA_WORKSPACE_" + key, value)
    opened, dispatched = [], []

    async def fake_open(binding, unit_id, revision):
        opened.append((binding.actor, unit_id, revision))
        return {"status": "opened"}

    async def fake_dispatch(*args):
        dispatched.append(args)

    monkeypatch.setattr(surrealfs_api, "open_persisted_workspace", fake_open)
    monkeypatch.setattr(surrealfs_api, "dispatch_workspace", fake_dispatch)
    app = FastAPI()
    app.include_router(surrealfs_api.router)

    async def check():
        async with AsyncClient(transport=ASGITransport(app), base_url="http://fixture") as client:
            path = "/workspaces/units/unit-fixture/revisions/8"
            headers = {"X-Propria-Subject": "tailscale:owner@example.test"}
            assert (await client.get(path)).status_code == 403
            assert (await client.get(path, headers=headers)).json() == {"status": "opened"}
            assert (await client.post(path, headers=headers)).status_code == 422
            assert not dispatched
            posted = await client.post(
                path + "?receipt_id=receipt-fixture&mode=DEV", headers=headers
            )
            assert posted.status_code == 200 and len(dispatched) == 1
            bad = path.replace("/8", "/9007199254740992.0")
            assert (await client.get(bad, headers=headers)).status_code == 409

    asyncio.run(check())
    first = surrealfs_api.subject_binding("actor-a")
    second = surrealfs_api.subject_binding("actor-b")
    assert first.actor != second.actor and first.base_path.startswith("/home/subject_")


def test_dispatch_joins_same_selection_without_credential_or_source_payload(monkeypatch):
    """Repeated HTTP attempts use the same durable ID and preserve exact string revisions."""
    from temporalio.client import Client
    from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy

    calls = []

    class Handle:
        async def result(self):
            return {"files_verified": 3}

    class Connection:
        async def start_workflow(self, name, request, **options):
            calls.append((name, request, options))
            return Handle()

    async def connect(*args, **kwargs):
        return Connection()

    monkeypatch.setattr(Client, "connect", connect)
    monkeypatch.setenv("TEMPORAL_ADDRESS", "127.0.0.1:7233")
    monkeypatch.setenv("PROPRIA_WORKSPACE_WORKFLOW_QUEUE", "proffer-v1")
    monkeypatch.setenv("TEMPORAL_TASK_QUEUE", "superindex-fixture")

    async def check():
        for _ in range(2):
            await surrealfs_api.dispatch_workspace("actor", "unit", "9007199254740993", "receipt")

    asyncio.run(check())
    assert calls[0] == calls[1]
    name, request, options = calls[0]
    assert name == "PrepareUnitWorkspaceWorkflow"
    assert request == {
        "subject": "actor",
        "unit_id": "unit",
        "revision": "9007199254740993",
        "receipt_id": "receipt",
        "mode": "LIVE",
        "activity_task_queue": "superindex-fixture",
    }
    assert options["id_conflict_policy"] == WorkflowIDConflictPolicy.USE_EXISTING
    assert options["id_reuse_policy"] == WorkflowIDReusePolicy.ALLOW_DUPLICATE
