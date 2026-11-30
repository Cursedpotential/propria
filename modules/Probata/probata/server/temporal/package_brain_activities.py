"""S3c and S4 of the package run: send a reviewed AI-chat plan to the Brain, held, and name the held batch for P3.

Byline: Claude Code · Opus 5.5 · 2026-11-22 (task brainwire, MVP execution Phase 2). Matt's rulings this follows:
AI chats only go to the Brain, never messages or SBV packages (19:23); the Brain takes in everything, Matt reviews at
P3 and decides what is noise, only what he keeps moves to Analysis (COVERAGE S6); zero assistant text credited to
Matt; zero evidence writes (18:11); the queue drives the runs and the materializer is a step those runs call (19:10).

Both run as memory-capped child steps of the Go worker (``python -m server.pystep <name>``; packageprocess.PythonSteps)
inside ``PackageProcessWorkflow.brainStages``, which is reached only for an ``ai_chat`` file whose generation Matt
committed, whose chunk plan he approved at P2, and only while the run pinned ``PACKAGE_BRAIN_STAGES`` on. The Go
``BrainStageRequest`` (reviews_types.go) is ``BrainStageParams`` here, field for field: references only.

``package_brain_documents_activity`` (S3c):

1. Asks the Brain whether it holds candidates for review (``GET /v1/review/hold``) and refuses, before any source text
   leaves this process, unless it answers ``holdForReview: true``.
2. Reads the pinned plan by its exact ``plan_ref`` from the run's platform store and refuses unless the stored
   revision and digest are the run's pins (never a latest plan). Reads the generation's rows from the Platform API
   and checks their count and SHA-256 against the generation (the chunk plan's own reader).
3. Materializes the chunks (``server.context_chunks.brain_handoff``): each piece is submitted as ``"<role>: <text>"``
   so the extractor sees who said what, with an exact code-point map back to every native turn.
4. Posts each chunk, in plan order and paced under the Brain's ingest throttle, to ``POST /v1/ingest/document``:
   ``mode: sync``, ``indexers: "auto"`` (the Brain's relevance router picks the domain pack or packs for each chunk;
   this code names no domain), ``objectMeta`` with the record locator, the package, occurrence, version, generation,
   conversation and chunk, ``span_basis: submitted_text`` and the chunk's own first time. A chunk Matt marked
   ``leave_behind`` at P2 is not sent; a chunk with no source time is not sent either (the Brain requires a document
   time and the file date is never one); both are counted and named in the answer. A chunk the router matched to no
   domain pack is counted and named too: a development or unrelated conversation can reach none (Matt 2026-11-25
   00:58), so that is an outcome Matt reads at P3, not an error. A 429 waits and posts again; any other refusal stops
   the step, and so does a routed pack run that failed.

``package_extract_held_activity`` (S4) re-reads the pinned plan and reads exactly the documents S3c recorded
(``GET /v1/documents/{id}/held``), checks each one's record locator and chunk against the plan, and answers the batch
key and counts. A batch with zero held candidates still gets a key, so Matt sees the empty result at P3.

Records: S3c answers the exact run's (chunk ID, document ID) pairs, one per chunk sent (bounded by the plan); the
workflow passes them to S4 and puts them, with the plan and source pins, in the P3 decision's result, which the
decision store keeps (``intake.package_review_decision.outcome``). The span map is not copied anywhere: it is
re-derived exactly from the immutable, digest-pinned plan (``brain_handoff.submitted_layout``). No text crosses
Temporal.

Writes: Brain documents and held candidates only. Nothing is written to Analysis, to evidence or to the graph; the
hold keeps every candidate pending until Matt's reviewed commit, which this module never calls.
"""

from __future__ import annotations

import os
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from temporalio import activity
from temporalio.exceptions import ApplicationError

from server.context_chunks import brain_handoff as bh
from server.context_chunks import package_plan as pp

