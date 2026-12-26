"""STEP 2 routes: contract shape, guards before any work, pollers and state mapping."""

import json
from types import SimpleNamespace

import pytest
import pytest_asyncio
from fastapi import FastAPI, HTTPException, Request
from httpx import ASGITransport, AsyncClient
from temporalio.client import WorkflowExecutionStatus
from temporalio.exceptions import ApplicationError

from casebible_index import identity
from casebible_index.identity import Identity
from casebible_index.investigation import duckdb_api, package_process

# The rig's stand-in for the Platform API's verified identity (task gates, 2026-11-16): start and
# progress take only a verified caller with the approved case's matter; headers are refused.
VERIFIED_HEADER = "x-test-verified-subject"
HEADERS = {VERIFIED_HEADER: "owner"}
START = "/context/packages/pkg-1/process"


def unit(*names, missing=()):
    members = [
        {
            "member_id": name,
            "native_path": "export/" + name,
            "required": True,
            "source": {
                "occurrence_id": "o-" + name,
                "version_id": "v-" + name,
                "provider_version_id": "b2-" + name,
                "source_ref": "b2://bucket/export/" + name,
                "source_kind": "human_messaging",
            },
        }
        for name in names
    ]
    members += [
        {"member_id": m, "native_path": "export/" + m, "required": True, "source": None}
        for m in missing
    ]
    return {"unit_id": "pkg-1", "declaration": {"members": members}}


class Handle:
    def __init__(self, status, progress=None, query_error=None):
        self.status, self.progress, self.query_error = status, progress, query_error

    async def describe(self):
        return SimpleNamespace(status=self.status)

    async def query(self, name):
        assert name == "progress"
        if self.query_error:
            raise self.query_error
        return self.progress


class FakeTemporal:
    """Records starts and serves a handle; the pollers answer is injectable."""

    namespace = "default"

    def __init__(self, handle=None, pollers=2):
        self.started, self.handle, self.pollers = [], handle, pollers
        self.workflow_service = SimpleNamespace(describe_task_queue=self.describe_task_queue)

    async def describe_task_queue(self, request):
        assert request.task_queue.name == "proffer-desktop-v1"
        if self.pollers is None:
            raise RuntimeError("temporal unavailable")
        return SimpleNamespace(pollers=[object()] * self.pollers)

    async def start_workflow(self, name, payload, **kwargs):
        self.started.append((name, payload, kwargs))

    def get_workflow_handle(self, workflow_id):
        assert workflow_id.startswith("package-process-")
        return self.handle


@pytest_asyncio.fixture
async def rig(tmp_path, monkeypatch):
    monkeypatch.setenv("PROPRIA_WORKSPACE_WORKFLOW_QUEUE", "proffer-desktop-v1")
    monkeypatch.setenv("TEMPORAL_TASK_QUEUE", "proffer-desktop-v1")
    state = SimpleNamespace(temporal=FakeTemporal(), unit=unit("a.xml", "b.json"), reads=0)

    async def read_unit_payload(subject, matter, unit_id):
        state.reads += 1
        if unit_id != "pkg-1":
            raise HTTPException(404, "Logical unit is unavailable in the selected scope")
        return state.unit

    async def temporal_client():
        return state.temporal

    async def submit_package_task(task):
        state.temporal.started.append(task)
        return package_process.workflow_id(task["package_id"], task["request_key"])

    monkeypatch.setattr(package_process, "read_unit_payload", read_unit_payload)
    monkeypatch.setattr(package_process, "temporal_client", temporal_client)
    monkeypatch.setattr(package_process, "submit_package_task", submit_package_task)
    app = FastAPI()
    app.include_router(package_process.router)

    def verified(request: Request) -> Identity:
        """Stand in for the Platform API's verified identity, marked explicitly by the test."""
        subject = request.headers.get(VERIFIED_HEADER)
        if not subject:
            return identity.verified_caller(request)  # the real dependency: 401
        return Identity(subject, "m1")

    app.dependency_overrides[identity.verified_caller] = verified
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as session:
        yield session, state


def test_members_are_the_received_sources_with_their_b2_pins():
    members = package_process.members_of(unit("a.xml", missing=("later.jpg",)))
    assert members == [
        {
            "path": "export/a.xml",
            "member_id": "a.xml",
            "occurrence_id": "o-a.xml",
            "version_id": "v-a.xml",
            "b2_version": "b2-a.xml",
            "source_ref": "b2://bucket/export/a.xml",
            "source_kind": "human_messaging",
        }
    ]
    assert package_process.members_of({"unit_id": "x"}) == []


def test_workflow_id_depends_only_on_package_and_request_key():
    a = package_process.workflow_id("p", "k")
    assert a == package_process.workflow_id("p", "k")
    assert a != package_process.workflow_id("p", "k2") != package_process.workflow_id("p2", "k")
    assert a.startswith("package-process-")


