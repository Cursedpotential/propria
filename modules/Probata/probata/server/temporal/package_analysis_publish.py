"""S5 of the package workflow: publish P3-kept AI-chat derivatives to analysis/main."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from functools import partial
from typing import Any
from urllib.parse import quote

from temporalio.exceptions import ApplicationError

from server.context_chunks import brain_handoff as bh
from server.context_chunks import package_plan as pp
from server.review.held_batch import read_held_batch, record_from_decision
from server.review.journal import PostgresDecisionJournal
from server.review.models import CandidateDecision, content_sha256
from server.temporal import package_chunk_plan_activities as plans
from server.temporal.package_analysis_mapping import load_mapping
from server.temporal.package_brain_activities import BrainClient
from server.temporal.package_brain_commit import COMMITTED, commit_client, commit_reviewed

ACTIVITY_NAME = "package_commit_candidates_activity"


def invalid(reason: str) -> ApplicationError:
    """Refuse a scope or input that cannot be resolved to an exact published record."""
    return ApplicationError(reason, type="AnalysisPublishInvalid", non_retryable=True)


def validate(request: dict[str, Any]) -> dict[str, str]:
    """Accept only references to a workflow and its journaled P3 decision."""
    if set(request) != {"decision_id", "workflow_id"}:
        raise invalid("S5 requires decision_id and workflow_id only")
    if any(not isinstance(v, str) or not v or len(v) > 512 or v.strip() != v or any(c in v for c in "\0\r\n")
           for v in request.values()):
        raise invalid("Invalid S5 decision or workflow reference")
    if not request["workflow_id"].startswith("package-process-"):
        raise invalid("S5 requires a package-processing workflow reference")
    return dict(request)


async def _decision(request: dict[str, str], env: Mapping[str, str]) -> tuple[dict, CandidateDecision, dict]:
    row = await PostgresDecisionJournal.from_environment(dict(env)).get(request["decision_id"])
    if not row or row["workflow_id"] != request["workflow_id"] or row["pause"] != "candidates" or row["is_test"]:
        raise invalid("Decision is not the owner’s P3 decision for this workflow")
    if row["delivery_state"] == "stored":
        raise ApplicationError("Waiting for the applied P3 journal record", type="AnalysisPublishAwaitingDecision")
    outcome = row["outcome"]
    if (row["update_name"] != "candidate_decision" or row["delivery_state"] != "applied"
        or not row["applied_at"] or not row["run_id"] or not isinstance(outcome, dict)
        or outcome.get("actor_kind") != "owner" or outcome.get("actor") != row["decided_by"]
        or outcome.get("decision_id") != request["decision_id"] or outcome.get("pause") != "candidates"
        or outcome.get("revision") != row["revision"] or outcome.get("batch_key") != row["target_key"]
        or outcome.get("outcome") != "committing"):
        raise invalid("Owner P3 acceptance does not match the stored review")
    record = record_from_decision(row, row["target_key"])
    if not record or record.get("source_type") != "ai_chat" or record.get("file_key") != outcome.get("file_key"):
        raise invalid("Applied P3 decision has no matching AI-chat batch")
    if any(not isinstance(record.get(k), str) or not record[k] for k in (
        "package_id", "file_key", "occurrence_id", "version_id", "generation_id", "plan_ref", "plan_digest",
    )):
        raise invalid("Applied P3 batch has incomplete source pins")
    payload = row["payload"]
    if not isinstance(payload, dict) or content_sha256(payload) != row["payload_sha256"]:
        raise invalid("P3 payload does not match its durable journal digest")
    decision = CandidateDecision.model_validate({**payload, "request_key": row["request_key"]})
    if decision.batch_key != record["batch_key"] or decision.revision != row["revision"]:
        raise invalid("P3 payload does not match the applied batch revision")
    return row, decision, record


def _selected(batch: dict, decision: CandidateDecision) -> tuple[list[tuple[dict, dict]], list[tuple[dict, dict]], int]:
    """Prove every decided ID belongs to this batch; return the kept and dropped items and the count left held."""
    if batch["next_after_document"] is not None or batch["candidates_read"] != batch["candidate_count"]:
        raise invalid("The exact P3 held batch is incomplete")
    candidates: dict[str, tuple[dict, dict]] = {}
    for document in batch["documents"]:
        for candidate in document["candidates"]:
            key = candidate.get("id")
            if not isinstance(key, str) or not key or key in candidates:
                raise invalid("The P3 batch has missing or duplicate candidate IDs")
            candidates[key] = (document, candidate)
    selected, dropped = set(decision.ticked), set(decision.rejected)
    decided = selected | dropped | set(decision.flags) | set(decision.relevance)
    decided.update(correction.candidate for correction in decision.corrections)
    if not decided <= candidates.keys():
        raise invalid("A P3 decision names a candidate outside its exact held batch")
    kept = [value for key, value in candidates.items() if key in selected]
    return kept, [value for key, value in candidates.items() if key in dropped], len(candidates) - len(selected | dropped)


class RetainedReader(plans.PlatformReader):
    """Reuse the plan reader's digest check and keep source metadata only for needed native turns."""

    def __init__(self, base_url: str, ordinals: set[int]):
        super().__init__(base_url)
        self.ordinals = ordinals
        self.turn_metadata: dict[int, dict[str, Any]] = {}

    def records(self, params: plans.ChunkPlanParams, beat: pp.Beat | None = None):
        for row in super().records(params, beat):
            if row.get("ordinal") in self.ordinals:
                self.turn_metadata[row["ordinal"]] = {
                    "fields": (row.get("native") or {}).get("fields") or {},
                    "locator": (row.get("locator") or {}).get("native_metadata") or {},
                }
            yield row

    def source(self, params: plans.ChunkPlanParams) -> dict:
        selection = self._selection(params)
        selection.pop("generation_id")
        return self._get("/context/source", selection)


