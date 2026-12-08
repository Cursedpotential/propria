"""Request bodies for Matt's three review decisions (E1 §2c) and the Update payloads built from them.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 task S2, the review decision API; source_type = the registry's kinds,
source_party unresolved + raw_id, per ADR-0101)

One body per pause. The field lists are the definitive "What Matt can adjust at each pause" in
``docs/planning/intermediate-intelligence-20261113/WORK-PRODUCTS.md``; the payload shapes are E1 §2c. Every model is
``extra="forbid"``: approval narrows a proposal, never widens it (owner 2026-11-13 02:17), and a format, parser or
route field is refused at the door (the registry picks them; the owner never picks a parser).

These checks are structural only. Whether a revision is stale, a ``file_key`` is waiting, or a target exists in the
plan is the workflow's Update validator's call; the API maps that refusal to HTTP 409.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, model_validator

Pause = Literal["metadata", "chunks", "candidates", "commit"]
Relevance = Literal["relevant", "irrelevant", "unmarked"]

# Pause -> the Temporal Update name the workflow registers (E1 §2c; task S1 builds the handlers). ``commit`` is the
# per-file final commit (task gates, Claude Code · Opus 5.5 · 2026-11-16; owner 11:13 "final commit to stores stops at
# me"): only Matt's commit publishes a file's output.
UPDATE_NAMES: dict[str, str] = {
    "metadata": "metadata_decision",
    "chunks": "chunk_decision",
    "candidates": "candidate_decision",
    "commit": "commit_decision",
}

# The restart Update (task gates): any signed-in caller, agent or Matt, may send it for a rejected file. It is not a
# decision, is not stored in the decision journal and never commits anything.
RESTART_UPDATE = "restart_stage"
RestartStage = Literal["metadata", "chunks"]

# Optional reject fields added by task gates. They are dropped from the stored content when unset, so a decision body
# stored before they existed hashes the same and a resend of it is still idempotent.
_OPTIONAL_WHEN_UNSET = ("reject", "reason")

# P1: the file-metadata fields Matt can correct (WORK-PRODUCTS.md, P1 list). ``identifier_person`` is "the person
# behind each raw identifier"; its correction names the raw identifier in ``target``.
P1Field = Literal[
    "file_created_at",
    "device_timezone",
    "tz_source",
    "discovered_at",
    "source_type",
    "source_party",
    "device_holder",
    "backup_holder",
    "device_id",
    "platform",
    "export_tool",
    "acquired_at",
    "acquisition_method",
    "identifier_person",
    "document_author",
    "document_date",
    "document_court",
    "document_type",
    # AI chats only: the dates inside the chats, per conversation, from the parsed records, never the file date (Matt
    # 2026-11-16 22:15; task datesfix, Claude Code · Opus 5.5 · 2026-11-16). Proposed by the Go engine's
    # ProposeFileMetadata; a correction's value is free JSON like the other date fields.
    "content_dates",
]
# source_type is the kind of source only, exactly the format registry's values (registry/formats.yaml header). The
# party is a separate field, set from the device holder (ADR-0101): first, second or third, or ``unresolved`` with the
# raw identifier it could not be resolved from in ``raw_id`` (ADR-0101 "unresolved: <raw id>").
SOURCE_TYPES = frozenset({"messaging", "ai_chat", "document", "media", "other"})
SOURCE_PARTIES = frozenset({"first", "second", "third", "unresolved"})

# P2: what a chunk-plan correction can touch, and the scopes each kind allows (WORK-PRODUCTS.md, P2 list).
P2Kind = Literal["segment_boundary", "chunk_boundary", "speaker", "occurred_at", "route_label", "created_work"]
P2Scope = Literal["item", "identifier", "file"]
P2_ALLOWED_SCOPES: dict[str, frozenset[str]] = {
    "segment_boundary": frozenset({"item"}),
    "chunk_boundary": frozenset({"item"}),
    "speaker": frozenset({"item", "identifier"}),
    "occurred_at": frozenset({"item", "file"}),
    "route_label": frozenset({"item"}),
    "created_work": frozenset({"item"}),
}
BOUNDARY_KINDS = frozenset({"segment_boundary", "chunk_boundary"})

# P3: the candidate fields Matt can correct (E1 §2c candidate_decision; WORK-PRODUCTS.md, P3 list).
P3Field = Literal[
    "kind",
    "said_by",
    "span",
    "stance",
    "hedge",
    "knowledge_basis",
    "certainty",
    "occurred_at",
    "told_at",
    "refers_to_time",
    "entity",
    "event_link",
    "ep_parties",
    "scope",
    "order_term",
    "corroborates",
]
CANDIDATE_KINDS = frozenset({"claim", "recollection", "event", "primary_source", "ai_context", "needs_testimony"})

_KEY = Field(min_length=1, max_length=1024)
_NOTE = Field(default=None, max_length=4000)


class _Strict(BaseModel):
    """Base for every review body: unknown fields are refused (narrow, never widen)."""

    model_config = ConfigDict(extra="forbid")


class _Decision(_Strict):
    """Fields every decision body carries.

    ``request_key`` is the caller's idempotency key: the same workflow, pause and key name the same stored decision,
    so re-sending the same body is safe and a different body under a used key is refused (409).
    """

    request_key: str = Field(min_length=1, max_length=256)


class MetadataCorrection(_Strict):
    """One P1 correction: a field, Matt's value, an optional note.

    ``target`` is the raw identifier a person stands behind (``identifier_person`` only). ``raw_id`` is the raw
    identifier an unresolved source party came from (``source_party`` = ``unresolved`` only, where it is required).
    """

    field: P1Field
    value: Any
    target: str | None = Field(default=None, min_length=1, max_length=1024)
    raw_id: str | None = Field(default=None, min_length=1, max_length=1024)
    note: str | None = _NOTE

    @model_validator(mode="after")
    def _check(self) -> MetadataCorrection:
        """Require ``target`` and ``raw_id`` only where they belong, and a known value for the enumerated fields."""
        if self.field == "identifier_person" and not self.target:
            raise ValueError("identifier_person needs target: the raw identifier the person stands behind")
        if self.field != "identifier_person" and self.target is not None:
            raise ValueError("target is only for identifier_person")
        if self.field == "source_type" and self.value not in SOURCE_TYPES:
            raise ValueError(f"source_type is the kind only, one of {sorted(SOURCE_TYPES)}; the party is source_party")
        if self.field == "source_party" and self.value not in SOURCE_PARTIES:
            raise ValueError(f"source_party must be one of {sorted(SOURCE_PARTIES)}")
        if self.field == "backup_holder" and (not isinstance(self.value, str) or not self.value.strip()):
            raise ValueError("backup_holder needs a name")
        unresolved = self.field == "source_party" and self.value == "unresolved"
        if unresolved and not self.raw_id:
            raise ValueError("source_party unresolved needs raw_id: the raw identifier it could not be resolved from")
        if not unresolved and self.raw_id is not None:
            raise ValueError("raw_id is only for source_party unresolved")
        return self


class MetadataDecision(_Decision):
    """P1, file metadata, per file: approve fields, correct fields, set the file's relevance."""

    file_key: str = _KEY
    revision: StrictInt = Field(ge=0)
    approved_fields: list[P1Field] = Field(default_factory=list, max_length=64)
    corrections: list[MetadataCorrection] = Field(default_factory=list, max_length=1000)
    relevance: Relevance = "unmarked"
    # Reject the proposal (task gates): the file's drafts stay unpublished and it waits for a restart.
    reject: StrictBool | None = None
    reason: str | None = _NOTE

    @model_validator(mode="after")
    def _check(self) -> MetadataDecision:
        """Refuse a field that is both approved as proposed and corrected, and a decision that says nothing.

        A reject carries no approved fields and no corrections.
        """
        if self.reject:
            if self.approved_fields or self.corrections:
                raise ValueError("a reject carries no approved fields and no corrections")
            return self
        corrected = {c.field for c in self.corrections if c.field != "identifier_person"}
        both = corrected & set(self.approved_fields)
        if both:
            raise ValueError(f"fields both approved and corrected: {sorted(both)}")
        if not self.approved_fields and not self.corrections and self.relevance == "unmarked":
            raise ValueError("an empty decision: approve fields, correct fields or set relevance")
        return self

    @property
    def target_key(self) -> str:
        """The key the stored row is indexed by (the file)."""
        return self.file_key

    @property
    def revision_value(self) -> int:
        """The proposal revision this decision answers."""
        return self.revision