@pytest.mark.asyncio
async def test_resolve_activity_returns_members_and_refuses_bad_selection(monkeypatch):
    async def read_unit_payload(subject, matter, unit_id):
        if unit_id == "gone":
            raise HTTPException(404, "Logical unit is unavailable in the selected scope")
        return unit("a.xml")

    monkeypatch.setattr(package_process, "read_unit_payload", read_unit_payload)
    request = {"subject": "owner", "matter_id": "m1", "package_id": "pkg-1"}
    result = await package_process.resolve_members(request)
    assert result["package_id"] == "pkg-1" and result["members"][0]["b2_version"] == "b2-a.xml"
    with pytest.raises(ApplicationError) as missing:
        await package_process.resolve_members({**request, "package_id": "gone"})
    assert missing.value.non_retryable
    with pytest.raises(ApplicationError):
        await package_process.resolve_members({"subject": "owner"})


@pytest.mark.asyncio
async def test_identity_headers_are_refused_without_a_verified_identity(rig):
    """Header identity, even complete, starts and reads nothing: 401 (task gates, 2026-11-16)."""
    client, state = rig
    poll = START + "/package-process-x"
    for headers in ({}, {"X-Propria-Subject": "owner"},
                    {"X-Propria-Subject": "owner", "X-Propria-Matter-Id": "m1"},
                    {"X-authentik-uid": "owner", "X-Propria-Matter-Id": "m1"}):
        assert (
            await client.post(START, json={"request_key": "k"}, headers=headers)
        ).status_code == 401
        assert (await client.get(poll, headers=headers)).status_code == 401
    assert state.reads == 0 and state.temporal.started == []


@pytest.mark.asyncio
async def test_no_format_parser_or_member_input_is_accepted(rig):
    client, state = rig
    for extra in ({"format": "sms_xml"}, {"parser": "sbv"}, {"template": "csv"}, {"sources": []}):
        response = await client.post(START, json={"request_key": "k", **extra}, headers=HEADERS)
        assert response.status_code == 422, extra
    assert (await client.post(START, json={}, headers=HEADERS)).status_code == 422
    assert state.temporal.started == []


@pytest.mark.asyncio
async def test_a_mode_query_from_an_older_client_is_ignored(rig):
    client, state = rig
    response = await client.post(START + "?mode=DEV", json={"request_key": "k"}, headers=HEADERS)
    assert response.status_code == 202
    assert len(state.temporal.started) == 1


@pytest.mark.asyncio
async def test_start_dispatches_one_validated_go_task_with_the_exact_payload(rig):
    client, state = rig
    response = await client.post(START, json={"request_key": "run-1"}, headers=HEADERS)
    assert response.status_code == 202
    assert response.json() == {"workflow_id": package_process.workflow_id("pkg-1", "run-1")}
    # Identity comes from the verified caller. Parsing and task queues belong to the Go worker.
    assert state.temporal.started == [{
        "subject": "owner",
        "matter_id": "m1",
        "request_key": "run-1",
        "package_id": "pkg-1",
    }]


@pytest.mark.asyncio
async def test_unknown_or_empty_packages_are_refused_before_dispatch(rig):
    client, state = rig
    gone = await client.post(
        "/context/packages/nope/process", json={"request_key": "k"}, headers=HEADERS
    )
    assert gone.status_code == 404
    state.unit = unit(missing=("x.xml",))
    empty = await client.post(START, json={"request_key": "k"}, headers=HEADERS)
    assert empty.status_code == 422
    assert state.temporal.started == []


@pytest.mark.asyncio
async def test_a_container_package_with_no_inline_members_is_started(rig):
    client, state = rig
    state.unit = {"unit_id": "pkg-1", "declaration": {"container_id": "c1", "member_count": 2}}
    started = await client.post(START, json={"request_key": "k"}, headers=HEADERS)
    assert started.status_code == 202 and len(state.temporal.started) == 1
    state.unit = {"unit_id": "pkg-1", "declaration": {"container_id": "c1", "member_count": 0}}
    assert (
        await client.post(START, json={"request_key": "k2"}, headers=HEADERS)
    ).status_code == 422


PROGRESS = {
    "package_id": "pkg-1",
    "state": "running",
    "members": [
        {
            "path": "export/a.xml",
            "b2_version": "b2-a",
            "detected_format": "smsbackuprestore_sms_xml",
            "route": "sbv",
            "step": "extracting",
            "native_count": 12,
        }
    ],
}


@pytest.mark.asyncio
async def test_progress_adds_temporal_status_and_a_real_poller_count(rig):
    client, state = rig
    state.temporal.handle = Handle(WorkflowExecutionStatus.RUNNING, PROGRESS)
    body = (await client.get(START + "/package-process-x", headers=HEADERS)).json()
    assert body["state"] == "running" and body["temporal_status"] == "RUNNING"
    assert body["pollers"] == 2 and body["members"] == PROGRESS["members"]
    state.temporal.pollers = 0
    zero = (await client.get(START + "/package-process-x", headers=HEADERS)).json()
    assert zero["pollers"] == 0
    state.temporal.pollers = None
    unknown = (await client.get(START + "/package-process-x", headers=HEADERS)).json()
    assert unknown["pollers"] is None and unknown["state"] == "running"


