"""Materialize exact retained AI-chat chunks for a Brain caller; no I/O or approval.

The run pins the stored plan and the verified generation. The caller reads both
before calling this function and sends text to Brain inside the Activity, not
through workflow history. Nothing here attributes an assertion to a person or
treats a source turn's date as the date of an event discussed in it.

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


@dataclass(frozen=True)
class BrainPlanHandoff:
    """A context-only transport input, not a Brain candidate or an analysis record."""

    pin: BrainPlanPin
    chunks: tuple[BrainChunkHandoff, ...]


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
        spans: list[BrainTurnSpan] = []
        document_offset = 0
        for index, lo, hi in pieces:
            turn = turns[index]
            source = rows[index].text
            if position != (index, lo) or not 0 <= lo < hi <= len(source):
                raise HandoffInputError("Retained chunk spans overlap, skip text or run past a native turn")
            if turn["conversation_id"] != chunk["conversation_id"]:
                raise HandoffInputError("Retained chunk crosses a native conversation boundary")
            position = (index + 1, 0) if hi == len(source) else (index, hi)
            texts.append(source[lo:hi])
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
                )
            )
            document_offset += hi - lo + len(pp.SEPARATOR)
        text = pp.SEPARATOR.join(texts)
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
