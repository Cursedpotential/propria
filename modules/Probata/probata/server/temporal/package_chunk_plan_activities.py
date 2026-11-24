"""The E1 chunk-plan Activity: segment and neurally chunk one verified file, store the plan, return its reference.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 task S6; stages S3a segment and S3b chunk, E1-ENGINE-DESIGN.md §2b)

``package_chunk_plan_activity`` runs as a memory-capped child-process step of the Go worker (``engine/steprunner``,
``python -m server.pystep package_chunk_plan_activity``; task pymove, Claude Code · Opus 5.5 · 2026-11-16); it stays
registered on the legacy ``evidence-pipeline`` worker only for tasks scheduled there before that change. The Go
``PackageProcessWorkflow`` (modules/engine/packageprocess/workflow_reviews.go) calls it after Matt releases a file at
P1, and again after each P2 decision that corrects a boundary. Its contract with Go is
``packageprocess.ChunkPlanRequest`` in and ``packageprocess.ChunkPlan`` out (reviews_types.go): references only, never
rows or chunk text (E1 §2h; ATOMICITY rule 5).

Where things are read and written:

- Rows: the published generation, read page by page from the Platform API's tailnet-open ``/context/generation`` and
  ``/context/records`` routes at ``PLATFORM_API_URL`` (the same setting the Go worker's decision lookup uses). The
  record count and the records SHA-256 are recomputed and must equal the generation's own, or the Activity refuses.
- Decisions: Matt's stored P1 and P2 decisions, from ``GET {PLATFORM_API_URL}/v1/reviews/decisions/{id}`` (task S2).
- Plan: one ``package_chunk_plan`` record in the run's pinned platform store (``platform_store``, namespace/database),
  through the ``PROPRIA_PLATFORM_SURREAL_URL`` / ``_USER`` / ``_PASSWORD`` (or ``_FILE``) / ``_AUTH_LEVEL`` login. The
  record ID is a hash of everything the plan depends on, so a retried Activity finds its own plan and returns it.

Bounds (E1 §2h, the Chunk row): one NeuralChunker per worker, shared by its Activity threads under one inference lock;
the input is capped per call at ``PACKAGE_CHUNK_PLAN_MAX_CHARS`` characters of turn text (default 2,000,000) and the
cap is checked while the rows are read, before the model loads; a heartbeat goes out per page of rows and every 20
model windows. Above the cap the Activity refuses with a non-retryable ``ChunkPlanInputTooLarge`` error that names
the numbers, which the workflow shows on the file.

Only ``ai_chat`` files are chunked. Messaging is segmented by subject (S3a), which needs the segmenter E1 §0c lists as
an open model choice; a messaging, document, media or other file is refused with ``ChunkPlanSourceTypeUnsupported``
rather than chunked by AI-chat rules.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import re
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from temporalio import activity
from temporalio.exceptions import ApplicationError

from server.context_chunks import package_plan as pp

ACTIVITY_NAME = "package_chunk_plan_activity"
TABLE = "package_chunk_plan"
# The plan table's schema statements. The Go worker's schema setup step (server/temporal/platform_schema.py) runs
# them once per schema version as the part named SCHEMA_PART; a prepared child step skips them (task steps,
# Claude Code · Opus 5.5 · 2026-11-16). SCHEMAFULL per the Surreal advisor review of 2026-11-16 (task surrealfix):
# every stored field is defined (a SCHEMAFULL table drops undefined ones), fields OVERWRITE so a corrected definition
# applies, revision is stored at write (previous plan's revision + 1) so a reader needs one SELECT. The index is not
# UNIQUE yet: a redone P1 could produce two first plans for one file (deferred until the workflow owner confirms one
# chain per file).
_TABLE_COMMENT = "id = sha256 plan key; immutable; one row per plan revision"
TABLE_DDL = (
    f"DEFINE TABLE IF NOT EXISTS {TABLE} SCHEMAFULL COMMENT '{_TABLE_COMMENT}' PERMISSIONS NONE;",
    f"DEFINE FIELD OVERWRITE plan_ref ON {TABLE} TYPE string;",
    f"DEFINE FIELD OVERWRITE matter_id ON {TABLE} TYPE string;",
    f"DEFINE FIELD OVERWRITE package_id ON {TABLE} TYPE string;",
    f"DEFINE FIELD OVERWRITE file_key ON {TABLE} TYPE string;",
    f"DEFINE FIELD OVERWRITE generation_id ON {TABLE} TYPE string;",
    f"DEFINE FIELD OVERWRITE previous_plan ON {TABLE} TYPE option<record<{TABLE}>>;",
    f"DEFINE FIELD OVERWRITE revision ON {TABLE} TYPE int ASSERT $value >= 1;",
    f"DEFINE FIELD OVERWRITE created_at ON {TABLE} TYPE datetime READONLY;",
    f"DEFINE FIELD OVERWRITE contract ON {TABLE} TYPE string;",
    f"DEFINE FIELD OVERWRITE digest ON {TABLE} TYPE string;",
    f"DEFINE FIELD OVERWRITE payload_json ON {TABLE} TYPE string;",
    f"DEFINE INDEX IF NOT EXISTS {TABLE}_file ON {TABLE} FIELDS package_id, file_key, revision;",
)
SCHEMA_PART = "chunk_plan"
PAGE = 500
DEFAULT_MAX_INPUT_CHARS = 2_000_000
AI_CHAT = "ai_chat"
SUPPORTED_SOURCE_TYPES = frozenset({AI_CHAT})
# Source types with no metadata step (P1): an AI chat's first plan may name no P1 decision (owner decision, Matt Salem
# 2026-11-23/24: AI chats have no metadata step and one review stop, P2). The Go workflow sends none for an AI chat on
# a run past its ``package-process-ai-chat-p2-only-v1`` marker; every other source type still needs one.
P1_OPTIONAL_SOURCE_TYPES = frozenset({AI_CHAT})
CHUNKER_LABEL = "chonkie-neural"
_STORE_PATTERN = re.compile(r"^[A-Za-z0-9_]+/[A-Za-z0-9_]+$")
_ID_PATTERN = re.compile(r"^[^\s/]{1,512}$")
_ROW_KEYS = ("native_id", "ordinal", "content", "role", "occurred_at", "raw_time", "parent_native_ids", "branch_id")


@dataclass
class ChunkPlanParams:
    """The Go ``ChunkPlanRequest`` (reviews_types.go), field for field. References only, never payloads."""

    subject: str = ""
    matter_id: str = ""
    package_id: str = ""
    file_key: str = ""
    occurrence_id: str = ""
    version_id: str = ""
    generation_id: str = ""
    source_type: str = ""
    platform_store: str = ""
    metadata_decision_id: str = ""
    rechunk_decision_id: str = ""
    previous_plan_ref: str = ""


def _refuse(message: str, kind: str) -> ApplicationError:
    """A visible, non-retryable refusal; the workflow fails the file with this message."""
    return ApplicationError(message, type=kind, non_retryable=True)


def _beat(detail: str) -> None:
    if activity.in_activity():
        activity.heartbeat(detail)


def _secret(env: Mapping[str, str], name: str) -> str:
    """A setting's value, or the content of the file its ``_FILE`` twin names. Never logged."""
    value = env.get(name, "").strip()
    if value:
        return value
    path = env.get(name + "_FILE", "").strip()
    if path:
        try:
            return Path(path).read_text(encoding="utf-8").strip()
        except OSError:
            raise _refuse(f"{name}_FILE is unreadable", "ChunkPlanUnconfigured") from None
    return ""