@pytest.mark.asyncio
async def test_unfinished_closed_run_is_never_shown_running(rig):
    client, state = rig
    state.temporal.handle = Handle(WorkflowExecutionStatus.TERMINATED, PROGRESS)
    body = (await client.get(START + "/package-process-x", headers=HEADERS)).json()
    assert body["state"] == "failed" and body["temporal_status"] == "TERMINATED"
    done = {**PROGRESS, "state": "completed_with_issues"}
    state.temporal.handle = Handle(WorkflowExecutionStatus.COMPLETED, done)
    body = (await client.get(START + "/package-process-x", headers=HEADERS)).json()
    assert body["state"] == "completed_with_issues"


@pytest.mark.asyncio
async def test_failed_run_without_a_queryable_history_is_reported_failed(rig):
    client, state = rig
    state.temporal.handle = Handle(WorkflowExecutionStatus.FAILED, query_error=ValueError("x"))
    body = (await client.get(START + "/package-process-x", headers=HEADERS)).json()
    assert body["state"] == "failed" and body["members"] == [] and body["package_id"] == "pkg-1"


@pytest.mark.asyncio
async def test_foreign_and_wrong_package_workflows_are_not_readable(rig):
    client, state = rig
    assert (await client.get(START + "/intake-unit-abc", headers=HEADERS)).status_code == 404
    state.temporal.handle = Handle(
        WorkflowExecutionStatus.RUNNING, {**PROGRESS, "package_id": "other"}
    )
    assert (await client.get(START + "/package-process-x", headers=HEADERS)).status_code == 404


def test_the_duckdb_extract_route_is_internal_and_its_formats_match_the_deployed_templates():
    paths = {(r.path, tuple(sorted(r.methods))) for r in duckdb_api.router.routes}
    assert paths == {("/context/duckdb/read", ("POST",))}
    import pathlib

    templates = (
        pathlib.Path(__file__).resolve().parents[4]
        / "Probata/probata/deploy/duckdb-elt/templates.json"
    )
    if templates.exists():
        names = set(json.loads(templates.read_text()))
        assert set(duckdb_api.ELTSelection.model_fields["format"].annotation.__args__) == names


@pytest.mark.asyncio
async def test_studio_package_uses_existing_configured_vault_queue(rig, monkeypatch):
    client, state = rig

    async def studio_listing(package_id, request):
        assert package_id == "pkg_fixture"
        return {"members": [{"vault_member": {"id": "member"}}]}

    monkeypatch.setattr(package_process, "studio_listing", studio_listing)
    monkeypatch.delenv("PROPRIA_VAULT_WORKER_QUEUE", raising=False)
    path = "/context/packages/pkg_fixture/process"
    assert (await client.post(path, json={"request_key": "k"}, headers=HEADERS)).status_code == 503
    assert state.temporal.started == []
    monkeypatch.setenv("PROPRIA_VAULT_WORKER_QUEUE", "fixture-vault")
    response = await client.post(path, json={"request_key": "k"}, headers=HEADERS)
    assert response.status_code == 202
    assert state.temporal.started == [{
        "subject": "owner", "matter_id": "m1", "request_key": "k",
        "package_id": "pkg_fixture", "vault_activity_task_queue": "fixture-vault",
    }]


@pytest.mark.asyncio
async def test_package_socket_validates_the_confirmed_workflow(monkeypatch):
    task = {"package_id": "pkg_fixture", "request_key": "retry", "subject": "owner", "matter_id": "scope"}
    expected = package_process.workflow_id("pkg_fixture", "retry")
    response = {"data": {"workflow_id": expected, "run_id": "run"}}
    sent = []

    class Writer:
        def write(self, raw):
            sent.append(json.loads(raw))

        async def drain(self):
            pass

        def close(self):
            pass

        async def wait_closed(self):
            pass

    class Reader:
        async def readline(self):
            return json.dumps(response).encode() + b"\n"

    async def connect(path):
        assert path == "/fixture/socket"
        return Reader(), Writer()

    monkeypatch.setenv("PROPRIA_STUDIO_SOCKET_PATH", "/fixture/socket")
    monkeypatch.setattr(package_process.asyncio, "open_unix_connection", connect)
    assert await package_process.submit_package_task(task) == expected
    assert sent == [{"operation": "start_package_task", "task": task}]
    response["data"]["workflow_id"] = "wrong"
    with pytest.raises(HTTPException) as error:
        await package_process.submit_package_task(task)
    assert error.value.status_code == 503
