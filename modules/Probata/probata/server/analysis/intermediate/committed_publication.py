"""Filter reviewed Brain commit readback before any typed Analysis write."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Annotated, Any, Literal

from pydantic import Field, ValidationError

from server.contracts.intermediate_graph import GraphRecord, RevisionRef, StrictModel, Text, parse_graph_record
from server.contracts.intermediate_payloads import AssertionRecord, Record, SourceAccountRecord, parse_record

_COMMITTED_STATUS = frozenset({"committed", "merged", "duplicate"})
_CONTRACT_READERS = {"record": parse_record, "graph": parse_graph_record}


class PublicationRule(StrictModel):
    """Destination and permitted link kinds for one reviewed pack predicate."""

    contract: Literal["record", "graph"]
    record_type: Text
    table: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$")]
    links: tuple[str, ...] = ()


class PublicationMapping(StrictModel):
    version: Text
    predicates: dict[str, PublicationRule]


@dataclass(frozen=True)
class OriginalSpan:
    """Source readback in the candidate's submitted-text coordinate space.

    The source reader supplies the original span reference, exact text, and
    original attribution after resolving the file/version and native locator.
    """

    reference: RevisionRef
    cp_start: int
    cp_end: int
    exact_text: str
    speaker: str
    role: str


@dataclass(frozen=True)
class PublicationKeep:
    candidate_id: str
    decision_id: str
    committed_id: str
    predicate: str
    pack_id: str
    pack_version: str
    mapping_version: str
    contract_version: str
    destination: PublicationRule
    source: OriginalSpan
    record: Record | GraphRecord


@dataclass(frozen=True)
class PublicationHold:
    candidate_id: str
    reason: str


def filter_committed_candidate(
    *,
    document_id: str,
    audit_document_id: str,
    decision_id: str,
    approved_ids: frozenset[str],
    candidate: Mapping[str, Any],
    run: Mapping[str, Any],
    committed: Mapping[str, Any],
    source: OriginalSpan | None,
    record_input: dict[str, Any],
    mapping: PublicationMapping,
) -> PublicationKeep | PublicationHold:
    """Validate one exact selected item, returning a keep or a visible hold.

    The caller fetches the audit by document, the approved decision and its
    candidate IDs, the candidate's versioned indexer run, and the committed
    object by commitRef. This function performs no storage or identity inference.
    """

    candidate_id = candidate.get("id")
    if not isinstance(candidate_id, str) or not candidate_id:
        return PublicationHold("", "Candidate ID is missing")

    review = candidate.get("review")
    if (
        not document_id or audit_document_id != document_id or not decision_id
        or candidate_id not in approved_ids or not isinstance(review, Mapping)
        or review.get("decisionId") != decision_id or review.get("verdict") != "approved"
    ):
        return PublicationHold(candidate_id, "Candidate is outside the exact approved document decision")

    committed_id, status = candidate.get("commitRef"), candidate.get("status")
    if (
        not isinstance(status, str) or status not in _COMMITTED_STATUS or not isinstance(committed_id, str)
        or not committed_id or committed.get("id") != committed_id
    ):
        return PublicationHold(candidate_id, "Reviewed candidate has no matching committed-object readback")

    pack_id, pack_version = run.get("packId"), run.get("packVersion")
    payload = candidate.get("payload")
    if (
        not isinstance(pack_id, str) or not pack_id or not isinstance(pack_version, str)
        or not pack_version or not isinstance(payload, Mapping)
        or not candidate.get("runId") or run.get("runId") != candidate.get("runId")
        or run.get("status") == "failed" or payload.get("packVersion") != pack_version
    ):
        return PublicationHold(candidate_id, "Candidate pack ID and version do not match its indexer run")

    kind = candidate.get("kind")
    predicate_field = {"fact": "predicate", "relation": "kind"}.get(kind) if isinstance(kind, str) else None
    if predicate_field is None:
        return PublicationHold(candidate_id, "Committed entity has no standalone typed output predicate")
    raw_predicate = payload.get(predicate_field)
    if not isinstance(raw_predicate, str) or not raw_predicate:
        return PublicationHold(candidate_id, "Candidate predicate is missing")
    if committed.get(predicate_field) != raw_predicate:
        return PublicationHold(candidate_id, "Candidate and committed predicates differ")
    predicate = raw_predicate if "__" in raw_predicate else f"{pack_id}__{raw_predicate}"
    if not predicate.startswith(f"{pack_id}__") or (rule := mapping.predicates.get(predicate)) is None:
        return PublicationHold(candidate_id, f"Unmapped predicate {predicate}")

    span = candidate.get("span")
    if (
        payload.get("ungrounded") is True or source is None or not isinstance(span, Mapping) or not source.speaker.strip()
        or not source.exact_text or not 0 <= source.cp_start < source.cp_end
        or type(span.get("cpStart")) is not int or type(span.get("cpEnd")) is not int
        or (span["cpStart"], span["cpEnd"]) != (source.cp_start, source.cp_end)
        or len(source.exact_text) != source.cp_end - source.cp_start
    ):
        return PublicationHold(candidate_id, "Exact original source span or speaker is unresolved")

    if record_input.get("type") != rule.record_type:
        return PublicationHold(candidate_id, f"Record type does not satisfy the mapping for {predicate}")
    try:
        record = _CONTRACT_READERS[rule.contract](record_input)
    except ValidationError as error:
        fields = sorted({".".join(str(part) for part in item["loc"]) for item in error.errors()})
        return PublicationHold(candidate_id, "Handoff contract rejected: " + ", ".join(fields))
    if record.review_state != "reviewed":
        return PublicationHold(candidate_id, "Typed record does not carry the reviewed disposition")
    if (
        record.source_role != source.role
        or source.reference not in record.provenance.source_span_refs
    ):
        return PublicationHold(candidate_id, "Typed record does not carry the original role and source span")
    if isinstance(record, AssertionRecord) and record.payload.asserted_by != source.speaker:
        return PublicationHold(candidate_id, "Assertion speaker does not match the verified attribution")
    if isinstance(record, SourceAccountRecord) and record.payload.speaker != source.speaker:
        return PublicationHold(candidate_id, "Account speaker does not match the verified attribution")
    if record.type in {"event_candidate", "recollection"} and source.role in {"assistant", "system", "tool", "unknown"}:
        return PublicationHold(candidate_id, "Generated or unattributed text cannot establish an occurrence or human recollection")

    return PublicationKeep(
        candidate_id, decision_id, committed_id, predicate, pack_id, pack_version,
        mapping.version, record.schema_version, rule, source, record,
    )