DOCUMENTS_ACTIVITY = "package_brain_documents_activity"
HELD_ACTIVITY = "package_extract_held_activity"
RECORDER = "propria-package-process"
DOCUMENT_KIND = "chat"
BATCH_PREFIX = "brainbatch:"
DEFAULT_PER_MINUTE = 10  # the Brain's ingest throttle: 10 per minute per credential (documents-ingest.controller.ts)
MAX_THROTTLE_WAITS = 30
MAX_READ_THROTTLE_WAITS = 3
READ_THROTTLE_WINDOW_SECONDS = 60
PAGE = 200
_ID = re.compile(r"^[^\s/]{1,512}$")
_STORE = re.compile(r"^[A-Za-z0-9_]+/[A-Za-z0-9_]+$")
_PLAN_REF = re.compile(r"^package_chunk_plan:[0-9a-f]{64}$")
_DIGEST = re.compile(r"^[0-9a-f]{64}$")


@dataclass
class BrainStageParams:
    """The Go ``BrainStageRequest`` (reviews_types.go), field for field. References only."""

    subject: str = ""
    matter_id: str = ""
    package_id: str = ""
    file_key: str = ""
    workflow_id: str = ""
    source_type: str = ""
    occurrence_id: str = ""
    version_id: str = ""
    generation_id: str = ""
    plan_ref: str = ""
    plan_revision: int = 0
    plan_digest: str = ""
    platform_store: str = ""
    decision_ids: list[str] = field(default_factory=list)
    # S3c's recorded (chunk ID, document ID) pairs; S4 reads exactly these.
    documents: list[list[str]] = field(default_factory=list)


def _refuse(message: str, kind: str) -> ApplicationError:
    """A visible, non-retryable refusal; the workflow fails the file with this message."""
    return ApplicationError(message, type=kind, non_retryable=True)


def validate(params: BrainStageParams, activity: str) -> None:
    """Refuse an incomplete or malformed request, and any source type but ``ai_chat`` (AI chats only, 19:23)."""
    if params.source_type != "ai_chat":
        raise _refuse(
            f"{activity} sends AI chats only; a {params.source_type or 'untyped'} file never goes to the Brain (Matt 19:23)",
            "BrainSourceTypeRefused",
        )
    required = {
        name: getattr(params, name)
        for name in ("matter_id", "package_id", "file_key", "workflow_id", "occurrence_id", "version_id", "generation_id")
    }
    missing = sorted(name for name, value in required.items() if not _ID.match(value or ""))
    if missing:
        raise _refuse(f"{activity} needs {', '.join(missing)} as single tokens", "BrainStageInvalid")
    if not _STORE.match(params.platform_store or ""):
        raise _refuse("platform_store must be namespace/database (the run's pinned PLATFORM_STORE)", "BrainStageInvalid")
    if not _PLAN_REF.match(params.plan_ref or ""):
        raise _refuse("plan_ref must be the approved package_chunk_plan:<sha256>", "BrainStageInvalid")
    if type(params.plan_revision) is not int or params.plan_revision < 1 or not _DIGEST.match(params.plan_digest or ""):
        raise _refuse(
            "the approved plan's stored revision and digest are required (an unpinned plan is never read)",
            "BrainStageInvalid",
        )


def pin_of(params: BrainStageParams) -> bh.BrainPlanPin:
    """The materializer's pin from the request; every field is the run's own."""
    return bh.BrainPlanPin(
        platform_store=params.platform_store,
        matter_id=params.matter_id,
        package_id=params.package_id,
        file_key=params.file_key,
        occurrence_id=params.occurrence_id,
        version_id=params.version_id,
        generation_id=params.generation_id,
        plan_ref=params.plan_ref,
        plan_revision=params.plan_revision,
        plan_digest=params.plan_digest,
    )


def _secret_file(env: Mapping[str, str], name: str) -> str:
    path = env.get(name, "").strip()
    if not path:
        return ""
    try:
        return Path(path).read_text(encoding="utf-8").strip()
    except OSError:
        raise _refuse(f"{name} is unreadable", "BrainStageUnconfigured") from None


