"""Materialize exact retained AI-chat chunks for a Brain caller; no I/O or approval.

The run pins the stored plan and the verified generation. The caller reads both
before calling this function and sends text to Brain inside the Activity, not
through workflow history. Nothing here attributes an assertion to a person or
treats a source turn's date as the date of an event discussed in it.

Submitted text (Phase 2, parent ruling 2026-11-22 for brainwire: option b). The Brain extractor must see who said
what, so each piece goes to the Brain as ``"<role>: <turn text>"`` and pieces are joined by the plan separator. The
plan coordinates stay as they were reviewed (``text``, ``document_cp_*``: the bare turn text joined by the separator);
the submitted text and its exact map back to every native turn are extra fields (``submitted_text``,
``label_cp_start``, ``submitted_cp_*``). The label is the native role, never a person's name. ``resolve_submitted_span``
maps a Brain code-point span over the submitted text back to the native turns and roles it covers.

These spans are not graph ``context_anchors``. This input lacks the native
platform/account and the export's initial catalog hash; projection has to wait
for that exact catalog lookup. Occurrence and version IDs are not export hashes.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from . import package_plan as pp

# How an AI-chat chunk reaches the Brain's domain packs; one definition for every caller
# (docs/planning/build-plan-20261124/BRAIN-PACKS-BY-DOMAIN.md, 2026-11-25).
# The AI-chat source name each document carries as contextRef.vertical. No pack routes on it.
AI_CONTEXT_VERTICAL = "propria_ai_context"
# The Brain's relevance router picks the domain pack(s) for each chunk (inite-brain src/indexers/routing.ts).
ROUTED_INDEXERS = "auto"
# The Brain's generalist union pass (inite-brain src/indexers/candidate.types.ts:19), never a routed domain pack.
GENERAL_INDEXER_ID = "_general"


class HandoffInputError(ValueError):
    """The retained plan and source turns do not match the supplied run pins."""


@dataclass(frozen=True)
class BrainPlanPin:
    """The exact selected plan; revision is the store's revision, not the P2 counter."""

    platform_store: str
    matter_id: str
    package_id: str
    file_key: str
    occurrence_id: str
    version_id: str
    generation_id: str
    plan_ref: str
    plan_revision: int
    plan_digest: str


@dataclass(frozen=True)
class BrainTurnSpan:
    """A native turn's role and times, and half-open Unicode offsets in turn and document."""

    ordinal: int
    native_id: str
    message_id: str
    branch_id: str | None
    role: str
    raw_speaker: str
    base_occurred_at: str | None
    base_time_source: str
    plan_speaker: str | None
    plan_speaker_source: str
    plan_occurred_at: str | None
    plan_occurred_precision: str | None
    plan_time_source: str
    turn_cp_start: int
    turn_cp_end: int
    document_cp_start: int
    document_cp_end: int
    # The piece as submitted to the Brain: ``label + ": "`` starts at label_cp_start, the turn text itself runs over
    # [submitted_cp_start, submitted_cp_end) of BrainChunkHandoff.submitted_text, and equals
    # source[turn_cp_start:turn_cp_end] exactly.
    label: str
    label_cp_start: int
    submitted_cp_start: int
    submitted_cp_end: int


@dataclass(frozen=True)
class BrainChunkHandoff:
    """One chunk document plus source anchors. Separators are not source spans."""

    chunk_id: str
    segment_id: str
    conversation_id: str
    route_label: str | None
    record_locator: str
    text: str
    occurred_from: str | None
    occurred_to: str | None
    turns: tuple[BrainTurnSpan, ...]
    # What the Brain receives: every piece prefixed with its native role (see the module docstring).
    submitted_text: str


@dataclass(frozen=True)
class BrainPlanHandoff:
    """A context-only transport input, not a Brain candidate or an analysis record."""

    pin: BrainPlanPin
    chunks: tuple[BrainChunkHandoff, ...]


# Between a piece's role label and its text in the submitted text ("user: ...", the pack's transcript form).
LABEL_SEPARATOR = ": "
# The roles whose words are a person's. Every other role (assistant, system, tool, model, unknown...) is generated
# context: a span inside it is never a person's statement (COVERAGE S6). An allow-list, so an unlisted role fails safe.
PERSON_ROLES = frozenset({"user", "human"})

_COORDINATES = (
    "platform_store",
    "matter_id",
    "package_id",
    "file_key",
    "occurrence_id",
    "version_id",
    "generation_id",
    "plan_ref",
)
_SOURCE_FIELDS = (
    "ordinal",
    "conversation_id",
    "native_id",
    "message_id",
    "branch_id",
    "role",
    "raw_speaker",
    "base_occurred_at",
    "base_time_source",
    "chars",
)


