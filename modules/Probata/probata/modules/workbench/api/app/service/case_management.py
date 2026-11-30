"""In-process adapter to the Platform's framework-neutral Matter API.

Byline: Codex · GPT-5 · 2026-08-15 (Matter adapter and read-only readiness)
Byline amendment: Claude Code · Sonnet · 2026-11-29 (TASK-261: call Platform handlers in process)
"""

from __future__ import annotations

from uuid import UUID

from app.repo.platform_ops import SpineError, call
from app.types.case_management import (
    CourtCaseCreate,
    EvidenceItemCreate,
    EvidenceReviewCreate,
    KnowledgeSourceRef,
    MatterCreate,
)

__all__ = [
    "SpineError",
    "create_court_case",
    "create_evidence_item",
    "create_matter",
    "get_case_management_capabilities",
    "get_court_readiness",
    "get_conversation_context",
    "get_evidence_detail",
    "get_original_source_content",
    "get_matter",
    "list_evidence_items",
    "list_evidence_reviews",
    "list_matters",
    "review_evidence_item",
    "resolve_knowledge_source",
]


def _dump(payload) -> dict:
    return payload.model_dump(mode="json", exclude_none=True)


def get_case_management_capabilities() -> dict:
    from server.api.case_management_routes import get_case_management_capabilities as handler

    return call(handler)


def list_matters(*, limit: int = 50, offset: int = 0) -> dict:
    from server.api.case_management_routes import list_matters as handler

    return call(lambda: handler(limit=limit, offset=offset))


def create_matter(payload: MatterCreate) -> dict:
    from server.api.case_management_routes import create_matter as handler
    from server.contracts.case_management import MatterCreate as PlatformMatterCreate

    return call(lambda: handler(PlatformMatterCreate.model_validate(_dump(payload))))


def get_matter(matter_id: UUID) -> dict:
    from server.api.case_management_routes import get_matter as handler

    return call(lambda: handler(UUID(str(matter_id))))


def create_court_case(matter_id: UUID, payload: CourtCaseCreate) -> dict:
    from server.api.case_management_routes import create_court_case as handler
    from server.contracts.case_management import CourtCaseCreate as PlatformCourtCaseCreate

    return call(lambda: handler(UUID(str(matter_id)), PlatformCourtCaseCreate.model_validate(_dump(payload))))


def resolve_knowledge_source(matter_id: UUID, payload: KnowledgeSourceRef) -> dict:
    from server.api.case_management_routes import resolve_knowledge_source as handler
    from server.contracts.case_management import KnowledgeSourceResolveRequest

    return call(lambda: handler(UUID(str(matter_id)), KnowledgeSourceResolveRequest.model_validate(_dump(payload))))


def create_evidence_item(matter_id: UUID, payload: EvidenceItemCreate) -> dict:
    from server.api.case_management_routes import promote_evidence_item as handler
    from server.contracts.case_management import EvidenceItemCreate as PlatformEvidenceItemCreate

    return call(lambda: handler(UUID(str(matter_id)), PlatformEvidenceItemCreate.model_validate(_dump(payload))))


def review_evidence_item(
    matter_id: UUID,
    evidence_item_id: UUID,
    payload: EvidenceReviewCreate,
) -> dict:
    from server.api.case_management_routes import review_evidence_item as handler
    from server.contracts.case_management import EvidenceReviewCreate as PlatformEvidenceReviewCreate

    return call(
        lambda: handler(
            UUID(str(matter_id)),
            UUID(str(evidence_item_id)),
            PlatformEvidenceReviewCreate.model_validate(_dump(payload)),
        )
    )


def list_evidence_reviews(matter_id: UUID, evidence_item_id: UUID) -> dict:
    from server.api.case_management_routes import list_evidence_reviews as handler

    return call(lambda: handler(UUID(str(matter_id)), UUID(str(evidence_item_id))))


def get_evidence_detail(matter_id: UUID, evidence_item_id: UUID) -> dict:
    from server.api.case_management_routes import get_evidence_item_detail as handler

    return call(lambda: handler(UUID(str(matter_id)), UUID(str(evidence_item_id))))


def get_court_readiness(matter_id: UUID, evidence_item_id: UUID) -> dict:
    from server.api.case_management_routes import get_evidence_item_court_readiness as handler

    return call(lambda: handler(UUID(str(matter_id)), UUID(str(evidence_item_id))))


def get_original_source_content(matter_id: UUID, evidence_item_id: UUID) -> dict:
    from server.api.case_management_routes import get_original_source_content as handler

    return call(lambda: handler(UUID(str(matter_id)), UUID(str(evidence_item_id))))


def get_conversation_context(
    matter_id: UUID,
    evidence_item_id: UUID,
    *,
    before: int = 25,
    after: int = 25,
) -> dict:
    from server.api.case_management_routes import get_conversation_context as handler

    return call(
        lambda: handler(UUID(str(matter_id)), UUID(str(evidence_item_id)), before=before, after=after)
    )


def list_evidence_items(
    matter_id: UUID,
    *,
    limit: int = 50,
    offset: int = 0,
) -> dict:
    from server.api.case_management_routes import list_evidence_items as handler

    return call(
        lambda: handler(UUID(str(matter_id)), review_status=None, limit=limit, offset=offset)
    )