def max_input_chars(env: Mapping[str, str] | None = None) -> int:
    """The per-call cap on turn text, from PACKAGE_CHUNK_PLAN_MAX_CHARS (default 2,000,000). Effects: none."""
    env = os.environ if env is None else env
    raw = env.get("PACKAGE_CHUNK_PLAN_MAX_CHARS", "").strip()
    if not raw:
        return DEFAULT_MAX_INPUT_CHARS
    if not raw.isdigit() or int(raw) <= 0:
        raise _refuse("PACKAGE_CHUNK_PLAN_MAX_CHARS must be a positive integer", "ChunkPlanUnconfigured")
    return int(raw)


def recipe(max_chars: int = pp.MAX_CHUNK_CHARS) -> str:
    """The exact chunker construction, part of every chunk ID: a new model, library, window or ceiling is a new recipe."""
    from server.context_chunks.chunker import NEURAL_DISTILBERT_MODEL
    from server.context_chunks.config import NEURAL_WINDOW_TOKENS

    def version(name: str) -> str:
        try:
            return importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            return "absent"

    return (
        f"{pp.CONTRACT}|neural_text_spans|{NEURAL_DISTILBERT_MODEL}|chonkie-{version('chonkie')}"
        f"|transformers-{version('transformers')}|window={NEURAL_WINDOW_TOKENS}|maxchars={max_chars}"
        f"|minchars={pp.MIN_CHUNK_CHARS}"
        f"|snap=turn-half|segmenter={pp.SEGMENTER}"
    )


