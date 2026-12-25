"""Human review of a single mention. Does not edit Reference or decide a claim."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from server.analysis.chat_claim_runs import analysis_connection, key
from server.analysis.chat_person_matches import registry, resolve_mentions
from server.api.chat_claim_review import Owner, MessageStretchCandidate, _checked_id, _read_candidate
from server.temporal.package_analysis_projection import _checked_query, record_id


class MentionReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    expected: str = Field(pattern=r"^[0-9a-f]{64}$")
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    choice: Literal["link", "separate", "defer"]
    person_id: str | None = None
    role: Literal["actor", "subject", "recipient", "speaker", "reporter", "incidental"] | None = None


def _view(db, row):
    previous = db.query("SELECT payload.person_reviews AS history, payload.person_association.version AS scan, status, payload.review_request != NONE AS busy "
                        "FROM ONLY $id", {"id": _checked_id(row.id)}).first()
    if not previous:
        raise HTTPException(404, "Missing candidate")
    history = previous.get("history") or []
    span = row.citation.spans[0]
    entries = resolve_mentions(row.exact_text, span.start, [m.model_dump() for m in row.mentions or []], registry(db))
    from server.analysis.chat_claim_runs import mention_ref
    for entry in entries:
        entry["source_span_ref"] = mention_ref(row.id, row.citation.version_id, entry["start"], entry["end"])
    stamp = key([row.id, row.citation.model_dump(mode="json"), row.exact_text, entries, history])
    return dict(expected=stamp, items=entries, history=history, scanned=bool(previous.get("scan")),
                editable=previous["status"] in ("pending", "deferred") and not previous["busy"])


def _chat(row):
    if isinstance(row, MessageStretchCandidate) or row.source_role not in {"user", "human"} or len(row.citation.spans) != 1:
        raise HTTPException(422, "Choose one human chat passage")
    return row


def _review(row, body, subject):
    with analysis_connection() as db:
        view = _view(db, row)
        request = body.model_dump(mode="json")
        for old in view["history"]:
            if old["request_id"] == request["request_id"]:
                if old["subject"] == subject and all(old.get(k) == v for k, v in request.items()):
                    return view
                raise HTTPException(409, "Request key already used")
        if not view["editable"] or view["expected"] != body.expected:
            raise HTTPException(409, "Candidate or identity changed. Refresh the passage.")
        entry = next((m for m in view["items"] if (m["start"], m["end"]) == (body.start, body.end)), None)
        if not entry or entry["exclamation"]:
            raise HTTPException(409, "The mention has changed")
        option = next((o for o in entry["options"] if o["person_id"] == body.person_id), None)
        if (body.choice == "link" and not option) or (body.choice != "link" and (body.person_id is not None or body.role is not None)):
            raise HTTPException(422, "Choose an available identity and role only for a link")
        action = dict(request, subject=subject, at=datetime.now(timezone.utc).isoformat(),
                      spelling=entry["text"], selected=option)
        _checked_query(db, """
          UPDATE $cid SET payload.person_reviews = array::append(payload.person_reviews ?? [], $entry)
          WHERE status IN ['pending','deferred'] AND payload.review_request = NONE
            AND array::len(payload.person_reviews ?? []) = $prior_count
            AND exact_text = $quote
            AND (IF !$require_person { true } ELSE { (SELECT VALUE id FROM ONLY $person_target WHERE
                review_status='approved' AND requires_human_review=false AND ref_rev=$revision
                AND retired=false AND merged_into=NONE) != NONE })
        """, {"cid": _checked_id(row.id), "entry": action, "prior_count": len(view["history"]),
              "quote": row.exact_text, "require_person": bool(option), "person_target": record_id("person", body.person_id) if option else None,
              "revision": option["revision"] if option else None})
        result = _view(db, row)
        if not any(x["request_id"] == action["request_id"] and x["subject"] == subject
                   and x["expected"] == action["expected"] and x["choice"] == action["choice"]
                   and x["start"] == body.start and x["end"] == body.end and x.get("person_id") == action["person_id"] for x in result["history"]):
            raise HTTPException(409, "Review was not saved. Reopen the candidate.")
        return result


def register_person_review(router, open_candidate):
    path = "/review/candidates/{candidate_id}/person-matches"

    @router.get(path, operation_id="chatPersonMatches")
    def matches(candidate_id: str, actor: Owner) -> dict:
        row = _chat(_read_candidate(candidate_id))
        with analysis_connection() as db:
            return _view(db, row)

    @router.post(path, operation_id="reviewChatPersonMatch")
    async def review(candidate_id: str, body: MentionReview, actor: Owner) -> dict:
        if actor.is_test:
            raise HTTPException(403, "Owner review required")
        row = _chat(await open_candidate(candidate_id, actor))
        return await asyncio.to_thread(_review, row, body, actor.subject)

    from server.api.chat_associations import register_associations
    from server.api.chat_person_groups import register_groups
    register_groups(router)
    register_associations(router)
