"""Intake-owned preview of explicit Superindex search-result selections.

A search hit is not an ingestion decision. This endpoint validates only the
caller-supplied selection intent; no catalog, original, or external service is
read or changed. The authenticated Workbench handles subsequent selection,
complete-unit checks, source resolution, and placement approval.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class IndexedSourceSelection(BaseModel):
    source_id: str = Field(min_length=1, max_length=255)
    document_id: str = Field(min_length=1, max_length=512)
    locator: str = Field(min_length=1, max_length=4096)
    version_id: str | None = Field(default=None, min_length=1, max_length=255)
    member_path: str | None = Field(default=None, min_length=1, max_length=4096)

    @field_validator("source_id", "document_id", "locator", "version_id", "member_path")
    @classmethod
    def nonblank(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Selection identifiers and locators must not be blank")
        return value


class IntakeSelectionPreviewRequest(BaseModel):
    selected: list[IndexedSourceSelection] = Field(min_length=1, max_length=100)
    review_scope: Literal["exact_files", "complete_package"] = "exact_files"


def intake_selection_preview(request: IntakeSelectionPreviewRequest) -> dict:
    """Echo exactly selected references for review, without admitting or processing sources.

    Repeated or uncertain references remain separate for the owner to resolve;
    no forged client flag is interpreted as authentication, authorization, or an
    approved ingestion command. Source availability is not invented.
    """
    return {
        "status": "requires_intake_review",
        "review_scope": request.review_scope,
        "selected_count": len(request.selected),
        "selected": [item.model_dump() for item in request.selected],
        "source_availability": "not_verified",
        "package_membership": "not_verified",
        "processing_started": False,
        "placement_started": False,
        "evidence_promoted": False,
    }