def _read_inputs(record: dict, request: dict[str, str], row: dict, decision: CandidateDecision, env: Mapping[str, str]):
    """Read the decided batch, commit Matt's keeps and drops natively in the Brain, and map each kept item.

    Output: pins, plan, the kept items that carry a native ``commitRef`` and a mapping rule (each with its run, rule
    and Brain outcome), the per-candidate holds ``[(candidate_id, run_id, reason)]``, the count left held and the mapping
    version. A document-level mismatch refuses S5; a per-candidate gap holds that candidate with its reason.
    """
    from server.temporal.package_analysis_projection import _prepare as prepare_item, corrections_by_id

    store = env.get("PLATFORM_STORE", "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_]+/[A-Za-z0-9_]+", store):
        raise invalid("S5 requires the existing PLATFORM_STORE namespace/database binding")
    mapping = load_mapping(env)
    opener = partial(plans.open_store, env=env)
    with opener(store) as db:
        loaded = plans.PlanStore(db).read(record["plan_ref"])
    if loaded is None:
        raise invalid("The exact P2 plan is missing from the platform store")
    plan, revision = loaded
    pin = bh.BrainPlanPin(store, plan["matter_id"], record["package_id"], record["file_key"],
                         record["occurrence_id"], record["version_id"], record["generation_id"], record["plan_ref"],
                         record["plan_store_revision"], record["plan_digest"])
    documents = record["documents"]
    if (not isinstance(documents, list) or len(documents) > len(plan["chunks"])
        or any(not isinstance(p, list) or len(p) != 2 or not all(isinstance(v, str) and v for v in p) for p in documents)
        or len({p[0] for p in documents}) != len(documents) or len({p[1] for p in documents}) != len(documents)):
        raise invalid("P3 document membership is invalid or contains duplicate pins")
    committer = commit_client(env)
    brain = BrainClient.from_env(env, key_env="BRAIN_REVIEW_KEY_FILE")
    holds: list[tuple[str, str, str]] = []
    try:
        batch = read_held_batch(record, request["workflow_id"], store, opener, brain, decision=row)
        kept, dropped, unticked = _selected(batch, decision)
        headers: dict[str, dict] = {}
        for document, _ in kept + dropped:
            document_id = document["document_id"]
            if document_id in headers:
                continue
            header = headers[document_id] = brain.get(f"/v1/documents/{quote(document_id, safe='')}")
            meta = header.get("objectMeta") or {}
            if (header.get("id") != document_id or meta.get("span_basis") != "submitted_text"
                or meta.get("record_locator") != document["record_locator"]
                or any(meta.get(key) != record[key] for key in ("package_id", "occurrence_id", "version_id", "generation_id"))):
                raise invalid(f"Brain document {document_id} does not match the pinned AI-chat source")
            document["header"] = {key: header.get(key) for key in ("contentHash", "userId", "circles")}
        # Classify every kept item before the Brain commit: only an item S5 can publish is committed. An unmapped,
        # unwritable or unresolved keep stays held in the Brain with its reason (contract: such items "remain held").
        corrections = corrections_by_id(decision)
        layout = {chunk.chunk_id: chunk for chunk in bh.submitted_layout(plan, revision, pin)}
        ready: list[tuple[dict, dict]] = []
        for document, candidate in kept:
            run = next((run for run in headers[document["document_id"]].get("runs", [])
                        if run.get("runId") == candidate.get("runId")), None)
            predicate = mapping.predicate_of(candidate, (run or {}).get("packId"))
            rule = mapping.rule(predicate)
            reason = None
            if (not run or not run.get("packId") or run.get("status") == "failed"
                    or run.get("packVersion") != candidate.get("payload", {}).get("packVersion")):
                reason = "Candidate pack ID and version do not match its indexer run"
            elif predicate is None:
                reason = f"{candidate.get('kind')} candidates have no typed output predicate"
            elif rule is None:
                reason = f"Unmapped predicate {predicate}"
            else:
                item = {**candidate, "indexer_run": run, "rule": rule}
                _, reason = prepare_item(document, item, corrections.get(candidate["id"], {}), layout)
                if reason is None:
                    ready.append((document, item))
                    continue
            holds.append((candidate["id"], candidate.get("runId") or "", reason or "Kept item cannot be published"))
        per_document: dict[str, tuple[list[str], list[str]]] = {}
        for document, item in ready:
            per_document.setdefault(document["document_id"], ([], []))[0].append(item["id"])
        for document, candidate in dropped:
            per_document.setdefault(document["document_id"], ([], []))[1].append(candidate["id"])
        outcomes = commit_reviewed(committer, row["decision_id"], row["decided_by"], per_document)
    finally:
        brain.client.close()
        committer.client.close()
    publishable = []
    for document, item in ready:
        outcome = outcomes[document["document_id"]][item["id"]]
        if outcome["status"] not in COMMITTED or not outcome["commitRef"]:
            holds.append((item["id"], item.get("runId") or "", "The Brain did not commit this kept candidate"))
        else:
            publishable.append((document, {**item, "brain_commit": outcome}))
    return pin, plan, revision, publishable, holds, unticked, mapping.version