def _check_pin(plan: dict[str, Any], stored_revision: int, pin: BrainPlanPin) -> None:
    if plan.get("contract") != pp.CONTRACT or plan.get("source_type") != "ai_chat":
        raise HandoffInputError("Expected an AI-chat package chunk plan")
    for field in _COORDINATES:
        value = getattr(pin, field)
        if not isinstance(value, str) or not value or plan.get(field) != value:
            raise HandoffInputError(f"Retained plan does not match pinned {field}")
    if not re.fullmatch(r"package_chunk_plan:[0-9a-f]{64}", pin.plan_ref):
        raise HandoffInputError("Invalid retained plan reference")
    if type(stored_revision) is not int or type(pin.plan_revision) is not int:
        raise HandoffInputError("Invalid stored plan revision")
    if stored_revision < 1 or stored_revision != pin.plan_revision:
        raise HandoffInputError("Retained plan revision does not match the pin")
    # The planner hashes the body before adding digest and created_at. Revision
    # is a PlanStore field, not a field of the hashed payload.
    content = {key: value for key, value in plan.items() if key not in ("digest", "created_at")}
    if plan.get("digest") != pin.plan_digest or pp.digest(content) != pin.plan_digest:
        raise HandoffInputError("Retained plan digest does not match the pin or payload")


def _materialize(plan: dict[str, Any], rows: Sequence[pp.RowText], pin: BrainPlanPin) -> tuple[BrainChunkHandoff, ...]:
    turns = plan["turns"]
    if not rows or len(rows) != len(turns):
        raise HandoffInputError("Retained turns are missing or do not match the plan")
    seen: set[int] = set()
    for row, turn in zip(rows, turns, strict=True):
        ordinal = row.turn["ordinal"]
        if type(ordinal) is not int or ordinal < 0 or ordinal in seen:
            raise HandoffInputError("Retained turn ordinals are invalid or repeated")
        seen.add(ordinal)
        native = (turn["conversation_id"], turn["native_id"], turn["message_id"], turn["role"])
        if not all(isinstance(value, str) and value for value in native):
            raise HandoffInputError(f"Turn {ordinal} does not have exact native identity and role")
        if any(row.turn[field] != turn[field] for field in _SOURCE_FIELDS):
            raise HandoffInputError(f"Retained turn {ordinal} does not match the plan's source identity or metadata")
        if not isinstance(row.text, str) or not row.text or type(turn["chars"]) is not int:
            raise HandoffInputError(f"Retained text is missing or invalid at turn {ordinal}")
        if len(row.text) != turn["chars"]:
            raise HandoffInputError(f"Retained text length does not match the plan at turn {ordinal}")

    identity = [pin.matter_id, pin.occurrence_id, pin.version_id, pin.generation_id]
    ceiling = plan["max_chunk_chars"]
    if type(ceiling) is not int or ceiling < 1:
        raise HandoffInputError("Invalid retained plan chunk ceiling")
    state = pp.PlanState.from_document(plan, identity, plan["recipe"], ceiling)
    # Reuse the original planner's boundaries/IDs and label projections, then
    # independently check that their spans exactly partition the selected turns.
    rendered = state.document()
    for section in ("turns", "segments", "chunk_starts", "chunks"):
        if pp.canonical(plan[section]) != pp.canonical(rendered[section]):
            raise HandoffInputError(f"Retained plan has inconsistent {section}")
    chunks = rendered["chunks"]
    route_labels = {s["segment_id"]: s["route_label"] for s in rendered["segments"]}
    output: list[BrainChunkHandoff] = []
    position = (0, 0)
    for chunk, (_, start, end) in zip(chunks, state.chunk_ranges(), strict=True):
        pieces = state.pieces(start, end)
        texts: list[str] = []
        submitted: list[str] = []
        spans: list[BrainTurnSpan] = []
        document_offset = 0
        submitted_offset = 0
        for index, lo, hi in pieces:
            turn = turns[index]
            source = rows[index].text
            if position != (index, lo) or not 0 <= lo < hi <= len(source):
                raise HandoffInputError("Retained chunk spans overlap, skip text or run past a native turn")
            if turn["conversation_id"] != chunk["conversation_id"]:
                raise HandoffInputError("Retained chunk crosses a native conversation boundary")
            position = (index + 1, 0) if hi == len(source) else (index, hi)
            label = turn["role"]
            prefix = label + LABEL_SEPARATOR
            texts.append(source[lo:hi])
            submitted.append(prefix + source[lo:hi])
            submitted_start = submitted_offset + len(prefix)
            spans.append(
                BrainTurnSpan(
                    ordinal=turn["ordinal"],
                    native_id=turn["native_id"],
                    message_id=turn["message_id"],
                    branch_id=turn["branch_id"],
                    role=turn["role"],
                    raw_speaker=turn["raw_speaker"],
                    base_occurred_at=turn["base_occurred_at"],
                    base_time_source=turn["base_time_source"],
                    plan_speaker=turn["speaker"],
                    plan_speaker_source=turn["speaker_source"],
                    plan_occurred_at=turn["occurred_at"],
                    plan_occurred_precision=turn["occurred_precision"],
                    plan_time_source=turn["time_source"],
                    turn_cp_start=lo,
                    turn_cp_end=hi,
                    document_cp_start=document_offset,
                    document_cp_end=document_offset + hi - lo,
                    label=label,
                    label_cp_start=submitted_offset,
                    submitted_cp_start=submitted_start,
                    submitted_cp_end=submitted_start + hi - lo,
                )
            )
            document_offset += hi - lo + len(pp.SEPARATOR)
            submitted_offset = submitted_start + hi - lo + len(pp.SEPARATOR)
        text = pp.SEPARATOR.join(texts)
        submitted_text = pp.SEPARATOR.join(submitted)
        if not spans or not 0 < len(text) == chunk["chars"] <= ceiling:
            raise HandoffInputError("Retained chunk text does not match its recorded character range")
        chunk_id = chunk["chunk_id"]
        locator = "propria:ai-chat:chunk:v1:" + pp.digest([*identity, chunk_id])
        output.append(
            BrainChunkHandoff(
                chunk_id=chunk_id,
                segment_id=chunk["segment_id"],
                conversation_id=chunk["conversation_id"],
                route_label=route_labels[chunk["segment_id"]],
                record_locator=locator,
                text=text,
                occurred_from=chunk["occurred_from"],
                occurred_to=chunk["occurred_to"],
                turns=tuple(spans),
                submitted_text=submitted_text,
            )
        )
    if position != (len(rows), 0):
        raise HandoffInputError("Retained chunk spans do not cover all planned turns")
    return tuple(output)


