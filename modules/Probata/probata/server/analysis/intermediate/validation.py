"""Validate independently stored candidates against exact resolved inputs.

This atomic operation performs no I/O or source promotion. The caller resolves
inputs through existing authorized readers; a client declaration is not a store
readback. Each finding preserves the failed record rather than hiding a miss.
"""

from __future__ import annotations

from hashlib import sha256
from typing import Any, Iterator

from pydantic import ValidationError

from server.contracts.intermediate import (
    BundleValidation,
    CapturedInputSnapshot,
    ExternalObject,
    IntermediateBundle,
    RevisionRef,
    ValidationFinding,
)
from server.work_product.atoms import SourceSpan

Key = tuple[str, str]


def ref_key(value: RevisionRef | dict[str, str]) -> Key:
    """Return a revision's opaque identity without normalizing or inventing it."""
    if isinstance(value, RevisionRef):
        return value.item_id, value.revision_id
    return value["item_id"], value["revision_id"]


def references(value: Any) -> Iterator[RevisionRef]:
    """Yield exact nested revision references, including typed payload dependencies."""
    if isinstance(value, dict):
        if set(value) == {"item_id", "revision_id"}:
            yield RevisionRef.model_validate(value)
        else:
            for nested in value.values():
                yield from references(nested)
    elif isinstance(value, list):
        for nested in value:
            yield from references(nested)


def canonical_ref(item_id: str, revision_id: str) -> RevisionRef:
    """Construct an explicit revision reference; never use a latest-version alias."""
    return RevisionRef(item_id=item_id, revision_id=revision_id)


def _span_text(obj: ExternalObject, index: dict[Key, ExternalObject]) -> str:
    payload = obj.payload
    source_ref = RevisionRef.model_validate(payload["source"])
    source = index.get(ref_key(source_ref))
    if source is None or source.kind not in {"source", "source_turn", "source_version"}:
        raise ValueError("Source span must resolve to the exact source text revision")
    text = source.payload.get("text")
    exact = payload.get("exact_text")
    if not isinstance(text, str) or not isinstance(exact, str) or not exact:
        raise ValueError("Source span and original text must both be retained")
    start, end = payload.get("start"), payload.get("end")
    if type(start) is not int or type(end) is not int:
        raise ValueError("Source offsets must be integers in Unicode code points")
    span = SourceSpan(
        turn_id=source_ref.item_id,
        char_start=start,
        char_end=end,
        coordinate_unit=payload.get("coordinate_unit", "unicode_code_point"),
        normalization=payload.get("normalization", "none"),
    )
    if span.char_end > len(text) or text[span.char_start : span.char_end] != exact:
        raise ValueError("Exact span does not reproduce the original unnormalized source text")
    return exact


_EXPECTED: dict[str, dict[str, set[str]]] = {
    "behavior_observation": {
        "account_statement_refs": {"attributed_statement", "assertion", "recollection", "source_account"},
        "event_candidate_refs": {"event_candidate", "event_account"},
    },
    "behavior_annotation": {
        "observation_refs": {"behavior_observation"},
        "definition_ref": {"behavior_definition"},
    },
    "pattern_hypothesis": {
        "definition_ref": {"pattern_definition", "behavior_definition"},
        "evidence_relation_refs": {"evidence_relation"},
        "coverage_receipt_ref": {"coverage_receipt"},
    },
    "evidence_assessment": {"evidence_relation_refs": {"evidence_relation"}},
    "event_reconciliation": {
        "candidate_ref": {"event_candidate", "event_account"},
        "compared_event_refs": {"event_candidate", "event_account"},
        "selected_event_refs": {"event_candidate", "event_account"},
    },
    "issue_analysis": {
        "issue_ref": {"issue"},
        "assessment_refs": {"evidence_assessment", "assessment"},
        "gap_refs": {"investigation_gap", "lead", "question"},
    },
    "conversation_analysis_packet": {"conversation_ref": {"conversation"}},
}


