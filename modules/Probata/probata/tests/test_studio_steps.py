"""Container Studio approval steps (server/studio/steps.py): references, error classes and the trimmed outcome.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (task steps, S4 option B; Matt 10:27-10:32: no HTTP hop). The kit's own
ProposalRunner is covered by modules/Consignatio/ContainerStudio/tests/test_block_proposals.py; here a recording
runner stands in for it so the step wrapper's contract with the Go Activities is checked. One case runs the real
``python -m server.pystep`` child, as the Go runner starts it.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest
from propria_containerkit.membership import MembershipError
from temporalio.exceptions import ApplicationError

from server.studio import steps

PROPOSAL = "prop_" + "a" * 32
DECISION = "dec_" + "b" * 32


class _Runner:
    """Records calls and answers as the kit's ProposalRunner does, or raises what it is given."""

    def __init__(self, raises: Exception | None = None) -> None:
        self.raises = raises
        self.calls: list[tuple] = []

    def execute(self, proposal_id: str, decision_id: str) -> tuple[int, dict]:
        self.calls.append(("execute", proposal_id, decision_id))
        if self.raises:
            raise self.raises
        return 200, {
            "container_id": "ctr_1",
            "membership_revision": 3,
            "packages": [{"files": ["a", "b"]}],  # payload: must not reach Temporal history
            "proposal": {"state": "approved", "request": {"blocks": []}},
        }

    def remind(self, proposal_id: str) -> dict:
        self.calls.append(("remind", proposal_id))
        if self.raises:
            raise self.raises
        return {"proposal_id": proposal_id, "waiting": True, "reminders": 1}


def _use(monkeypatch, runner: _Runner) -> None:
    @contextmanager
    def fake(environ=None):
        yield runner

    monkeypatch.setattr(steps, "_runner", fake)


def test_execute_returns_only_references(monkeypatch) -> None:
    runner = _Runner()
    _use(monkeypatch, runner)
    out = steps.container_studio_proposal_execute_step({"proposal_id": PROPOSAL, "decision_id": DECISION})
    assert out == {
        "status": 200,
        "body": {
            "container_id": "ctr_1",
            "membership_revision": 3,
            "state": "approved",
            "proposal_id": PROPOSAL,
            "decision_id": DECISION,
        },
    }
    assert runner.calls == [("execute", PROPOSAL, DECISION)]
    assert steps.container_studio_proposal_remind_step({"proposal_id": PROPOSAL})["waiting"] is True


@pytest.mark.parametrize(
    ("status", "final"), [(400, True), (403, True), (404, True), (409, True), (422, True), (503, False), (500, False)]
)
def test_kit_refusals_keep_the_go_error_classes(monkeypatch, status: int, final: bool) -> None:
    _use(monkeypatch, _Runner(MembershipError("code", f"refused {status}", status)))
    with pytest.raises(ApplicationError) as caught:
        steps.container_studio_proposal_execute_step({"proposal_id": PROPOSAL, "decision_id": DECISION})
    assert caught.value.type == "ProposalActivityFailed"
    assert caught.value.non_retryable is final
    assert f"refused {status}" in caught.value.message


@pytest.mark.parametrize(
    "request_",
    [
        {"proposal_id": PROPOSAL},
        {"proposal_id": PROPOSAL, "decision_id": DECISION, "actor": "matt"},
        {"proposal_id": PROPOSAL + "/x", "decision_id": DECISION},
        {"proposal_id": PROPOSAL, "decision_id": "dec_" + "B" * 32},
    ],
)
def test_bad_references_never_reach_the_kit(monkeypatch, request_: dict) -> None:
    runner = _Runner()
    _use(monkeypatch, runner)
    with pytest.raises(ApplicationError) as caught:
        steps.container_studio_proposal_execute_step(request_)
    assert caught.value.type == "ProposalInvalid" and caught.value.non_retryable
    assert runner.calls == []


def test_not_hosted_is_a_final_configuration_error() -> None:
    with pytest.raises(ApplicationError) as caught, steps._runner({"CS_DB_MODE": "embedded"}):
        pass
    assert caught.value.type == "ProposalConfiguration" and caught.value.non_retryable
    assert "CS_DB_MODE=hosted" in caught.value.message


def test_the_real_child_answers_with_the_error_class(tmp_path: Path) -> None:
    """``python -m server.pystep`` as the Go runner starts it: an unconfigured worker answers ProposalConfiguration."""
    result = tmp_path / "result.json"
    root = Path(__file__).resolve().parents[1]
    env = {k: v for k, v in os.environ.items() if not k.startswith("CS_")}
    env.update(STEP_RESULT_FILE=str(result), PYTHONPATH=os.pathsep.join([str(root), env.get("PYTHONPATH", "")]))
    done = subprocess.run(
        [sys.executable, "-m", "server.pystep", "container_studio_proposal_remind_step"],
        check=False,
        input=json.dumps({"proposal_id": PROPOSAL}),
        text=True,
        capture_output=True,
        cwd=root,
        env=env,
        timeout=120,
    )
    answer = json.loads(result.read_text())
    assert done.returncode == 2, done.stderr
    assert answer["ok"] is False
    assert answer["error"]["type"] == "ProposalConfiguration" and answer["error"]["non_retryable"] is True