def materialize_brain_handoff(
    plan: dict[str, Any], stored_revision: int, rows: Sequence[pp.RowText], *, pin: BrainPlanPin
) -> BrainPlanHandoff:
    """Render the pinned plan against turns from the independently verified generation.

    Inputs: the PlanStore payload/revision, ordered RowText from the generation
    reader after its source digest check, and independently known plan pins.
    Output: immutable exact chunk text and offsets. Effects: none. The caller
    retains authorization for routing, review, and any Brain submission; a
    segment's route label is reported rather than applied here.
    """
    try:
        _check_pin(plan, stored_revision, pin)
        return BrainPlanHandoff(pin=pin, chunks=_materialize(plan, rows, pin))
    except HandoffInputError:
        raise
    except (AttributeError, IndexError, KeyError, TypeError, ValueError) as exc:
        raise HandoffInputError(f"Invalid retained plan structure ({type(exc).__name__})") from None


@dataclass(frozen=True)
class SubmittedSpanTurn:
    """The part of one native turn that a submitted-text span covers, in that turn's own code points."""

    ordinal: int
    native_id: str
    message_id: str
    role: str
    generated: bool
    turn_cp_start: int
    turn_cp_end: int


@dataclass(frozen=True)
class SubmittedSpanResolution:
    """Where a Brain span over the submitted text lands: the native turns it covers and what else it touches."""

    turns: tuple[SubmittedSpanTurn, ...]
    # The span covers a role label or a separator, which are not source words.
    touches_label: bool
    # Any covered turn's role is not a person's (PERSON_ROLES): its words are never a person's statement.
    generated: bool
    # The span covers words of more than one role.
    mixed_roles: bool


@dataclass(frozen=True)
class BrainChunkLayout:
    """A chunk's submitted-text map without its text, from the pinned plan alone (``submitted_layout``)."""

    chunk_id: str
    segment_id: str
    conversation_id: str
    route_label: str | None
    record_locator: str
    occurred_from: str | None
    occurred_to: str | None
    submitted_chars: int
    turns: tuple[BrainTurnSpan, ...]