def validate(params: ChunkPlanParams) -> None:
    """Refuse a request that is incomplete, malformed or for a source type this Activity does not chunk."""
    required = {
        "matter_id": params.matter_id,
        "package_id": params.package_id,
        "file_key": params.file_key,
        "occurrence_id": params.occurrence_id,
        "version_id": params.version_id,
        "generation_id": params.generation_id,
    }
    if params.metadata_decision_id or params.source_type not in P1_OPTIONAL_SOURCE_TYPES:
        required["metadata_decision_id"] = params.metadata_decision_id
    missing = sorted(name for name, value in required.items() if not _ID_PATTERN.match(value or ""))
    if missing:
        raise _refuse(f"{ACTIVITY_NAME} needs {', '.join(missing)} as single tokens", "ChunkPlanInvalid")
    if not _STORE_PATTERN.match(params.platform_store or ""):
        raise _refuse("platform_store must be namespace/database (the run's pinned PLATFORM_STORE)", "ChunkPlanInvalid")
    if params.source_type not in SUPPORTED_SOURCE_TYPES:
        raise _refuse(
            f"{ACTIVITY_NAME} chunks ai_chat files only; source type {params.source_type!r} needs its own segmenter "
            "(messaging is segmented by subject, E1 §2b S3a), which is not built",
            "ChunkPlanSourceTypeUnsupported",
        )
    if bool(params.rechunk_decision_id) != bool(params.previous_plan_ref):
        raise _refuse("a re-chunk names both rechunk_decision_id and previous_plan_ref", "ChunkPlanInvalid")


def plan_key(params: ChunkPlanParams, chunk_recipe: str) -> str:
    """The plan's record key: a hash of the request's references and the recipe, so a retry finds the same plan."""
    return pp.digest(
        [
            pp.CONTRACT,
            params.platform_store,
            params.matter_id,
            params.occurrence_id,
            params.version_id,
            params.generation_id,
            params.package_id,
            params.file_key,
            chunk_recipe,
            params.metadata_decision_id,
            params.rechunk_decision_id,
            params.previous_plan_ref,
        ]
    )


