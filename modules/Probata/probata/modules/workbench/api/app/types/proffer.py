"""Typed boundary models for the Proffer starter.

Byline: Codex · GPT-5 · 2026-08-28.
"""

from __future__ import annotations

import json
from typing import Annotated, Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.types.matter_mode import LIVE, MatterMode
from app.types.placement import AdmissionRequest
from app.types.proffer_content import ProfferContentResponse  # noqa: F401
from app.types.proffer_handler import (
    ProfferHandlerCandidate,  # noqa: F401
    ProfferHandlerSelectionDecisionRequest,  # noqa: F401
    ProfferHandlerSelectionDecisionResponse,  # noqa: F401
)
from app.types.proffer_messages import (
    ProfferPreviewAttachment,  # noqa: F401
    ProfferPreviewEvent,  # noqa: F401
    ProfferPreviewMessage,  # noqa: F401
    ProfferPreviewMessagesResponse,  # noqa: F401
    ProfferPreviewParticipant,  # noqa: F401
)
from app.types.proffer_sources import (
    ProfferSourceBrowserResponse,  # noqa: F401
    ProfferSourceObject,  # noqa: F401
    ProfferSourcePrefix,  # noqa: F401
    ProfferSourceRoot,  # noqa: F401
    SourceFileKind,  # noqa: F401
    SourceLocation,  # noqa: F401
)
from app.types.source_roots import validate_authorized_source_ref
from app.types.proffer_preview import (  # noqa: F401
    ProfferOperationResults,
    ProfferParserIdentity,
    ProfferPreviewCheckpoint,
    ProfferPreviewCorrelation,
    ProfferPreviewReceipt,
    ProfferPreviewResponse,
    ProfferRepairAssessmentView,
    ProfferSourceFingerprint,
)
from app.types.proffer_scalars import (  # noqa: F401
    BoundedActorIdentity,
    BoundedReason,
    BoundedToolID,
    NonBlank,
    OpaqueCursor,
    OpaquePreviewHandle,
    ProfferOperationLifecycle,
    ProfferOperationWait,
    Sha256Digest,
)


class ProfferStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: NonBlank
    matter_id: UUID
    court_case_id: UUID
    source_ref: NonBlank
    declared_format: NonBlank
    parser_options_ref: NonBlank
    source_context_ref: UUID | None = None
    placement_proof: AdmissionRequest | None = None
    # First-party context import (D04): the case owner and whose device or
    # export the source is, as registry.person ids. Passed through unchanged;
    # the engine fails a message run loudly when either is absent.
    # Byline: Claude Code · Opus 5.5 · 2026-10-01
    owner_person_id: UUID | None = None
    perspective_person_id: UUID | None = None
    matter_mode: MatterMode = "LIVE"

    @field_validator("source_ref")
    @classmethod
    def source_must_be_authorized(cls, value: str) -> str:
        return validate_authorized_source_ref(value)


class ProfferStartResponse(BaseModel):
    # Go may add non-security response metadata without breaking this typed BFF.
    model_config = ConfigDict(extra="ignore")

    preview_handle: OpaquePreviewHandle
    matter_mode: MatterMode = LIVE


class ProfferUploadResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    acquisition_ref: NonBlank
    acquisition_id: NonBlank | None = None
    validation_ref: NonBlank | None = None
    sha256: Sha256Digest
    byte_length: Annotated[int, Field(ge=0)]
    matter_mode: MatterMode = LIVE


class ProfferDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approved: bool
    reason: BoundedReason = ""


class ProfferDecisionResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    preview_handle: OpaquePreviewHandle
    status: NonBlank
    matter_mode: MatterMode = LIVE


class ProfferDecisionActor(BaseModel):
    """Immutable identity forwarded by the authenticated BFF, never the browser."""

    model_config = ConfigDict(extra="forbid")

    subject_uid: BoundedActorIdentity
    username: BoundedActorIdentity


class ProfferRepairDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approved: bool
    apply_repair: bool
    tool_id: BoundedToolID = ""
    tool_payload: Annotated[dict[str, Any], Field(max_length=128)] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_repair_choice(self) -> ProfferRepairDecisionRequest:
        if self.apply_repair and (not self.approved or not self.tool_id):
            raise ValueError("an applied repair requires approval and a tool_id")
        if not self.apply_repair and (self.tool_id or self.tool_payload):
            raise ValueError("a non-applied repair decision must not carry tool state")
        try:
            canonical = json.dumps(
                self.tool_payload,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            )
        except (TypeError, ValueError):
            raise ValueError("tool_payload must be canonical JSON") from None
        if len(canonical.encode("utf-8")) > 32 * 1024:
            raise ValueError("tool_payload exceeds the 32 KiB decision limit")
        return self


class ProfferRepairDecisionResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    preview_handle: OpaquePreviewHandle
    decision_ref: NonBlank
    status: NonBlank
    matter_mode: MatterMode = LIVE