# --------------------------------------------------------------------------------------------- the Brain client
class BrainClient:
    """The Brain's document and review routes, with its pinned origin and one key; no redirects, no proxy.

    Inputs: origin, bearer key, an optional httpx client, a sleep function and the ingest pace. Effects: HTTP only.
    """

    def __init__(
        self,
        base_url: str,
        key: str,
        client: Any = None,
        sleep: Callable[[float], None] = time.sleep,
        per_minute: int = DEFAULT_PER_MINUTE,
    ):
        import httpx

        self.base = base_url.rstrip("/")
        self.client = client or httpx.Client(timeout=httpx.Timeout(600.0, connect=10.0), follow_redirects=False, trust_env=False)
        self.headers = {"Authorization": "Bearer " + key, "Accept": "application/json"}
        self.sleep = sleep
        self.interval = 60.0 / max(1, per_minute)
        self._last_post: float | None = None

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None, key_env: str = "PACKAGE_BRAIN_KEY_FILE") -> BrainClient:
        """Build from BRAIN_BASE_URL, the key file ``key_env`` names, and PACKAGE_BRAIN_INGEST_PER_MINUTE (default 10).

        The package run's steps use PACKAGE_BRAIN_KEY_FILE (brain:read, brain:write); the Platform API's P3 read uses
        BRAIN_REVIEW_KEY_FILE (brain:read, brain:read_pii, so the held candidates carry their source words).
        """
        from urllib.parse import urlparse

        env = os.environ if env is None else env
        base = env.get("BRAIN_BASE_URL", "").strip()
        parsed = urlparse(base)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.path.strip("/"):
            raise _refuse("BRAIN_BASE_URL must be the Brain's http(s) origin", "BrainStageUnconfigured")
        key = _secret_file(env, key_env)
        if not key or any(c in key for c in "\r\n"):
            raise _refuse(f"{key_env} must name a readable Brain key file", "BrainStageUnconfigured")
        raw = env.get("PACKAGE_BRAIN_INGEST_PER_MINUTE", "").strip()
        if raw and (not raw.isdigit() or int(raw) < 1):
            raise _refuse("PACKAGE_BRAIN_INGEST_PER_MINUTE must be a positive integer", "BrainStageUnconfigured")
        return cls(base, key, per_minute=int(raw) if raw else DEFAULT_PER_MINUTE)

    def _send(self, method: str, path: str, **kwargs: Any) -> Any:
        import httpx

        try:
            return self.client.request(method, self.base + path, headers=self.headers, **kwargs)
        except httpx.HTTPError as error:
            raise RuntimeError(f"Brain unreachable for {path}: {type(error).__name__}") from None

    def _json(self, response: Any, path: str) -> Any:
        try:
            return response.json()
        except ValueError:
            raise _refuse(f"Brain answer for {path} is not JSON", "BrainAnswerInvalid") from None

    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        """Retry a throttled read in place so a batch keeps its position through a rate window."""
        response = self._send("GET", path, params=params)
        for _ in range(MAX_READ_THROTTLE_WAITS):
            if response.status_code != 429:
                break
            delays = [
                int(value)
                for name, value in response.headers.items()
                if (name == "retry-after" or name.startswith("retry-after-")) and value.isascii() and value.isdigit()
            ]
            self.sleep(max(delays, default=READ_THROTTLE_WINDOW_SECONDS) + 1)
            response = self._send("GET", path, params=params)
        if response.status_code >= 500 or response.status_code == 429:
            raise RuntimeError(f"Brain answered {response.status_code} for {path}")
        if response.status_code >= 300:
            raise _refuse(f"Brain refused {path}: HTTP {response.status_code} {response.text[:300]}", "BrainRefused")
        return self._json(response, path)

    def hold_on(self) -> bool:
        """Whether the Brain holds candidates for review now (``GET /v1/review/hold``)."""
        answer = self.get("/v1/review/hold")
        return isinstance(answer, dict) and answer.get("holdForReview") is True

    def ingest(self, body: dict[str, Any]) -> dict[str, Any]:
        """Post one document, paced under the throttle; a 429 waits (Retry-After or one interval) and posts again."""
        path = "/v1/ingest/document"
        for _ in range(MAX_THROTTLE_WAITS):
            if self._last_post is not None:
                wait = self.interval - (time.monotonic() - self._last_post)
                if wait > 0:
                    self.sleep(wait)
            self._last_post = time.monotonic()
            response = self._send("POST", path, json=body)
            if response.status_code == 429:
                retry_after = response.headers.get("retry-after", "")
                self.sleep(float(retry_after) if retry_after.isdigit() else self.interval)
                continue
            if response.status_code >= 500:
                raise RuntimeError(f"Brain answered {response.status_code} for {path}")
            if response.status_code >= 300:
                raise _refuse(
                    f"Brain refused chunk {body['objectMeta']['chunk_id']}: HTTP {response.status_code} "
                    f"{response.text[:300]}",
                    "BrainRefused",
                )
            answer = self._json(response, path)
            if not isinstance(answer, dict) or not isinstance(answer.get("documentId"), str):
                raise _refuse("Brain ingest answer has no documentId", "BrainAnswerInvalid")
            return answer
        raise RuntimeError(f"Brain kept answering 429 after {MAX_THROTTLE_WAITS} waits")

    def held_documents(self, filters: dict[str, str]) -> list[dict[str, Any]]:
        """Every document with held candidates matching the objectMeta filters, all pages."""
        out: list[dict[str, Any]] = []
        start: int | None = 0
        while start is not None:
            page = self.get("/v1/review/held", {**filters, "start": start, "limit": PAGE})
            out.extend(page.get("documents") or [])
            start = page.get("next")
        return out

    def review(self, document_id: str, body: dict[str, Any]) -> dict[str, Any]:
        """Commit one owner review of a document's held candidates (``POST /v1/documents/{id}/review``, brain:admin).

        A 429 or 5xx is retryable (the Activity retries; a repeated ``decisionId`` replays); any other refusal is final.
        """
        from urllib.parse import quote

        path = f"/v1/documents/{quote(document_id, safe='')}/review"
        response = self._send("POST", path, json=body)
        if response.status_code >= 500 or response.status_code == 429:
            raise RuntimeError(f"Brain answered {response.status_code} for {path}")
        if response.status_code >= 300:
            raise _refuse(f"Brain refused {path}: HTTP {response.status_code} {response.text[:300]}", "BrainRefused")
        return self._json(response, path)

    def held_page(self, document_id: str, start: int, limit: int) -> dict[str, Any]:
        """One page of one document's held candidates (span, overlay; quote only with brain:read_pii)."""
        from urllib.parse import quote

        return self.get(f"/v1/documents/{quote(document_id, safe='')}/held", {"start": start, "limit": limit})