# --------------------------------------------------------------------------------------------- Platform API reads
class PlatformReader:
    """Reads the published generation and Matt's stored decisions from the Platform API over the tailnet.

    Inputs: the API base URL and an optional httpx client (one is opened per Activity otherwise). Effects: HTTP GETs
    only. 404 and malformed answers refuse non-retryably; 5xx and transport errors raise retryable errors.
    """

    def __init__(self, base_url: str, client: Any = None, timeout: float = 60.0):
        import httpx

        self.base = base_url.rstrip("/")
        self.client = client or httpx.Client(timeout=timeout)

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        import httpx

        try:
            response = self.client.get(self.base + path, params=params)
        except httpx.HTTPError as error:
            raise RuntimeError(f"Platform API unreachable for {path}: {type(error).__name__}") from None
        if response.status_code == 404:
            raise _refuse(f"Platform API has no {path} for this selection (404)", "ChunkPlanNotFound")
        if response.status_code >= 500:
            raise RuntimeError(f"Platform API answered {response.status_code} for {path}")
        if response.status_code >= 400:
            raise _refuse(f"Platform API refused {path}: HTTP {response.status_code}", "ChunkPlanInvalid")
        try:
            return response.json()
        except ValueError:
            raise _refuse(f"Platform API answer for {path} is not JSON", "ChunkPlanInvalid") from None

    def generation(self, params: ChunkPlanParams) -> dict[str, Any]:
        """The generation's metadata (template, record_count, records_sha256)."""
        return self._get("/context/generation", self._selection(params))

    def records(self, params: ChunkPlanParams, beat: pp.Beat | None = None) -> Iterator[dict[str, Any]]:
        """Every record of the generation in ordinal order, one page of 500 at a time, with a heartbeat per page."""
        after = -1
        while True:
            page = self._get("/context/records", {**self._selection(params), "after_ordinal": after, "limit": PAGE})
            yield from page["items"]
            if beat:
                beat(f"read rows after ordinal {after}")
            after = page.get("next_after_ordinal")
            if after is None:
                return

    def decision(self, decision_id: str, pause: str, file_key: str) -> dict[str, Any]:
        """Matt's stored decision; refused unless it is for this pause and file and was stored by Matt or the test client."""
        stored = self._get("/v1/reviews/decisions/" + decision_id)
        if (
            stored.get("decision_id") != decision_id
            or stored.get("pause") != pause
            or stored.get("file_key") != file_key
        ):
            raise _refuse(
                f"stored decision {decision_id} is not a {pause} decision for file {file_key}",
                "ChunkPlanDecisionMismatch",
            )
        if stored.get("actor_kind") not in {"owner", "test_client"}:
            raise _refuse(
                f"decision {decision_id} was not stored by Matt or the admitted test client",
                "ChunkPlanDecisionMismatch",
            )
        payload = stored.get("payload")
        if not isinstance(payload, dict) or payload.get("decision_id") != decision_id:
            raise _refuse(f"stored decision {decision_id} has no matching payload", "ChunkPlanDecisionMismatch")
        return payload

    @staticmethod
    def _selection(params: ChunkPlanParams) -> dict[str, str]:
        return {
            "matter_id": params.matter_id,
            "occurrence_id": params.occurrence_id,
            "version_id": params.version_id,
            "generation_id": params.generation_id,
        }


def read_turns(
    reader: PlatformReader, params: ChunkPlanParams, cap: int, beat: pp.Beat | None = None
) -> tuple[list[pp.RowText], dict[str, Any], dict[str, Any]]:
    """Read the whole generation, check its count and SHA-256, and stop at the cap before any model loads.

    Outputs: the text turns, their counts and the generation facts the plan records. Effects: Platform API reads.
    Refuses with ChunkPlanInputTooLarge once the turn text passes ``cap`` characters, and with
    ChunkPlanGenerationMismatch when the rows read do not digest to the generation's own count and SHA-256.
    """
    generation = reader.generation(params)
    metadata = generation.get("metadata") or {}
    running = hashlib.sha256(b"[")
    count, text_chars, rows = 0, 0, []
    for row in reader.records(params, beat):
        if count:
            running.update(b",")
        running.update(pp.canonical(row).encode("utf-8"))
        count += 1
        content = row.get("content")
        text_chars += len(content) if isinstance(content, str) else 0
        if text_chars > cap:
            raise _refuse(
                f"file {params.file_key} holds more than {cap:,} characters of turn text (read {text_chars:,} by "
                f"row {count}); {ACTIVITY_NAME} refuses above PACKAGE_CHUNK_PLAN_MAX_CHARS",
                "ChunkPlanInputTooLarge",
            )
        # Keep only what the plan needs; the native source row stays in the store.
        slim = {key: row.get(key) for key in _ROW_KEYS}
        slim["native"] = {"fields": (row.get("native") or {}).get("fields") or {}}
        slim["locator"] = {"native_metadata": _slim_metadata(row)}
        rows.append(slim)
    running.update(b"]")
    if count != metadata.get("record_count") or running.hexdigest() != metadata.get("records_sha256"):
        raise _refuse(
            f"generation {params.generation_id} read {count} rows digesting {running.hexdigest()}, but it records "
            f"{metadata.get('record_count')} rows and {metadata.get('records_sha256')}",
            "ChunkPlanGenerationMismatch",
        )
    turns, counts = pp.turns_from_rows(rows)
    facts = {
        "template": metadata.get("template"),
        "record_count": count,
        "records_sha256": metadata.get("records_sha256"),
        "text_chars": text_chars,
    }
    return turns, counts, facts