class ChunkCorrection(_Strict):
    """One P2 correction: what kind, which plan target, Matt's value, its scope, an optional note."""

    kind: P2Kind
    target: str = _KEY
    value: Any
    scope: P2Scope = "item"
    note: str | None = _NOTE

    @model_validator(mode="after")
    def _check(self) -> ChunkCorrection:
        """Refuse a scope the kind does not allow (speaker: item or identifier; occurred_at: item or file)."""
        allowed = P2_ALLOWED_SCOPES[self.kind]
        if self.scope not in allowed:
            raise ValueError(f"{self.kind} allows scope {sorted(allowed)}, not {self.scope!r}")
        return self


class ChunkRelevance(_Strict):
    """The relevance checkbox on one chunk or conversation of the plan."""

    target: str = _KEY
    value: Relevance


class ChunkDecision(_Decision):
    """P2, chunks with the speaker and dates on each, per file: approve the plan or correct it."""

    file_key: str = _KEY
    plan_revision: StrictInt = Field(ge=0)
    approve: StrictBool = False
    corrections: list[ChunkCorrection] = Field(default_factory=list, max_length=5000)
    relevance: list[ChunkRelevance] = Field(default_factory=list, max_length=5000)
    # Reject the plan (task gates): it stays an unpublished draft and the file waits for a restart.
    reject: StrictBool | None = None
    reason: str | None = _NOTE

    @model_validator(mode="after")
    def _check(self) -> ChunkDecision:
        """Approve, correct or reject; a boundary correction reruns chunking, so it cannot ride on an approval."""
        if self.reject:
            if self.approve or self.corrections:
                raise ValueError("a reject carries no approval and no corrections")
            return self
        if not self.approve and not self.corrections and not self.relevance:
            raise ValueError("an empty decision: approve the plan, correct it or set relevance")
        if self.approve and any(c.kind in BOUNDARY_KINDS for c in self.corrections):
            raise ValueError("a segment or chunk boundary correction reruns chunking; send it without approve")
        return self

    @property
    def target_key(self) -> str:
        """The key the stored row is indexed by (the file)."""
        return self.file_key

    @property
    def revision_value(self) -> int:
        """The chunk-plan revision this decision answers."""
        return self.plan_revision