# --------------------------------------------------------------------------------------------- the plan and rows
def read_pinned_plan(params: BrainStageParams, opener: Callable[[str], Any] | None = None) -> tuple[dict[str, Any], int]:
    """The stored plan named by the run's exact plan_ref and its stored revision; refused when absent."""
    from server.temporal.package_chunk_plan_activities import PlanStore, open_store

    with (opener or open_store)(params.platform_store) as client:
        found = PlanStore(client).read(params.plan_ref)
    if found is None:
        raise _refuse(f"approved plan {params.plan_ref} is not in {params.platform_store}", "BrainPlanNotFound")
    return found


def read_rows(params: BrainStageParams, reader: Any = None) -> list[pp.RowText]:
    """The generation's text turns, through the chunk plan's own reader (count and SHA-256 checked)."""
    from server.temporal import package_chunk_plan_activities as cpa

    if reader is None:
        base = os.environ.get("PLATFORM_API_URL", "").strip()
        if not base:
            raise _refuse("PLATFORM_API_URL is not set on the platform worker", "BrainStageUnconfigured")
        reader = cpa.PlatformReader(base)
    selection = cpa.ChunkPlanParams(
        matter_id=params.matter_id,
        package_id=params.package_id,
        file_key=params.file_key,
        occurrence_id=params.occurrence_id,
        version_id=params.version_id,
        generation_id=params.generation_id,
        source_type=params.source_type,
        platform_store=params.platform_store,
    )
    turns, _, _ = cpa.read_turns(reader, selection, cpa.max_input_chars())
    return turns


def _handoff_error(error: bh.HandoffInputError) -> ApplicationError:
    return _refuse(f"retained plan and generation do not match the run's pins: {error}", "BrainHandoffMismatch")


