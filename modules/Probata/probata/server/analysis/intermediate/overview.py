"""Read the adopted container's retained context without parsing originals or inferring analysis."""

from __future__ import annotations

from collections import Counter
import json
from typing import Any

from fastapi import HTTPException


def publication_summary(saved: dict) -> dict:
    """Project verified records into bounded card metadata with exact original-message links."""
    records, external = saved["bundle"]["records"], saved["external"]
    objects = {(x["ref"]["item_id"], x["ref"]["revision_id"]): x for x in external}

    def resolve(ref):
        return objects.get((ref["item_id"], ref["revision_id"]), {})

    def source_link(record):
        refs = record["provenance"]["source_span_refs"]
        span = resolve(refs[0]) if refs else {}
        turn = resolve(span.get("payload", {}).get("source", {"item_id": "", "revision_id": ""}))
        payload = turn.get("payload", {})
        locator = json.loads(payload.get("native_locator", "{}"))
        return {
            "selection": {
                "unit_id": saved["snapshot"]["package_refs"][0],
                "occurrence_id": payload.get("source_occurrence_id"),
                "version_id": payload.get("source_version_id"),
                "generation_id": locator.get("generation_id"),
            },
            "ordinal": locator.get("ordinal"),
            "conversation_id": payload.get("conversation_id"),
            "source_role": payload.get("role"),
        }

    titles = {r["item_id"]: r["payload"]["title"] for r in records if r["type"] == "draft_work"}
    works = [
        {
            "item_id": r["item_id"],
            "revision_id": r["revision_id"],
            "title": titles.get(r["payload"]["work"]["item_id"], "Recovered work"),
            "preview": r["payload"]["content"][:500],
            "characters": len(r["payload"]["content"]),
            "content_sha256": r["payload"]["content_sha256"],
            "source": source_link(r),
        }
        for r in records
        if r["type"] == "draft_revision"
    ]
    return {
        "publication_id": saved["publication_id"],
        "digest": saved["digest"],
        "package_refs": saved["snapshot"]["package_refs"],
        "membership_revision": saved["snapshot"]["membership_revision"],
        "generation_ref": saved["snapshot"]["generation_ref"],
        "counts": dict(Counter(r["type"] for r in records)),
        "works": works[:100],
        "works_truncated": len(works) > 100,
        "phase": saved["bundle"]["phase"],
        "coverage": "captured_conversation_window",
    }


class GenerationSummary:
    """Accumulate bounded conversation coordinates and native message clocks from retained rows."""

    def __init__(self, selection: dict[str, str]):
        self.selection = selection
        self.conversations: dict[str, dict[str, Any]] = {}
        self.envelopes: dict[int, dict[str, Any]] = {}
        self.roles: Counter[str] = Counter()
        self.record_count = 0
        self.message_count = 0
        self.first_time: str | None = None
        self.last_time: str | None = None

    def add(self, row: dict) -> None:
        """Consume one source-ordered row; posting times never become claimed event times."""
        self.record_count += 1
        fields = row.get("native", {}).get("fields", {})
        metadata = row.get("locator", {}).get("native_metadata", {})
        native = metadata.get("source_row", {})
        index = metadata.get("conversation_index")
        if type(index) is int and not metadata.get("mapping_key") and isinstance(native, dict) and "title" in native:
            self.envelopes[index] = {"title": native["title"], "first_ordinal": row["ordinal"]}
        envelope = self.envelopes.get(index, {})
        conversation_id = fields.get("conversation_id") or metadata.get("conversation_id")
        if not isinstance(conversation_id, str) or not conversation_id:
            return
        conversation = self.conversations.setdefault(
            conversation_id,
            {
                "conversation_id": conversation_id,
                "title": envelope.get("title"),
                "first_ordinal": envelope.get("first_ordinal", row["ordinal"]),
                "last_ordinal": row["ordinal"],
                "first_message_ordinal": None,
                "message_count": 0,
                "text_count": 0,
                "roles": {},
                "selection": self.selection,
            },
        )
        conversation["last_ordinal"] = row["ordinal"]
        title = fields.get("conversation_title") or fields.get("title")
        if isinstance(title, str) and title.strip():
            conversation["title"] = title
        if row.get("kind") != "duckdb.message" and fields.get("record_kind") != "message":
            return
        self.message_count += 1
        conversation["message_count"] += 1
        if conversation["first_message_ordinal"] is None:
            conversation["first_message_ordinal"] = row["ordinal"]
        if isinstance(row.get("content"), str) and row["content"]:
            conversation["text_count"] += 1
        role = row.get("role") or fields.get("source_role") or "unknown"
        self.roles[role] += 1
        conversation["roles"][role] = conversation["roles"].get(role, 0) + 1
        clock = row.get("occurred_at")
        if isinstance(clock, str):
            self.first_time = min(self.first_time, clock) if self.first_time else clock
            self.last_time = max(self.last_time, clock) if self.last_time else clock

    def payload(self) -> dict[str, Any]:
        """Return exact inventory counts and locators; mapping order is explicitly retained."""
        return {
            "record_count": self.record_count,
            "message_count": self.message_count,
            "structural_count": self.record_count - self.message_count,
            "conversation_count": len(self.conversations),
            "roles": dict(self.roles),
            "conversations": list(self.conversations.values()),
            "native_message_times": {"start": self.first_time, "end": self.last_time, "basis": "message_posting_time"},
            "order_basis": "retained_parser_ordinal; native branches remain in source records",
        }


