"""Build native Brain candidates without serializing analytical payloads as quotes."""

from __future__ import annotations

from typing import Any

from server.analysis.intermediate.extraction import fingerprint
from server.analysis.intermediate.validation import _span_text, ref_key, validate_bundle
from server.contracts.intermediate import ExternalObject, IntermediateBundle

PACK_ID = "intermediate_context"
PACK_VERSION = "0.1.0"
QUOTED_TYPES = {
    "source_account",
    "assertion",
    "recollection",
    "event_candidate",
    "issue",
    "interest",
    "lead",
    "question",
    "interpretation",
    "theory",
    "condition",
    "assessment",
    "strategy",
    "decision",
    "task",
    "draft_revision",
    "review",
    "report",
    "correction",
}


def pack_manifest() -> dict[str, Any]:
    """Generate the external pack vocabulary for source passages, never model-generated facts.

    Input: platform record vocabulary. Output: an installable native manifest.
    Effects: none. Full typed records and review remain in the platform; Brain
    stores attributed passage candidates with native external-record identities.
    """
    return {
        "id": PACK_ID,
        "version": PACK_VERSION,
        "description": "Source passages linked to Propria's versioned context records; AI material remains context.",
        "indexer": {"mode": "external"},
        "extractionProfile": {
            "guidance": "Consume validated external candidates only. Objects are literal source passages classified by record kind. The classification and all analytical payloads remain candidates in the linked platform revision. Preserve source role, uncertainty and native source identity. A Brain commit is memory resolution, not factual approval, evidence promotion or permission to act."
        },
        "predicates": [
            {
                "localId": kind,
                "displayLabel": "source passage: " + kind,
                "description": "Literal source passage linked to a candidate "
                + kind
                + " revision. Preserve attribution; this is not proof its contents occurred.",
                "datatype": "string",
                "semantics": "append_only",
                "decayHalfLifeDays": None,
                "piiClass": "sensitive",
                "status": "active",
            }
            for kind in sorted(QUOTED_TYPES)
        ],
    }


def build_candidate_batch(
    bundle: IntermediateBundle, external: list[ExternalObject], *, document_text: str
) -> dict[str, Any]:
    """Adapt compatible exact passages to one bounded native external-candidate batch.

    Inputs: validated saved records/inputs and the exact prepared Brain document
    text. Output: native DTO plus a separate source/record bridge and explicit
    deferred records. Effects: none; no extraction, embedding, document creation,
    merge, commit or network call. Native submission requires the existing
    source-document, installed external pack and scoped indexer run boundary.
    """
    report = validate_bundle(bundle, external)
    if not report.valid:
        raise ValueError("Brain handoff requires valid exact source references")
    if bundle.phase != "context":
        raise ValueError("This pack adapts context; analysis uses its separate authorized recipe")
    ext = {ref_key(x.ref): x for x in external}
    entities: list[dict[str, Any]] = []
    facts: list[dict[str, Any]] = []
    bridge: list[dict[str, Any]] = []
    deferred: list[dict[str, Any]] = []
    for record in bundle.records:
        ref = {"item_id": record.item_id, "revision_id": record.revision_id}
        quotes = [
            (span_ref, _span_text(ext[ref_key(span_ref)], ext)) for span_ref in record.provenance.source_span_refs
        ]
        reason = None
        if record.type not in QUOTED_TYPES:
            reason = "Typed aggregate/link/work identity remains in the platform; it has no native passage predicate"
        elif not quotes or any(not quote.strip() for _, quote in quotes):
            reason = "No exact source passage"
        elif any(len(quote.encode("utf-16-le")) // 2 > 2000 for _, quote in quotes):
            reason = (
                "Full source passage exceeds native 2000 UTF-16-unit object cap; full content stays in the platform"
            )
        elif any(quote not in document_text for _, quote in quotes):
            reason = "Exact passage is absent from the prepared Brain document"
        elif len(entities) + 1 > 200 or len(facts) + len(quotes) > 200:
            reason = "Native batch cap reached; select another bounded record window"
        if reason:
            deferred.append({"record_ref": ref, "reason": reason})
            continue
        entity_index = len(entities)
        # A passage entity is not a person. Its literal name is independently
        # checked by Brain grounding; external identity includes the revision.
        entities.append(
            {
                "name": quotes[0][1].lstrip()[:128],
                "type": "source_passage",
                "externalId": "intermediate:" + fingerprint(ref),
            }
        )
        for span_ref, quote in quotes:
            fact_index = len(facts)
            facts.append({"entityIndex": entity_index, "predicate": PACK_ID + "__" + record.type, "object": quote})
            bridge.append(
                {
                    "fact_index": fact_index,
                    "record_ref": ref,
                    "source_span_ref": span_ref.model_dump(),
                    "source_role": record.source_role,
                    "snapshot_ref": record.temporal.knowledge_snapshot_ref.model_dump(),
                }
            )
    native = {"indexerId": PACK_ID, "packVersion": PACK_VERSION, "entities": entities, "facts": facts, "relations": []}
    return {
        "native_body": native,
        "record_bridge": bridge,
        "deferred": deferred,
        "factual_status": "not_assessed",
        "evidence_promoted": False,
    }
