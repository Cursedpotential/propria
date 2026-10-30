"""Lossless parser-output contracts for the new Intake context database.

Source IDs and versions are supplied by their existing authority, never inferred
from equal bytes. Optional times stay unknown. Native payloads retain fields the
current application does not understand, including conversation branches and tools.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    StrictInt,
    model_validator,
)


def _nonblank(value: str) -> str:
    """Validate an opaque identifier without trimming or rewriting it."""
    if not value.strip():
        raise ValueError("Identifier must not be blank")
    return value


Identity = Annotated[str, Field(strict=True, min_length=1), AfterValidator(_nonblank)]


class ContextModel(BaseModel):
    """Reject accidental envelope fields; native JSON remains unrestricted."""

    model_config = ConfigDict(extra="forbid")


class SourceVersion(ContextModel):
    """Reference one acquired source occurrence/version without copying its bytes."""

    matter_id: Identity
    unit_id: Identity
    occurrence_id: Identity
    version_id: Identity
    source_ref: Identity
    provider_version_id: str | None = None
    source_kind: Literal["ai_conversation", "human_messaging", "document", "image", "geodata"]
    attribution: Literal["first_party", "second_party", "owner_ai", "unknown"]
    acquired_at: AwareDatetime | None = None
    raw_acquired_at: str | None = None
    metadata: dict[str, JsonValue] = Field(default_factory=dict)


class Generation(ContextModel):
    """Identify a reproducible parser result independently of the original version."""

    generation_id: Identity
    parser_id: Identity
    parser_version: Identity
    metadata: dict[str, JsonValue] = Field(default_factory=dict)


class ContextRecord(ContextModel):
    """Preserve one source-located node, message, document block, or observation."""

    native_id: Identity
    ordinal: Annotated[StrictInt, Field(ge=0)]
    locator: Annotated[dict[str, JsonValue], Field(min_length=1)]
    kind: Identity
    content: str | None = None
    role: str | None = None
    parent_native_ids: list[Identity] = Field(default_factory=list)
    branch_id: str | None = None
    occurred_at: AwareDatetime | None = None
    known_at: AwareDatetime | None = None
    raw_time: str | None = None
    native: dict[str, JsonValue] = Field(default_factory=dict)


class ContextBatch(ContextModel):
    """Carry one bounded parser batch; batch acceptance is not import completion."""

    source: SourceVersion
    generation: Generation
    records: list[ContextRecord]

    @model_validator(mode="after")
    def unique_batch_records(self) -> ContextBatch:
        """Reject duplicate IDs or ordinals before any database operation."""
        if len({r.native_id for r in self.records}) != len(self.records):
            raise ValueError("Duplicate native_id in batch")
        if len({r.ordinal for r in self.records}) != len(self.records):
            raise ValueError("Duplicate source ordinal in batch")
        return self
