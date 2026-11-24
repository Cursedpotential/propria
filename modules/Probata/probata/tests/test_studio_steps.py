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


# The candidate rescan as a step (task smsflow, Claude Code · Opus 5.5 · 2026-11-20): it replaces the CLI command.


@pytest.mark.parametrize(
    "request_",
    [{}, {"apply": "yes"}, {"apply": True, "other": 1}, {"apply": True, "unity": 1},
     {"apply": True, "container_ids": "ctr_1"}, {"apply": True, "container_ids": ["a b"]}],
)
def test_the_rescan_step_refuses_a_request_without_an_explicit_apply(request_: dict) -> None:
    with pytest.raises(ApplicationError) as caught:
        steps.container_studio_candidates_rescan_step(request_)
    assert caught.value.type == "ProposalInvalid" and caught.value.non_retryable


def test_the_rescan_step_dry_run_writes_nothing_and_apply_rewrites_the_candidate(tmp_path, monkeypatch) -> None:
    """The real step on a throwaway embedded store (purged with tmp_path): saved under an old folder, the folder moved,
    a dry run reports would_rescan and writes nothing, apply rewrites the URIs; no source file changes."""
    pytest.importorskip("surrealdb_embedded")
    from propria_containerkit.api import location_identity
    from propria_containerkit.engine import discover
    from propria_containerkit.sessions import SessionManager
    from propria_containerkit.storage import LocalStorage
    from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig

    old = tmp_path / "old" / "vault" / "v1"
    folder = old / "Phones"
    folder.mkdir(parents=True)
    backup = folder / "sms-20250101000000.xml"
    backup.write_text('<?xml version="1.0"?><smses count="0"></smses>', encoding="utf8")
    data = tmp_path / "db"
    url = "surrealkv://" + (data / "surrealkv").as_posix()
    config = WorkspaceConfig(url=url, data_dir=data, namespace="studio_test", database="workspace")
    SessionManager.reset()
    ws = SurrealWorkspace(config).connect()
    report = discover(LocalStorage(folder), source_id=location_identity("vault-v1", "Phones"))
    ws.save_report(report, source_label="vault-v1/Phones")
    ws.close()
    SessionManager.reset()
    new = tmp_path / "new" / "vault" / "v1"
    new.parent.mkdir(parents=True)
    old.rename(new)
    before = (new / "Phones" / backup.name).read_bytes()
    for key, value in {"CS_DB_MODE": "embedded", "CS_DB_URL": url, "CS_DB_NAMESPACE": "studio_test",
                       "CS_DB_DATABASE": "workspace", "CS_DATA_DIR": str(data),
                       "CS_SCAN_ROOTS_JSON": json.dumps({"vault-v1": str(new)}),
                       "CS_SUPERINDEX_PREFIXES_JSON": json.dumps({"vault-v1": "archive/vault/v1/"})}.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("CS_DB_PASSWORD_FILE", raising=False)
    try:
        dry = steps.container_studio_candidates_rescan_step({"apply": False, "unity": False})
        assert dry["applied"] is False and [r["status"] for r in dry["containers"]] == ["would_rescan"]
        assert "unresolved_examples" not in dry["containers"][0]  # counts only through Temporal history
        SessionManager.reset()
        done = steps.container_studio_candidates_rescan_step({"apply": True, "unity": False})
        assert done["applied"] is True and done["totals"]["rescanned"] == 1
        assert done["source_files_modified"] is False
        assert (new / "Phones" / backup.name).read_bytes() == before
    finally:
        SessionManager.reset()