async def read_package_context(
    *, actor: str, matter_ref: str, container_id: str, package_id: str, generation_pins: dict[str, str] | None = None
) -> dict:
    """Read exact published generations for one currently adopted package through existing reader checks.

    Inputs: host-resolved actor/case, authoritative membership IDs and optional exact generation pins. Output:
    verified generation inventories and exact reader pins, or an explicit missing
    extraction state. Effects: bounded canonical reads only; no original fetch,
    parser, model, chunking, membership mutation or evidence operation.
    """
    from casebible_index.investigation.context_reader import canonical_selection
    from casebible_index.investigation.duckdb_context import RecordsDigest
    from casebible_index.investigation.unit_catalog import read_unit_payload

    try:
        catalog = await read_unit_payload(actor, matter_ref, package_id)
    except HTTPException as error:
        if error.status_code != 404:
            raise
        return {"package_id": package_id, "state": "not_processed", "generations": []}
    generations = []
    for version in catalog.get("versions", {}).values():
        selection = version.get("selection", {})
        if not selection.get("generation_id"):
            continue
        if generation_pins is not None and any(selection.get(key) != value for key, value in generation_pins.items()):
            continue
        async with canonical_selection(
            actor,
            matter_ref,
            package_id,
            selection["occurrence_id"],
            selection["version_id"],
            selection["generation_id"],
        ) as (store, source, matches, _):
            if not matches or any(x.get("metadata_state") != "enriched_from_retained_generation" for x in matches):
                continue
            try:
                if source.metadata.get("container_id") not in (None, container_id):
                    raise ValueError("Retained generation is not bound to this adopted container")
                generation = await store.get_generation(
                    matter_ref, selection["occurrence_id"], selection["version_id"], selection["generation_id"]
                )
                if generation is None:
                    raise ValueError("Published generation is missing; reopen its processing receipt")
                summary, digest, after = GenerationSummary(selection), RecordsDigest(), -1
                while True:
                    page = await store.list_records(
                        matter_ref,
                        selection["occurrence_id"],
                        selection["version_id"],
                        selection["generation_id"],
                        after_ordinal=after,
                        limit=500,
                    )
                    for row in page["items"]:
                        digest.add(row)
                        summary.add(row)
                    if digest.count > 50000 or len(summary.conversations) > 5000:
                        raise ValueError("Container summary exceeds its bounded read; open the exact source reader")
                    after = page["next_after_ordinal"]
                    if after is None:
                        break
                metadata = generation.metadata
                if digest.count != metadata.get("record_count") or digest.hexdigest() != metadata.get("records_sha256"):
                    raise ValueError(
                        "Retained generation count/digest mismatch; records remain available in the source reader"
                    )
            except ValueError as error:
                generations.append(
                    {
                        "selection": selection,
                        "source_kind": source.source_kind,
                        "source_ref": source.source_ref,
                        "provider_version_id": source.provider_version_id,
                        "verified": False,
                        "verification_error": str(error),
                        "record_count": 0,
                        "conversation_count": 0,
                        "conversations": [],
                        "chunking": "no_chunk_receipt",
                        "analysis": "no_analysis_receipt",
                    }
                )
                continue
            generations.append(
                {
                    **summary.payload(),
                    "selection": selection,
                    "source_kind": source.source_kind,
                    "source_ref": source.source_ref,
                    "provider_version_id": source.provider_version_id,
                    "parser_id": generation.parser_id,
                    "parser_version": generation.parser_version,
                    "verified": True,
                    "records_sha256": digest.hexdigest(),
                    "disk_staging": metadata.get("disk_staging"),
                    "extraction_manifest": metadata.get("extraction_manifest"),
                    "chunking": "no_chunk_receipt",
                    "analysis": "no_analysis_receipt",
                }
            )
    return {
        "package_id": package_id,
        "state": "retained" if generations else "not_processed",
        "generations": generations,
    }
