"""Container Studio mount (/api/studio) and live channel (/api/live) in the Platform API (plan D9, D10).

Unit tests use a real closed port for "database unreachable"; nothing is mocked. The integration test needs a
real SurrealDB 3 and a database-scoped login; set STUDIO_LIVE_TEST_URL, STUDIO_LIVE_TEST_NAMESPACE,
STUDIO_LIVE_TEST_DATABASE, STUDIO_LIVE_TEST_USER and STUDIO_LIVE_TEST_PASSWORD, then run ``pytest -m integration``.
It defines the scratch table cs_live_probe, inserts one record, reads it back, and removes the table afterwards.
"""

from __future__ import annotations

import asyncio
import json
import os
import socket
import threading
import time

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

pytest.importorskip("propria_containerkit", reason="Container Studio kit is not installed in this environment")

from server.studio import register_studio
from server.studio.live import LiveHub, LiveSource, register_live_routes
from server.studio.mount import StudioMount, chain_lifespan


def _closed_port() -> int:
    """Return a localhost port with nothing listening on it."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _env(monkeypatch: pytest.MonkeyPatch, **values: str) -> None:
    """Replace every CS_* and PROPRIA_CONTEXT_SURREAL_* variable with ``values``."""
    for name in list(os.environ):
        if name.startswith(("CS_", "PROPRIA_CONTEXT_SURREAL_")):
            monkeypatch.delenv(name, raising=False)
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    # The mounted kit's search client needs the Platform API's internal address (2026-11-25); loopback in the image.
    monkeypatch.setenv("PLATFORM_API_URL", "http://127.0.0.1:8000")


def test_backend_starts_with_database_unreachable(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    """With SurrealDB unreachable, startup completes and /api/studio answers with a clear error."""
    url = f"ws://127.0.0.1:{_closed_port()}/rpc"
    _env(
        monkeypatch,
        CS_DB_MODE="hosted",
        CS_DB_URL=url,
        CS_DB_USERNAME="container_studio",
        CS_DB_PASSWORD="unused",
        CS_DB_AUTH_LEVEL="database",
        CS_DATA_DIR=str(tmp_path),
        CS_SCAN_ROOTS_JSON=json.dumps({"vault-v1": str(tmp_path / "absent") + "/*"}),
    )
    app = FastAPI()
    register_studio(app)
    started = time.monotonic()
    with TestClient(app) as client:
        assert time.monotonic() - started < 5, "startup must not wait on SurrealDB"
        health = client.get("/api/studio/api/health")
        assert health.status_code == 200
        body = health.json()
        assert body["status"] == "database_unavailable"
        assert url.removesuffix("/rpc") in body["error"] or "connecting" in body["error"]
        listing = client.get("/api/studio/api/containers")
        assert listing.status_code == 503
        assert listing.json()["detail"]
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            studio = client.get("/api/live/status").json()["sources"]["studio"]
            if "failed" in (studio["error"] or ""):
                break
            time.sleep(0.2)
        assert studio["state"] == "down" and "failed" in studio["error"]
        assert "not configured" in client.get("/api/live/status").json()["sources"]["catalog"]["error"]


def test_unconfigured_studio_answers_503_with_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without CS_DB_MODE=hosted, every /api/studio path answers 503 naming the settings to add."""
    _env(monkeypatch)
    app = FastAPI()
    register_studio(app)
    with TestClient(app) as client:
        response = client.get("/api/studio/api/health")
        assert response.status_code == 503
        assert "CS_DB_MODE=hosted" in response.json()["error"]


def _live_settings() -> dict[str, str] | None:
    """Return the STUDIO_LIVE_TEST_* settings, or None when any is missing."""
    keys = ("URL", "NAMESPACE", "DATABASE", "USER", "PASSWORD")
    values = {key: os.environ.get(f"STUDIO_LIVE_TEST_{key}", "") for key in keys}
    return values if all(values.values()) else None


class _Server(threading.Thread):
    """Run an app under uvicorn on a free localhost port in a background thread."""

    def __init__(self, app: FastAPI) -> None:
        import uvicorn

        super().__init__(daemon=True)
        self.port = _closed_port()
        self.server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=self.port, log_level="warning"))

    def run(self) -> None:
        """Serve until ``should_exit`` is set."""
        self.server.run()


