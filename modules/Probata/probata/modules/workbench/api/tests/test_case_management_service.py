"""Contract tests for the Workbench-to-Platform Matter adapter (in-process handler calls).

Byline: Codex · GPT-5 · 2026-08-15
Byline amendment: Claude Code · Sonnet · 2026-11-29 (TASK-261: handlers replace HTTP)
"""

from __future__ import annotations

from uuid import UUID

import pytest
from app.service import case_management
from app.types.case_management import (
    EvidenceItemCreate,
    EvidenceReviewCreate,
    EvidenceSourcePointer,
    KnowledgeSourceRef,
)

MATTER_ID = UUID("11111111-1111-4111-8111-111111111111")
COURT_CASE_ID = UUID("22222222-2222-4222-8222-222222222222")
ARTIFACT_ID = UUID("33333333-3333-4333-8333-333333333333")
RECORD_ID = UUID("44444444-4444-4444-8444-444444444444")
SHA256 = "a" * 64


ITEM_ID = UUID("88888888-8888-4888-8888-888888888888")


def _patch_handler(monkeypatch, name, result=None):
    """Replace one Platform handler with a recorder; the adapter imports it lazily."""
    captured = {}

    def fake(*args, **kwargs):
        captured.update(args=args, kwargs=kwargs)
        return {} if result is None else result

    monkeypatch.setattr(f"server.api.case_management_routes.{name}", fake)
    return captured


def _body(model) -> dict:
    return model.model_dump(mode="json", exclude_none=True)


def test_capability_probe_forwards_to_platform(monkeypatch):
    captured = _patch_handler(
        monkeypatch,
        "get_case_management_capabilities",
        {"registry_available": True, "advanced_evidence_available": False, "advanced_evidence_reason": "held"},
    )

    result = case_management.get_case_management_capabilities()

    assert result["advanced_evidence_available"] is False
    assert captured == {"args": (), "kwargs": {}}


def test_resolve_forwards_only_platform_source_coordinates(monkeypatch):
    captured = _patch_handler(monkeypatch, "resolve_knowledge_source", {"matter_id": str(MATTER_ID), "candidates": []})
    payload = KnowledgeSourceRef(
        lane="evidence",
        partition_key="primary",
        artifact_id=ARTIFACT_ID,
        sha256=SHA256.upper(),
        quote="exact quote",
        retrieval_ref="hit-1",
        content_ref="content-1",
    )

    case_management.resolve_knowledge_source(MATTER_ID, payload)

    matter_id, body = captured["args"]
    assert matter_id == MATTER_ID
    assert _body(body) == {
        "lane": "evidence",
        "partition_key": "primary",
        "artifact_id": str(ARTIFACT_ID),
        "sha256": SHA256,
        "quote": "exact quote",
        "retrieval_ref": "hit-1",
        "content_ref": "content-1",
    }


def test_promote_forwards_explicit_court_case_and_selected_record(monkeypatch):
    captured = _patch_handler(monkeypatch, "promote_evidence_item")
    source = EvidenceSourcePointer(
        lane="evidence",
        partition_key="primary",
        artifact_id=ARTIFACT_ID,
        sha256=SHA256,
        normalized_record_id=RECORD_ID,
        retrieval_ref="hit-1",
    )
    payload = EvidenceItemCreate(
        court_case_id=COURT_CASE_ID,
        source=source,
        title="Draft text message",
        quote="exact quote",
    )

    case_management.create_evidence_item(MATTER_ID, payload)

    matter_id, body = captured["args"]
    assert matter_id == MATTER_ID
    assert _body(body)["court_case_id"] == str(COURT_CASE_ID)
    assert _body(body)["source"]["normalized_record_id"] == str(RECORD_ID)
    assert _body(body)["source"]["partition_key"] == "primary"


def test_lists_are_bounded_and_matter_scoped(monkeypatch):
    matters = _patch_handler(monkeypatch, "list_matters")
    items = _patch_handler(monkeypatch, "list_evidence_items")

    case_management.list_matters(limit=10, offset=2)
    case_management.list_evidence_items(MATTER_ID, limit=7, offset=3)

    assert matters == {"args": (), "kwargs": {"limit": 10, "offset": 2}}
    assert items == {"args": (MATTER_ID,), "kwargs": {"review_status": None, "limit": 7, "offset": 3}}


def test_review_forwards_human_decision_to_exact_matter_item(monkeypatch):
    captured = _patch_handler(monkeypatch, "review_evidence_item")
    payload = EvidenceReviewCreate(
        decision="needs_changes",
        rationale="The record needs a narrower quote span.",
    )

    case_management.review_evidence_item(MATTER_ID, ITEM_ID, payload)

    matter_id, item_id, body = captured["args"]
    assert (matter_id, item_id) == (MATTER_ID, ITEM_ID)
    assert _body(body) == {
        "decision": "needs_changes",
        "rationale": "The record needs a narrower quote span.",
        "reviewer": "owner",
    }


def test_review_history_forwards_exact_matter_item_scope(monkeypatch):
    captured = _patch_handler(monkeypatch, "list_evidence_reviews", {"data": [], "total": 0})

    result = case_management.list_evidence_reviews(MATTER_ID, ITEM_ID)

    assert result == {"data": [], "total": 0}
    assert captured == {"args": (MATTER_ID, ITEM_ID), "kwargs": {}}


def test_evidence_detail_forwards_exact_matter_item_scope(monkeypatch):
    captured = _patch_handler(monkeypatch, "get_evidence_item_detail")

    case_management.get_evidence_detail(MATTER_ID, ITEM_ID)

    assert captured == {"args": (MATTER_ID, ITEM_ID), "kwargs": {}}


def test_court_readiness_forwards_exact_matter_item_scope(monkeypatch):
    captured = _patch_handler(monkeypatch, "get_evidence_item_court_readiness")

    case_management.get_court_readiness(MATTER_ID, ITEM_ID)

    assert captured == {"args": (MATTER_ID, ITEM_ID), "kwargs": {}}


def test_original_source_forwards_exact_matter_item_scope(monkeypatch):
    captured = _patch_handler(monkeypatch, "get_original_source_content", {"content": "original"})

    assert case_management.get_original_source_content(MATTER_ID, ITEM_ID) == {"content": "original"}
    assert captured == {"args": (MATTER_ID, ITEM_ID), "kwargs": {}}


def test_conversation_context_forwards_bounded_window(monkeypatch):
    captured = _patch_handler(
        monkeypatch, "get_conversation_context", {"messages": [], "before": 2, "after": 3, "total": 0}
    )

    result = case_management.get_conversation_context(MATTER_ID, ITEM_ID, before=2, after=3)

    assert result["messages"] == []
    assert captured == {"args": (MATTER_ID, ITEM_ID), "kwargs": {"before": 2, "after": 3}}


def test_platform_http_errors_become_spine_errors(monkeypatch):
    from fastapi import HTTPException

    def refuse(*args, **kwargs):
        raise HTTPException(404, "matter not found")

    monkeypatch.setattr("server.api.case_management_routes.get_matter", refuse)

    with pytest.raises(case_management.SpineError, match="matter not found") as error:
        case_management.get_matter(MATTER_ID)
    assert error.value.status_code == 404


def test_invalid_platform_body_becomes_422(monkeypatch):
    class EmptyBody:
        def model_dump(self, **kwargs):
            return {}

    _patch_handler(monkeypatch, "create_matter")

    with pytest.raises(case_management.SpineError) as error:
        case_management.create_matter(EmptyBody())  # type: ignore[arg-type]
    assert error.value.status_code == 422
