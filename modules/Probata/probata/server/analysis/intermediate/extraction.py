"""Adapt existing ELT and source-grounded model outputs to shared typed records.

No parser, chunker, model classifier, source store or second orchestration engine
is created here. Each operation consumes already prepared exact source turns.
"""

from __future__ import annotations

from hashlib import sha256
import json
from typing import Any

from pydantic import ValidationError

from server.contracts.intermediate import ExternalObject, parse_intermediate_record
from server.contracts.intermediate_extraction import (
    ExtractionContext,
    ExtractionRecipe,
    GroundedExtraction,
    SourceTurn,
)
from server.contracts.intermediate_graph import AnalyticalRecord, RevisionRef
from server.work_product.atoms import MentionAtom, SourceSpan


def fingerprint(value: Any) -> str:
    """Fingerprint canonical derived metadata; never hash or gate original source bytes."""
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _ref(name: str, value: Any) -> RevisionRef:
    identity = name + "_" + fingerprint(value)
    return RevisionRef(item_id=identity, revision_id=identity + "@1")


def source_objects(turns: list[SourceTurn], context: ExtractionContext) -> list[ExternalObject]:
    """Expose exact resolved turns as validation inputs, preserving all native roles."""
    return [
        ExternalObject(
            ref=turn.ref,
            kind="source_turn",
            matter_ref=context.matter_ref,
            container_ref=context.container_ref,
            payload={
                "text": turn.text,
                "role": turn.role,
                "source_kind": turn.source_kind,
                "attribution": turn.attribution,
                "speaker": turn.speaker,
                "source_occurrence_id": turn.source_occurrence_id,
                "source_version_id": turn.source_version_id,
                "conversation_id": turn.conversation_id,
                "turn_id": turn.turn_id,
                "native_locator": turn.native_locator,
            },
        )
        for turn in turns
    ]


def _envelope(
    context: ExtractionContext,
    span_refs: list[RevisionRef],
    item_id: str,
    payload: dict[str, Any],
    statement_time_ref: RevisionRef | None = None,
    additional_inputs: list[RevisionRef] | None = None,
) -> dict[str, Any]:
    result = {
        "item_id": item_id,
        "matter_ref": context.matter_ref,
        "container_ref": context.container_ref,
        "temporal": {
            "knowledge_snapshot_ref": context.snapshot_ref.model_dump(),
            "statement_time_refs": [statement_time_ref.model_dump()] if statement_time_ref else [],
        },
        "provenance": {
            "origin": "document_extraction",
            "author_ref": context.author_ref.model_dump(),
            "source_span_refs": [ref.model_dump() for ref in span_refs],
            "input_revision_refs": [r.model_dump() for r in [context.generation_ref, *(additional_inputs or [])]],
            "run_ref": context.run_ref.model_dump(),
        },
        "review_state": "candidate",
        "sensitivity": "case_sensitive",
        **payload,
    }
    result["revision_id"] = item_id + "@" + fingerprint(result)
    return result


def _span_object(turn: SourceTurn, start: int, end: int, context: ExtractionContext) -> ExternalObject:
    span = SourceSpan(turn_id=turn.turn_id, char_start=start, char_end=end)
    if end > len(turn.text):
        raise ValueError("Source span exceeds its original turn")
    ref = _ref("source_span", {"source": turn.ref.model_dump(), "span": span.model_dump()})
    return ExternalObject(
        ref=ref,
        kind="source_span",
        matter_ref=context.matter_ref,
        container_ref=context.container_ref,
        payload={
            "source": turn.ref.model_dump(),
            "start": start,
            "end": end,
            "exact_text": turn.text[start:end],
            "coordinate_unit": "unicode_code_point",
            "normalization": "none",
        },
    )


def recover_tangible_works(turns: list[SourceTurn], context: ExtractionContext) -> dict[str, Any]:
    """Recover exact tangible work occurrences using the existing ELT detector.

    Inputs: already decoded turns and server-resolved scope/pins. Output: distinct
    work and immutable revision candidates plus exact spans. Effects: none; no
    source byte writes or grouping of separately sourced drafts by similarity.
    """
    from server.analysis.intermediate.work_product_spans import full_work_product_spans

    records, spans = [], []
    for turn in turns:
        for found in full_work_product_spans(
            {"body": turn.text, "turn_id": turn.turn_id, "native_locator": turn.native_locator, "role": turn.role}
        ):
            start, end = found["body_start"], found["body_end"]
            span = _span_object(turn, start, end, context)
            spans.append(span)
            content = turn.text[start:end]
            work = _ref("work", {"source": turn.ref.model_dump(), "start": start, "end": end, "kind": found["kind"]})
            work_payload = {
                "type": "draft_work",
                "payload": {
                    "title": found.get("title") or "Recovered work",
                    "purpose": "Retained source-created work",
                    "audience": "Unspecified in this extraction",
                    "work_kind": found.get("kind") or "document",
                    "branch_names": [turn.turn_id],
                },
            }
            work_data = _envelope(context, [span.ref], work.item_id, work_payload, turn.statement_time_ref)
            work_ref = RevisionRef(item_id=work_data["item_id"], revision_id=work_data["revision_id"])
            revision_payload = {
                "type": "draft_revision",
                "payload": {
                    "work": work_ref.model_dump(),
                    "branch": turn.turn_id,
                    "parent_draft_revisions": [],
                    "content": content,
                    "content_sha256": sha256(content.encode()).hexdigest(),
                    "strategy_basis": [],
                    "status": "rough",
                    "approval_refs": [],
                },
            }
            revision_data = _envelope(
                context, [span.ref], work.item_id + "_text", revision_payload, turn.statement_time_ref
            )
            for data in (work_data, revision_data):
                data["source_role"] = turn.role
                records.append(parse_intermediate_record(data))
    return {"records": records, "source_spans": spans, "errors": [], "coverage": "selected_turns"}