class CandidateCorrection(_Strict):
    """One P3 correction on a held candidate: which candidate, which field, Matt's value."""

    candidate: str = _KEY
    field: P3Field
    value: Any

    @model_validator(mode="after")
    def _check(self) -> CandidateCorrection:
        """Refuse an unknown kind label; whether the item may take it (AI chats) is the workflow's check."""
        if self.field == "kind" and self.value not in CANDIDATE_KINDS:
            raise ValueError(f"kind must be one of {sorted(CANDIDATE_KINDS)}")
        return self


class CandidateFlags(_Strict):
    """The three flags on one candidate, each optional, with one optional note."""

    known_original: StrictBool | None = None
    evidence_candidate: StrictBool | None = None
    hindsight: StrictBool | None = None
    note: str | None = _NOTE


class ConflictAction(_Strict):
    """One Conflicts-queue action: keep the alternatives unresolved, split them, or set a working resolution."""

    conflict: str = _KEY
    action: Literal["keep_unresolved", "split", "resolve"]
    value: Any = None
    note: str | None = _NOTE


class CandidateDecision(_Decision):
    """P3, held Brain candidates, before commit: tick, reject, correct, flag; unticked items stay held."""

    batch_key: str = _KEY
    revision: StrictInt = Field(ge=0)
    ticked: list[str] = Field(default_factory=list, max_length=10000)
    rejected: list[str] = Field(default_factory=list, max_length=10000)
    corrections: list[CandidateCorrection] = Field(default_factory=list, max_length=10000)
    flags: dict[str, CandidateFlags] = Field(default_factory=dict, max_length=10000)
    relevance: dict[str, Relevance] = Field(default_factory=dict, max_length=10000)
    conflicts: list[ConflictAction] = Field(default_factory=list, max_length=10000)

    @model_validator(mode="after")
    def _check(self) -> CandidateDecision:
        """Refuse a candidate both ticked and rejected, and a decision that says nothing."""
        both = set(self.ticked) & set(self.rejected)
        if both:
            raise ValueError(f"candidates both ticked and rejected: {sorted(both)[:20]}")
        if not (self.ticked or self.rejected or self.corrections or self.flags or self.relevance or self.conflicts):
            raise ValueError("an empty decision: tick, reject, correct, flag or set relevance")
        return self

    @property
    def target_key(self) -> str:
        """The key the stored row is indexed by (the candidate batch)."""
        return self.batch_key

    @property
    def revision_value(self) -> int:
        """The batch revision this decision answers."""
        return self.revision