# --------------------------------------------------------------------------------------------- S3c
def document_body(params: BrainStageParams, chunk: bh.BrainChunkHandoff, sequence: int) -> dict[str, Any]:
    """The ``POST /v1/ingest/document`` body for one chunk. The chunk's own first time is its document time."""
    if chunk.occurred_from is None:
        raise ValueError("a chunk without a source time has no document time")
    return {
        "kind": DOCUMENT_KIND,
        "text": chunk.submitted_text,
        "title": f"AI chat {chunk.conversation_id} part {sequence}",
        "originUri": chunk.record_locator,
        "occurredAt": chunk.occurred_from,
        "contextRef": {"vertical": bh.AI_CONTEXT_VERTICAL, "recorder": RECORDER},
        "storeContent": True,
        "indexers": bh.ROUTED_INDEXERS,
        "mode": "sync",
        "objectMeta": {
            "record_locator": chunk.record_locator,
            "package_id": params.package_id,
            "occurrence_id": params.occurrence_id,
            "version_id": params.version_id,
            "generation_id": params.generation_id,
            "conversation_id": chunk.conversation_id,
            "chunk_id": chunk.chunk_id,
            "span_basis": "submitted_text",
            # The first dated turn of the chunk, as the source gives it; the chunk's range ends at occurred_to.
            "occurred_at": {"value": chunk.occurred_from, "precision": "chunk_first_turn"},
        },
    }


def submit(
    params: BrainStageParams, handoff: bh.BrainPlanHandoff, brain: BrainClient, beat: Callable[[str], None] | None = None
) -> dict[str, Any]:
    """Post every sendable chunk and answer the S3c receipt (counts and a submission digest, no text, no ID list)."""
    pairs: list[list[str]] = []
    left_behind: list[str] = []
    no_time: list[str] = []
    no_pack: list[str] = []
    deduplicated = held = 0
    runs: dict[str, int] = {}
    packs: dict[str, int] = {}
    for sequence, chunk in enumerate(handoff.chunks, start=1):
        if chunk.route_label == "leave_behind":
            left_behind.append(chunk.chunk_id)
            continue
        if chunk.occurred_from is None:
            no_time.append(chunk.chunk_id)
            continue
        answer = brain.ingest(document_body(params, chunk, sequence))
        all_runs = answer.get("runs") or []
        routed = [run for run in all_runs if run.get("packId") != bh.GENERAL_INDEXER_ID]
        if answer.get("mode") != "sync" or any(run.get("status") == "failed" for run in routed):
            raise _refuse(
                f"the Brain did not read chunk {chunk.chunk_id} with the packs it routed it to (mode "
                f"{answer.get('mode')!r}, runs {[(r.get('packId'), r.get('status')) for r in all_runs]})",
                "BrainIndexerFailed",
            )
        if not routed:
            no_pack.append(chunk.chunk_id)
        pairs.append([chunk.chunk_id, answer["documentId"]])
        deduplicated += 1 if answer.get("deduplicated") else 0
        held += int(answer.get("held") or 0)
        for run in all_runs:
            status = str(run.get("status") or "unknown")
            runs[status] = runs.get(status, 0) + 1
        for run in routed:
            pack = str(run.get("packId"))
            packs[pack] = packs.get(pack, 0) + 1
        if beat:
            beat(f"chunk {sequence}/{len(handoff.chunks)} sent")
    return {
        "chunk_count": len(handoff.chunks),
        "submitted_count": len(pairs),
        "deduplicated_count": deduplicated,
        "held_count": held,
        "run_statuses": runs,
        # Chunks per domain pack the Brain's router chose; a chunk can reach more than one. When no_pack_count equals
        # submitted_count no pack read anything: expected for a development file, and also what DOCUMENT_MULTI_INDEXER_
        # ENABLED off or no installed domain pack looks like.
        "routed_packs": packs,
        "no_pack_count": len(no_pack),
        "no_pack": no_pack[:20],
        "left_behind_count": len(left_behind),
        "unsent_no_source_time_count": len(no_time),
        # A few IDs so a refusal is findable; never the whole list.
        "unsent_no_source_time": no_time[:20],
        "submission_digest": pp.digest(sorted(pairs)),
        # The exact run's documents, one pair per chunk sent (bounded by the plan; no text).
        "documents": pairs,
    }


def brain_documents(params: BrainStageParams, *, brain: BrainClient, opener: Any = None, reader: Any = None) -> dict[str, Any]:
    """S3c: hold check, pinned plan, checked rows, materialize, submit. See the module docstring."""
    validate(params, DOCUMENTS_ACTIVITY)
    if not brain.hold_on():
        raise _refuse(
            "the Brain does not hold candidates for review (CANDIDATE_HOLD_FOR_REVIEW is off): no source text is sent",
            "BrainHoldOff",
        )
    plan, revision = read_pinned_plan(params, opener)
    rows = read_rows(params, reader)
    try:
        handoff = bh.materialize_brain_handoff(plan, revision, rows, pin=pin_of(params))
    except bh.HandoffInputError as error:
        raise _handoff_error(error) from None
    return {"plan_ref": params.plan_ref, "plan_revision": revision, **submit(params, handoff, brain)}