def _slim_metadata(row: dict[str, Any]) -> dict[str, Any]:
    """The locator metadata the turn order needs: conversation, mapping key and the native parent, nothing else."""
    metadata = ((row.get("locator") or {}).get("native_metadata")) or {}
    raw = metadata.get("source_row")
    source_row: dict[str, Any] = raw if isinstance(raw, dict) else {}
    return {
        "conversation_id": metadata.get("conversation_id"),
        "mapping_key": metadata.get("mapping_key"),
        "source_row": {"parent": source_row.get("parent")},
    }


# --------------------------------------------------------------------------------------------- the plan store
class PlanStore:
    """Stores and reads chunk plans as ``package_chunk_plan`` records in the platform store.

    Inputs: a connected SurrealDB client whose namespace and database are already selected. Each record keeps the
    lossless plan as ``payload_json`` beside queryable fields (file, package, generation, digest). Effects: database
    reads and one CREATE per new plan; a plan is never changed after it is written. Writing a different plan under an
    existing key refuses with ChunkPlanConflict.
    """

    def __init__(self, client: Any):
        self.client = client

    def initialize(self, prepared: bool = False) -> None:
        """Define the plan table and its fields (``TABLE_DDL``), unless the worker already did.

        Inputs: ``prepared``, True when the Go worker's schema setup covered this store (``schema_prepared``).
        Effects: the TABLE_DDL statements, or nothing when prepared.
        """
        if not prepared:
            for statement in TABLE_DDL:
                self.client.query(statement).execute()

    @staticmethod
    def _record(plan_ref: str) -> Any:
        from surrealdb import RecordID

        prefix = TABLE + ":"
        if not plan_ref.startswith(prefix) or not re.fullmatch(r"[0-9a-f]{64}", plan_ref[len(prefix) :]):
            raise _refuse(f"plan_ref {plan_ref!r} is not {TABLE}:<sha256>", "ChunkPlanInvalid")
        return RecordID(TABLE, plan_ref[len(prefix) :])

    def read(self, plan_ref: str) -> tuple[dict[str, Any], int] | None:
        """The stored plan named by ``plan_ref`` and its stored revision (first plan = 1), or None. One SELECT.

        Byline: Claude Code · Opus 5.5 · 2026-11-16 (task surrealfix: the revision is stored, so no chain walk).
        """
        row = self.client.query("SELECT payload_json, revision FROM ONLY $id;", {"id": self._record(plan_ref)}).first()
        if not isinstance(row, dict):
            return None
        plan: dict[str, Any] = json.loads(row["payload_json"])
        return plan, int(row["revision"])

    def get(self, plan_ref: str) -> dict[str, Any] | None:
        """The stored plan document named by ``plan_ref``, or None. Effects: one SELECT."""
        found = self.read(plan_ref)
        return found[0] if found else None

    def put(self, plan: dict[str, Any]) -> int:
        """Write a plan once and return its stored revision; an identical stored plan is a no-op, a different refuses.

        Effects: one SELECT, at most one CREATE and one read-back SELECT. The CREATE links ``previous_plan`` (the
        plan named by ``basis.previous_plan_ref``, which ``make_plan`` already read) and stores ``revision`` as that
        plan's revision + 1, or 1 for a first plan, computed by the database at write; ``created_at`` is cast to a
        datetime there. The revision is kept out of ``payload_json`` and the digest, which stay exactly the plan.
        Two retries racing on the same key both end with the same stored plan: the loser's CREATE fails as already
        existing and it compares digests instead. Byline: Claude Code · Opus 5.5 · 2026-11-16 (task surrealfix:
        SCHEMAFULL row, stored revision).
        """
        from surrealdb import AlreadyExistsError

        found = self.read(plan["plan_ref"])
        if found is None:
            document = {
                "plan_ref": plan["plan_ref"],
                "matter_id": plan["matter_id"],
                "package_id": plan["package_id"],
                "file_key": plan["file_key"],
                "generation_id": plan["generation_id"],
                "created_at": plan["created_at"],
                "contract": plan["contract"],
                "digest": plan["digest"],
                "payload_json": pp.canonical(plan),
            }
            variables: dict[str, Any] = {"id": self._record(plan["plan_ref"]), "doc": document}
            previous = (plan.get("basis") or {}).get("previous_plan_ref")
            if previous:
                variables["prev"] = self._record(previous)
            try:
                self.client.query(
                    """CREATE $id CONTENT {
                        plan_ref: $doc.plan_ref, matter_id: $doc.matter_id, package_id: $doc.package_id,
                        file_key: $doc.file_key, generation_id: $doc.generation_id,
                        previous_plan: $prev,
                        revision: IF $prev = NONE { 1 } ELSE { $prev.revision + 1 },
                        created_at: <datetime>$doc.created_at,
                        contract: $doc.contract, digest: $doc.digest, payload_json: $doc.payload_json
                    } RETURN NONE;""",
                    variables,
                ).execute()
            except AlreadyExistsError:
                pass
            found = self.read(plan["plan_ref"])
            if found is None:
                raise RuntimeError(f"{plan['plan_ref']} did not read back after CREATE")
        existing, revision = found
        if existing["digest"] != plan["digest"]:
            raise _refuse(f"{plan['plan_ref']} already holds a different plan", "ChunkPlanConflict")
        return revision


