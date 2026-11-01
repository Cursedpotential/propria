"""Propria retains the Intake workflows; no search result processes itself."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from casebible_index.intake_selection import (
    IntakeSelectionPreviewRequest,
    intake_selection_preview,
)


def test_selected_file_preview_has_no_automatic_processing():
    request = IntakeSelectionPreviewRequest.model_validate({
        "selected": [{
            "source_id": "source:external",
            "document_id": "document:one",
            "locator": "b2://authorized-bucket/archive/chat_1.json",
            "version_id": "v3",
        }]
    })
    preview = intake_selection_preview(request)
    assert preview["selected_count"] == 1
    assert preview["selected"][0]["locator"] == request.selected[0].locator
    assert preview["status"] == "requires_intake_review"
    assert preview["source_availability"] == "not_verified"
    assert preview["processing_started"] is False
    assert preview["placement_started"] is False
    assert preview["evidence_promoted"] is False


def test_complete_package_does_not_claim_package_is_verified():
    request = IntakeSelectionPreviewRequest.model_validate({
        "review_scope": "complete_package",
        "selected": [{"source_id": "one", "document_id": "d", "locator": "b2://vault/export.zip"}],
    })
    preview = intake_selection_preview(request)
    assert preview["review_scope"] == "complete_package"
    assert preview["package_membership"] == "not_verified"


def test_empty_selection_and_blank_identity_rejected():
    with pytest.raises(ValidationError):
        IntakeSelectionPreviewRequest.model_validate({"selected": []})
    with pytest.raises(ValidationError):
        IntakeSelectionPreviewRequest.model_validate({
            "selected": [{"source_id": "  ", "document_id": "doc", "locator": "uri"}]
        })


def test_repeated_hits_preserved_without_false_dedup():
    req = IntakeSelectionPreviewRequest.model_validate({
        "selected": [
            {"source_id": "s", "document_id": "d", "locator": "b2://same", "version_id": "v1"},
            {"source_id": "s", "document_id": "d", "locator": "b2://same", "version_id": "v2"},
        ]
    })
    assert [x["version_id"] for x in intake_selection_preview(req)["selected"]] == ["v1", "v2"]