# --------------------------------------------------------------------------------------------- S4
def held_batch(params: BrainStageParams, *, brain: BrainClient, opener: Any = None) -> dict[str, Any]:
    """S4: the held documents of exactly this plan's chunks, and the batch key P3 decides on."""
    validate(params, HELD_ACTIVITY)
    plan, revision = read_pinned_plan(params, opener)
    try:
        layout = bh.submitted_layout(plan, revision, pin_of(params))
    except bh.HandoffInputError as error:
        raise _handoff_error(error) from None
    locators = {chunk.chunk_id: chunk.record_locator for chunk in layout}
    mine: list[list[str]] = []
    candidates = 0
    for pair in params.documents:
        if not isinstance(pair, list) or len(pair) != 2 or pair[0] not in locators:
            raise _refuse(f"recorded document {pair!r} is not one of this plan's chunks", "BrainHandoffMismatch")
        chunk_id, document_id = str(pair[0]), str(pair[1])
        page = brain.held_page(document_id, 0, 1)
        meta = page.get("objectMeta") or {}
        if meta.get("record_locator") != locators[chunk_id] or meta.get("chunk_id") != chunk_id:
            raise _refuse(f"Brain document {document_id} is not chunk {chunk_id} of this plan", "BrainHandoffMismatch")
        mine.append([chunk_id, document_id])
        candidates += int(page.get("total") or 0)
    batch_key = BATCH_PREFIX + pp.digest([params.workflow_id, params.file_key, params.plan_ref, params.plan_digest, sorted(mine)])
    return {"batch_key": batch_key, "candidate_count": candidates, "document_count": len(mine), "chunk_count": len(layout)}


# --------------------------------------------------------------------------------------------- the Activities
@activity.defn(name=DOCUMENTS_ACTIVITY)
def package_brain_documents_activity(params: BrainStageParams) -> dict[str, Any]:
    """S3c: send one approved AI-chat plan's chunks to the Brain, held for Matt's review.

    Inputs: ``BrainStageParams`` (Go ``BrainStageRequest``): the file's source pins, the run's plan pins (ref, stored
    revision, digest) and platform store. Outputs: counts, the run statuses and a digest of the submitted
    (chunk, document) pairs; never text. Side effects: Brain reads, one ``POST /v1/ingest/document`` per sendable
    chunk (the Brain stores the document, its router picks the domain packs that read it, and it holds their
    candidates); Platform API and platform store reads. Errors: non-retryable ``BrainSourceTypeRefused``,
    ``BrainStageInvalid``, ``BrainStageUnconfigured``, ``BrainHoldOff``, ``BrainPlanNotFound``, ``BrainHandoffMismatch``,
    ``BrainRefused``, ``BrainAnswerInvalid``, ``BrainIndexerFailed``, or the chunk plan reader's ``ChunkPlan*`` refusals; transport, 5xx and repeated 429 retry
    (a retry re-posts: the Brain deduplicates on the record locator and its indexer runs are idempotent per document).
    """
    validate(params, DOCUMENTS_ACTIVITY)  # refuse a bad request before any setting is read
    return brain_documents(params, brain=BrainClient.from_env())


@activity.defn(name=HELD_ACTIVITY)
def package_extract_held_activity(params: BrainStageParams) -> dict[str, Any]:
    """S4: name the batch of this plan's held Brain candidates for P3 (Go ``HeldCandidateBatch``).

    Inputs: as S3c plus ``documents``, S3c's recorded pairs. Outputs: ``{batch_key, candidate_count, document_count,
    chunk_count}``; a batch with no held candidate still has a key. Side effects: one ``GET /v1/documents/{id}/held``
    per recorded document and one platform store SELECT; no write anywhere. Errors as S3c, without the hold check.
    """
    validate(params, HELD_ACTIVITY)
    return held_batch(params, brain=BrainClient.from_env())