class CommitDecision(_Decision):
    """The commit pause, per file: Matt's final commit of the file's context output, or its rejection.

    Inputs: ``{request_key, file_key, revision, commit | reject, reason?, relevance?}``; exactly one of ``commit`` and
    ``reject`` is true. Commit publishes the file's verified generation to the catalog and recovers its created works;
    before it the output is a draft (readable, never current). Reject leaves the drafts unpublished and the file waits
    for a restart. Byline: Claude Code · Opus 5.5 · 2026-11-16 (task gates).
    """

    file_key: str = _KEY
    revision: StrictInt = Field(ge=0)
    commit: StrictBool = False
    reject: StrictBool = False
    reason: str | None = _NOTE
    relevance: Relevance | None = None

    @model_validator(mode="after")
    def _check(self) -> CommitDecision:
        """Refuse a decision that is not exactly one of commit and reject."""
        if self.commit == self.reject:
            raise ValueError("a commit decision either commits or rejects the file, exactly one")
        return self

    @property
    def target_key(self) -> str:
        """The key the stored row is indexed by (the file)."""
        return self.file_key

    @property
    def revision_value(self) -> int:
        """The commit-pause revision this decision answers."""
        return self.revision


class RestartRequest(_Strict):
    """Restart a rejected file's stage (task gates): any signed-in caller may send it; it is never a commit.

    Inputs: ``{request_key, file_key, stage?, reason?}``. ``stage`` is ``metadata`` or ``chunks``; empty means the
    stage that was rejected (for a rejected commit, the file's last stage). ``request_key`` makes a resend idempotent.
    """

    request_key: str = Field(min_length=1, max_length=256)
    file_key: str = _KEY
    stage: RestartStage | None = None
    reason: str | None = _NOTE


def restart_id(workflow_id: str, request_key: str) -> str:
    """Name a restart from its run and the caller's request key (``rst_`` plus 32 hex); it is the Update ID."""
    digest = hashlib.sha256(canonical_json(["restart-stage/v1", workflow_id, request_key]).encode()).hexdigest()
    return "rst_" + digest[:32]


BODIES: dict[str, type[_Decision]] = {
    "metadata": MetadataDecision,
    "chunks": ChunkDecision,
    "candidates": CandidateDecision,
    "commit": CommitDecision,
}


def canonical_json(value: Any) -> str:
    """Serialize JSON with sorted keys and no spaces, so the same content always gives the same bytes."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def decision_id(workflow_id: str, pause: str, request_key: str) -> str:
    """Name a decision from its run, pause and the caller's request key.

    Inputs: workflow ID, pause and request key. Output: ``dec_`` plus 32 hex characters. Effects: none. The ID is
    deterministic, so a re-sent request lands on the same stored row, and it is the Temporal Update ID, so the
    workflow sees one decision however often it is sent.
    """
    digest = hashlib.sha256(
        canonical_json(["review-decision/v1", workflow_id, pause, request_key]).encode()
    ).hexdigest()
    return "dec_" + digest[:32]


def decision_content(body: _Decision) -> dict[str, Any]:
    """Return the decision's own content: the body without its request key.

    Inputs: a validated body. Output: a JSON-ready dict. Effects: none. This is what is hashed and sent; the
    request key only names the decision.
    """
    content = body.model_dump(mode="json", exclude={"request_key"})
    for name in _OPTIONAL_WHEN_UNSET:
        if name in content and content[name] is None:
            del content[name]
    return content


def content_sha256(content: dict[str, Any]) -> str:
    """Hash a decision's content (canonical JSON, SHA-256 hex), to tell a resend from a different body."""
    return hashlib.sha256(canonical_json(content).encode()).hexdigest()


def update_payload(row: dict[str, Any]) -> dict[str, Any]:
    """Build the Update argument from the STORED decision row, never from the request.

    Inputs: a stored row (``decision_id``, ``payload``, ``decided_by``, ``decided_at``, ``is_test``). Output: the
    E1 §2c payload: the pause's fields plus ``decision_id`` and ``decided_by`` (and ``decided_at``, ``test_mode``).
    Effects: none. One function, so the shape can follow task S1's handler signatures without touching the routes.
    """
    decided_at = row.get("decided_at")
    return {
        **row["payload"],
        "decision_id": row["decision_id"],
        "decided_by": row["decided_by"],
        "decided_at": decided_at.isoformat() if isinstance(decided_at, datetime) else decided_at,
        "test_mode": bool(row.get("is_test")),
    }