@pytest.mark.integration
def test_live_channel_emits_change_for_scratch_insert() -> None:
    """Insert into a scratch table, read it back, see create and delete on /api/live, then remove the table."""
    settings = _live_settings()
    if settings is None:
        pytest.skip("set STUDIO_LIVE_TEST_URL/NAMESPACE/DATABASE/USER/PASSWORD to a real SurrealDB 3")
    from surrealdb import AsyncSurreal

    ns, db_name = settings["NAMESPACE"], settings["DATABASE"]
    signin = {"namespace": ns, "database": db_name, "username": settings["USER"], "password": settings["PASSWORD"]}

    async def admin(sql: str) -> object:
        """Run one statement block as the scoped login."""
        async with AsyncSurreal(settings["URL"]) as db:
            await db.signin(signin)
            await db.use(ns, db_name)
            return await db.query(sql)

    asyncio.run(admin("DEFINE TABLE IF NOT EXISTS cs_live_probe SCHEMALESS;"))
    source = LiveSource("studio", settings["URL"], ns, db_name, signin, ("cs_live_probe",))
    hub = LiveHub([source])
    app = FastAPI()
    register_live_routes(app, hub)
    chain_lifespan(app, StudioMount(app=FastAPI()), hub)
    server = _Server(app)
    server.start()
    try:
        base = f"http://127.0.0.1:{server.port}"
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            try:
                if httpx.get(f"{base}/api/live/status").json()["sources"]["studio"]["state"] == "live":
                    break
            except httpx.TransportError:
                pass
            time.sleep(0.2)
        else:
            pytest.fail("live hub never reached state live")

        events: list[dict] = []
        done = threading.Event()

        def read_stream() -> None:
            """Collect change events from /api/live until a delete arrives."""
            with httpx.stream("GET", f"{base}/api/live?tables=cs_live_probe", timeout=30) as response:
                kind = None
                for line in response.iter_lines():
                    if line.startswith("event: "):
                        kind = line[7:]
                    elif line.startswith("data: ") and kind == "change":
                        events.append(json.loads(line[6:]))
                        if events[-1]["action"] == "delete":
                            done.set()
                            return

        reader = threading.Thread(target=read_stream, daemon=True)
        reader.start()
        time.sleep(1.0)
        created = asyncio.run(
            admin("CREATE cs_live_probe:probe SET note = 'd10 live test'; SELECT * FROM cs_live_probe:probe;")
        )
        assert "d10 live test" in json.dumps(created, default=str)
        asyncio.run(admin("DELETE cs_live_probe:probe;"))
        assert done.wait(15), f"no delete event; got {events}"
        assert [e["action"] for e in events] == ["create", "delete"]
        assert events[0]["source"] == "studio" and events[0]["table"] == "cs_live_probe"
        assert events[0]["id"] == "cs_live_probe:probe"
        assert events[0]["record"]["note"] == "d10 live test" and events[0]["at"]
    finally:
        server.server.should_exit = True
        server.join(10)
        asyncio.run(admin("REMOVE TABLE IF EXISTS cs_live_probe;"))


def test_password_file_is_read_when_password_unset(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    """CS_DB_PASSWORD_FILE supplies the password to both the mount and the live channel; a missing file is named."""
    from server.studio.live import studio_source, with_password_file

    secret = tmp_path / "password"
    secret.write_text("s3cret\n", encoding="utf-8")
    env = {
        "CS_DB_MODE": "hosted",
        "CS_DB_URL": "ws://127.0.0.1:1/rpc",
        "CS_DB_USERNAME": "container_studio",
        "CS_DB_PASSWORD_FILE": str(secret),
    }
    resolved = with_password_file(env)
    assert isinstance(resolved, dict) and resolved["CS_DB_PASSWORD"] == "s3cret"
    source = studio_source(env)
    assert isinstance(source, LiveSource) and source.signin["password"] == "s3cret"
    missing = with_password_file({**env, "CS_DB_PASSWORD_FILE": str(tmp_path / "absent")})
    assert isinstance(missing, str) and "CS_DB_PASSWORD_FILE is unreadable" in missing
    _env(monkeypatch, **env, CS_DATA_DIR=str(tmp_path))
    app = FastAPI()
    register_studio(app)
    with TestClient(app) as client:
        body = client.get("/api/studio/api/health").json()
        assert body["status"] == "database_unavailable", body
