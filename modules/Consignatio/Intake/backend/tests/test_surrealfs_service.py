"""Check workspace authentication, retry/readback and kernel lock ownership boundaries."""

import asyncio
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient

from casebible_index import surrealfs_api
from casebible_index.projections.surrealfs_runtime import SurrealWorkspaceBinding
from casebible_index.projections.surrealfs_service import workspace_write_lock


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
    assert error.value.detail == "Workspace credentials are unavailable"


def test_route_auth_and_dev_fail_before_catalog_or_filesystem(monkeypatch, tmp_path):
    """Spoofed subjects and DEV writes cannot dispatch catalog reads or workspace writes."""
    token = tmp_path / "service-token"
    token.write_text("t" * 40)
    password = tmp_path / "db-password"
    password.write_text("p" * 40)
    for key, value in {
        "SERVICE_TOKEN_FILE": str(token),
        "PASSWORD_FILE": str(password),
        "ENDPOINT": "ws://127.0.0.1:1/rpc",
        "NAMESPACE": "intake",
        "DATABASE": "fixture",
        "USERNAME": "writer",
    }.items():
        monkeypatch.setenv("PROPRIA_WORKSPACE_" + key, value)
    calls = []

    async def forbidden(*args, **kwargs):
        calls.append(kwargs)
        raise AssertionError("unauthorized dispatch")

    monkeypatch.setattr(surrealfs_api, "access_workspace", forbidden)
    app = FastAPI()
    app.include_router(surrealfs_api.router)

    async def check():
        async with AsyncClient(transport=ASGITransport(app), base_url="http://fixture") as client:
            path = "/workspaces/units/unit-fixture/revisions/8?receipt_id=receipt-fixture"
            assert (
                await client.get(path, headers={"X-Propria-Subject": "victim"})
            ).status_code == 401
            headers = {
                "Authorization": "Bearer " + "t" * 40,
                "X-Propria-Subject": "tailscale:owner@example.test",
            }
            assert (await client.post(path + "&mode=DEV", headers=headers)).status_code == 409
            assert (
                await client.get(path.replace("/8?", "/9007199254740992.0?"), headers=headers)
            ).status_code == 409

    asyncio.run(check())
    assert not calls
    first = surrealfs_api.actor_binding("Bearer " + "t" * 40, "actor-a")
    second = surrealfs_api.actor_binding("Bearer " + "t" * 40, "actor-b")
    assert first.actor != second.actor and first.base_path.startswith("/home/subject_")


@pytest.mark.skipif(sys.platform == "win32", reason="production Linux kernel flock")
def test_shared_lock_blocks_another_process_then_releases(tmp_path):
    """Separate workers cannot publish into the same database until the owning FD closes."""
    binding = SurrealWorkspaceBinding(
        "ws://localhost:8000/rpc",
        "intake",
        "fixture",
        "alice",
        "writer",
        "password",
    )
    script = """
import asyncio,sys
from pathlib import Path
from casebible_index.projections.surrealfs_service import workspace_write_lock
from casebible_index.projections.surrealfs_runtime import SurrealWorkspaceBinding
async def run():
    binding=SurrealWorkspaceBinding('ws://localhost:8000/rpc','intake','fixture','bob','writer','password')
    try:
        async with workspace_write_lock(Path(sys.argv[1]),binding,timeout=0.15): print('acquired')
    except TimeoutError: print('blocked')
asyncio.run(run())
"""

    async def run():
        async with workspace_write_lock(tmp_path, binding):
            result = await asyncio.to_thread(
                subprocess.run,
                [sys.executable, "-c", script, str(tmp_path)],
                capture_output=True,
                text=True,
                timeout=10,
                env=os.environ.copy(),
            )
            assert result.returncode == 0, result.stderr
            assert result.stdout.strip() == "blocked"
        result = await asyncio.to_thread(
            subprocess.run,
            [sys.executable, "-c", script, str(tmp_path)],
            capture_output=True,
            text=True,
            timeout=10,
            env=os.environ.copy(),
        )
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == "acquired"

    asyncio.run(run())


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