def _read_retained(pin: bh.BrainPlanPin, plan: dict, revision: int, ordinals: set[int], env: Mapping[str, str]):
    from casebible_index.context.store import generation_key

    base_url = env.get("PLATFORM_API_URL", "").strip()
    if not base_url:
        raise invalid("PLATFORM_API_URL is required for exact Intake reads")
    params = plans.ChunkPlanParams(matter_id=pin.matter_id, package_id=pin.package_id, file_key=pin.file_key,
                                   occurrence_id=pin.occurrence_id, version_id=pin.version_id,
                                   generation_id=pin.generation_id, source_type="ai_chat", platform_store=pin.platform_store)
    reader = RetainedReader(base_url, ordinals)
    try:
        source = reader.source(params)
        rows, _, facts = plans.read_turns(reader, params, plans.max_input_chars(env))
    finally:
        reader.client.close()
    if (source.get("unit_id") != pin.package_id or source.get("matter_id") != pin.matter_id
        or source.get("occurrence_id") != pin.occurrence_id or source.get("version_id") != pin.version_id
        or source.get("source_kind") != "ai_conversation"):
        raise invalid("Exact retained source does not belong to the P3 package")
    if facts["records_sha256"] != plan["generation"]["records_sha256"]:
        raise invalid("The retained generation changed after the P2 plan")
    try:
        handoff = bh.materialize_brain_handoff(plan, revision, rows, pin=pin)
    except bh.HandoffInputError as error:
        raise invalid(f"The retained turns do not match P2: {error}") from None
    gkey = generation_key(pin.matter_id, pin.occurrence_id, pin.version_id, pin.generation_id)
    with plans.open_store(pin.platform_store, env) as db:
        found = db.query("SELECT id, ordinal FROM context_record WHERE generation_key = $g AND ordinal IN $ordinals;") \
            .bind("g", gkey).bind("ordinals", sorted(ordinals)).execute()
    records = {r["ordinal"]: str(r["id"]) for r in found}
    if set(records) != ordinals or len(found) != len(records):
        raise invalid("A native source span lacks a unique retained context record")
    return source, facts, gkey, records, handoff, reader.turn_metadata


async def run(argument: dict[str, Any], env: Mapping[str, str]) -> dict[str, Any]:
    """Validate the applied decision, recover exact anchors and publish one atomic Analysis batch."""
    from server.temporal.package_analysis_projection import project_and_store

    request = validate(argument)
    row, decision, record = await _decision(request, env)
    pin, plan, revision, selected, holds, unticked, mapping_version = _read_inputs(record, request, row, decision, env)
    return project_and_store(pin, plan, revision, selected, row, decision, record, unticked, env, _read_retained,
                             holds=holds, mapping_version=mapping_version)


async def package_commit_candidates_activity(argument: dict[str, Any]) -> dict[str, Any]:
    """The bounded child step called by the existing Go package worker."""
    return await run(argument, dict(os.environ))