def schema_prepared(platform_store: str, env: Mapping[str, str] | None = None) -> bool:
    """Whether the Go worker's schema setup already defined the plan table in this store.

    Inputs: the run's ``namespace/database`` and the environment (``PROPRIA_SCHEMA_READY``, the marker the worker's
    ``platform_schema_setup_activity`` returned, and ``PROPRIA_PLATFORM_SURREAL_URL``). Output: True only when the
    marker names this endpoint and store and carries this code's ``chunk_plan`` digest. Effects: none.
    Byline: Claude Code · Opus 5.5 · 2026-11-16 (task steps).
    """
    from casebible_index.investigation.synapse_activity import SCHEMA_READY_ENV, marker_covers, schema_digest

    env = os.environ if env is None else env
    namespace, _, database = platform_store.partition("/")
    return marker_covers(
        env.get(SCHEMA_READY_ENV, ""),
        env.get("PROPRIA_PLATFORM_SURREAL_URL", "").strip(),
        namespace,
        database,
        SCHEMA_PART,
        schema_digest(list(TABLE_DDL)),
    )


@contextmanager
def open_store(platform_store: str, env: Mapping[str, str] | None = None) -> Iterator[Any]:
    """Connect to the platform store the run pinned, as the configured login, and yield the open sync client.

    Inputs: ``namespace/database`` and the PROPRIA_PLATFORM_SURREAL_* settings. Effects: one connection, sign-in and
    ``INFO FOR DB`` (which fails for a missing database, so nothing is created by accident); the connection closes on
    exit. Refuses naming the missing setting when the login is not configured.
    """
    from surrealdb import Surreal

    env = os.environ if env is None else env
    url = env.get("PROPRIA_PLATFORM_SURREAL_URL", "").strip()
    user = _secret(env, "PROPRIA_PLATFORM_SURREAL_USER")
    password = _secret(env, "PROPRIA_PLATFORM_SURREAL_PASSWORD")
    auth = env.get("PROPRIA_PLATFORM_SURREAL_AUTH_LEVEL", "database").strip() or "database"
    if not url or not user or not password:
        raise _refuse(
            "the chunk plan store is not configured: set PROPRIA_PLATFORM_SURREAL_URL, PROPRIA_PLATFORM_SURREAL_USER "
            "(or _FILE) and PROPRIA_PLATFORM_SURREAL_PASSWORD (or _FILE) on the platform worker",
            "ChunkPlanUnconfigured",
        )
    namespace, database = platform_store.split("/", 1)
    credentials: dict[str, Any] = {"username": user, "password": password}
    if auth in {"namespace", "database"}:
        credentials["namespace"] = namespace
    if auth == "database":
        credentials["database"] = database
    with Surreal(url) as client:
        client.signin(credentials)
        client.use(namespace, database)
        client.query("INFO FOR DB;").execute()
        yield client


