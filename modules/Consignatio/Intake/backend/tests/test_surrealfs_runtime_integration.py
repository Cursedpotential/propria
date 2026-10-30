"""Exercise the real donor against a separate persistent SurrealDB test process.

Set PROPRIA_TEST_SURREAL_BINARY to an explicit executable on the test VPS.
All data is synthetic. No production URL, credential, namespace or source is used.
The child process stops in finally; its database and logs remain for review.
"""

from __future__ import annotations

import asyncio
import copy
import json
import os
import secrets
import socket
import subprocess
import time
from pathlib import Path

import pytest
from test_surrealfs_units import UNIT_ID, FakePG, accepted

from casebible_index.projections.surrealfs_runtime import (
    SurrealWorkspaceBinding,
    open_surreal_unit_workspace,
)
from casebible_index.projections.surrealfs_units import (
    UnitProjectionConflict,
    UnitProjectionError,
    project_accepted_unit,
)


@pytest.mark.parametrize(
    "changed",
    [
        {"actor": "root"},
        {"actor": "../alice"},
        {"namespace": "probata"},
        {"endpoint": "ws://user:secret@localhost:8000/rpc"},
        {"endpoint": "ws://localhost:8000/rpc?token=secret"},
        {"database": ""},
    ],
)
def test_runtime_rejects_unsafe_binding_before_connection(changed):
    """Invalid scope and URL credentials fail before the SDK can make a connection."""
    fields = {
        "endpoint": "ws://localhost:8000/rpc",
        "namespace": "intake",
        "database": "fixture",
        "actor": "alice",
        "username": "reader",
        "password": "secret",
    }
    fields.update(changed)
    with pytest.raises(UnitProjectionError):
        SurrealWorkspaceBinding(**fields)


def test_binding_repr_never_contains_password():
    """Routine logging of a validated binding cannot print its database password."""
    binding = SurrealWorkspaceBinding(
        "ws://localhost:8000/rpc",
        "intake",
        "fixture",
        "alice",
        "reader",
        "hidden-secret",
    )
    assert "hidden-secret" not in repr(binding)