@pytest.mark.parametrize(
    "request_",
    [{}, {"read": "all"}, {"read": "queue", "limit": 5}, {"read": "container"}, {"read": "container", "container_id": "a b"},
     {"read": "containers", "limit": 0}, {"read": "containers", "limit": True}, {"read": "containers", "container_id": "c"},
     {"read": "queue", "write": True}],
)
def test_the_membership_read_step_refuses_anything_but_its_three_reads(request_: dict) -> None:
    """Claude Code · Opus 5.5 · 2026-11-20 (task queuebuild): the engine's read of containers, adopted packages and
    the processing queue takes exactly its read and that read's fields."""
    with pytest.raises(ApplicationError) as caught:
        steps.container_studio_membership_read_step(request_)
    assert caught.value.type == "ProposalInvalid" and caught.value.non_retryable


def test_the_membership_read_step_needs_the_hosted_store(monkeypatch) -> None:
    """Adopted packages live in the hosted documents only; any other mode is a final configuration error."""
    monkeypatch.setenv("CS_DB_MODE", "embedded")
    monkeypatch.delenv("CS_DB_PASSWORD_FILE", raising=False)
    with pytest.raises(ApplicationError) as caught:
        steps.container_studio_membership_read_step({"read": "queue"})
    assert caught.value.type == "ProposalConfiguration" and caught.value.non_retryable


@pytest.mark.parametrize(
    "request_",
    [{}, {"package_id": "pkg_a", "workflow_id": "package-process-" + "a" * 64, "processing_queued_at": "t"},
     {"package_id": "pkg_a", "workflow_id": "agent-run", "processing_queued_at": "t", "status": "failed"},
     {"package_id": "pkg a", "workflow_id": "package-process-" + "a" * 64, "processing_queued_at": "t",
      "status": "failed"},
     {"package_id": "pkg_a", "workflow_id": "package-process-" + "a" * 64, "processing_queued_at": "t",
      "status": "Failed!"},
     {"package_id": "pkg_a", "workflow_id": "package-process-" + "a" * 64, "processing_queued_at": "t",
      "status": "failed", "x": 1}],
)
def test_the_queue_run_step_refuses_anything_but_a_closed_runs_reference(request_: dict) -> None:
    """Task queuebuild: the system write takes exactly the package, a package run's ID, the queue time, the status."""
    with pytest.raises(ApplicationError) as caught:
        steps.container_studio_processing_queue_run_step(request_)
    assert caught.value.type == "ProposalInvalid" and caught.value.non_retryable


@pytest.mark.parametrize(
    "request_",
    [{"package_id": "pkg_a", "workflow_id": "package-process-" + "a" * 64, "processing_queued_at": "t",
      "status": "failed", "reset_mark": "yes"},
     {"package_id": "pkg_a", "workflow_id": "agent-run", "actor": "x", "result": {}}],
)
def test_reset_mark_must_be_a_bool_and_the_run_cleared_step_checks_its_reference(request_: dict) -> None:
    """Task runclear: reset_mark is optional but a bool; the cleared step takes a package run's exact reference."""
    step = (steps.container_studio_run_cleared_step if "actor" in request_
            else steps.container_studio_processing_queue_run_step)
    with pytest.raises(ApplicationError) as caught:
        step(request_)
    assert caught.value.type == "ProposalInvalid" and caught.value.non_retryable


# The SBV summary path (task sbvsummary, Claude Code · Opus 5.5 · 2026-11-23): the propose step hands the Go summary one
# reference per backup XML, and the save step stores only what Go read.
def test_sms_backup_refs_give_one_reference_per_backup_xml() -> None:
    from types import SimpleNamespace as NS

    member = lambda path: NS(path=path, uri="b2://bucket/archive/vault/v1/" + path)  # noqa: E731
    report = NS(packages=[
        NS(id="pkg_a", members=[member("Phones/sms-20250101000000.xml"), member("Phones/attachments/a.jpg")]),
        NS(id="pkg_b", members=[member("Phones/calls-20250101000000.xml"), member("Phones/sms-20250101000000.xml")]),
    ])
    census = {"files": [
        {"path": "Phones/sms-20250101000000.xml", "kind": "sms", "root": {"tag": "smses"}, "size": 10},
        {"path": "Phones/calls-20250101000000.xml", "kind": "calls", "root": None, "size": 20},
    ]}
    refs = steps.sms_backup_refs(report, census)
    assert refs == [
        {"package_id": "pkg_a", "path": "Phones/sms-20250101000000.xml",
         "source_ref": "b2://bucket/archive/vault/v1/Phones/sms-20250101000000.xml",
         "format": "smsbackuprestore_sms_xml", "size": 10},
        {"package_id": "pkg_b", "path": "Phones/calls-20250101000000.xml",
         "source_ref": "b2://bucket/archive/vault/v1/Phones/calls-20250101000000.xml",
         "format": "smsbackuprestore_calls_xml", "size": 20},
    ]