def submitted_layout(plan: dict[str, Any], stored_revision: int, pin: BrainPlanPin) -> tuple[BrainChunkLayout, ...]:
    """The exact submitted-text map of every chunk of the pinned plan, without reading any source text.

    Inputs: the PlanStore payload and stored revision, and the run's pins (checked exactly as the materializer
    checks them). Output: per chunk its record locator and the turn spans ``materialize_brain_handoff`` produces,
    which a test holds equal. Effects: none. Pick it where the spans are needed but the text is not (S4, the P3
    read); it trusts the plan's recorded turn lengths, which the materializer checks against the generation.
    """
    try:
        _check_pin(plan, stored_revision, pin)
        identity = [pin.matter_id, pin.occurrence_id, pin.version_id, pin.generation_id]
        state = pp.PlanState.from_document(plan, identity, plan["recipe"], plan["max_chunk_chars"])
        rendered = state.document()
        for section in ("turns", "segments", "chunk_starts", "chunks"):
            if pp.canonical(plan[section]) != pp.canonical(rendered[section]):
                raise HandoffInputError(f"Retained plan has inconsistent {section}")
        turns = plan["turns"]
        route_labels = {s["segment_id"]: s["route_label"] for s in rendered["segments"]}
        out: list[BrainChunkLayout] = []
        for chunk, (_, start, end) in zip(rendered["chunks"], state.chunk_ranges(), strict=True):
            spans: list[BrainTurnSpan] = []
            document_offset = submitted_offset = 0
            for index, lo, hi in state.pieces(start, end):
                turn = turns[index]
                if not 0 <= lo < hi <= turn["chars"]:
                    raise HandoffInputError("Retained chunk spans run past a native turn")
                label = turn["role"]
                submitted_start = submitted_offset + len(label) + len(LABEL_SEPARATOR)
                spans.append(
                    BrainTurnSpan(
                        ordinal=turn["ordinal"],
                        native_id=turn["native_id"],
                        message_id=turn["message_id"],
                        branch_id=turn["branch_id"],
                        role=turn["role"],
                        raw_speaker=turn["raw_speaker"],
                        base_occurred_at=turn["base_occurred_at"],
                        base_time_source=turn["base_time_source"],
                        plan_speaker=turn["speaker"],
                        plan_speaker_source=turn["speaker_source"],
                        plan_occurred_at=turn["occurred_at"],
                        plan_occurred_precision=turn["occurred_precision"],
                        plan_time_source=turn["time_source"],
                        turn_cp_start=lo,
                        turn_cp_end=hi,
                        document_cp_start=document_offset,
                        document_cp_end=document_offset + hi - lo,
                        label=label,
                        label_cp_start=submitted_offset,
                        submitted_cp_start=submitted_start,
                        submitted_cp_end=submitted_start + hi - lo,
                    )
                )
                document_offset += hi - lo + len(pp.SEPARATOR)
                submitted_offset = submitted_start + hi - lo + len(pp.SEPARATOR)
            if not spans:
                raise HandoffInputError("Retained chunk has no turn span")
            out.append(
                BrainChunkLayout(
                    chunk_id=chunk["chunk_id"],
                    segment_id=chunk["segment_id"],
                    conversation_id=chunk["conversation_id"],
                    route_label=route_labels[chunk["segment_id"]],
                    record_locator="propria:ai-chat:chunk:v1:" + pp.digest([*identity, chunk["chunk_id"]]),
                    occurred_from=chunk["occurred_from"],
                    occurred_to=chunk["occurred_to"],
                    submitted_chars=submitted_offset - len(pp.SEPARATOR),
                    turns=tuple(spans),
                )
            )
        return tuple(out)
    except HandoffInputError:
        raise
    except (AttributeError, IndexError, KeyError, TypeError, ValueError) as exc:
        raise HandoffInputError(f"Invalid retained plan structure ({type(exc).__name__})") from None


def resolve_submitted_span(
    chunk: BrainChunkHandoff | BrainChunkLayout, cp_start: int, cp_end: int
) -> SubmittedSpanResolution:
    """Map a half-open code-point span over ``chunk.submitted_text`` back to the native turns it covers.

    Inputs: the materialized chunk (or its layout) and the Brain's code-point span (``cpStart``/``cpEnd``, never UTF-16).
    Output: the covered part of each native turn with its role, and flags. Effects: none. Raises HandoffInputError
    when the span is empty or outside the submitted text.
    """
    length = chunk.submitted_chars if isinstance(chunk, BrainChunkLayout) else len(chunk.submitted_text)
    if type(cp_start) is not int or type(cp_end) is not int or not 0 <= cp_start < cp_end <= length:
        raise HandoffInputError("Span is empty or outside the submitted chunk text")
    covered: list[SubmittedSpanTurn] = []
    in_turns = 0
    for turn in chunk.turns:
        lo, hi = max(cp_start, turn.submitted_cp_start), min(cp_end, turn.submitted_cp_end)
        if lo >= hi:
            continue
        in_turns += hi - lo
        offset = turn.turn_cp_start - turn.submitted_cp_start
        covered.append(
            SubmittedSpanTurn(
                ordinal=turn.ordinal,
                native_id=turn.native_id,
                message_id=turn.message_id,
                role=turn.role,
                generated=turn.role not in PERSON_ROLES,
                turn_cp_start=lo + offset,
                turn_cp_end=hi + offset,
            )
        )
    return SubmittedSpanResolution(
        turns=tuple(covered),
        touches_label=in_turns != cp_end - cp_start,
        generated=any(item.generated for item in covered),
        mixed_roles=len({item.role for item in covered}) > 1,
    )
