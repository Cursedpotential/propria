"""Tests for server.pystep, the child-process entrypoint of the Go engine's Python steps.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (task pymove). The steps are called for real; each case stops at the
step's own input validation, so nothing reaches a network or a store.
"""

from __future__ import annotations

import io
import json

import pytest

# The steps are Intake and Container Studio code, installed in the worker image; skip where they are absent,
# as tests/test_intake_mount.py does.
pytest.importorskip("casebible_index")
pytest.importorskip("propria_containerkit")

from server import pystep  # noqa: E402


def run_step(name: str, request: object, tmp_path, monkeypatch) -> tuple[int, dict]:
    """Run one step the way the Go runner does (request on stdin, answer in a file) and return (exit, answer)."""
    out = tmp_path / "result.json"
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(request)))
    code = pystep.run(name, str(out))
    return code, json.loads(out.read_text())


def test_check_imports_every_step(capsys):
    """Every step and lazy import resolves, and each function carries the Activity name it is filed under."""
    assert pystep.check() == 0
    assert json.loads(capsys.readouterr().out) == sorted(pystep.STEPS)


def test_application_error_keeps_type_and_retry_flag(tmp_path, monkeypatch):
    """An Intake refusal crosses the process boundary with its retry flag (non-retryable here)."""
    code, answer = run_step("package_resolve_members_activity", {"subject": ""}, tmp_path, monkeypatch)
    assert code == 2
    assert answer["ok"] is False
    assert answer["error"]["non_retryable"] is True
    assert "Exact package selection required" in answer["error"]["message"]


def test_dataclass_parameter_is_built_from_the_request(tmp_path, monkeypatch):
    """The chunk plan takes ChunkPlanParams: the dict is shaped into it (unknown keys ignored) before validation."""
    code, answer = run_step(
        "package_chunk_plan_activity", {"matter_id": "m", "unknown_key": 1, "source_type": "ai_chat"}, tmp_path, monkeypatch
    )
    assert code == 2
    assert answer["error"]["type"] == "ChunkPlanInvalid"
    assert answer["error"]["non_retryable"] is True


def test_brain_steps_refuse_before_any_call(tmp_path, monkeypatch):
    """S3c refuses any source but an AI chat, S4 an unpinned plan, before the Brain or a store is reached (brainwire)."""
    code, answer = run_step("package_brain_documents_activity", {"source_type": "messaging", "unknown": 1}, tmp_path, monkeypatch)
    assert code == 2
    assert answer["error"]["type"] == "BrainSourceTypeRefused" and answer["error"]["non_retryable"] is True
    code, answer = run_step("package_extract_held_activity", {"source_type": "ai_chat", "matter_id": "m"}, tmp_path, monkeypatch)
    assert code == 2
    assert answer["error"]["type"] == "BrainStageInvalid" and answer["error"]["non_retryable"] is True


def test_placement_refuses_a_bad_plan_reference(tmp_path, monkeypatch):
    """A placement step validates its frozen plan reference before any Platform call."""
    code, answer = run_step("prepare_container_placement", {"plan_id": "../x", "plan_digest": "0"}, tmp_path, monkeypatch)
    assert code == 2
    assert answer["error"]["type"] == "PlacementInvalid"


@pytest.mark.parametrize(
    ("exc", "kind", "non_retryable"),
    [
        (MemoryError(), pystep.OUT_OF_MEMORY, True),
        (OSError(12, "Cannot allocate memory"), pystep.OUT_OF_MEMORY, True),
        (RuntimeError("DefaultCPUAllocator: can't allocate memory: you tried to allocate 1 bytes"), pystep.OUT_OF_MEMORY, True),
        (ConnectionError("refused"), "ConnectionError", False),
    ],
)
def test_classify(exc, kind, non_retryable):
    """Memory failures are non-retryable OOM; other exceptions retry under their class name."""
    _, got_kind, got_non_retryable = pystep.classify(exc)
    assert (got_kind, got_non_retryable) == (kind, non_retryable)


def test_unknown_step_is_a_usage_error(tmp_path, monkeypatch):
    """Only names in STEPS run; anything else exits 64 without importing a module."""
    monkeypatch.setenv("STEP_RESULT_FILE", str(tmp_path / "r.json"))
    assert pystep.main(["pystep", "os.system"]) == 64