def validate_bundle(
    bundle: IntermediateBundle,
    external: list[ExternalObject],
    snapshot: CapturedInputSnapshot | None = None,
) -> BundleValidation:
    """Check structure, exact references, source spans and optional captured scope.

    Inputs: parsed candidates and caller-resolved exact inputs, optionally a
    server-built snapshot. Output: complete bounded validation findings. Effects:
    none. This checks extraction fidelity, never factual truth or evidence status.
    """
    findings: list[ValidationFinding] = []
    local = {(r.item_id, r.revision_id): r for r in bundle.records}
    ext: dict[Key, ExternalObject] = {}
    checked = 0

    def fail(code: str, message: str, record: Any = None) -> None:
        findings.append(
            ValidationFinding(
                code=code,
                message=message,
                record_ref=canonical_ref(record.item_id, record.revision_id) if record is not None else None,
            )
        )

    for obj in external:
        key = ref_key(obj.ref)
        if key in ext or key in local:
            fail("duplicate_input_revision", f"Revision has competing input representations: {key}")
        ext[key] = obj
    declared = [ref_key(r) for r in bundle.external_refs]
    if len(set(declared)) != len(declared):
        fail("duplicate_external_reference", "External references must name unique revisions")
    if set(declared) != set(ext):
        fail("unresolved_external_set", "Declared external references must match the resolved input set exactly")
    all_keys = set(local) | set(ext)
    kinds = {key: value.type for key, value in local.items()} | {key: value.kind for key, value in ext.items()}
    for obj in external:
        try:
            for ref in references(obj.payload):
                if ref_key(ref) not in all_keys:
                    fail("dangling_input_reference", f"Resolved input references a missing revision: {ref_key(ref)}")
            if obj.kind == "source_span":
                _span_text(obj, ext)
                checked += 1
        except (KeyError, TypeError, ValueError, ValidationError) as error:
            fail("invalid_source_span", str(error))

    allowed_inputs = set()
    if snapshot is not None:
        allowed_inputs = {ref_key(r) for r in snapshot.available_revision_refs} | {ref_key(snapshot.ref)}
        if len(allowed_inputs - {ref_key(snapshot.ref)}) != len(snapshot.available_revision_refs):
            fail("duplicate_snapshot_input", "Captured input manifest must name unique available revisions")
        for obj in external:
            if obj.matter_ref != snapshot.matter_ref or obj.container_ref != snapshot.container_ref:
                fail("input_scope_mismatch", "Resolved input belongs to another or unspecified matter/container")
            if ref_key(obj.ref) not in allowed_inputs:
                fail("input_outside_snapshot", "An external input was not available in the captured input set")

    for record in bundle.records:
        data = record.model_dump(mode="json")
        if any(not v.strip() for v in (record.item_id, record.revision_id, record.matter_ref)):
            fail("blank_identity", "Record identities cannot consist only of whitespace", record)
        for ref in references(data):
            if ref_key(ref) not in all_keys:
                fail("dangling_reference", f"Missing exact revision: {ref_key(ref)}", record)
        if kinds.get(ref_key(record.temporal.knowledge_snapshot_ref)) != "knowledge_snapshot":
            fail("invalid_snapshot_reference", "Knowledge snapshot reference must resolve to a snapshot", record)
        for ref in record.provenance.source_span_refs:
            if kinds.get(ref_key(ref)) != "source_span":
                fail("invalid_source_reference", "Source provenance must reference an exact source span", record)
        if snapshot is not None:
            if (record.matter_ref, record.container_ref) != (snapshot.matter_ref, snapshot.container_ref):
                fail("record_scope_mismatch", "Record escaped its captured matter/container scope", record)
            if record.temporal.knowledge_snapshot_ref != snapshot.ref:
                fail("snapshot_mismatch", "Record names another captured input snapshot", record)
        fields = _EXPECTED.get(record.type, {})
        for field, expected in fields.items():
            values = data.get(field, [])
            if isinstance(values, dict):
                values = [values]
            for ref in values:
                if kinds.get(ref_key(ref)) not in expected:
                    fail("wrong_reference_type", f"{field} requires {sorted(expected)}", record)
        if record.type == "conversation_analysis_packet":
            omitted = record.coverage.omitted_source_refs or record.coverage.failed_source_refs
            if omitted and record.outcome not in {"partial", "failed"}:
                fail("incomplete_coverage", "Omitted or failed inputs require a partial/failed packet", record)
            for ref in record.extracted_record_refs + record.proposed_link_refs:
                if ref_key(ref) not in local:
                    fail("packet_output_missing", "Packet outputs must be independently present in this bundle", record)
            if record.processing.input_snapshot_ref != record.temporal.knowledge_snapshot_ref:
                fail("processing_snapshot_mismatch", "Processing and analytical input snapshots differ", record)
        payload = data.get("payload", {})
        interval = payload.get("event_time")
        if interval and interval["precision"] == "unknown" and (interval["start"] or interval["end"]):
            fail("false_temporal_precision", "Unknown source time must not contain fabricated bounds", record)
        if record.type == "draft_revision":
            content = payload["content"]
            if sha256(content.encode("utf-8")).hexdigest() != payload["content_sha256"]:
                fail("draft_content_changed", "Draft hash differs from the exact retained text", record)
            if record.provenance.origin == "document_extraction" and record.provenance.source_span_refs:
                try:
                    quoted = "".join(_span_text(ext[ref_key(r)], ext) for r in record.provenance.source_span_refs)
                    if content != quoted:
                        fail("draft_not_verbatim", "Recovered work must retain the exact source text", record)
                except (KeyError, ValueError, ValidationError):
                    pass  # The span/ref failure is reported above.
    return BundleValidation(
        valid=not findings, record_count=len(local), checked_source_spans=checked, findings=findings
    )
