"""Retrieve indexed SMS candidates, reopen their threads and classify saved meanings."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
import re
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from server.api.task_routes import resolve_tasks
from server.analysis.search_intent import plan_question, words
from server.api.sms_routes import _sql, message_context


# ---------------------------------------------------------------------------
# Configuration: every value resolves from runtime settings; nothing hardcoded.
# ---------------------------------------------------------------------------

# Stage 0 utilities: Damerau-Levenshtein distance (<= 2) fuzzy lexical matching.
# ---------------------------------------------------------------------------

_TOKEN = re.compile(r"[A-Za-z0-9']+")


def damerau_levenshtein(a: str, b: str) -> int:
    """Damerau-Levenshtein distance between two strings (transposition-aware).

    Used by :func:`fuzzy_token_match` so misspellings such as ``faggot``
    <-> ``fagget`` / ``faggott`` are recalled with distance <= 2.
    """
    if a == b:
        return 0
    la, lb = len(a), len(b)
    if la == 0:
        return lb
    if lb == 0:
        return la
    prev = list(range(lb + 1))
    cur = [0] * (lb + 1)
    for i in range(1, la + 1):
        cur[0] = i
        ai = a[i - 1]
        for j in range(1, lb + 1):
            cost = 0 if ai == b[j - 1] else 1
            cur[j] = min(
                prev[j] + 1,        # deletion
                cur[j - 1] + 1,     # insertion
                prev[j - 1] + cost,  # substitution
            )
            if i > 1 and j > 1 and ai == b[j - 2] and a[i - 2] == b[j - 1]:
                cur[j] = min(cur[j], prev[j - 2] + 1)  # transposition
        prev, cur = cur, prev
    return prev[lb]


def _tokens(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN.findall(text or "")]


def fuzzy_token_match(query: str, text: str, max_distance: int = 2) -> bool:
    """True if any query token is within Damerau-Levenshtein distance
    ``max_distance`` of any text token.

    Misspellings and typos (e.g. ``faggot`` <-> ``fagget`` / ``faggott``) are
    always recalled alongside semantic HNSW paraphrases. Benign unrelated words
    are rejected.
    """
    if max_distance < 0:
        return False
    qt = _tokens(query)
    tt = _tokens(text)
    if not qt or not tt:
        return False
    for q in qt:
        for t in tt:
            if abs(len(q) - len(t)) > max_distance:
                continue
            if damerau_levenshtein(q, t) <= max_distance:
                return True
    return False


# ---------------------------------------------------------------------------
# Pydantic models.
# ---------------------------------------------------------------------------

class PrecisionSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=4096)
    positive_criteria: str | None = None
    exclusion_criteria: str | None = None
    ontology_class_id: str | None = None
    sender: str | None = None
    recipient: str | None = None
    date_from: str | None = None
    date_to: str | None = None
    include_quotes: bool = False
    context_turns: int = Field(default=3, ge=0, le=10)
    fuzzy_edit_distance: int = Field(default=2, ge=0, le=5)
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=50, ge=1, le=200)
    escalate_unclear: bool = True


class OntologyClassRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    class_id: str = Field(min_length=1, max_length=256)
    name: str = Field(min_length=1, max_length=256)
    description: str | None = None
    kind: str | None = Field(default=None, max_length=64)
    domain: str | None = None
    positive_criteria: str | None = None
    exclusion_criteria: str | None = None
    surface_hints: str | None = None
    fuzzy_match: bool = True
    required_scope: str | None = None
    sender: str | None = None
    recipient: str | None = None
    date_from: str | None = None
    date_to: str | None = None
    aliases: list[str] = Field(default_factory=list, max_length=20)
    variants: list[str] = Field(default_factory=list, max_length=20)
    references: list[str] = Field(default_factory=list)
    temporal_axes: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Stage 1: candidate retrieval (reuse the unified_search 3-lane hybrid RRF).
# ---------------------------------------------------------------------------

def _owner(request: Request) -> None:
    """Owner check, same pattern as unified_search.py."""
    from propria_containerkit.membership_api import is_owner

    if not is_owner(getattr(request.state, "subject_uid", ""), getattr(request.state, "principal", "")):
        raise HTTPException(403, "Precision search is available to the Propria owner")


def _parse_iso(value: str) -> datetime:
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _apply_deterministic_filters(
    rows: list[dict[str, Any]],
    sender: str | None,
    recipient: str | None,
    date_from: str | None,
    date_to: str | None,
) -> list[dict[str, Any]]:
    """ADR-0101 attribution filters applied before scoring."""
    if not any((sender, recipient, date_from, date_to)):
        return rows
    out: list[dict[str, Any]] = []
    for row in rows:
        source = row.get("source_ref") or {}
        row_sender = str(source.get("sender") or row.get("sender") or "")
        addresses = [*(row.get("recipients") or []), *(row.get("recipient_ids") or [])]
        row_date = str(source.get("date") or row.get("date") or "")
        if sender and sender.casefold() not in {row_sender.casefold(), str(row.get("sender_id")).casefold()}:
            continue
        if recipient and recipient.casefold() not in {str(value).casefold() for value in addresses if value}:
            continue
        if date_from or date_to:
            try:
                msg_date = _parse_iso(row_date)
            except ValueError:
                continue
            if date_from and msg_date < _parse_iso(date_from):
                continue
            if date_to and msg_date > _parse_iso(date_to):
                continue
        out.append(row)
    return out


async def _stage1_candidates(request: Request, body: PrecisionSearchRequest, rule: dict, keywords: list[str], hints: list[str]) -> tuple[list, dict]:
    from server.api.unified_search import message_result, _rrf_fuse, search
    from server.api.sms_routes import NORMALIZED_TIMELINE_COLUMNS, _timeline_items

    terms = list(keywords)
    hints = [*rule.get("aliases", []), *hints]
    if rule.get("surface_hints"):
        # Native ontology seeds use semicolons; saved legacy rules use commas.
        hints.extend(x.strip() for x in re.split(r"[;,]", rule["surface_hints"]) if x.strip())
    distance = body.fuzzy_edit_distance if rule.get("fuzzy_match", True) else 0
    variants = set(rule.get("variants", []))
    if distance:
        for term in terms:
            for token in _tokens(term):
                if 4 <= len(token) <= 24:
                    variants.update(token[:i] + token[i:i+2][::-1] + token[i+2:] for i in range(len(token)-1))
                    variants.update(token[:i] + token[i+1:] for i in range(len(token)))
                    variants.update(token[:i] + v + token[i+1:] for i, c in enumerate(token)
                                    if c in "aeiou" for v in "aeiou" if v != c)
    # Bound only generated spelling variants, preserving explicit and reference terms.
    extra = list(dict.fromkeys([*terms, *rule.get("variants", []), *hints, *sorted(variants)]))
    extra = [term for term in extra if term != body.query]
    cap = 500
    page = await search(request, request.state.subject_uid, body.query, "hybrid", cap, "analysis", "good")
    status = page["scope_status"]
    if not status.get("messages", {}).get("available"):
        raise HTTPException(503, "Message index unavailable")
    # Keep the retrieval pool stable across result pages. Project only ranking
    # and filter columns until the page is selected, then resolve its source pins.
    columns = "id, date, direction, body"
    if body.sender:
        columns += ", sender AS sender_id, sender.name ?? sender.normalized_value ?? type::string(sender) AS sender"
    if body.recipient:
        columns += ", recipients AS recipient_ids, recipients.normalized_value AS recipients"
    specified = set(terms) | set(hints) | set(rule.get("variants", []))
    checked = [body.query, *(t for i, t in enumerate(extra) if i < 24 or t in specified)]
    lists, indirect, counts = [], {}, []
    for term in checked:
        # Use the same full-text index as the SMS reader. Follow every page
        # even when one surface has many more matches than the requested page.
        offset = 0
        rows = []
        while True:
            batch, = await _sql(
                f"SELECT {columns} FROM message WHERE body @1@ $term ORDER BY date, id LIMIT 1000 START $offset",
                term=term, offset=offset,
            )
            size = len(batch)
            offset += size
            if term != body.query and term not in specified:
                batch = [r for r in batch if fuzzy_token_match(term, r.get("body") or "", 0)]
            rows.extend(batch)
            if size < 1000:
                break
        counts.append({"term": term, "index_hits": offset, "retained": len(rows)})
        for r in rows:
            r["match"] = "body" if term == body.query else "variant" if term in variants else "alias"
        if term == body.query or term in terms:
            lists.append(rows)
        else:
            for row in rows:
                indirect.setdefault(row["id"], row)
    # One candidate per source. A hint can add recall but never another ranking vote.
    direct = _rrf_fuse(*lists)
    for row in direct:
        indirect.pop(row["id"], None)
    weights = Counter(words(body.query))
    from server.analysis.behavioral.search_review import owner_mention

    incoming = bool(re.search(r"\b(?:me|my|mine)\b", body.query, re.I) and
                    re.search(r"\b(?:he|she|they)\b", body.query, re.I))

    def relevance(row):
        # A counterpart addressing the owner is a retrieval cue, not a verdict.
        # Rank utterances with surrounding words ahead of isolated tokens.
        # Preserve both directions and every candidate for contextual review.
        text = row.get("body") or ""
        tokens = _tokens(text)
        literal = sum(weights[t] for t in set(tokens))
        received = incoming and row.get("direction") == "received"
        addressed = received and bool(owner_mention(text))
        initial = received and bool(tokens) and tokens[0] in weights
        return (-int(bool(literal)), -int(addressed), -int(received), -literal,
                -int(initial and len(tokens) > 1), -int(initial),
                len(tokens) if literal and incoming else 0)

    direct.sort(key=relevance)
    candidates = _apply_deterministic_filters([*direct, *indirect.values()], body.sender, body.recipient,
                                               body.date_from, body.date_to)
    selected = candidates[body.offset:body.offset + body.limit]
    if selected:
        full, = await _sql(
            f"SELECT {NORMALIZED_TIMELINE_COLUMNS} FROM $ids.map(|$id| type::record($id))",
            ids=[r["id"] for r in selected],
        )
        hydrated = {r["id"]: message_result(r) for r in _timeline_items(full)}
        for row in selected:
            record = hydrated.get(row["id"])
            if not record or any(row.get(k) != record.get(k) for k in ("date", "direction", "body")):
                raise HTTPException(409, "Message changed while searching. Run the search again.")
            row.update({**record, "match": row["match"], "score": row.get("score")})
    for row in selected:
        row["evidence_promoted"] = False
        row["context"] = await message_context(row["id"], body.context_turns) if body.context_turns else []
    return selected, {"complete": False, "scope_status": status, "candidate_pool": len(candidates), "offset": body.offset,
                      "more": len(candidates) > body.offset + body.limit,
                      "terms_checked": checked, "terms_skipped": len(extra) + 1 - len(checked),
                      "term_counts": counts, "page_size": len(selected),
                      "per_term_limit": None, "scope": "Indexed SMS only. Related chat and claims are separate.",
                      "related": [r for r in page["items"] if not str(r["id"]).startswith("message:")]}


def _item_id(row: dict[str, Any]) -> str:
    return row.get("id") or row.get("path") or ""


def _candidate_text(row: dict[str, Any], request: str = "") -> str:
    def turn(item):
        return {"direction": item.get("direction"), "body": item.get("body")}

    # Use the reader's exact order even at thread boundaries and tied timestamps.
    turns = row.get("context") or []
    anchor = next((i for i, item in enumerate(turns) if item["id"] == row["id"]), None)
    context = [] if anchor is None else [
        {**turn(item), "relative_turn": i - anchor}
        for i, item in enumerate(turns) if i != anchor
    ]
    from server.analysis.behavioral.search_review import owner_mention

    target = {**turn(row), "relative_turn": 0}
    if name := owner_mention(row.get("body") or ""):
        target["account_owner_name_in_target"] = name
    participants = {k: row.get(k) for k in ("sender", "recipients")}
    if set(_tokens(request)) & set(_tokens(" ".join(str(v or "") for v in participants.values()))):
        target.update(participants)
    return json.dumps({"request": request, "context": context, "TARGET": target}, ensure_ascii=False)


# Stage 3: custom ontology_class CRUD (existing SCHEMAFULL SurrealDB table).
# ---------------------------------------------------------------------------

_BASE_FIELDS = {"class_id", "name", "description", "kind", "domain", "references", "temporal_axes"}


async def _classes(class_id: str | None = None) -> list[dict]:
    where = "search_rule != NONE AND search_rule.hidden != true"
    if class_id is not None:
        where += " AND class_id = $key"
    rows, = await _sql(
        f"SELECT * OMIT id FROM ontology_class WHERE {where} ORDER BY class_id",
        **({"key": class_id} if class_id is not None else {}),
    )
    return [{**{k: v for k, v in row.items() if k in _BASE_FIELDS},
             **{k: v for k, v in row["search_rule"].items() if k in OntologyClassRequest.model_fields.keys() - _BASE_FIELDS}}
            for row in rows]


async def load_search_class(class_id: str) -> dict:
    rows = await _classes(class_id)
    if not rows:
        raise HTTPException(404, "Search class not found")
    return rows[0]


def rule_snapshot(rule: dict) -> dict:
    payload = json.dumps(rule, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return {"rule_revision": hashlib.sha256(payload.encode()).hexdigest(), "definition": rule}


async def _save_class(body: OntologyClassRequest, *, edit: bool) -> dict:
    data = body.model_dump(include=_BASE_FIELDS, exclude_none=True)
    data["search_rule"] = body.model_dump(exclude=_BASE_FIELDS, exclude_none=True)
    statement = ("UPDATE ontology_class CONTENT $data WHERE class_id = $key AND search_rule != NONE RETURN AFTER"
                 if edit else "CREATE ontology_class CONTENT $data RETURN AFTER")
    if edit:
        await load_search_class(body.class_id)
    elif await _classes(body.class_id):
        raise HTTPException(409, "Search class already exists")
    rows, = await _sql(statement, key=body.class_id, data=data)
    if not rows:
        raise HTTPException(409, "Class was not saved")
    return await load_search_class(body.class_id)


async def ontology_class_get(class_id: str, request: Request) -> dict:
    _owner(request)
    return await load_search_class(class_id)


async def ontology_class_edit(class_id: str, body: OntologyClassRequest, request: Request) -> dict:
    _owner(request)
    if class_id != body.class_id:
        raise HTTPException(422, "Class identifier cannot change")
    return await _save_class(body, edit=True)


async def ontology_class_remove(class_id: str, request: Request) -> dict:
    _owner(request)
    await load_search_class(class_id)
    rows, = await _sql("UPDATE ontology_class SET search_rule.hidden = true "
                       "WHERE class_id = $key AND search_rule != NONE RETURN class_id", key=class_id)
    return {"removed": bool(rows)}


async def search_context(request: Request, anchor: str, radius: int = 3) -> dict:
    _owner(request)
    return {"anchor": anchor, "items": await message_context(anchor, radius)}


async def precision_search(body: PrecisionSearchRequest, request: Request) -> dict[str, Any]:
    """POST /v1/search/precision — natural-language precision search with
    decision-model exclusion and custom ontology classes."""
    _owner(request)

    rule = await load_search_class(body.ontology_class_id) if body.ontology_class_id else {}
    definitions, keywords, packs, hints = await plan_question(body.query, rule)
    positive = body.query.strip()
    if not positive:
        raise HTTPException(422, "Enter a question")
    if criteria := body.positive_criteria or rule.get("positive_criteria") or rule.get("description") or rule.get("name"):
        positive += " Include when " + criteria
    exclusion = body.exclusion_criteria or rule.get("exclusion_criteria")
    # Reference definitions are screening metadata. Only owner-selected criteria
    # and the complete question can change the meaning of a search.
    body = body.model_copy(update={k: rule[k] for k in ("sender", "recipient", "date_from", "date_to")
                                   if rule.get(k) and not getattr(body, k)})
    candidates, coverage = await _stage1_candidates(request, body, rule, keywords, hints)

    from server.analysis.behavioral.search_review import review_page
    route_names = ["search-plan", "search-synthesis", "search-decision", "search-span"]
    if body.escalate_unclear:
        route_names.append("search-verify")
    revision, routes = await resolve_tasks(*route_names)
    bulk = routes["search-decision"]
    verify = routes.get("search-verify")
    matched, unclear, excluded, receipts = await run_in_threadpool(
        review_page, candidates, positive, exclusion, routes,
        _candidate_text,
    )

    # Every hit keeps evidence_promoted: false and exact source references.
    for item in matched + unclear + excluded:
        item.setdefault("evidence_promoted", False)
        item.setdefault("open_url", item.get("open_url"))
        item.setdefault("source_ref", item.get("source_ref"))

    return {
        "matched_items": matched,
        "unclear_items": unclear,
        "excluded_items": excluded,
        "coverage": coverage,
        "query_plan": {
            "query": body.query,
            "positive_criteria": positive,
            "exclusion_criteria": exclusion,
            "ontology_class_id": body.ontology_class_id,
            "applied_rule": rule_snapshot(rule) if rule else None,
            "sender": body.sender,
            "recipient": body.recipient,
            "date_from": body.date_from,
            "date_to": body.date_to,
            "context_turns": body.context_turns,
            "fuzzy_edit_distance": body.fuzzy_edit_distance,
            "provider": bulk["provider"], "routes": routes, "settings_revision": revision,
            "definitions": definitions,
            "retrieval_hints": hints,
            "packs": packs,
            "bulk_model": bulk["model"],
            "verify_model": verify["model"] if verify else None,
            "candidate_count": len(candidates),
        },
        "model_receipts": receipts,
    }


async def ontology_classes(request: Request) -> dict[str, Any]:
    """GET /v1/search/ontology-classes — list custom ontology classes."""
    _owner(request)
    rows = await _classes()
    return {"items": rows, "count": len(rows)}


async def ontology_class_create(body: OntologyClassRequest, request: Request) -> dict[str, Any]:
    """POST /v1/search/ontology-classes — create a custom ontology class."""
    _owner(request)
    return await _save_class(body, edit=False)