@pytest.mark.skipif(
    not os.environ.get("PROPRIA_TEST_SURREAL_BINARY"),
    reason="requires explicit isolated SurrealDB binary on test VPS",
)
def test_real_surrealfs_process_restart_and_database_scoped_reader(tmp_path, monkeypatch):
    """Persist real donor pointers, restart only the test process, and cold-read exact refs.

    Synthetic authority replaces PG only; SurrealFS and SurrealDB are actual components.
    Verifies private actor scope, read-only DB role, drift refusal and working material.
    Does not establish PG integration, B2 availability, parser execution or UI acceptance.
    """
    from surrealdb import AsyncSurreal
    from surrealfs import PermissionDenied, SurrealFs, apply_schema

    binary = Path(os.environ["PROPRIA_TEST_SURREAL_BINARY"])
    assert binary.is_absolute() and binary.is_file()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    endpoint = f"ws://127.0.0.1:{port}/rpc"
    root_password, reader_password = secrets.token_urlsafe(30), secrets.token_urlsafe(30)
    binding = SurrealWorkspaceBinding(
        endpoint,
        "intake",
        "runtime_fixture",
        "alice",
        "workspace_reader",
        reader_password,
    )
    snapshot = accepted()
    authority = FakePG(copy.deepcopy(snapshot))
    process = None
    logs = []

    def start_server(attempt):
        """Launch a loopback child; the VPS runner supplies the parent memory/CPU cgroup."""
        output = (tmp_path / f"surreal-{attempt}.log").open("wb")
        logs.append(output)
        child = subprocess.Popen(
            [
                str(binary),
                "start",
                "--bind",
                f"127.0.0.1:{port}",
                "--user",
                "fixture_root",
                "--pass",
                root_password,
                f"rocksdb:{tmp_path / 'database'}",
            ],
            stdout=output,
            stderr=subprocess.STDOUT,
        )
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            if child.poll() is not None:
                raise AssertionError(f"isolated SurrealDB exited {child.returncode}")
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                    return child
            except OSError:
                time.sleep(0.1)
        child.terminate()
        child.wait(timeout=10)
        raise AssertionError("isolated SurrealDB did not become reachable")

    async def seed():
        """Provision only the isolated fixture DB, then use the real H04 publisher."""
        async with AsyncSurreal(endpoint) as db:
            await db.signin({"username": "fixture_root", "password": root_password})
            await db.use("intake", "runtime_fixture")
            await apply_schema(db)
            await db.query(
                "DEFINE USER workspace_reader ON DATABASE PASSWORD "
                + json.dumps(reader_password)
                + " ROLES VIEWER;",
            )
            await db.query(
                "DEFINE USER workspace_writer ON DATABASE PASSWORD "
                + json.dumps(reader_password)
                + " ROLES EDITOR;",
            )
            fs = SurrealFs(db, user="alice")
            receipt = await project_accepted_unit(
                fs,
                authority,
                unit_id=UNIT_ID,
                revision="7",
                base_path=binding.base_path,
            )
            assert receipt.files_verified == 6
            await fs.write_text(f"{receipt.workspace_path}/working/draft.md", "Private draft v1")
            await fs.write_text(f"{receipt.workspace_path}/derived/notes.md", "Derived context")

    async def verify():
        """Read after process restart through a fresh database-role-limited connection."""
        async with open_surreal_unit_workspace(binding, authority) as reader:
            receipt = await reader.inspect(UNIT_ID, "7")
            assert receipt.status == "verified" and receipt.files_verified == 6
            pointer = await reader.member(UNIT_ID, "7", "unit-member-04")
            assert pointer["originals"][0]["provider_version_id"] == "4_fixture_version_4"
            assert pointer["native_locator"] == "fixture:archive/entry#4"
            authority.snapshot["members"][0]["originals"][0]["provider_version_id"] = "changed"
            with pytest.raises(UnitProjectionConflict):
                await reader.inspect(UNIT_ID, "7")
            authority.snapshot = copy.deepcopy(snapshot)
        other = SurrealWorkspaceBinding(
            endpoint,
            "intake",
            "runtime_fixture",
            "bob",
            "workspace_reader",
            reader_password,
        )
        async with open_surreal_unit_workspace(other, authority) as reader:
            with pytest.raises(UnitProjectionError, match="incomplete"):
                await reader.inspect(UNIT_ID, "7")
        async with AsyncSurreal(endpoint) as db:
            await db.signin(
                {
                    "namespace": "intake",
                    "database": "runtime_fixture",
                    "username": "workspace_reader",
                    "password": reader_password,
                }
            )
            await db.use("intake", "runtime_fixture")
            fs = SurrealFs(db, user="alice")
            root = f"{binding.base_path}/{UNIT_ID}"
            assert await fs.read_text(f"{root}/working/draft.md") == "Private draft v1"
            assert await fs.read_text(f"{root}/derived/notes.md") == "Derived context"
            with pytest.raises(PermissionDenied):
                await fs.write_text(f"{root}/working/draft.md", "must not persist")
            assert await fs.read_text(f"{root}/working/draft.md") == "Private draft v1"
            with pytest.raises(PermissionDenied):
                await SurrealFs(db, user="bob").read_text(f"{root}/working/draft.md")

    async def verify_routes():
        """Exercise real route preparation/retry/reopen with synthetic catalog authority only."""
        from fastapi import FastAPI
        from httpx import ASGITransport, AsyncClient
        from test_placement_unit_bridge import accepted_pair

        from casebible_index import surrealfs_api
        from casebible_index.projections.placement_unit_bridge import PlacementAcceptedReader
        from casebible_index.projections.surrealfs_service import access_workspace

        unit, placement_receipt = accepted_pair()

        class Catalog:
            async def read_unit(self, unit_id):
                return unit if unit_id == unit["unit_id"] else None

            async def read_receipt(self, receipt_id):
                return placement_receipt if receipt_id == placement_receipt["receipt_id"] else None

        monkeypatch.setattr(surrealfs_api, "ExistingIntakePlacementReader", lambda mode: Catalog())
        token_path, password_path = tmp_path / "service-token", tmp_path / "db-password"
        token_path.write_text("t" * 40)
        password_path.write_text(reader_password)
        locks = tmp_path / "locks"
        locks.mkdir()
        for key, value in {
            "SERVICE_TOKEN_FILE": str(token_path),
            "PASSWORD_FILE": str(password_path),
            "ENDPOINT": endpoint,
            "NAMESPACE": "intake",
            "DATABASE": "runtime_fixture",
            "USERNAME": "workspace_writer",
            "LOCK_DIR": str(locks),
        }.items():
            monkeypatch.setenv("PROPRIA_WORKSPACE_" + key, value)

        async def dispatch(subject, unit_id, revision, receipt_id):
            # This test exercises the real Activity body operation; Go/Temporal is a separate gate.
            await access_workspace(
                surrealfs_api.subject_binding(subject),
                PlacementAcceptedReader(Catalog(), receipt_id),
                unit_id=unit_id,
                revision=revision,
                publish=True,
                lock_directory=locks,
            )

        monkeypatch.setattr(surrealfs_api, "dispatch_workspace", dispatch)
        app = FastAPI()
        app.include_router(surrealfs_api.router)
        headers = {"Authorization": "Bearer " + "t" * 40, "X-Propria-Subject": "fixture-owner"}
        path = (
            f"/workspaces/units/{unit['unit_id']}/revisions/8"
            f"?receipt_id={placement_receipt['receipt_id']}"
        )
        async with AsyncClient(transport=ASGITransport(app), base_url="http://fixture") as client:
            assert (await client.get(path, headers=headers)).status_code == 409
            results = await asyncio.gather(*[client.post(path, headers=headers) for _ in range(2)])
            assert [r.status_code for r in results] == [200, 200], [r.text for r in results]
            initial = results[0].json()
            assert initial == results[1].json()
            assert initial["manifest"]["revision"] == "8"
            assert initial["manifest"]["missing_member_refs"] == ["member-2"]
            assert (await client.get(path, headers=headers)).json() == initial
            other = {**headers, "X-Propria-Subject": "another-owner"}
            assert (await client.get(path, headers=other)).status_code == 409
            assert (await client.post(path + "&mode=DEV", headers=headers)).status_code == 409
            unit["decision_ref"] = "changed-after-publication"
            assert (await client.post(path, headers=headers)).status_code == 409
            assert (await client.get(path, headers=headers)).status_code == 409

    try:
        process = start_server("seed")
        asyncio.run(seed())
        process.terminate()
        process.wait(timeout=15)
        process = start_server("reopen")
        asyncio.run(verify())
        asyncio.run(verify_routes())
    finally:
        if process is not None and process.poll() is None:
            process.terminate()
            process.wait(timeout=15)
        for output in logs:
            output.close()
