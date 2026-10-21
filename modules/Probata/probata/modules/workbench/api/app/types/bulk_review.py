"""Bounded source selection and independent overlay commands for existing writers.

Inputs are references and owner edits, never conversation bodies. Outputs retain
exact membership, revisions and per-command outcomes. No storage side effects.
Use for bulk review; source discovery, identity and transfer keep their own APIs.
"""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    StringConstraints,
    model_validator,
)

Text = Annotated[str, StringConstraints(min_length=1, max_length=2048)]
Revision = UUID | Literal[""]
Mark = Literal["hindsight", "known_original", "evidence_candidate", "send_to_surreal"]
Choice = Literal["leave", "set", "clear"]
MAX_MEMBERS = 100


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SourcePin(Contract):
    source_version_ref: UUID
    source_ref: Text
    scope: Literal["source"] = "source"
    locator: Literal["$"] = "$"


class SelectionQuery(Contract):
    """Supported catalog filters; no unimplemented browser filter is accepted."""

    source_versions: list[UUID] | None = Field(default=None, min_length=1, max_length=MAX_MEMBERS)
    declared_format: Annotated[str, StringConstraints(max_length=100)] = ""
    name_contains: Annotated[str, StringConstraints(max_length=200)] = ""
    marked: Mark | None = None


class SaveSelection(Contract):
    selection_id: UUID
    anchor_version: UUID
    query: SelectionQuery
    excluded_versions: list[UUID] = Field(default_factory=list, max_length=MAX_MEMBERS)

    @model_validator(mode="after")
    def unique_ids(self):
        """Reject duplicate exclusions/explicit IDs before catalog reads; no effects."""
        for values in (self.excluded_versions, self.query.source_versions or []):
            if len(values) != len(set(values)):
                raise ValueError("selection IDs must be unique")
        return self


class SavedSelection(Contract):
    selection_id: UUID
    anchor_version: UUID
    request: SaveSelection
    members: list[SourcePin] = Field(max_length=MAX_MEMBERS)
    matched_count: int = Field(ge=0)
    revision: UUID
    receipt_ref: str


class Change(Contract):
    action: Choice = "leave"
    value: JsonValue = None

    @model_validator(mode="after")
    def explicit_value(self):
        """Require an explicit Set value while preserving zero, false and null."""
        if self.action == "set" and "value" not in self.model_fields_set:
            raise ValueError("set requires an explicit value, including null")
        if self.action != "set" and "value" in self.model_fields_set:
            raise ValueError("leave/clear must omit value")
        return self


class ReviewCommand(Contract):
    command_id: UUID
    subject: SourcePin
    expected_revision: Revision = ""
    kind: Literal["mark", "metadata"]
    field: Annotated[str, StringConstraints(min_length=1, max_length=100, pattern=r"^[a-z][a-z0-9_.-]*$")]
    change: Change
    note: Change = Field(default_factory=Change)

    @model_validator(mode="after")
    def typed_value(self):
        """Validate mark and optional-note edits independently, without storage."""
        if self.kind == "mark":
            if self.field not in ("hindsight", "known_original", "evidence_candidate", "send_to_surreal"):
                raise ValueError("unknown review mark")
            if self.change.action == "set" and self.change.value is not True:
                raise ValueError("mark Set requires true; use Clear to unmark")
        if self.note.action == "set" and (not isinstance(self.note.value, str) or len(self.note.value) > 4000):
            raise ValueError("note must be a string of at most 4000 characters")
        if self.kind == "metadata" and isinstance(self.change.value, (dict, list)):
            raise ValueError("this editor accepts scalar metadata only; structured fields need their typed editor")
        return self


class ReviewState(Contract):
    subject: SourcePin
    fields: dict[str, dict] = Field(default_factory=dict)
    evidence_candidate_eligible: bool = False
    evidence_candidate_reason: str = "Origin is unresolved"


class CommandOutcome(Contract):
    command_id: UUID
    status: Literal["applied", "unchanged", "rejected", "unknown"]
    revision: str | None = None
    receipt_ref: str | None = None
    detail: str | None = None