@pytest.mark.parametrize(
    "request_",
    [{}, {"package_id": "pkg_a", "path": "a.xml", "source": {}},
     {"package_id": "pkg a", "path": "a.xml", "source": {}, "summary": {}},
     {"package_id": "pkg_a", "path": "../a.xml", "source": {}, "summary": {}},
     {"package_id": "pkg_a", "path": "/a.xml", "source": {}, "summary": {}},
     {"package_id": "pkg_a", "path": "a.xml", "source": {}, "summary": "text"},
     {"package_id": "pkg_a", "path": "a.xml", "source": {}, "summary": {}, "messages": []}],
)
def test_the_sms_summary_step_refuses_anything_but_its_four_references(request_: dict) -> None:
    with pytest.raises(ApplicationError) as caught:
        steps.container_studio_sms_summary_save_step(request_)
    assert caught.value.type == "ProposalInvalid" and caught.value.non_retryable


def test_the_sms_summary_step_saves_on_the_candidate(tmp_path, monkeypatch) -> None:
    """The real step on a throwaway embedded store (purged with tmp_path): a summary lands on the candidate package
    and a path that is not a member is a final refusal."""
    pytest.importorskip("surrealdb_embedded")
    from propria_containerkit.engine import discover
    from propria_containerkit.sessions import SessionManager
    from propria_containerkit.storage import LocalStorage
    from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig

    folder = tmp_path / "Phones"
    folder.mkdir()
    (folder / "sms-20250101000000.xml").write_text('<?xml version="1.0"?><smses count="0"></smses>', encoding="utf8")
    data = tmp_path / "db"
    url = "surrealkv://" + (data / "surrealkv").as_posix()
    config = WorkspaceConfig(url=url, data_dir=data, namespace="studio_test", database="workspace")
    SessionManager.reset()
    ws = SurrealWorkspace(config).connect()
    report = discover(LocalStorage(folder))
    ws.save_report(report)
    ws.close()
    SessionManager.reset()
    package = report.packages[0]
    path = package.members[0].path
    for key, value in {"CS_DB_MODE": "embedded", "CS_DB_URL": url, "CS_DB_NAMESPACE": "studio_test",
                       "CS_DB_DATABASE": "workspace", "CS_DATA_DIR": str(data)}.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("CS_DB_PASSWORD_FILE", raising=False)
    summary = {"kinds": {"sms": 2}, "records_seen": 2, "people": [{"identity": "+15550000001", "records": 2}]}
    try:
        answer = steps.container_studio_sms_summary_save_step(
            {"package_id": package.id, "path": path, "source": {"source_ref": "b2://b/k", "byte_length": 0},
             "summary": summary})
        assert answer == {"package_id": package.id, "path": path, "saved": True}
        with pytest.raises(ApplicationError) as caught:
            steps.container_studio_sms_summary_save_step(
                {"package_id": package.id, "path": "Phones/other.xml", "source": {}, "summary": summary})
        assert caught.value.type == "ProposalActivityFailed" and caught.value.non_retryable
        SessionManager.reset()
        ws = SurrealWorkspace(config).connect()
        row = ws.get_package(package.id)
        ws.close()
        assert row["sms_summaries"][0]["summary"]["records_seen"] == 2 and row["message_count"] == 2
    finally:
        SessionManager.reset()