# --------------------------------------------------------------------------------------------- the plan itself
def make_plan(
    params: ChunkPlanParams,
    reader: PlatformReader,
    store: PlanStore,
    spans_fn: Callable[[str], list[tuple[int, int]]] | None,
    *,
    cap: int,
    max_chars: int = pp.MAX_CHUNK_CHARS,
    beat: pp.Beat | None = None,
) -> dict[str, Any]:
    """Build (or find) one file's chunk plan, store it, and answer the Go ``ChunkPlan``.

    Inputs: the validated request, the Platform API reader, the plan store, the span function (None means the
    worker's shared NeuralChunker, loaded only when a first plan is built), the per-call cap, the chunk ceiling and a
    heartbeat. Outputs: ``{plan_ref, chunker, segment_count, chunk_count, max_chunk_chars, turn_count,
    applied_corrections, refused_corrections, recipe}``; Go reads the first five. Effects: Platform API reads, at most
    one plan CREATE, model inference for a first plan only. A re-chunk starts from ``previous_plan_ref`` and applies the
    stored P2 decision ``rechunk_decision_id`` without re-running the model, carrying every earlier correction forward.
    """
    chunk_recipe = recipe(max_chars)
    plan_ref = f"{TABLE}:{plan_key(params, chunk_recipe)}"
    identity = [params.matter_id, params.occurrence_id, params.version_id, params.generation_id]
    stored = store.read(plan_ref)
    if stored is not None:
        return answer(*stored)
    if params.previous_plan_ref:
        previous = store.get(params.previous_plan_ref)
        if previous is None:
            raise _refuse(
                f"previous plan {params.previous_plan_ref} is not in {params.platform_store}", "ChunkPlanNotFound"
            )
        for name in ("file_key", "package_id", "generation_id", "occurrence_id", "version_id", "matter_id"):
            if previous[name] != getattr(params, name):
                raise _refuse(
                    f"previous plan {params.previous_plan_ref} has another {name}", "ChunkPlanDecisionMismatch"
                )
        if previous["recipe"] != chunk_recipe:
            raise _refuse(
                f"previous plan was cut with recipe {previous['recipe']}; this worker runs {chunk_recipe}",
                "ChunkPlanRecipeChanged",
            )
        state = pp.PlanState.from_document(previous, identity, chunk_recipe, max_chars)
        p2 = reader.decision(params.rechunk_decision_id, "chunks", params.file_key)
        applied, refused = pp.apply_chunk_decision(state, params.rechunk_decision_id, p2, params.file_key)
        history = {
            "applied": previous["corrections"]["applied"] + applied,
            "refused": previous["corrections"]["refused"] + refused,
        }
        generation, counts = previous["generation"], previous["counts"]
        this_round = {"applied": len(applied), "refused": len(refused)}
    else:
        turns, counts, generation = read_turns(reader, params, cap, beat)
        if not turns:
            raise _refuse(f"file {params.file_key} has no text turns to chunk", "ChunkPlanInvalid")
        from server.context_chunks.chunker import NeuralWindowLimit

        if spans_fn is None:
            from server.context_chunks.chunker import neural_text_spans

            def spans_fn(text: str) -> list[tuple[int, int]]:
                return neural_text_spans(text, max_chars=max_chars, beat=beat)

        try:
            state = pp.build(turns, identity, chunk_recipe, spans_fn, max_chars=max_chars, beat=beat)
        except NeuralWindowLimit as error:
            raise _refuse(f"file {params.file_key}: {error}", "ChunkPlanInputTooLarge") from error
        if params.metadata_decision_id:
            p1 = reader.decision(params.metadata_decision_id, "metadata", params.file_key)
            pp.apply_metadata_decision(state, params.metadata_decision_id, p1)
        history = {"applied": [], "refused": []}
        this_round = {"applied": 0, "refused": 0}
    body = state.document()
    plan: dict[str, Any] = {
        "contract": pp.CONTRACT,
        "plan_ref": plan_ref,
        "matter_id": params.matter_id,
        "package_id": params.package_id,
        "file_key": params.file_key,
        "occurrence_id": params.occurrence_id,
        "version_id": params.version_id,
        "generation_id": params.generation_id,
        "source_type": params.source_type,
        "platform_store": params.platform_store,
        "generation": generation,
        "counts": counts,
        "recipe": chunk_recipe,
        "chunker": f"{CHUNKER_LABEL}:{chunk_recipe.split('|')[2]}",
        "segmenter": pp.SEGMENTER,
        "max_chunk_chars": max_chars,
        "min_chunk_chars": pp.MIN_CHUNK_CHARS,
        "basis": {
            # None for an AI chat that had no metadata step (P1_OPTIONAL_SOURCE_TYPES).
            "metadata_decision_id": params.metadata_decision_id or None,
            "rechunk_decision_id": params.rechunk_decision_id or None,
            "previous_plan_ref": params.previous_plan_ref or None,
        },
        "corrections": history,
        "this_round": this_round,
        **body,
    }
    plan["digest"] = pp.digest(plan)
    plan["created_at"] = datetime.now(UTC).isoformat()
    revision = store.put(plan)
    return answer(plan, revision)