def prepare_text(turns: list[SourceTurn]) -> tuple[str, list[tuple[int, int, SourceTurn]]]:
    """Render exact turn bodies with source-coordinate maps and explicit role headers."""
    parts, spans, cursor = [], [], 0
    for turn in turns:
        header = f"[{turn.turn_id} | role={turn.role} | speaker={turn.speaker or 'unknown'}]\n"
        first = cursor + len(header)
        part = header + turn.text + "\n"
        spans.append((first, first + len(turn.text), turn))
        parts.append(part)
        cursor += len(part)
    return "".join(parts), spans


def _ground(
    extraction: GroundedExtraction,
    text: str,
    segments: list[tuple[int, int, SourceTurn]],
) -> tuple[SourceTurn, int, int]:
    supplied = extraction.start is not None or extraction.end is not None
    if supplied:
        start, end = extraction.start, extraction.end
        if start is None or end is None or not 0 <= start < end <= len(text):
            raise ValueError("A supplied alignment must contain both valid code-point offsets")
        if text[start:end] != extraction.extraction_text:
            raise ValueError("Supplied extraction text differs from its exact source slice")
        matches = [(turn, start - first, end - first) for first, last, turn in segments if first <= start < end <= last]
    else:
        matches = []
        for _, _, turn in segments:
            first = turn.text.find(extraction.extraction_text)
            while first >= 0:
                matches.append((turn, first, first + len(extraction.extraction_text)))
                first = turn.text.find(extraction.extraction_text, first + 1)
    if len(matches) != 1:
        raise ValueError("Extraction must bind to one exact source-body occurrence, excluding headers")
    return matches[0]


def adapt_extractions(
    extractions: list[GroundedExtraction],
    turns: list[SourceTurn],
    context: ExtractionContext,
    recipe: ExtractionRecipe,
) -> dict[str, Any]:
    """Validate source-aligned model payloads and assign stable platform identities.

    Inputs: provider-neutral outputs, exact turns, authorized source context and
    recipe. Outputs: independent typed candidates/spans plus every invalid result.
    Effects: none. Models supply payload content, never authoritative scope,
    snapshot, review status or ingestion-derived occurrence/statement clocks.
    """
    text, segments = prepare_text(turns)
    records, spans, errors = [], {}, []
    seen: dict[str, Any] = {}
    for index, extraction in enumerate(extractions):
        try:
            if extraction.extraction_class not in recipe.allowed_record_types:
                raise ValueError("Extraction class is outside the selected recipe")
            turn, start, end = _ground(extraction, text, segments)
            span = _span_object(turn, start, end, context)
            spans[(span.ref.item_id, span.ref.revision_id)] = span
            payload = dict(extraction.attributes)
            if set(payload) == {"payload_json"}:
                payload = json.loads(payload["payload_json"])
                if not isinstance(payload, dict):
                    raise ValueError("Payload JSON must be an object")
            if extraction.extraction_class == "recollection":
                if turn.role in {"assistant", "system", "tool"}:
                    raise ValueError("Generated source turns cannot become a person's recollection")
            if extraction.extraction_class == "assertion":
                payload["asserted_by"] = turn.speaker or (turn.role + ":" + turn.turn_id)
                payload["factual_status"] = "unassessed"
            atom = MentionAtom(
                source_occurrence_id=turn.source_occurrence_id,
                source_version_id=turn.source_version_id,
                provenance_origin_id=turn.turn_id,
                spans=(SourceSpan(turn_id=turn.turn_id, char_start=start, char_end=end),),
                mention_key=extraction.extraction_class,
                record_class="OPEN",
                statement=extraction.extraction_text,
                origin_class="AI_ORIGIN" if turn.role in {"assistant", "system", "tool"} else "HUMAN_SOURCE",
            )
            flat_types = {
                "behavior_observation",
                "behavior_annotation",
                "association_candidate",
                "evidence_relation",
                "pattern_hypothesis",
                "conversation_analysis_packet",
                "event_reconciliation",
                "evidence_assessment",
                "issue_analysis",
                "investigation_gap",
                "change_impact",
            }
            if extraction.extraction_class in flat_types and set(payload) & {"type", *AnalyticalRecord.model_fields}:
                raise ValueError("Model payload cannot supply authoritative envelope fields")
            typed = (
                {"type": extraction.extraction_class, **payload}
                if extraction.extraction_class in flat_types
                else {"type": extraction.extraction_class, "payload": payload}
            )
            data = _envelope(
                context,
                [span.ref],
                atom.atom_id,
                typed,
                turn.statement_time_ref,
                [recipe.ref, recipe.prompt_ref, *recipe.example_refs],
            )
            data["source_role"] = turn.role
            record = parse_intermediate_record(data)
            previous = seen.get(record.item_id)
            if previous is not None and previous.revision_id != record.revision_id:
                raise ValueError("Same source/class occurrence has conflicting candidate payloads; retain for review")
            if previous is None:
                records.append(record)
                seen[record.item_id] = record
        except (KeyError, TypeError, ValueError, ValidationError) as error:
            errors.append(
                {
                    "extraction_index": index,
                    "extraction_class": extraction.extraction_class,
                    "reason": str(error),
                    "candidate": extraction.model_dump(mode="json"),
                }
            )
    return {
        "records": records,
        "source_spans": list(spans.values()),
        "errors": errors,
        "outcome": "partial" if errors else "candidate_output",
        "coverage": "selected_turns",
        "recipe_ref": recipe.ref.model_dump(),
        "model_route": recipe.model_route,
    }
