"""Maintain actor-scoped logical units independently of original bytes and parser output.

Inputs: existing source identities and metadata. Outputs: paged unit references.
Effects: Temporal Activities update Surreal projections; HTTP routes only read them.
"""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from contextlib import suppress
from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from surrealdb import RecordID
from temporalio import activity

from ..context.models import SourceVersion
from ..context.store import source_key
from ..identity import Identity, caller_with_matter, owner_caller
from .synapse import MAX_PAYLOAD_BYTES, canonical, operation_key
from .synapse_activity import graph_session
from .unit_models import RegisterUnitCommand

SCOPE = "intake-probata-rebuild-20261029"
FIELDS = ("source_kind", "platform", "medium", "device", "account", "category")
router = APIRouter(prefix="/context/unit-catalog", tags=["logical-units"])
Caller = Annotated[Identity, Depends(caller_with_matter)]
# Routes that create a unit or commit output without a review: Matt's own session only
# (task gates, 2026-11-16).
Owner = Annotated[Identity, Depends(owner_caller)]


async def schema(store) -> None:
    """Define the unit-catalog tables and indexes (additive, idempotent).

    Inputs: connected repository. Output: none. Effects: DDL only. It runs once per database per
    process, from synapse_activity.graph_session at app and worker startup, never per request.
    The indexes carry scope, matter and unit only: the sign-in subject is not part of any key.
    """
    await store._query("""REMOVE INDEX IF EXISTS context_unit_catalog_scope ON context_unit_catalog;
        REMOVE INDEX IF EXISTS context_unit_source_pin ON context_unit_source_lookup;
        REMOVE INDEX IF EXISTS context_unit_source_membership ON context_unit_source_lookup;""")
    await store._query("""DEFINE TABLE IF NOT EXISTS context_unit_catalog SCHEMALESS;
        DEFINE INDEX IF NOT EXISTS context_unit_catalog_by_matter ON context_unit_catalog
        FIELDS scope, matter_id, unit_id UNIQUE;
        DEFINE TABLE IF NOT EXISTS context_unit_source_lookup SCHEMALESS;
        DEFINE INDEX IF NOT EXISTS context_unit_source_by_pin ON context_unit_source_lookup
        FIELDS scope, matter_id, source_ref, provider_version_id, active;
        DEFINE INDEX IF NOT EXISTS context_unit_source_by_unit ON context_unit_source_lookup
        FIELDS scope, matter_id, unit_id;""")


