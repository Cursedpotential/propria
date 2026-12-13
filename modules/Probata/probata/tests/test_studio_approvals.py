"""Container Studio approvals in the Platform API and the native proposal runner.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (task S4 of E1). Real kit on a throwaway embedded SurrealKV store under
pytest's ``tmp_path`` (purged with it); no Temporal server: the workflow's part is tested in
``modules/engine/studioproposal`` with Temporal's test environment. Here the workflow stand-in calls the same
proposal runner and reference serializer as the worker's native child step.
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

pytest.importorskip("propria_containerkit", reason="Container Studio kit is not installed in this environment")
pytest.importorskip("surrealdb_embedded")

from propria_containerkit.api import create_app
from propria_containerkit.membership import MembershipError
from propria_containerkit.sessions import SessionManager
from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig

from server.studio.approvals import ProposalWorkflowService, outcome_refs

AGENT, MATT = {"X-Test-Subject": "agent-1"}, {"X-Test-Subject": "matt-uid"}
BLOCKS = {"request_key": "s4-routes", "blocks": [{"block": "container", "mode": "create", "label": "SMS-K_KINZEL-x"}]}


class ActivityStandIn:
    """Execute the stored decision with the kit runner and return its outcome references."""

    def __init__(self, runner):
        self.runner = runner
        self.started: list[str] = []

    def start(self, proposal_id):
        self.started.append(proposal_id)
        return {"state": "started"}

    def decide(self, proposal_id, decision_id, action):
        if action == "reject":
            return {"status": 200, "body": {"state": "rejected"}}
        status, body = self.runner.execute(proposal_id, decision_id)
        return outcome_refs(status, body, proposal_id, decision_id)


@pytest.fixture
def platform(tmp_path, monkeypatch):
    """The kit mounted in a Platform-like app."""
    monkeypatch.setenv("CS_OWNER_SUBJECTS", "matt-uid")
    SessionManager.reset()
    data = tmp_path / "db"
    config = WorkspaceConfig(url="surrealkv://" + (data / "surrealkv").as_posix(), data_dir=data,
                             namespace="studio_test", database="workspace")
    ws = SurrealWorkspace(config).connect()
    ws.enable_documents()
    (tmp_path / "src").mkdir()
    kit = create_app(config=config, workspace=ws, scan_roots={"src": tmp_path / "src"})

    @kit.middleware("http")
    async def subject(request: Request, call_next):
        if request.headers.get("X-Test-Subject"):
            request.state.subject_uid = request.headers["X-Test-Subject"]
        return await call_next(request)

    app = FastAPI()
    app.mount("/api/studio", kit)
    with TestClient(app) as client:
        yield client, kit, ws
    ws.close()
    SessionManager.reset()


def test_the_typed_name_lands_through_the_native_proposal_runner(platform):
    client, kit, ws = platform
    standin = ActivityStandIn(kit.state.proposal_runner)
    kit.state.proposal_workflow = standin
    made = client.post("/api/studio/api/proposals/blocks", headers=AGENT, json=BLOCKS)
    assert made.status_code == 202 and standin.started == [made.json()["proposal_id"]]
    pid = made.json()["proposal_id"]
    assert client.post(f"/api/studio/api/proposals/{pid}/approve", headers=AGENT, json={}).status_code == 403
    approved = client.post(f"/api/studio/api/proposals/{pid}/approve", headers=MATT,
                           json={"blocks": [{"block": "container", "label": "SMS-K_KINZEL"}]})
    assert approved.status_code == 200, approved.text
    body = approved.json()
    assert body["state"] == "approved" and body["proposal"]["state"] == "approved"
    assert ws.get_container(body["container_id"])["label"] == "SMS-K_KINZEL"
    # The result keeps only references in Temporal history.
    decision = body["decision_id"]
    again = standin.decide(pid, decision, "approve")
    assert set(again["body"]) <= {"state", "container_id", "membership_revision", "membership_revision_id",
                                  "receipt_id", "error", "idempotent", "proposal_id", "decision_id",
                                  "placements", "placement"}  # the approved move's references (2026-11-23)
    for move in (again["body"].get("placements") or {}).values():
        assert set(move) <= {"state", "plan_id", "plan_digest", "workflow_id", "members", "bytes", "plan_state",
                             "packages", "message"}
    assert again["body"]["idempotent"] is True


def test_the_native_runner_refuses_what_matt_did_not_decide(platform):
    client, kit, _ws = platform
    pid = client.post("/api/studio/api/proposals/blocks", headers=AGENT, json=BLOCKS).json()["proposal_id"]
    runner = kit.state.proposal_runner
    with pytest.raises(MembershipError) as unknown:
        runner.execute(pid, "dec_" + "0" * 32)
    assert unknown.value.status == 404
    reminded = runner.remind(pid)
    assert reminded["waiting"] is True and reminded["reminders"] == 1


def test_without_temporal_configured_approval_fails_closed_and_can_be_approved_again(platform):
    client, kit, ws = platform
    kit.state.proposal_workflow = ProposalWorkflowService({})
    made = client.post("/api/studio/api/proposals/blocks", headers=AGENT, json=BLOCKS)
    assert made.status_code == 202 and made.json()["workflow"]["state"] == "not_started"
    pid = made.json()["proposal_id"]
    refused = client.post(f"/api/studio/api/proposals/{pid}/approve", headers=MATT, json={})
    assert refused.status_code == 503 and refused.json()["error"]["code"] == "workflow_not_configured"
    stored = refused.json()["proposal"]
    # The decision is kept, and the row is retryable rather than stuck in "approving".
    assert stored["state"] == "failed" and stored["decisions"][-1]["decided_by"] == "matt-uid"
    assert ws._query("RETURN count(SELECT VALUE id FROM container);") == 0  # nothing ran
    standin = ActivityStandIn(kit.state.proposal_runner)
    kit.state.proposal_workflow = standin  # Temporal is back
    again = client.post(f"/api/studio/api/proposals/{pid}/approve", headers=MATT, json={})
    assert again.status_code == 200, again.text
    assert again.json()["proposal"]["state"] == "approved" and len(again.json()["proposal"]["decisions"]) == 2


def test_run_state_reports_the_failing_activity_from_temporal(monkeypatch):
    """2026-11-23: an approval showed "Being carried out" while its execute Activity failed 5 times. Temporal's own
    pending-activity state (attempt, last failure) is what the page reads now (Matt 09:00: "Isn't that the whole
    point of [Temporal]?")."""
    import asyncio as _asyncio
    from types import SimpleNamespace

    from temporalio.api.enums.v1 import PendingActivityState
    from temporalio.api.failure.v1 import Failure
    from temporalio.api.workflow.v1 import PendingActivityInfo
    from temporalio.client import WorkflowExecutionStatus

    from server.studio.approvals import ProposalWorkflowService, workflow_id

    info = PendingActivityInfo(activity_id="10", state=PendingActivityState.PENDING_ACTIVITY_STATE_SCHEDULED, attempt=5,
                               maximum_attempts=0, last_failure=Failure(message="memory allocation of 30284505 bytes failed"))
    info.activity_type.name = "execute_container_studio_proposal"
    described = SimpleNamespace(status=WorkflowExecutionStatus.RUNNING,
                                raw_description=SimpleNamespace(pending_activities=[info]))
    asked = []

    class Handle:
        async def describe(self):
            return described

    class Client:
        def get_workflow_handle(self, wid):
            asked.append(wid)
            return Handle()

    service = ProposalWorkflowService({"TEMPORAL_ADDRESS": "x:7233", "PROPRIA_WORKSPACE_WORKFLOW_QUEUE": "q"})

    async def fake_client():
        return Client()

    monkeypatch.setattr(service, "_client", fake_client)
    proposal = "prop_" + "a" * 32
    state = service.run_state(proposal)
    assert asked == [workflow_id(proposal)]
    assert state["status"] == "RUNNING" and state["failure"] is None
    assert state["pending"] == [{"activity": "execute_container_studio_proposal", "state": "SCHEDULED", "attempt": 5,
                                 "maximum_attempts": 0, "last_failure": "memory allocation of 30284505 bytes failed",
                                 "last_started_at": None}]
