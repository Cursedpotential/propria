"""Maintain actor-scoped logical units independently of original bytes and parser output.

Inputs: existing source identities and metadata. Outputs: paged unit references.
Effects: Temporal Activities update Surreal projections; HTTP routes only read them.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from surrealdb import RecordID
from temporalio import activity

from ..context.api import require_context_service
from ..projections.surrealfs_service import workspace_write_lock
from .synapse import canonical, operation_key
from .synapse_activity import graph_session

SCOPE = "intake-probata-rebuild-20261029"
FIELDS = ("source_kind", "platform", "medium", "device", "account", "category")
router = APIRouter(prefix="/context/unit-catalog", tags=["logical-units"],
                   dependencies=[Depends(require_context_service)])


def identity(parts: list[str]) -> str:
    """Hash an exact projection key; input identities remain unchanged in the payload.

    Inputs: opaque existing refs. Output: storage key. Effects: none; not a new unit ID.
    """
    return hashlib.sha256(canonical(parts).encode()).hexdigest()


def classification(source: dict) -> dict:
    """Read explicit source metadata without inferring categories from filenames.

    Inputs: retained source envelope. Output: values, missing fields and citation basis.
    Effects: none; unknown values stay visible for subsequent workflow enrichment.
    """
    metadata = source.get("metadata") or {}
    result = {field: source.get(field) if field == "source_kind" else metadata.get(field)
              for field in FIELDS}
    result = {key: value if isinstance(value, str) and value.strip() else "unknown"
              for key, value in result.items()}
    required = ["platform"] if result["source_kind"] == "ai_conversation" else (
        ["platform", "medium", "device"] if result["source_kind"] == "human_messaging" else ["category"])
    return {"classification": result, "missing_metadata": [k for k in required if result[k] == "unknown"],
            "classification_basis": {k: {"kind": "explicit_source_metadata", "locator": "metadata." + k}
                                     for k in FIELDS if k != "source_kind" and result[k] != "unknown"}}


async def project(request: dict, *, enrich: bool) -> dict:
    """Project one registered source reference with locked, retry-safe unit membership.

    Inputs: exact LIVE actor/matter/unit/source/generation. Output: revision receipt.
    Effects: hosted reads and mutable projection only; preserves native records and pins.
    """
    operation_key(request)
    if request.get("mode") != "LIVE":
        raise ValueError("LIVE unit projection required")
    async with graph_session(request["subject"]) as (store, _, binding):
        args = [request[k] for k in ("matter_id", "occurrence_id", "version_id")]
        source = await store.get_source(*args)
        if source is None or source.unit_id != request["unit_id"]:
            raise ValueError("Registered source/unit is unavailable")
        payload = source.model_dump(mode="json")
        detail = classification(payload)
        generation = None
        temporal = {"start": None, "end": None, "basis": "unknown", "dated_record_count": 0}
        if enrich:
            generation = await store.get_generation(*args, request["generation_id"])
            if generation is None:
                raise ValueError("Selected generation is unavailable")
            template = generation.metadata.get("template")
            platforms = {"chatgpt_json_array": "ChatGPT", "chatgpt_json_array_legacy": "ChatGPT",
                         "claude_ai_export_json": "Claude"}
            if detail["classification"]["platform"] == "unknown" and template in platforms:
                detail["classification"]["platform"] = platforms[template]
                detail["classification_basis"]["platform"] = {
                    "kind": "recognized_parser_template", "locator": "generation.metadata.template",
                    "value": template, "confidence": 1.0}
                detail["missing_metadata"] = [v for v in detail["missing_metadata"] if v != "platform"]
            after = -1
            while True:
                page = await store.list_records(*args, request["generation_id"], after_ordinal=after, limit=500)
                for record in page["items"]:
                    date = record.get("occurred_at")
                    if date:
                        parsed = datetime.fromisoformat(date.replace("Z", "+00:00"))
                        if parsed.utcoffset() is None:
                            continue
                        temporal["dated_record_count"] += 1
                        normalized = parsed.isoformat()
                        if temporal["start"] is None or parsed < datetime.fromisoformat(temporal["start"]):
                            temporal["start"] = normalized
                        if temporal["end"] is None or parsed > datetime.fromisoformat(temporal["end"]):
                            temporal["end"] = normalized
                after = page["next_after_ordinal"]
                if after is None:
                    break
            if temporal["dated_record_count"]:
                temporal["basis"] = "native_record_occurred_at"
        if temporal["start"] is None:
            detail["missing_metadata"].append("source_dates")
        if not isinstance(payload.get("metadata", {}).get("members"), list):
            detail["missing_metadata"].append("package_membership")
        if not payload.get("provider_version_id"):
            detail["missing_metadata"].append("provider_version_id")
        version = {"source": payload, **detail, "temporal_bounds": temporal,
                   "selection": {k: request[k] for k in ("unit_id", "occurrence_id", "version_id", "generation_id")},
                   "generation": generation.model_dump(mode="json") if generation else None,
                   "metadata_state": "enriched_from_retained_generation" if enrich else "registered_before_extraction"}
        key = identity([SCOPE, binding.actor, request["matter_id"], request["unit_id"]])
        selection_key = identity([request["occurrence_id"], request["version_id"], request["generation_id"]])
        async with workspace_write_lock(Path(os.environ.get("PROPRIA_WORKSPACE_LOCK_DIR", "")), binding):
            await store._query("""DEFINE TABLE IF NOT EXISTS context_unit_catalog SCHEMALESS;
                DEFINE INDEX IF NOT EXISTS context_unit_catalog_scope ON context_unit_catalog
                FIELDS scope, actor, matter_id, unit_id UNIQUE;""")
            old = (await store._query("SELECT * FROM ONLY $id;", {"id": RecordID("context_unit_catalog", key)}))[0]
            row = json.loads(old["payload_json"]) if old else {"unit_id": request["unit_id"], "versions": {}}
            previous = row["versions"].get(selection_key)
            if previous and previous.get("metadata_state") == "enriched_from_retained_generation" and not enrich:
                return {"unit_id": row["unit_id"], "revision": old["revision"], "status": "already_enriched"}
            if previous == version:
                return {"unit_id": row["unit_id"], "revision": old["revision"], "status": "unchanged"}
            row["versions"][selection_key] = version
            values = list(row["versions"].values())
            aggregate = {}
            for field in FIELDS:
                distinct = {v["classification"][field] for v in values}
                aggregate[field] = next(iter(distinct)) if len(distinct) == 1 else "mixed"
            row.update(classification=aggregate, missing_metadata=sorted({f for v in values for f in v["missing_metadata"]}))
            starts = [v["temporal_bounds"]["start"] for v in values if v["temporal_bounds"]["start"]]
            ends = [v["temporal_bounds"]["end"] for v in values if v["temporal_bounds"]["end"]]
            row["date_start"] = min(starts, key=datetime.fromisoformat) if starts else None
            row["date_end"] = max(ends, key=datetime.fromisoformat) if ends else None
            revision = (old["revision"] if old else 0) + 1
            document = {"scope": SCOPE, "actor": binding.actor, "matter_id": request["matter_id"],
                        "unit_id": request["unit_id"], "revision": revision, **aggregate,
                        "facets": {f: sorted({v["classification"][f] for v in values}) for f in FIELDS},
                        "date_start": row["date_start"], "date_end": row["date_end"],
                        "missing_metadata": row["missing_metadata"], "payload_json": canonical(row)}
            await store._query("""BEGIN TRANSACTION;
                LET $old = (SELECT * FROM ONLY $id);
                IF ($old.revision ?? 0) != $expected { THROW 'context_unit_catalog_conflict'; };
                UPSERT $id CONTENT $document;
                COMMIT TRANSACTION;""", {"id": RecordID("context_unit_catalog", key),
                                          "expected": revision - 1, "document": document})
            return {"unit_id": row["unit_id"], "revision": revision, "metadata_state": version["metadata_state"],
                    "missing_metadata": row["missing_metadata"]}


@activity.defn(name="context_register_unit_activity")
async def register_unit(request: dict) -> dict:
    """Register an existing source in logical browsing before extraction.

    Inputs: exact LIVE source refs. Output: revision receipt. Effects: projection write;
    Go invokes this after source registration, without changing original source bytes.
    """
    return await project(request, enrich=False)


@activity.defn(name="context_enrich_unit_metadata_activity")
async def enrich_unit(request: dict) -> dict:
    """Enrich logical metadata from a retained generation after verification.

    Inputs: exact LIVE source/generation refs. Output: metadata receipt. Effects: projection
    write only; this does not assert full extraction or independent verification succeeded.
    """
    return await project(request, enrich=True)


ACTIVITIES = [register_unit, enrich_unit]


@router.get("")
async def list_units(request: Request, limit: Annotated[int, Query(ge=1, le=100)] = 40,
                     after: Annotated[str, Query(max_length=512)] = "",
                     source_kind: Annotated[str, Query(max_length=100)] = "",
                     platform: Annotated[str, Query(max_length=100)] = "",
                     medium: Annotated[str, Query(max_length=100)] = "",
                     device: Annotated[str, Query(max_length=100)] = "",
                     account: Annotated[str, Query(max_length=100)] = "",
                     category: Annotated[str, Query(max_length=100)] = "",
                     date_from: Annotated[str, Query(max_length=32)] = "",
                     date_to: Annotated[str, Query(max_length=32)] = "",
                     unit_id: Annotated[str, Query(max_length=512)] = "") -> dict:
    """Read real logical units with server filters, keyset pagination and whole-filter counts.

    Inputs: authenticated BFF subject/matter and bounded filters. Output: exact unit refs,
    total and next cursor. Effects: hosted reads only; no historical source enrollment.
    """
    subject = request.headers.get("X-Propria-Subject", "")
    matter = request.headers.get("X-Propria-Matter-Id", "")
    if not subject or not matter or len(subject) > 512 or len(matter) > 512:
        raise HTTPException(403, "Authenticated actor and server-approved matter required")
    if request.query_params.get("mode", "LIVE") != "LIVE":
        raise HTTPException(409, "DEV unit catalog isolation is unavailable")
    filters = dict(source_kind=source_kind, platform=platform, medium=medium, device=device,
                   account=account, category=category, unit_id=unit_id)
    async with graph_session(subject) as (store, _, binding):
        where = "scope = $scope AND actor = $actor AND matter_id = $matter"
        variables = {"scope": SCOPE, "actor": binding.actor, "matter": matter,
                     "after": after, "limit": limit + 1}
        for field, value in filters.items():
            if value:
                where += f" AND {field} = ${field}" if field == "unit_id" or value == "mixed" else f" AND ${field} IN facets.{field}"
                variables[field] = value
        for name, value, field, operator in (("date_from", date_from, "date_end", ">="),
                                              ("date_to", date_to, "date_start", "<=")):
            if value:
                try:
                    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                    if parsed.utcoffset() is None:
                        raise ValueError("Timezone required")
                except ValueError:
                    raise HTTPException(422, "Source date filters require ISO timestamps with timezone") from None
                where += f" AND {field} != NONE AND <datetime>{field} {operator} <datetime>${name}"
                variables[name] = parsed.isoformat()
        results = await store._query(f"""BEGIN TRANSACTION;
            SELECT count() AS total FROM context_unit_catalog WHERE {where} GROUP ALL;
            SELECT unit_id, revision, payload_json FROM context_unit_catalog
            WHERE {where} AND unit_id > $after ORDER BY unit_id LIMIT $limit;
            COMMIT TRANSACTION;""", variables)
        # Transaction control statements return NONE; select statements return lists.
        pages = [r for r in results if isinstance(r, list)]
        totals, rows = pages[0], pages[1]
        return {"scope": SCOPE, "total": totals[0]["total"] if totals else 0,
                "items": [{**json.loads(r["payload_json"]), "revision": r["revision"]} for r in rows[:limit]],
                "next_after": rows[limit - 1]["unit_id"] if len(rows) > limit else None}
