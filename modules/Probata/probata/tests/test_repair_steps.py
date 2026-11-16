"""The repair tools as child steps (server/tools/repair/steps.py) and the one JSON repair.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (task steps). Real tool code on small files the test writes into its own
temporary folder; nothing outside it is read or written.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from temporalio.exceptions import ApplicationError

from server.tools.repair import RepairReport, iter_chunks, steps
from server.tools.repair.json_repair_text import repair_json_text


def test_every_tool_has_a_step_function() -> None:
    for tool_id in steps.TOOL_IDS:
        assert callable(getattr(steps, steps.step_attribute(tool_id)))


def test_detect_and_json_repair_run_the_registry_tools(tmp_path: Path) -> None:
    broken = tmp_path / "broken.json"
    broken.write_text('{"a": 1, "b": [1, 2', encoding="utf-8")
    detected = steps.detect({"path": str(broken)})
    assert detected["detection"]["fmt"] == "json"
    repaired = steps.json_repair({"path": str(broken)})
    assert repaired["was_valid"] is False and json.loads(repaired["repaired_json"]) == {"a": 1, "b": [1, 2]}


def test_writing_tools_are_refused_while_writes_are_off(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv(steps.WRITES_ENABLED_ENV, raising=False)
    source = tmp_path / "s.xml"
    source.write_text("<a><b/>", encoding="utf-8")
    payload = {
        "path": str(source),
        "_execution_mode": "manual",
        "approved": True,
        "artifact_root": str(tmp_path),
        "dest": str(tmp_path / "out.xml"),
    }
    for step in (steps.write_derived, steps.pdf_derived, steps.flag_damaged, steps.quarantine_copy):
        with pytest.raises(ApplicationError) as caught:
            step(payload)
        assert caught.value.type == "RepairWriteDisabled" and caught.value.non_retryable
    assert not (tmp_path / "out.xml").exists()


def test_error_classes_follow_the_facade(tmp_path: Path) -> None:
    with pytest.raises(ApplicationError) as missing:
        steps.detect({"path": str(tmp_path / "absent.xml")})
    assert missing.value.type == "RepairSourceMissing" and missing.value.non_retryable
    with pytest.raises(ApplicationError) as rejected:
        steps.detect({})
    assert rejected.value.type == "RepairToolRejected" and rejected.value.non_retryable


def test_preview_events_are_bounded(tmp_path: Path, monkeypatch) -> None:
    from server.tools.registry import registry

    tool = registry.get("repair.preview")
    many = {"report": {"clean": False}, "events": [{"kind": "x"}] * (steps.MAX_EVENTS + 7), "samples": []}
    monkeypatch.setattr(type(tool), "run", lambda self, payload: many)
    out = steps.preview({"path": str(tmp_path)})
    assert len(out["events"]) == steps.MAX_EVENTS and out["events_total"] == steps.MAX_EVENTS + 7


def test_one_json_repair_behind_the_streaming_reader(tmp_path: Path) -> None:
    """The chunker's fallback now uses repair_json_text: a valid document comes back as parsed, a broken one
    repaired, and one with no JSON structure is a failed chunk with a json_repair_failed event."""
    assert repair_json_text('{"x": [1]}') == ({"x": [1]}, [], True)
    valid = tmp_path / "valid.json"
    valid.write_text('{"x": 5}', encoding="utf-8")
    report = RepairReport()
    chunks = list(iter_chunks(valid, fmt="json", report=report))
    assert [c.node for c in chunks] == [{"x": 5}]
    broken = tmp_path / "broken.json"
    broken.write_text('[{"x": 1}, {"x": 2', encoding="utf-8")
    report = RepairReport()
    chunks = list(iter_chunks(broken, fmt="json", report=report))
    assert [c.node for c in chunks if c.ok] and any(e.kind == "json_document_repaired" for e in report.events)
