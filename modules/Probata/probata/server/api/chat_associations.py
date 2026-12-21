"""Bounded, opt-in scan of existing draft mentions. No LLM or graph writes.

Only scan explicitly configured extraction runs. Cache offset references and
suggestion IDs, never quoted text. Review reopens the source independently.
"""
from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import APIRouter, HTTPException

from server.analysis.chat_claim_runs import analysis_connection, key
from server.analysis.chat_person_matches import exclamations, registry, resolve_mentions
from server.api.chat_claim_review import Owner
from server.temporal.package_analysis_projection import _checked_query

log = logging.getLogger(__name__)
SCOPE = """
    source_kind='ai_conversation' AND source_role IN ['user','human']
    AND status IN ['pending','deferred'] AND payload.review_request=NONE
    AND array::len(payload.citation.spans ?? [])=1 AND extraction_run_id IN $runs
"""


def _settings():
    runs = sorted({s.strip() for s in os.getenv("CHAT_ASSOCIATION_RUNS", "").split(",") if s.strip()})
    batch = int(os.getenv("CHAT_ASSOCIATION_BATCH", "10"))
    interval = int(os.getenv("CHAT_ASSOCIATION_INTERVAL_SECONDS", "60"))
    if batch <= 0 or interval <= 0:
        raise ValueError("Invalid association schedule")
    return runs, batch, interval


def _version(people):
    return key(["person-suggestions-v1", people, exclamations(),
                os.getenv("CHAT_PERSON_MIN_CHARS"), os.getenv("CHAT_PERSON_SIMILARITY")])


def _proposal(row, people, version):
    payload = row["payload"]
    span = payload["citation"]["spans"][0]
    entries = resolve_mentions(row["exact_text"], span["start"], payload.get("mentions") or [], people)
    items = []
    for m in entries:
        options = [{k: o[k] for k in ("person_id", "revision", "score", "basis")} for o in m["options"]]
        state = ("exclamation" if m["exclamation"] else "ambiguous" if len(options)>1
                 else "suggested" if options else "unresolved")
        items.append(dict(start=m["start"], end=m["end"], state=state, options=options))
    return dict(version=version, items=items)


WRITE = """
    UPDATE $cid SET payload.person_association=$proposal WHERE """ + SCOPE + """
    AND exact_text=$quote AND payload.citation=$citation
    AND (payload.mentions ?? [])=$mentions
    AND (payload.person_association.version ?? '')!=$version RETURN VALUE id
"""


def _tick():
    runs, batch, _ = _settings()
    if not runs:
        return 0
    with analysis_connection() as db:
        people = registry(db)
        version = _version(people)
        args = dict(runs=runs, version=version, batch=batch)
        rows = list(db.query("""
            SELECT id, exact_text, payload.citation, payload.mentions FROM analysis_candidate
            WHERE """ + SCOPE + """
            AND (payload.person_association.version ?? '')!=$version ORDER BY id LIMIT $batch
        """, args).rows())
        count = 0
        for row in rows:
            saved = _checked_query(db, WRITE, dict(args, cid=row["id"], quote=row["exact_text"],
                citation=row["payload"]["citation"], mentions=row["payload"].get("mentions") or [],
                proposal=_proposal(row, people, version)))
            if not saved:
                continue  # Another scan or a human decision won the race.
            count += 1
        return count


def register_associations(router):
    health = {"last_scan": None, "error": None}

    async def scan(interval):
        from datetime import datetime, timezone
        while True:
            try:
                count = await asyncio.to_thread(_tick)
                health.update(saved=count, last_scan=datetime.now(timezone.utc).isoformat(), error=None)
            except Exception as exc:
                health.update(error=type(exc).__name__)
                log.warning("Person association scan failed (%s)", type(exc).__name__)
            await asyncio.sleep(interval)

    @asynccontextmanager
    async def lifespan(app):
        runs, _, interval = _settings()
        task = asyncio.create_task(scan(interval)) if runs else None
        try:
            yield
        finally:
            if task:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    child = APIRouter(lifespan=lifespan)

    @child.get("/review/person-associations", operation_id="personAssociationStatus")
    def status(extraction_run_id: str, actor: Owner) -> dict:
        runs, batch, interval = _settings()
        if extraction_run_id not in runs:
            raise HTTPException(404, "This run is outside the configured association scan")
        with analysis_connection() as db:
            version = _version(registry(db))
            rows = db.query("SELECT id, payload.person_association AS proposal FROM analysis_candidate WHERE "
                            + SCOPE + " ORDER BY id", {"runs":[extraction_run_id]}).rows()
            items = []
            for row in rows:
                proposal = row.get("proposal") or {}
                cid = str(row["id"].id)
                ready = proposal.get("version") == version
                items.append(dict(candidate_id=cid, ready=ready, items=proposal["items"] if ready else [],
                                  source=f"/v1/review/candidates/{cid}",
                                  review=f"/v1/review/candidates/{cid}/person-matches"))
        return dict(health=health.copy(), batch=batch, interval_seconds=interval, items=items)


    @child.get("/review/person-inbox", operation_id="chatPersonInbox")
    def inbox(actor: Owner) -> dict:
        from server.analysis.chat_person_matches import context
        runs, _, _ = _settings()
        result = dict(enabled=bool(runs), entries=[], scanned=0, eligible=0, error=health["error"])
        if not runs:
            return result
        with analysis_connection() as db:
            version = _version(registry(db))
            rows = db.query("""
                SELECT id, exact_text, payload.citation.spans[0].start AS base_offset,
                       payload.person_reviews AS reviews, payload.person_association AS proposal
                FROM analysis_candidate WHERE """ + SCOPE + " ORDER BY id", {"runs": runs}).rows()
            for row in rows:
                result["eligible"] += 1
                proposal = row.get("proposal") or {}
                if proposal.get("version") != version:
                    continue
                result["scanned"] += 1
                reviewed = {(v["start"], v["end"]): v["choice"] for v in row.get("reviews") or []}
                for item in proposal["items"]:
                    start, end = item["start"], item["end"]
                    decision = reviewed.get((start, end))
                    if decision in {"link", "separate"} or item["state"] == "exclamation":
                        continue
                    left, right = start-row["base_offset"], end-row["base_offset"]
                    text = row["exact_text"]
                    if not 0 <= left < right <= len(text):
                        continue
                    result["entries"].append(dict(candidate_id=str(row["id"].id), start=start, end=end,
                        state="deferred" if decision == "defer" else item["state"], choices=len(item["options"]),
                        text=text[left:right], **context(text, left, right)))
        priority = {"ambiguous": 0, "unresolved": 1, "deferred": 2, "suggested": 3}
        result["entries"].sort(key=lambda e: priority.get(e["state"], len(priority)))
        return result

    router.include_router(child)