def go_assigned_unit_id(subject: str, matter: str, request_key: str) -> str:
    """Reproduce the unit ID Go IntakeUnitWorkflow assigns to a declaration without one.

    Inputs: trusted actor, matter and request key. Output: UUIDv5 string. Effects: none.
    Go hashes the JSON tuple [scope, subject, matter, request_key] under the OID namespace;
    its encoder escapes <, >, & and U+2028/2029, which is mirrored here.
    """
    seed = json.dumps([SCOPE, subject, matter, request_key],
                      separators=(",", ":"), ensure_ascii=False)
    for raw, escaped in (("<", "\\u003c"), (">", "\\u003e"), ("&", "\\u0026"),
                         ("\u2028", "\\u2028"), ("\u2029", "\\u2029")):
        seed = seed.replace(raw, escaped)
    return str(uuid.uuid5(uuid.NAMESPACE_OID, seed))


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
    """Project one registered source reference with CAS-protected, retry-safe unit membership.

    Inputs: exact subject/matter/unit/source/generation. Output: revision receipt.
    Effects: hosted reads and mutable projection only; preserves native records and pins. The
    row is rewritten whole, so top-level fields the projection does not compute (a package's
    ``container_id``) are carried over from the previous row instead of being dropped. Choose it
    through the register or enrich Activity; it never links a unit to a container itself.
    """
    if enrich:
        operation_key(request)
    else:
        for field in ("subject", "matter_id", "unit_id", "occurrence_id", "version_id"):
            if not isinstance(request.get(field), str) or not request[field].strip() or len(request[field]) > 512:
                raise ValueError("Exact actor and source references are required")
    async with graph_session(request["subject"]) as (store, _, _):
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
                   "selection": {k: request.get(k) for k in ("unit_id", "occurrence_id", "version_id", "generation_id")},
                   "generation": generation.model_dump(mode="json") if generation else None,
                   "metadata_state": "enriched_from_retained_generation" if enrich else "registered_before_extraction"}
        if enrich and request.get("commit_decision_id"):
            # task gates, 2026-11-16: the catalog entry names the commit that made it current
            version["committed_by_decision"] = request["commit_decision_id"]
        key = identity([SCOPE, request["matter_id"], request["unit_id"]])
        selection_key = identity([request["occurrence_id"], request["version_id"], request.get("generation_id") or ""])
        old = (await store._query("SELECT * FROM ONLY $id;", {"id": RecordID("context_unit_catalog", key)}))[0]
        row = json.loads(old["payload_json"]) if old else {"unit_id": request["unit_id"], "versions": {}}
        if row.get("declaration"):
            version["missing_metadata"] = [v for v in version["missing_metadata"] if v != "package_membership"]
            version["classification"]["category"] = row["declaration"]["category"]
            version["classification_basis"]["category"] = {"kind": "explicit_unit_declaration", "locator": "declaration.category"}
            version["missing_metadata"] = [v for v in version["missing_metadata"] if v != "category"]
        if enrich:
            pending = identity([request["occurrence_id"], request["version_id"], ""])
            row["versions"].pop(pending, None)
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
        document = {"scope": SCOPE, "matter_id": request["matter_id"],
                    "unit_id": request["unit_id"], "revision": revision, **aggregate,
                    "facets": {f: sorted({v["classification"][f] for v in values}) for f in FIELDS},
                    "date_start": row["date_start"], "date_end": row["date_end"],
                    "missing_metadata": row["missing_metadata"], "payload_json": canonical(row)}
        # UPSERT ... CONTENT replaces the whole row. Keep every top-level field this projection
        # does not own (a package's `container_id` from STEP 1 above all): `packages_of`, the
        # container's package count and the package-name check all select on it.
        document = {**{k: v for k, v in (old or {}).items() if k != "id"}, **document}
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

    Inputs: exact source refs. Output: revision receipt. Effects: projection write;
    Go invokes this after source registration, without changing original source bytes.
    """
    return await project(request, enrich=False)


async def require_owner_commit(request: dict) -> str:
    """Confirm the publish is authorised by Matt's own stored commit for this run and file.

    Owner, 2026-11-16 11:13: "final commit to stores stops at me." Inputs: the publish request with
    ``commit_decision_id``, ``workflow_id`` and ``file_key`` (the Go PublishRequest). Output: the
    decision ID. Effects: one GET {PROPRIA_PLACEMENT_PLATFORM_URL}/v1/reviews/decisions/{id} (the
    review journal's read-only lookup). Refuses, non-retryable: no decision ID; a decision that is
    not a commit, not Matt's (a test-client or agent decision never publishes), for another run or
    file, or whose payload is not ``commit: true``. A 5xx or unreachable API is retryable. This is
    the write-side guard: a workflow or child started outside the reviewed path cannot make a
    generation current. Byline: Claude Code · Opus 5.5 · 2026-11-16 (task gates).

    An AI chat has no commit pause: Matt's own stored P2 decision (pause ``chunks``) with
    ``approve: true`` and no reject is its commit, under the same owner, run and file checks
    (task aichat-p2, Claude Code · Opus 5.5 · 2026-11-23, parent ruling (B)).
    """
    import httpx
    from temporalio.exceptions import ApplicationError

    def refuse(message: str) -> ApplicationError:
        return ApplicationError(message, type="PublishNotCommitted", non_retryable=True)

    decision = str(request.get("commit_decision_id") or "").strip()
    if not decision:
        raise refuse(
            "Publishing a generation needs Matt's commit decision (commit_decision_id); "
            "start PackageProcessWorkflow and commit the file at its commit pause"
        )
    base = os.environ.get("PROPRIA_PLACEMENT_PLATFORM_URL", "").strip().rstrip("/")
    if not base.startswith(("http://", "https://")):
        raise refuse(
            "Set PROPRIA_PLACEMENT_PLATFORM_URL so the publish can check Matt's commit decision"
        )
    timeout = httpx.Timeout(15, connect=5)
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
            response = await client.get(f"{base}/v1/reviews/decisions/{decision}")
    except httpx.HTTPError as exc:
        raise ApplicationError(
            f"Review decision lookup failed: {exc}", type="PublishLookupUnavailable"
        ) from None
    if response.status_code == 404:
        raise refuse(f"Commit decision {decision} is not stored")
    if response.status_code != 200:
        raise ApplicationError(
            f"Review decision lookup answered HTTP {response.status_code}",
            type="PublishLookupUnavailable",
            non_retryable=400 <= response.status_code < 500,
        )
    stored = response.json()
    payload = stored.get("payload") or {}
    # An AI chat's commit is Matt's own P2 approve (parent ruling (B), 2026-11-23, on Matt 17:19: the chunk check is
    # the one stop before the Brain; 2026-11-16 11:13 still holds because the approve is his own action). Only AI
    # chats are chunked, so only they have a P2 decision; every other file still needs its commit-pause decision.
    commit = stored.get("pause") == "commit" and payload.get("commit") is True
    p2_approve = stored.get("pause") == "chunks" and payload.get("approve") is True and not payload.get("reject")
    if not (commit or p2_approve):
        raise refuse(f"Decision {decision} is not a commit or an AI chat's P2 approve")
    if stored.get("actor_kind") != "owner":
        raise refuse(f"Decision {decision} was not made by Matt; only his commit publishes")
    same_run = stored.get("workflow_id") == request.get("workflow_id")
    if not same_run or stored.get("file_key") != request.get("file_key"):
        raise refuse(f"Decision {decision} commits another run or file")
    return decision


@activity.defn(name="context_enrich_unit_metadata_activity")
async def enrich_unit(request: dict) -> dict:
    """Enrich logical metadata from a retained generation after verification.

    Inputs: exact source/generation refs plus ``commit_decision_id``, ``workflow_id`` and
    ``file_key``. Output: metadata receipt. Effects: projection write only; this does not assert
    full extraction or independent verification succeeded. This write is what makes a generation
    current (the reader, read_package_context, created works and search all read the catalog
    entry), so it runs only on Matt's stored commit (``require_owner_commit``, task gates,
    2026-11-16); the catalog entry records the decision as ``committed_by_decision``.
    """
    request = {**request, "commit_decision_id": await require_owner_commit(request)}
    return await project(request, enrich=True)


@activity.defn(name="intake_register_unit_activity")
async def register_declaration(request: dict) -> dict:
    """Persist one Go-assigned complete declaration and register its received references.

    Inputs: trusted subject/matter, request key, CAS and explicit declaration. Output:
    canonical snapshot receipt. Effects: CAS metadata writes plus immutable source
    registration; no parsing, raw bytes, evidence gate or generation completion.
    """
    command = RegisterUnitCommand.model_validate({k: request[k] for k in
        ("request_key", "expected_revision", "declaration")})
    if not command.declaration.unit_id:
        raise ValueError("Go-assigned unit identity required")
    subject, matter = request.get("subject", ""), request.get("matter_id", "")
    if not subject or not matter or len(subject) > 512 or len(matter) > 512:
        raise ValueError("Trusted subject and matter required")
    declaration = command.declaration.model_dump(mode="json")
    unit_id = declaration["unit_id"]
    for member in declaration["members"]:
        received = member["source"]
        if received is not None:
            if received.get("matter_id") not in {None, matter} or received.get("unit_id") not in {None, unit_id}:
                raise ValueError("Received source is bound to a different unit or matter")
            received.update(matter_id=matter, unit_id=unit_id)
    fingerprint = identity([canonical(declaration), str(command.expected_revision)])
    async with graph_session(subject) as (store, _, _):
        key = identity([SCOPE, matter, unit_id])
        record = RecordID("context_unit_catalog", key)
        old = (await store._query("SELECT * FROM ONLY $id;", {"id": record}))[0]
        row = json.loads(old["payload_json"]) if old else {"unit_id": unit_id, "versions": {}}
        receipt = row.get("commands", {}).get(command.request_key)
        if receipt:
            if receipt["fingerprint"] != fingerprint:
                raise ValueError("Request key already identifies a different unit declaration")
            return {"unit_id": unit_id, "revision": receipt["revision"], "status": "unchanged",
                    "declaration": receipt["declaration"], "received_sources": receipt["received_sources"],
                    "missing_required_members": receipt["missing_required_members"]}
        previous = row.get("declaration")
        prior_revision = previous["revision"] if previous else 0
        if prior_revision != command.expected_revision:
            raise ValueError("Canonical unit revision conflict")
        if prior_revision == 2**64 - 1:
            raise ValueError("Canonical unit revision cannot exceed uint64")
        if previous and previous["source_root"] != declaration["source_root"]:
            raise ValueError("Existing unit identity cannot be rebound to a different original root")
        if previous:
            changed_members = canonical(previous["members"]) != canonical(declaration["members"])
            if declaration["member_revision"] < previous["member_revision"] or (
                changed_members and declaration["member_revision"] <= previous["member_revision"]):
                raise ValueError("Changed membership requires an advanced member revision")
        sources = []
        for member in declaration["members"]:
            received = member["source"]
            if received is None:
                continue
            if received.get("matter_id") not in {None, matter} or received.get("unit_id") not in {None, unit_id}:
                raise ValueError("Received source is bound to a different unit or matter")
            received.update(matter_id=matter, unit_id=unit_id)
            source = SourceVersion.model_validate(received)
            await store.register_source(source)
            sources.append({"matter_id": matter, "unit_id": unit_id, "occurrence_id": source.occurrence_id,
                            "version_id": source.version_id, "source_ref": source.source_ref,
                            "provider_version_id": source.provider_version_id,
                            "source_key": source_key(matter, source.occurrence_id, source.version_id)})
        declaration["revision"] = prior_revision + 1
        row["declaration"] = declaration
        row["missing_required_members"] = [m["member_id"] for m in declaration["members"] if m["required"] and m["source"] is None]
        row.setdefault("commands", {})[command.request_key] = {"fingerprint": fingerprint,
            "revision": declaration["revision"], "received_sources": sources,
            "declaration": declaration, "missing_required_members": row["missing_required_members"]}
        row.setdefault("classification", {f: "unknown" for f in FIELDS})
        row["classification"]["category"] = declaration["category"]
        row.setdefault("missing_metadata", [])
        document = {**(old or {}), "scope": SCOPE, "matter_id": matter,
                    "unit_id": unit_id, "revision": (old["revision"] if old else 0) + 1,
                    **row["classification"], "payload_json": canonical(row)}
        document.pop("id", None)
        document["facets"] = {f: sorted({row["classification"].get(f, "unknown")} |
            {v["classification"][f] for v in row["versions"].values()}) for f in FIELDS}
        document["missing_metadata"] = row["missing_metadata"]
        variables = {"id": record, "document": document, "expected": document["revision"] - 1,
                     "matter": matter, "scope": SCOPE, "unit": unit_id}
        sql = """BEGIN TRANSACTION; LET $old = (SELECT * FROM ONLY $id);
            IF ($old.revision ?? 0) != $expected { THROW 'context_unit_catalog_conflict'; };
            UPSERT $id CONTENT $document;
            UPDATE context_unit_source_lookup SET active = false
            WHERE scope = $scope AND matter_id = $matter AND unit_id = $unit;
        """
        for index, source in enumerate(sources):
            lookup = {**source, "scope": SCOPE, "active": True,
                      "catalog_key": key, "declaration_revision": declaration["revision"]}
            lookup_key = identity([key, source["occurrence_id"], source["version_id"]])
            variables[f"lookup_id_{index}"] = RecordID("context_unit_source_lookup", lookup_key)
            variables[f"lookup_{index}"] = lookup
            sql += f" UPSERT $lookup_id_{index} CONTENT $lookup_{index};"
        await store._query(sql + " COMMIT TRANSACTION;", variables)
        return {"unit_id": unit_id, "revision": declaration["revision"], "status": "registered",
                "declaration": declaration, "received_sources": sources,
                "missing_required_members": row["missing_required_members"]}


ACTIVITIES = [register_unit, enrich_unit, register_declaration]


@router.post("/commands/register", status_code=202)
async def start_registration(request: Request, who: Owner) -> dict:
    """Start the Go-owned whole-unit workflow with bounded metadata and no HTTP writes.

    Inputs: caller identity, approved matter and explicit declaration.
    Output: workflow ID plus unit_id (declared, or the Go-assigned ID when expected_revision
    is 0). Effects: Temporal dispatch only; registration never
    starts extraction, guesses folders, duplicates bytes or requires evidence admission.

    Matt's own session only (task gates, 2026-11-16): a unit declares its members, which is
    package membership outside Container Studio, and membership stops at Matt (owner 11:13).
    """
    from pydantic import ValidationError
    from temporalio.client import Client
    from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy
    from temporalio.exceptions import WorkflowAlreadyStartedError

    subject, matter = who
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > MAX_PAYLOAD_BYTES:
            raise HTTPException(413, "Unit registration exceeds the 1.5 MiB Temporal payload limit")
    try:
        command = RegisterUnitCommand.model_validate_json(raw)
    except ValidationError as exc:
        raise HTTPException(422, "Invalid unit declaration: " + str(exc)) from None
    for member in command.declaration.members:
        if member.source and (member.source.matter_id not in {None, matter} or
            member.source.unit_id not in {None, command.declaration.unit_id}):
            raise HTTPException(409, "Member source differs from approved matter or selected unit")
    address = os.environ.get("TEMPORAL_ADDRESS", "")
    queue = os.environ.get("PROPRIA_WORKSPACE_WORKFLOW_QUEUE", "")
    if not address or not queue:
        raise HTTPException(503, "Existing Go Intake workflow is not configured")
    payload = command.model_dump(mode="json") | {"mode": "LIVE", "subject": subject, "matter_id": matter,
        "activity_task_queue": os.environ.get("TEMPORAL_TASK_QUEUE", "superindex")}
    if len(canonical(payload).encode()) > MAX_PAYLOAD_BYTES:
        raise HTTPException(413, "Complete Intake workflow command exceeds the 1.5 MiB Temporal payload limit")
    fingerprint = identity([canonical(command.model_dump(mode="json"))])
    workflow_id = "intake-unit-" + identity([SCOPE, subject, matter, command.request_key, fingerprint])
    client = await Client.connect(address, namespace=os.environ.get("TEMPORAL_NAMESPACE", "default"))
    with suppress(WorkflowAlreadyStartedError):
        await client.start_workflow("IntakeUnitWorkflow", payload, id=workflow_id, task_queue=queue,
            execution_timeout=timedelta(minutes=10), id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY, rpc_timeout=timedelta(seconds=5))
    unit_id = command.declaration.unit_id
    if not unit_id and command.expected_revision == 0:
        unit_id = go_assigned_unit_id(subject, matter, command.request_key)
    return {"status": "started_or_existing", "workflow_id": workflow_id,
            "request_fingerprint": fingerprint, "unit_id": unit_id}


async def temporal_client():
    """Connect to the configured Temporal service or answer 503 naming the missing setting.

    Inputs: TEMPORAL_ADDRESS, PROPRIA_WORKSPACE_WORKFLOW_QUEUE, TEMPORAL_NAMESPACE. Output: client.
    Effects: one connection. Choose it from any route that starts or queries a Go workflow.
    """
    from temporalio.client import Client

    address = os.environ.get("TEMPORAL_ADDRESS", "")
    if not address:
        raise HTTPException(503, "Set TEMPORAL_ADDRESS to reach the Go workflow service")
    if not os.environ.get("PROPRIA_WORKSPACE_WORKFLOW_QUEUE", ""):
        raise HTTPException(503, "Set PROPRIA_WORKSPACE_WORKFLOW_QUEUE to the Go workflow task queue")
    return await Client.connect(address, namespace=os.environ.get("TEMPORAL_NAMESPACE", "default"))


async def read_unit_payload(subject: str, matter: str, unit_id: str) -> dict:
    """Read the stored unit payload or answer 404.

    Inputs: subject, matter and unit ID. Output: the catalog row JSON. Effects: one keyed
    hosted read, the same record GET /context/unit-catalog/{unit_id} serves.
    """
    async with graph_session(subject) as (store, _, _):
        key = identity([SCOPE, matter, unit_id])
        row = (
            await store._query(
                "SELECT revision, payload_json FROM ONLY $id;",
                {"id": RecordID("context_unit_catalog", key)},
            )
        )[0]
    if row is None:
        raise HTTPException(404, "Logical unit is unavailable in the selected scope")
    return json.loads(row["payload_json"])


@router.get("/resolve-source")
async def resolve_source(who: Caller, source_ref: Annotated[str, Query(min_length=1, max_length=4096)],
                         provider_version_id: Annotated[str, Query(min_length=1, max_length=512)],
                         unit_id: Annotated[str, Query(max_length=512)] = "",
                         occurrence_id: Annotated[str, Query(max_length=512)] = "",
                         version_id: Annotated[str, Query(max_length=512)] = "") -> dict:
    """Resolve an exact original pin through the scoped metadata index without choosing a winner.

    Inputs: caller identity and complete source/provider version. Output:
    unresolved, resolved or ambiguous plus canonical declarations and all occurrences.
    Effects: indexed lookup and exact unit reads only; no catalog scan or enrollment.
    """
    subject, matter = who
    async with graph_session(subject) as (store, _, _):
        where = "scope = $scope AND matter_id = $matter AND source_ref = $source AND provider_version_id = $provider AND active = true"
        variables = {"scope": SCOPE, "matter": matter,
                     "source": source_ref, "provider": provider_version_id}
        for field, value in (("unit_id", unit_id), ("occurrence_id", occurrence_id), ("version_id", version_id)):
            if value:
                where += f" AND {field} = ${field}"
                variables[field] = value
        lookups = (await store._query(f"SELECT * FROM context_unit_source_lookup WHERE {where};", variables))[0]
        matches = []
        for lookup in lookups:
            row = (await store._query("SELECT payload_json FROM ONLY $id;",
                {"id": RecordID("context_unit_catalog", lookup["catalog_key"])}))[0]
            if not row:
                raise HTTPException(503, "Unit source index points to an unavailable declaration")
            unit = json.loads(row["payload_json"])
            declaration = unit.get("declaration")
            if not declaration or declaration["revision"] != lookup["declaration_revision"]:
                raise HTTPException(503, "Unit source index revision differs from its canonical declaration")
            source = next((m["source"] for m in declaration["members"] if m["source"] and
                m["source"]["occurrence_id"] == lookup["occurrence_id"] and m["source"]["version_id"] == lookup["version_id"] and
                m["source"]["source_ref"] == source_ref and m["source"]["provider_version_id"] == provider_version_id), None)
            if source is None:
                raise HTTPException(503, "Unit source index no longer matches canonical membership")
            matches.append({"unit_id": lookup["unit_id"], "revision": declaration["revision"],
                "source": source, "selection": {"unit_id": lookup["unit_id"], "occurrence_id": lookup["occurrence_id"],
                    "version_id": lookup["version_id"], "provider_version_id": provider_version_id},
                "declaration": declaration, "source_ref": source_ref, "provider_version_id": provider_version_id,
                "occurrence_id": lookup["occurrence_id"], "version_id": lookup["version_id"],
                "source_key": lookup["source_key"], "missing_required_members": unit["missing_required_members"]})
        return {"status": "unresolved" if not matches else "resolved" if len(matches) == 1 else "ambiguous",
                "matches": matches}


@router.get("")
async def list_units(who: Caller, limit: Annotated[int, Query(ge=1, le=100)] = 40,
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

    Inputs: caller identity and bounded filters. Output: exact unit refs,
    total and next cursor. Effects: hosted reads only; no historical source enrollment.
    """
    subject, matter = who
    filters = dict(source_kind=source_kind, platform=platform, medium=medium, device=device,
                   account=account, category=category, unit_id=unit_id)
    async with graph_session(subject) as (store, _, _):
        where = "scope = $scope AND matter_id = $matter"
        variables = {"scope": SCOPE, "matter": matter,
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


@router.get("/{unit_id}")
async def read_unit(who: Caller, unit_id: str) -> dict:
    """Reopen one exact logical unit, canonical membership and source references.

    Inputs: existing unit ID plus the caller identity. Output: the same flat
    unit payload as a list item, with projection revision and declaration revision
    kept separate. Effects: one direct keyed hosted read; no latest-source guessing.
    """
    subject, matter = who
    if not unit_id.strip() or len(unit_id) > 512:
        raise HTTPException(422, "Exact unit identity required")
    async with graph_session(subject) as (store, _, _):
        key = identity([SCOPE, matter, unit_id])
        row = (await store._query("SELECT revision, payload_json FROM ONLY $id;",
            {"id": RecordID("context_unit_catalog", key)}))[0]
        if row is None:
            raise HTTPException(404, "Logical unit is unavailable in the selected scope")
        return {**json.loads(row["payload_json"]), "revision": row["revision"]}
