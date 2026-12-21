"""Read routes for the stored P2 chunk plan and for an already applied decision (E1 gaps G1 and G2).

Byline: Claude Code · Opus 5.5 · 2026-11-16 (task p2read; Codex review finding 3)

Routes (Platform API, behind the Workbench identity middleware, same identity rule as ``GET /api/review/pending``:
any signed-in caller may read; deciding stays Matt's, see ``routes.py``):

- ``GET /api/review/runs/{workflow_id}/chunk-plan?file_key=…&plan_ref=…[&revision=…]``  the stored plan, lossless
- ``GET /api/review/decisions/{decision_id}``  the stored decision for the signed-in owner's browser (the
  ``/v1/reviews/decisions/{id}`` route is the tailnet machine lookup and has no identity layer)
- ``GET /api/review/runs/{workflow_id}/held-batch?batch_key=…``  P3: the run's held Brain batch, each candidate mapped
  to its native turn and role (held_batch.py; task brainwire, Claude Code · Opus 5.5 · 2026-11-22)
- ``GET /api/review/runs/{workflow_id}/chunk-plan/text?file_key=…&plan_ref=…&conversation_id=…[&revision=…]
  [&after_chunk=…][&limit=…]``  the text of one conversation's chunks and turns, a page of whole chunks at a time
  (task p2text, Claude Code · Opus 5.5 · 2026-11-23). The plan stores no text; this reads it from the published
  generation through the same context store that serves ``/context/records`` (the chunk-plan Activity's read), in
  this process, and rebuilds each chunk with ``package_plan.rebuild_chunk``.

The plan is read by ``PlanStore.get`` (server/temporal/package_chunk_plan_activities.py) from the platform store, as
soon as the Activity has stored it, so it is readable while the run still waits at P2. A plan record is never
changed once written; its ``plan_ref`` hashes everything it depends on, so the ref names one exact revision. The
revision number the workflow counts (a first plan is 1, each boundary re-chunk adds 1) is stored on the plan row at
write (``previous_plan`` link, ``revision``; task surrealfix, Claude Code · Opus 5.5 · 2026-11-16) and read here in one
SELECT; passing ``revision`` makes the read refuse (409) when the stored plan is at another revision, so the browser
never decides on a stale plan. The route checks ``file_key`` against the plan; it cannot check ``workflow_id``,
because the Go ``ChunkPlanRequest`` does not carry it into the plan (adding it changes reviews_types.go and
workflow_reviews.go, owned by the gates task).
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, AbstractContextManager, asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool

from .journal import DecisionJournal, JournalUnavailable, PostgresDecisionJournal
from .routes import (
    PREFIX,
    SEND_STATUS,
    _check_workflow_id,
    analysis_publication_eligible,
    analysis_publication_retry,
    decision_view,
    lookup_view,
)
from .temporal_client import ReviewTemporal, SendError, TemporalReviewClient

try:
    from temporalio.exceptions import ApplicationError
except ImportError:  # pragma: no cover - temporalio is installed beside the Platform API
    ApplicationError = RuntimeError  # type: ignore[assignment,misc]

StoreOpener = Callable[[str], AbstractContextManager[Any]]
# Opens the context store (``get_generation`` and ``list_records``, as Intake's ContextStore has them) for a request.
RecordsOpener = Callable[[Request], AbstractAsyncContextManager[Any]]

# One text page holds whole chunks: at most ``limit`` (cap TEXT_PAGE_CHUNKS) and about TEXT_PAGE_CHARS characters of
# chunk text (the first chunk always fits; one chunk is at most the plan's 16,000-character ceiling).
TEXT_PAGE_CHUNKS = 200
TEXT_PAGE_CHARS = 1_000_000
RECORD_PAGE = 500  # the most /context/records (ContextStore.list_records) returns per read


@asynccontextmanager
async def _context_records(request: Request) -> AsyncIterator[Any]:
    """The context store behind ``/context/records``, chosen as that route chooses it (casebible_index.context.api).

    An app-bound ``context_store`` when the app has one, else a connection through Intake's platform login. Imported
    late so the Platform API starts without Intake. Effects: one connection, closed on exit.
    """
    existing = getattr(request.app.state, "context_store", None)
    if existing is not None:
        yield existing
        return
    from casebible_index.context.runtime import connect_context_store

    async with connect_context_store() as store:
        yield store


def text_page(
    plan: dict[str, Any], conversation_id: str, after_chunk: int, limit: int
) -> tuple[list[dict[str, Any]], bool, int]:
    """Choose one page of a conversation's chunks: whole chunks after ``after_chunk`` (a plan chunk ``index``).

    Inputs: the stored plan, the conversation, the cursor and the page size. Output: (the page's chunks in plan
    order, whether more chunks follow, the conversation's chunk count). Effects: none. A page stops at ``limit``
    chunks or once TEXT_PAGE_CHARS characters of chunk text are in it; it always holds at least one chunk.
    """
    chunks = sorted((c for c in plan["chunks"] if c["conversation_id"] == conversation_id), key=lambda c: c["index"])
    rest = [c for c in chunks if c["index"] > after_chunk]
    page: list[dict[str, Any]] = []
    size = 0
    for chunk in rest:
        if page and (len(page) >= limit or size + chunk["chars"] > TEXT_PAGE_CHARS):
            break
        page.append(chunk)
        size += chunk["chars"]
    return page, len(page) < len(rest), len(chunks)


async def read_turn_texts(store: Any, plan: dict[str, Any], turns: dict[int, dict[str, Any]]) -> dict[int, str]:
    """Read the published text of the given plan turns from the plan's own generation, checked against the plan.

    Inputs: an open context store, the stored plan (its matter/occurrence/version/generation pins, never the
    caller's) and the wanted turns keyed by ordinal. Output: ordinal -> text. Effects: ``get_generation`` once, then
    ``list_records`` pages of RECORD_PAGE from just before the lowest wanted ordinal to the highest (the template
    keeps a conversation's rows together, so this is about the conversation's own rows). Raises HTTPException 404 when
    the generation is gone, 409 when a record's native ID or text length differs from the plan's turn or a wanted
    turn is not in the generation, 503 when the store fails.
    """
    pins = (plan["matter_id"], plan["occurrence_id"], plan["version_id"], plan["generation_id"])
    found: dict[int, str] = {}
    last = max(turns)
    after = min(turns) - 1
    try:
        if await store.get_generation(*pins) is None:
            raise HTTPException(404, f"Context generation {plan['generation_id']} not found")
        while len(found) < len(turns):
            # Do not load unrelated turns beyond the last requested position.
            page = await store.list_records(*pins, after_ordinal=after, limit=min(RECORD_PAGE, last - after))
            for row in page["items"]:
                ordinal = row["ordinal"]
                turn = turns.get(ordinal)
                if turn is None:
                    continue
                text = row.get("content")
                if (
                    str(row.get("native_id")) != turn["native_id"]
                    or not isinstance(text, str)
                    or len(text) != turn["chars"]
                ):
                    raise HTTPException(
                        409, f"generation record {ordinal} does not match turn {ordinal} of plan {plan['plan_ref']}"
                    )
                found[ordinal] = text
            after = page.get("next_after_ordinal")
            if after is None or after >= last:
                break
    except HTTPException:
        raise
    except Exception as exc:  # ContextStoreError, driver and connection errors
        raise HTTPException(503, f"Context store: {type(exc).__name__}") from None
    missing = sorted(set(turns) - set(found))
    if missing:
        raise HTTPException(409, f"generation {plan['generation_id']} has no record for turns {missing[:5]}")
    return found


def _open_store(platform_store: str) -> AbstractContextManager[Any]:
    """Open the platform store as the Activity does (``open_store``); imported late so the API starts without it."""
    from server.temporal.package_chunk_plan_activities import open_store

    return open_store(platform_store)


def _review_brain() -> Any:
    """The Platform API's Brain reader for P3: BRAIN_BASE_URL and BRAIN_REVIEW_KEY_FILE (brain:read, brain:read_pii)."""
    from server.temporal.package_brain_activities import BrainClient

    return BrainClient.from_env(key_env="BRAIN_REVIEW_KEY_FILE")


def _require_identity(request: Request) -> None:
    """Refuse an unsigned caller with 403, as the pending list does."""
    if not getattr(request.state, "subject_uid", ""):
        raise HTTPException(403, "Reading a review needs a signed-in identity")


def read_plan(platform_store: str, plan_ref: str, opener: StoreOpener) -> tuple[dict[str, Any], int]:
    """Return the stored plan named by ``plan_ref`` and its stored revision number (first plan = 1).

    Inputs: ``namespace/database``, the ref, a store opener. Output: (plan document, revision). Effects: one SELECT,
    read-only: the revision is stored on the plan row when it is written (``PlanStore.put``: previous plan's revision
    + 1), so no chain walk (Surreal advisor review 2026-11-16; task surrealfix, Claude Code · Opus 5.5). Raises
    HTTPException 400 (malformed ref), 404 (not stored) or 503 (store unreachable or unconfigured). Pick it from the
    chunk-plan route; the Activity reads plans through ``PlanStore.read`` itself.
    """
    from server.temporal.package_chunk_plan_activities import PlanStore

    try:
        with opener(platform_store) as client:
            found = PlanStore(client).read(plan_ref)
            if found is None:
                raise HTTPException(404, f"No stored chunk plan {plan_ref}")
            return found
    except HTTPException:
        raise
    except Exception as exc:  # ApplicationError from the Activity module (bad ref, unconfigured store), driver errors
        kind = getattr(exc, "type", "") or type(exc).__name__
        status = 400 if kind == "ChunkPlanInvalid" else 503
        raise HTTPException(status, f"Chunk plan store: {kind}: {exc}") from None


def register_plan_routes(
    app: FastAPI,
    *,
    journal: Callable[[], DecisionJournal] = PostgresDecisionJournal.from_environment,
    opener: StoreOpener = _open_store,
    env: Callable[[], dict[str, str]] = lambda: dict(os.environ),
    temporal: Callable[[], ReviewTemporal] = TemporalReviewClient,
    brain: Callable[[], Any] = _review_brain,
    records: RecordsOpener = _context_records,
) -> None:
    """Add the chunk-plan and decision read-back routes to the Platform API.

    Register beside ``register_review_routes`` (before the Workbench SPA catch-all). Keyword arguments let tests pass
    a journal, a store opener and a context-records opener; production uses PostgreSQL, the platform SurrealDB login
    and Intake's context store.
    """

    def platform_store() -> str:
        from casebible_index.platform_connection import configured_platform_store

        try:
            return configured_platform_store(env())
        except RuntimeError as exc:
            raise HTTPException(503, str(exc)) from exc

    async def pinned_plan(file_key: str, plan_ref: str, revision: int | None) -> tuple[dict[str, Any], int]:
        """The stored plan, refused (409) unless it is this file's plan at the expected revision."""
        plan, number = await run_in_threadpool(read_plan, platform_store(), plan_ref, opener)
        if plan.get("file_key") != file_key:
            raise HTTPException(409, f"plan {plan_ref} is for another file than {file_key}")
        if revision is not None and revision != number:
            raise HTTPException(409, f"plan {plan_ref} is at revision {number}, not {revision}")
        return plan, number

    @app.get(PREFIX + "/runs/{workflow_id}/chunk-plan/text", tags=["review"])
    async def chunk_plan_text(
        workflow_id: str,
        request: Request,
        file_key: str = Query(max_length=512),
        plan_ref: str = Query(max_length=128),
        conversation_id: str = Query(min_length=1, max_length=512),
        revision: int | None = Query(default=None, ge=1),
        after_chunk: int = Query(default=-1, ge=-1),
        limit: int = Query(default=50, ge=1, le=TEXT_PAGE_CHUNKS),
    ) -> dict[str, Any]:
        """Return the real text of one conversation of a stored P2 plan: its chunks rebuilt, and the turns they hold.

        Inputs: the plan pins the plan route checks (run, ``file_key``, ``plan_ref``, optional ``revision``), the
        ``conversation_id`` (a plan chunk's or turn's), and the page cursor ``after_chunk`` (the last chunk ``index``
        already read, -1 to start) with ``limit`` chunks per page (default 50, at most 200, and about 1,000,000
        characters). Any signed-in caller may read. Output: ``chunks`` (``chunk_id``, ``index``, ``segment_id``,
        ``text``, ``pieces``) and ``turns`` (``ordinal``, ``position``, ``role``, ``text``) of the page in plan order,
        the conversation's ``turn_count`` and ``chunk_count``, and ``next_after_chunk`` (None on the last page).
        Offsets are Unicode code points. Effects: one plan SELECT, then reads of the plan's own generation; nothing is
        written and no text goes into the plan. 404 when no plan, generation or such conversation; 409 when the plan
        pins differ or the generation's text no longer matches the plan; 503 when a store is unavailable.
        """
        from server.context_chunks.package_plan import PlanInputError, rebuild_chunk, turn_positions

        _require_identity(request)
        _check_workflow_id(workflow_id)
        plan, number = await pinned_plan(file_key, plan_ref, revision)
        page, more, chunk_count = text_page(plan, conversation_id, after_chunk, limit)
        conversation_turns = [t for t in plan["turns"] if t["conversation_id"] == conversation_id]
        if not chunk_count or not conversation_turns:
            raise HTTPException(404, f"plan {plan_ref} has no conversation {conversation_id}")
        positions = turn_positions(plan["turns"])
        by_ordinal = {t["ordinal"]: t for t in conversation_turns}
        wanted = {o for chunk in page for o in chunk["turn_ordinals"]}
        if not wanted:  # after_chunk is past the conversation's last chunk
            texts: dict[int, str] = {}
        else:
            if not wanted <= by_ordinal.keys():
                raise HTTPException(409, f"plan {plan_ref} names turns its conversation does not hold")
            async with records(request) as store:
                texts = await read_turn_texts(store, plan, {o: by_ordinal[o] for o in wanted})
        chunks = []
        for chunk in page:
            try:
                text, pieces = rebuild_chunk(chunk, texts)
            except PlanInputError as exc:
                raise HTTPException(409, str(exc)) from None
            for piece in pieces:
                piece["position"] = positions[piece["ordinal"]]
            chunks.append(
                {
                    "chunk_id": chunk["chunk_id"],
                    "index": chunk["index"],
                    "segment_id": chunk["segment_id"],
                    "chars": chunk["chars"],
                    "text": text,
                    "pieces": pieces,
                }
            )
        return {
            "workflow_id": workflow_id,
            "plan_ref": plan["plan_ref"],
            "plan_revision": number,
            "file_key": plan["file_key"],
            "generation_id": plan["generation_id"],
            "conversation_id": conversation_id,
            "offset_unit": "unicode_code_point",
            "turn_count": len(conversation_turns),
            "chunk_count": chunk_count,
            "after_chunk": after_chunk,
            "next_after_chunk": page[-1]["index"] if more and page else None,
            "chunks": chunks,
            "turns": [
                {
                    "ordinal": t["ordinal"],
                    "position": positions[t["ordinal"]],
                    "role": t["role"],
                    "text": texts[t["ordinal"]],
                }
                for t in conversation_turns
                if t["ordinal"] in texts
            ],
        }

    @app.get(PREFIX + "/runs/{workflow_id}/chunk-plan", tags=["review"])
    async def chunk_plan(
        workflow_id: str,
        request: Request,
        file_key: str = Query(max_length=512),
        plan_ref: str = Query(max_length=128),
        revision: int | None = Query(default=None, ge=1),
    ) -> dict[str, Any]:
        """Return one stored P2 chunk plan at its exact revision, for the review screen.

        Inputs: the package run in the path; ``file_key`` and ``plan_ref`` (both from the run's pending review);
        optional ``revision`` (the plan revision the caller expects). Any signed-in caller may read. Output: the
        lossless plan (``chunks`` with turn range, offsets, speakers and dates, ``segments``, ``turns``, ``basis``,
        ``corrections``, ``plan_ref``, ``digest``) plus ``plan_revision``, and every turn's ``position`` (stored, or
        derived for a plan written before positions were stored). Effects: read-only store SELECTs. 404 when
        no such plan, 409 when ``file_key`` is not this plan's file or ``revision`` is not its revision. Readable
        while the run is still waiting at P2; pick the decision routes to answer it.
        """
        _require_identity(request)
        _check_workflow_id(workflow_id)
        from server.context_chunks.package_plan import turn_positions

        plan, number = await pinned_plan(file_key, plan_ref, revision)
        # A plan stored before 2026-11-23 has no turn ``position``; the answer adds the same value the planner now
        # stores (turn_positions), so every caller can show conversation positions. Stored plans are not changed.
        if any("position" not in t for t in plan.get("turns", [])):
            positions = turn_positions(plan["turns"])
            plan = {**plan, "turns": [{**t, "position": positions[t["ordinal"]]} for t in plan["turns"]]}
        return {**plan, "plan_revision": number, "workflow_id": workflow_id}

    @app.get(PREFIX + "/runs/{workflow_id}/held-batch", tags=["review"])
    async def held_batch(
        workflow_id: str,
        request: Request,
        batch_key: str = Query(max_length=128),
        after_document: int = Query(-1, ge=-1),
        limit: int | None = Query(None, ge=1),
    ) -> dict[str, Any]:
        """P3: read one page of a package run's held Brain batch, each candidate tied to its native turn and role.

        Inputs: the package run in the path and ``batch_key`` (from the run's pending P3 review or its progress);
        ``after_document`` (the previous page's ``next_after_document``, -1 to start) and ``limit`` (candidates per
        page, default ``held_batch.PAGE_CANDIDATES``). A page holds whole recorded documents; page with
        ``next_after_document`` until it is null to read every held candidate.
        Any signed-in caller may read; only Matt decides, through ``candidate-decision``. Output: the file and its
        source and plan pins, the S3c counts (left behind, unsent for no source time), the applied P3 decision or the
        run's live state, and per recorded document its chunk and held candidates (span, review overlay, quote with
        the review key's brain:read_pii) with ``source`` (the native turns the span covers, their roles, and
        ``generated`` when a role is not a person's) and, after a decision, ``p3``. Effects: one journal SELECT, a
        Temporal query only while no decision is applied, one plan SELECT, Brain GETs; read-only. A decided batch is
        read from the decision store, so it outlives Temporal's history. 404 when the run or batch is unknown, 409
        when the plan or a document does not match the record, 503 when a store or the Brain is unavailable.
        """
        from server.review.held_batch import PAGE_CANDIDATES, read_held_batch, record_from_decision, record_from_progress

        _require_identity(request)
        _check_workflow_id(workflow_id)
        row: dict[str, Any] | None = None
        try:
            row = await journal().latest_applied(workflow_id, "candidates", batch_key)
        except JournalUnavailable as exc:
            log_note = f"decision store unavailable: {exc}"
        else:
            log_note = ""
        record = record_from_decision(row, batch_key)
        state: dict[str, Any] | None = None
        if record is None:
            try:
                progress = await temporal().progress(workflow_id)
            except SendError as exc:
                detail = exc.message + (f"; {log_note}" if log_note else "")
                raise HTTPException(SEND_STATUS.get(exc.kind, 503), detail) from None
            record, state = record_from_progress(progress, batch_key)
            row = None
        store = platform_store()

        def read() -> dict[str, Any]:
            try:
                client = brain()
            except (ApplicationError, RuntimeError) as exc:  # BrainStageUnconfigured names the missing setting
                raise HTTPException(503, f"Brain review reader: {exc}") from None
            try:
                return read_held_batch(record, workflow_id, store, opener, client, decision=row, state=state,
                                       after_document=after_document, candidate_budget=limit or PAGE_CANDIDATES)
            except HTTPException:
                raise
            except (ApplicationError, RuntimeError, ValueError) as exc:  # Brain refusals, transport, bad answers
                raise HTTPException(503, f"Brain held read: {type(exc).__name__}: {exc}") from None

        return await run_in_threadpool(read)

    @app.get(PREFIX + "/decisions/{decision_id}", tags=["review"])
    async def decision_readback(decision_id: str, request: Request) -> dict[str, Any]:
        """Return one stored review decision with its delivery state, for the signed-in owner's browser.

        Inputs: the decision ID a decision route returned. Any signed-in caller may read. Output: the decision view
        (``delivery_state``, ``outcome``, ``error``, ``retry``) merged with the stored decision (``file_key`` or
        ``batch_key``, ``revision``, ``actor_*``, ``stored_at``, ``payload`` as sent). Effects: one journal SELECT.
        404 when not stored, 503 when the store is unavailable. The tailnet ``/v1/reviews/decisions/{id}`` lookup
        serves the workflow; people use this one.
        """
        _require_identity(request)
        try:
            stored = await journal().get(decision_id)
        except JournalUnavailable as exc:
            raise HTTPException(503, f"Decision store unavailable: {exc}") from None
        if stored is None:
            raise HTTPException(404, f"No stored review decision {decision_id}")
        view = {**decision_view(stored), **lookup_view(stored)}
        if analysis_publication_eligible(view):
            try:
                publication = await temporal().analysis_publication_status(decision_id)
            except SendError as exc:
                publication = {"state": "unavailable", "error": exc.message}
            if publication["state"] in {"not_scheduled", "failed", "timed_out", "terminated", "canceled"}:
                publication["retry"] = analysis_publication_retry(decision_id)
            view["analysis_publication"] = publication
        return view