def answer(plan: dict[str, Any], revision: int) -> dict[str, Any]:
    """The Go ``ChunkPlan`` (plan_ref, chunker, segment_count, chunk_count, max_chunk_chars) plus counts Go ignores.

    ``plan_revision`` is the stored revision (first plan = 1; task surrealfix, Claude Code · Opus 5.5 · 2026-11-16).
    """
    return {
        "plan_revision": revision,
        # The Brain stages read the plan by ref, stored revision and this digest (task brainwire, 2026-11-22).
        "plan_digest": plan["digest"],
        "plan_ref": plan["plan_ref"],
        "chunker": plan["chunker"],
        "segment_count": len(plan["segments"]),
        "chunk_count": len(plan["chunks"]),
        "max_chunk_chars": plan["max_chunk_chars"],
        "turn_count": len(plan["turns"]),
        "applied_corrections": plan["this_round"]["applied"],
        "refused_corrections": plan["this_round"]["refused"],
        "recipe": plan["recipe"],
    }


@activity.defn(name=ACTIVITY_NAME)
def package_chunk_plan_activity(params: ChunkPlanParams) -> dict[str, Any]:
    """Segment and neurally chunk one verified AI-chat file, store the P2 plan, and return its reference.

    Inputs: ``ChunkPlanParams`` (Go ``ChunkPlanRequest``): the file's generation pins, the run's pinned
    ``platform_store``, Matt's P1 decision ID (optional for an AI chat, which has no metadata step) and, on a
    re-chunk, his P2 decision ID and the previous plan's reference.
    Outputs: the Go ``ChunkPlan`` as a dict (``plan_ref`` plus counts); never rows or chunk text.
    Side effects: Platform API reads (generation, records, decisions); one ``package_chunk_plan`` record created in the
    platform store; NeuralChunker inference on the worker's one shared model (first plan only); heartbeats.
    Errors: non-retryable ApplicationError with type ``ChunkPlanInvalid``, ``ChunkPlanSourceTypeUnsupported``,
    ``ChunkPlanInputTooLarge``, ``ChunkPlanGenerationMismatch``, ``ChunkPlanDecisionMismatch``, ``ChunkPlanNotFound``,
    ``ChunkPlanRecipeChanged``, ``ChunkPlanConflict`` or ``ChunkPlanUnconfigured``; transport and 5xx errors retry.
    Pick it for E1's S3a/S3b only; the older ``chunk_context_threads_activity`` chunks messaging threads for the
    retired search lane, and ``document_context_chunk_activity`` chunks documents.
    """
    validate(params)
    base = os.environ.get("PLATFORM_API_URL", "").strip()
    if not base:
        raise _refuse("PLATFORM_API_URL is not set on the platform worker", "ChunkPlanUnconfigured")
    cap = max_input_chars()
    with open_store(params.platform_store) as client:
        store = PlanStore(client)
        store.initialize(prepared=schema_prepared(params.platform_store))
        result = make_plan(params, PlatformReader(base), store, None, cap=cap, beat=_beat)
    activity.logger.info(
        "chunk plan %s for file %s: %d segment(s), %d chunk(s)",
        result["plan_ref"],
        params.file_key,
        result["segment_count"],
        result["chunk_count"],
    )
    return result


PACKAGE_CHUNK_PLAN_ACTIVITIES = (package_chunk_plan_activity,)
