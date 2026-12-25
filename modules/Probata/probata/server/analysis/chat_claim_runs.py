"""Candidate extraction and typed publication for exact approved AI-chat spans."""

from __future__ import annotations

from functools import lru_cache
import hashlib
import time
import json
import os
import re
from datetime import UTC, datetime
from typing import Any

import httpx

from server.analysis.chat_case_filter import allowed_ranges_for_piece, partition_piece_spans
from server.analysis.chat_claim_snapshot import SnapshotUnavailable, cache_enabled, read_snapshot
from server.analysis.chat_legal_citations import extract_legal_citations
from server.analysis.chat_temporal import propose_event_reconciliations, resolve_temporal_expression
from server.analysis.chat_work_products import extract_assistant_and_work_product_units
from server.analysis.message_revisions import CHECK_MESSAGE_PINS
from server.analysis.surreal_client import load_analysis_db_config, open_analysis_sdk
from server.temporal.package_analysis_projection import _checked_query, datetime_value, record_id, ref

WORKFLOW = "ExtractApprovedChatClaims"
RUN_PREFIX = "chat-claims-"
LEGACY = "explicit-chat-accounts/v1"
RECIPE = "typed-chat-passes/v2"
SEMANTIC = "semantic-chat-passes/v3"
HUMAN_ROLES = {"human", "user"}

# Keep explicit accounts and attributed reports. The surface text remains a
# review candidate even when it matches a pattern, since a quote can be qualified
# by its surrounding conversation.
ACCOUNT = re.compile(
    r"^(?:I|We)\s+(?:(?:had|have|did|was|were|am|are|saw|heard|"
    r"remember|recall|went|met|sent|received|said|told|asked|called|"
    r"left|arrived|spoke|paid|filed|found|worked|lived|took|gave)\b)",
    re.IGNORECASE,
)
SENTENCE = re.compile(r"[^\r\n]+?(?:[.!?](?=\s|$)|$)", re.MULTILINE)


def key(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def run_key(citation: dict, recipe: str = RECIPE, settings: dict | None = None) -> str:
    if recipe == SEMANTIC:
        if not settings or not settings.get("tasks"):
            raise ValueError("Semantic extraction requires saved task settings")
        return RUN_PREFIX + key([recipe, citation, settings])
    return RUN_PREFIX + key([recipe, citation])


def analysis_connection(*, worker: bool = False):
    return open_analysis_sdk(load_analysis_db_config(convention="PACKAGE_ANALYSIS_SURREAL" if worker else None))


def validate_window(params):
    citation = params["citation"]
    if params["recipe"] not in (RECIPE, SEMANTIC) or params["run_id"] != run_key(
            citation, params["recipe"], params.get("settings")):
        raise ValueError("Wrong extraction recipe or pin")


def _window(params):
    validate_window(params)
    return _open_extraction_source(params)


def _fingerprint(opened):
    return key([[p["turn_id"], p["role"], p["text"]] for p in opened["pieces"] + opened["neighbors"]])


def read_chat_units(params, *, opened=None):
    from server.analysis.chat_passes import first_read

    if opened is None:
        opened = _window(params)
    partitioned = partition_piece_spans(opened["pieces"], citation=params.get("citation"))
    allowed = {
        i: allowed_ranges_for_piece(partitioned, i, include_fenced_drafts=False)
        for i in range(len(opened["pieces"]))
    }
    if params.get("pass_id") or params.get("run_configured_passes"):
        from server.analysis.chat_configured_passes import run_step

        pin = _fingerprint(opened)
        if params.get("pass_id"):
            res = run_step(params, opened, pin, allowed_ranges=allowed)
            res["case_filter"] = partitioned["counts"]
            res["exclusions"] = partitioned["exclusions"]
            return res
        steps = params["settings"]["passes"]
        if [step["id"] for step in steps] != params.get("pass_ids"):
            raise ValueError("Configured pass selection changed")
        result: dict[str, Any] | None = None
        for step in steps:
            result = run_step(
                {**params, "pass_id": step["id"], "read_chat_units": result},
                opened, pin, allowed_ranges=allowed,
            )
        if result is None:
            raise ValueError("No configured passes ran")
        result["case_filter"] = partitioned["counts"]
        result["exclusions"] = partitioned["exclusions"]
        return result
    units = first_read(opened["pieces"], allowed_ranges=allowed)
    result = {
        "pin": _fingerprint(opened),
        "units": units,
        "case_filter": partitioned["counts"],
        "exclusions": partitioned["exclusions"],
    }
    if params["recipe"] == SEMANTIC:
        from server.analysis.chat_semantic import semantic_pass
        proposal = semantic_pass(opened, params["settings"]["tasks"], list(units), allowed_ranges=allowed)
        result["semantic"] = proposal
        units.extend(u for u in proposal["units"] if u not in units)
    return result


def find_chat_omissions(params):
    from server.analysis.chat_nlp import chat_nlp
    from server.analysis.chat_passes import omissions

    opened = _window(params)
    first = params["read_chat_units"]
    if first["pin"] != _fingerprint(opened):
        raise ValueError("Chat window changed between passes")
    partitioned = partition_piece_spans(opened["pieces"], citation=params.get("citation"))
    allowed = {
        i: allowed_ranges_for_piece(partitioned, i, include_fenced_drafts=False)
        for i in range(len(opened["pieces"]))
    }
    result = omissions(opened["pieces"], first["units"], chat_nlp, allowed_ranges=allowed)
    if params.get("pass_ids"):
        if [p["id"] for p in first["semantic"]["passes"]] != [p["id"] for p in params["settings"]["passes"]]:
            raise ValueError("Incomplete configured passes")
    elif params["recipe"] == SEMANTIC:
        from server.analysis.chat_semantic import semantic_pass
        original = first["units"] + result["extra"]
        audit = semantic_pass(opened, params["settings"]["tasks"], original, audit=True, allowed_ranges=allowed)
        result["semantic"] = audit
        result["extra"].extend(u for u in audit["units"] if u not in original and u not in result["extra"])
    return result


def _legacy_units(pieces):
    for index, piece in enumerate(pieces):
        if piece["role"] not in HUMAN_ROLES:
            continue
        for match in SENTENCE.finditer(piece["text"]):
            quote = match[0].strip()
            if 18 <= len(quote) <= 1200 and not quote.endswith("?") and ACCOUNT.match(quote):
                left = match.start() + len(match[0]) - len(match[0].lstrip())
                yield index, left, left + len(quote), "assertion"


KINDS = {"feeling": "assertion", "experience": "assertion", "reflection": "interpretation",
         "need": "assertion", "allegation": "assertion", "reported": "assertion", "observation": "assertion", "thought": "interpretation",
         "implicit_question": "question", "assistant_context": "interpretation"}


_UNSUPPORTED_MENTION_GAPS = {
    "EVENT": "TASK-23: standalone event mention target requires typed graph endpoint",
    "EVENT_PHRASE": "TASK-23: standalone event phrase mention requires typed graph endpoint",
    "PRODUCT": "TASK-23: thing/product mention endpoint not supported in current mentions/participated_in DDL",
    "WORK_OF_ART": "TASK-23: work/thing mention endpoint not supported in current mentions/participated_in DDL",
    "GPE": "TASK-23: standalone place/GPE graph relation endpoint not supported in mentions/participated_in DDL",
    "LOC": "TASK-23: standalone place/LOC graph relation endpoint not supported in mentions/participated_in DDL",
    "FAC": "TASK-23: standalone facility/FAC graph relation endpoint not supported in mentions/participated_in DDL",
}
_TEMPORAL_CUE = re.compile(
    r"\b(?:(?:about|around|roughly|approximately|approx\.?|maybe|nearly)\s+)?"
    r"(?:(?:a\s+couple(?:\s+of)?|a\s+few|\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+"
    r"(?:days?|weeks?|months?|years?)\s+(?:before|earlier|ago|prior\s+to|after|later)|"
    r"(?:before|after|during|around)\s+the\s+(?:call|hearing|meeting|visit|argument|incident|exchange)|"
    r"today|yesterday|last\s+weekend|last\s+week|last\s+month|last\s+year|this\s+year|"
    r"(?:early|mid|late)\s+(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
    r"aug(?:ust)?|sep(?:t|tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+\d{4}|"
    r"\d{4}-\d{1,2}-\d{1,2}|\d{1,2}/\d{1,2}/\d{4})\b",
    re.IGNORECASE,
)


def _semantic_detail(detail, opened, number):
    """Materialize validated references only after rechecking the source window."""
    from server.analysis.chat_semantic import _reference_text
    times = []
    for entry in detail.get("times", []):
        loc = entry["source"]
        point = opened["neighbors"][loc[1]] if len(loc) == 4 else opened["pieces"][loc[0]]
        origin = point.get("turn_start", 0)
        raw_text = _reference_text(loc, opened)
        said_at = (point.get("time") or {}).get("said_at") or point.get("at")
        resolved = resolve_temporal_expression({**entry, "text": raw_text}, said_at=said_at)
        times.append({
            **entry,
            "text": raw_text,
            "turn_id": point["turn_id"],
            "start": origin + loc[-2],
            "end": origin + loc[-1],
            "said_at": said_at,
            "resolved_time": resolved,
        })
    if detail["form"] == "claimed_event":
        from server.analysis.chat_account_details import occurrence_year
        index, left, right, _ = detail["unit"]
        piece = opened["pieces"][index]
        year = occurrence_year(times, turn_id=piece["turn_id"], span_start=piece["turn_start"] + left,
                               span_end=piece["turn_start"] + right)
        if year is not None:
            detail = {**detail, "occurrence_year": year}
    return {**detail, "times": times, "pass_number": detail.get("pass_number", number)}


def _deterministic_temporal_proposals(quote: str, *, said_at: Any, source_role: str) -> list[dict[str, Any]]:
    proposals: list[dict[str, Any]] = []
    effective_said_at = said_at if source_role != "assistant" else None
    for match in _TEMPORAL_CUE.finditer(quote):
        resolved = resolve_temporal_expression({"text": match.group(0)}, said_at=effective_said_at)
        proposals.append({
            "text": match.group(0),
            "start": match.start(),
            "end": match.end(),
            "clock": "occurrence",
            "resolved_time": resolved,
        })
    return proposals


def source_candidates(opened, citation, run_id, passes=None):
    candidates = {}
    recipe = passes.get("recipe", RECIPE) if passes else LEGACY
    pieces = opened["pieces"]
    if passes and passes.get("read_chat_units") and passes["read_chat_units"]["pin"] != _fingerprint(opened):
        raise ValueError("Chat window changed before staging")
    partitioned = partition_piece_spans(pieces, citation=citation)
    first = passes["read_chat_units"]["units"] if (passes and passes.get("read_chat_units")) else list(_legacy_units(pieces))
    second = passes.get("find_chat_omissions") or {"extra": [], "mentions": []} if passes else {"extra": [], "mentions": []}
    context = [{"turn_id": p["turn_id"], "role": p["role"]} for p in opened.get("neighbors", [])]
    accounts: dict[tuple[int, int, int], list[str]] = {}
    recovered_works = (passes or {}).get("recovered_works")

    raw_items: list[tuple[int, int, int, str, int, dict[str, Any] | None]] = []
    seen_tuples: set[tuple[int, int, int, str]] = set()
    for index, left, right, reading in first + second["extra"]:
        # Assistant prose must not enter as primary human account assertions; assistant work products are handled below.
        if passes and pieces[index]["role"] == "assistant" and reading == "assistant_context":
            continue
        stage = 1 if [index, left, right, reading] in first or not passes else 2
        tup = (index, left, right, reading)
        if tup not in seen_tuples:
            seen_tuples.add(tup)
            raw_items.append((index, left, right, reading, stage, None))

    if passes is not None:
        wp_units = extract_assistant_and_work_product_units(opened, partitioned, recovered_works=recovered_works)
        for wp_item in wp_units:
            tup = (wp_item["piece_index"], wp_item["left"], wp_item["right"], wp_item["candidate_type"])
            # Keep distinct candidate_type even on same span, avoid duplicating exact identical reading+type
            if (wp_item["piece_index"], wp_item["left"], wp_item["right"], wp_item["reading"]) in seen_tuples:
                continue
            seen_tuples.add((wp_item["piece_index"], wp_item["left"], wp_item["right"], wp_item["reading"]))
            raw_items.append((wp_item["piece_index"], wp_item["left"], wp_item["right"], wp_item["reading"], 1, wp_item))

    for index, left, right, reading, stage, wp in raw_items:
        piece = pieces[index]
        kind = wp["candidate_type"] if wp else KINDS.get(reading, reading)
        if not 0 <= left < right <= len(piece["text"]):
            raise ValueError("Invalid source interval")
        quote = piece["text"][left:right]
        mentions = [{"label": label, "start": piece["start"] + a, "end": piece["start"] + b,
                     "text": piece["text"][a:b]} for j, a, b, label in second.get("mentions", [])
                    if j == index and left <= a < b <= right]
        span = {field: piece[field] for field in ("conversation_id", "turn_id", "field_pointer")}
        span.update(start=piece["start"] + left, end=piece["start"] + right)
        exact = {**citation, "spans": [span]}
        candidate_id = key([run_id, span, reading]) if passes else key([LEGACY, {k: citation[k] for k in ("package_id", "occurrence_id", "version_id")}, span])
        anchor = {
            "platform": "chatgpt" if "/mapping/" in span["field_pointer"] else "claude",
            "export": opened["export_sha256"], "conversation": span["conversation_id"],
            "conversation_id": span["conversation_id"], "turn": span["turn_id"],
            "generation": citation["generation_id"], "ordinal": piece["turn"],
            "cp_start": piece["turn_start"] + left, "cp_end": piece["turn_start"] + right,
            "exact_text": quote, "unit_id": citation["package_id"],
            "occurrence_id": citation["occurrence_id"], "version_id": citation["version_id"],
        }
        meta: dict[str, Any] = {}
        evidence: list[dict[str, Any]] = []
        if recipe == SEMANTIC and passes and passes.get("read_chat_units"):
            unit = [index, left, right, reading]
            for number, part in enumerate((passes["read_chat_units"], second), 1):
                for detail in part.get("semantic", {}).get("metadata", []):
                    if detail["unit"] == unit:
                        evidence.append(_semantic_detail(detail, opened, number))
            from server.analysis.chat_account_details import without_age_date_mentions
            from server.analysis.chat_configured_passes import sentiments_for_piece
            mentions = without_age_date_mentions(mentions, source_text=piece["text"], source_start=piece["start"])
            sentiment = list(sentiments_for_piece(passes["read_chat_units"].get("semantic", {}), opened, index))
            meta = {"semantic": evidence, "sentiment": sentiment, "model_settings": passes["settings"],
                    "selection": citation["spans"], "selection_turn_starts": [p["turn_start"] for p in pieces]}

        said_at = (piece.get("time") or {}).get("said_at")
        legal_refs = wp["case_law_references"] if wp else extract_legal_citations(
            quote,
            base_offset=piece["start"] + left,
            source_role=piece["role"],
            turn_id=piece["turn_id"],
            conversation_id=piece["conversation_id"],
            field_pointer=piece["field_pointer"],
        )
        temporal_proposals = _deterministic_temporal_proposals(quote, said_at=said_at, source_role=piece["role"])
        contract_gaps = sorted({
            _UNSUPPORTED_MENTION_GAPS[m["label"]]
            for m in mentions if m.get("label") in _UNSUPPORTED_MENTION_GAPS
        })
        origin = wp["origin"] if wp else ("ai_proposal" if meta.get("semantic") else "deterministic_check")
        statement_text = wp["statement"] if wp else (quote if len(quote) <= 1200 else quote[:1197] + "...")
        payload: dict[str, Any] = {
            **meta,
            "citation": exact,
            "said_at": said_at,
            "rule": recipe,
            "reading": reading,
            "pass_number": stage,
            "mentions": mentions,
            "context_turns": context,
            "case_law_references": legal_refs,
            "temporal_proposals": temporal_proposals,
            "contract_gaps": contract_gaps,
        }
        if wp and wp.get("extra_payload"):
            payload["work_product"] = wp["extra_payload"]

        candidates[candidate_id] = {
            "id": record_id("analysis_candidate", candidate_id),
            "content": {
                "extraction_run_id": run_id, "processing_run": record_id("processing_run", run_id),
                "package_id": citation["package_id"], "container_id": opened["container_id"],
                "matter_ref": opened["matter_id"], "source_kind": "ai_conversation", "source_role": piece["role"],
                "candidate_type": kind, "statement": statement_text, "exact_text": quote,
                "status": "pending", "context_anchors": [anchor],
                "payload": payload,
                "provenance": {"origin": origin,
                               "author": recipe, "run": run_id, "recipe_version": recipe,
                               **({"model_name": evidence[0].get("model") or passes["settings"]["tasks"][
                                   "extraction" if stage == 1 else "omission"]["model"]} if evidence and passes else {})},
            },
        }
        if kind in {"assertion", "recollection"}:
            accounts.setdefault((index, left, right), []).append(candidate_id)

    for candidate_id, item in candidates.items():
        payload = item["content"]["payload"]
        span = payload["citation"]["spans"][0]
        if item["content"]["candidate_type"] not in {"event_candidate", "lead", "interpretation", "question"}:
            continue
        matches = [account for (idx, a, b), group in accounts.items() for account in group
                   if pieces[idx]["turn_id"] == span["turn_id"] and pieces[idx]["start"] + a == span["start"]
                   and pieces[idx]["start"] + b == span["end"]]
        if len(matches) == 1:
            payload["account_id"] = matches[0]
            if item["content"]["candidate_type"] == "event_candidate":
                candidates[matches[0]]["content"]["payload"]["event_id"] = candidate_id

    # Non-destructive event-reconciliation proposals across distinct event occurrences
    event_items = []
    for cid, item in candidates.items():
        if item["content"]["candidate_type"] != "event_candidate":
            continue
        props = item["content"]["payload"].get("temporal_proposals") or []
        resolved = props[0]["resolved_time"] if len(props) == 1 else {}
        event_items.append({
            "candidate_id": cid,
            "exact_text": item["content"]["exact_text"],
            "mentions": item["content"]["payload"].get("mentions") or [],
            "occurred_stated": resolved,
        })
    if len(event_items) >= 2:
        reconciliations = propose_event_reconciliations(event_items)
        by_cid: dict[str, list[dict[str, Any]]] = {}
        for rec in reconciliations:
            by_cid.setdefault(rec["candidate_a_id"], []).append(rec)
            by_cid.setdefault(rec["candidate_b_id"], []).append(rec)
        for cid, recs in by_cid.items():
            candidates[cid]["content"]["payload"]["event_reconciliation_proposals"] = recs

    return list(candidates.values())


def _registry_mentions(db, candidates):
    """A name match is a proposal. Keep all alternative approved references."""
    people = db.query(
        "SELECT id, name, canonical_name, short_name FROM person "
        "WHERE review_status = 'approved' AND requires_human_review = false"
    ).first()
    aliases: dict[str, set[str]] = {}
    for person in people:
        for field in ("name", "canonical_name", "short_name"):
            alias = person.get(field)
            if alias:
                aliases.setdefault(alias.casefold(), set()).add(str(person["id"].id))
    if not aliases:
        return
    names = re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(aliases, key=len, reverse=True))) + r")(?!\w)", re.I)
    for item in candidates:
        candidate = item["content"]
        if candidate["source_role"] not in HUMAN_ROLES:
            continue
        payload = candidate["payload"]
        base = payload["citation"]["spans"][0]["start"]
        for match in names.finditer(candidate["exact_text"]):
            start, end = base + match.start(), base + match.end()
            ids = sorted(aliases.get(match[0].casefold(), ()))
            existing = next((m for m in payload["mentions"] if m["start"] == start and m["end"] == end), None)
            if not existing:
                existing = {"text": match[0], "start": start, "end": end, "label": "PERSON"}
                payload["mentions"].append(existing)
            existing["person_ids"] = ids



def _semantic_signature(semantic_rows: list[dict] | None) -> Any:
    if not semantic_rows:
        return ()
    return tuple(
        (
            row.get("form"),
            row.get("speaker"),
            row.get("subject"),
            row.get("recipient"),
            row.get("knowledge_basis"),
            tuple((t.get("text"), t.get("clock")) for t in row.get("times") or []),
        )
        for row in semantic_rows
    )


def _reuse_readings(db, candidates, citation, run_id):
    """Preserve earlier dispositions and attach a new pass only to an exact identical reading."""
    rows = db.query(
        "SELECT id, source_role, candidate_type, exact_text, payload.citation.spans AS spans, "
        "payload.reading AS reading, payload.semantic AS semantic, status "
        "FROM analysis_candidate WHERE source_kind = 'ai_conversation' AND package_id = $pkg "
        "AND payload.citation.occurrence_id = $occ AND payload.citation.version_id = $version "
        "AND payload.citation.generation_id = $gen AND payload.citation.plan_digest = $digest "
        "AND extraction_run_id != $run AND payload.reading != NONE",
        {"pkg": citation["package_id"], "occ": citation["occurrence_id"], "version": citation["version_id"],
         "gen": citation["generation_id"], "digest": citation["plan_digest"], "run": run_id},
    ).first()
    exact_existing = {
        key([r["spans"], r.get("source_role"), r.get("candidate_type"), r["reading"], r.get("exact_text"), _semantic_signature(r.get("semantic"))]): r
        for r in rows
    }
    span_existing = {key([r["spans"], r.get("source_role"), r["reading"]]): r for r in rows}
    replaced, supplemental, fresh = {}, [], []
    for item in candidates:
        content = item["content"]
        payload = content["payload"]
        sig_key = key([
            payload["citation"]["spans"], content["source_role"], content["candidate_type"],
            payload["reading"], content["exact_text"], _semantic_signature(payload.get("semantic")),
        ])
        match = exact_existing.get(sig_key)
        if not match:
            alt = span_existing.get(key([payload["citation"]["spans"], content["source_role"], payload["reading"]]))
            if alt:
                payload["alternative_of"] = str(alt["id"].id)
            fresh.append(item)
            continue
        replaced[str(item["id"].id)] = str(match["id"].id)
        if (payload.get("semantic") or payload.get("sentiment")) and match["status"] == "pending":
            supplemental.append({"target": match["id"], "review": {
                "run_id": run_id, "sentiment": payload.get("sentiment", []), "semantic": payload.get("semantic", []),
                "model_settings": payload.get("model_settings"),
                "selection": payload.get("selection"), "selection_turn_starts": payload.get("selection_turn_starts")}})
    links = []
    for item in candidates:
        account = item["content"]["payload"].get("account_id")
        if not account or item["content"]["candidate_type"] != "event_candidate":
            continue
        event_key = str(item["id"].id)
        if event_key in replaced or account in replaced:
            links.append({"account_key": replaced.get(account, account), "event_key": replaced.get(event_key, event_key)})
    for item in fresh:
        payload = item["content"]["payload"]
        for field in ("account_id", "event_id"):
            if payload.get(field) in replaced:
                payload[field] = replaced[payload[field]]
    return fresh, supplemental, list(replaced.values()), links


# Run after candidate creation so a reused pending row can see its new counterpart.
_LINK_PENDING_PAIRS = """
    FOR $pair IN $links {
        LET $a_ref = type::record('analysis_candidate', $pair.account_key);
        LET $e_ref = type::record('analysis_candidate', $pair.event_key);
        LET $a_row = SELECT * FROM ONLY $a_ref;
        LET $e_row = SELECT * FROM ONLY $e_ref;
        IF $a_row.status = 'pending' AND $e_row.status = 'pending'
           AND $a_row.review_request IS NONE AND $e_row.review_request IS NONE
           AND $a_row.source_kind = 'ai_conversation' AND $e_row.source_kind = 'ai_conversation'
           AND $a_row.candidate_type IN ['assertion', 'recollection'] AND $e_row.candidate_type = 'event_candidate'
           AND $a_row.payload.citation = $e_row.payload.citation
           AND $a_row.exact_text = $e_row.exact_text AND $a_row.source_role = $e_row.source_role {
            IF $e_row.payload.account_id = $pair.account_key AND $a_row.payload.event_id IS NONE {
                UPDATE $a_ref SET payload.event_id = $pair.event_key;
            };
            IF $a_row.payload.event_id = $pair.event_key AND $e_row.payload.account_id IS NONE {
                UPDATE $e_ref SET payload.account_id = $pair.account_key;
            };
        };
    };
"""

_ATTACH_REVIEWS = """
    FOR $addition IN $supplements {
        LET $existing_candidate = $addition.target;
        UPDATE $existing_candidate SET payload.semantic_runs = array::append(
            payload.semantic_runs ?? [], $addition.review) WHERE status = 'pending';
    };
"""

_SAVE_TEMPLATE = """
BEGIN TRANSACTION;
LET $prior = SELECT VALUE id FROM ONLY $run;
IF $prior = NONE {
    __CHECK_MESSAGE_PINS__
    CREATE ONLY $run CONTENT $receipt;
    FOR $item IN $candidates {
        LET $target = $item.id;
        IF (SELECT VALUE id FROM ONLY $target) = NONE {
            CREATE ONLY $target CONTENT $item.content;
        };
    };
    __PAIR_LINKS__
};
COMMIT TRANSACTION;
""".replace("__CHECK_MESSAGE_PINS__", CHECK_MESSAGE_PINS)


SAVE_CANDIDATES = _SAVE_TEMPLATE.replace("__PAIR_LINKS__", "")


@lru_cache(maxsize=1)
def _passage_client():
    return httpx.Client(timeout=150, trust_env=False, limits=httpx.Limits(
        max_keepalive_connections=5, max_connections=5, keepalive_expiry=120,
    ))


def _passage_post(url, *, json):
    # Only the two idempotent source reads use this pool.
    client = _passage_client()
    for delay in (0, 0.5, 2):
        if delay:
            time.sleep(delay)
        try:
            response = client.post(url, json=json)
        except (httpx.ConnectError, httpx.RemoteProtocolError):
            if delay == 2:
                raise
            continue
        if response.status_code not in (502, 503, 504):
            return response
    return response


def reopen_source(citation: dict) -> dict:
    """Read the approved package version through the same registered adapter as extraction."""
    package_id = citation["package_id"]
    if not re.fullmatch(r"pkg_[a-z0-9]+", package_id):
        raise ValueError("Invalid chat Package identity")
    response = _passage_post(
        os.environ["PLATFORM_API_URL"].rstrip("/") + f"/v1/ai-chats/{package_id}/passages/open",
        json={"citation": citation, "scope": citation["scope"]},
    )
    if not response.is_success:
        raise RuntimeError(f"Approved passage could not be opened (HTTP {response.status_code})")
    opened = response.json()
    if any(citation.get(field) != value for field, value in opened["source"].items()):
        raise ValueError("The reopened chat does not match the extraction pin")
    return opened


def _snapshot_request(citation: dict, run_id: str, *, binding: str | None = None) -> None:
    package_id = citation["package_id"]
    if not re.fullmatch(r"pkg_[a-z0-9]+", package_id):
        raise ValueError("Invalid chat Package identity")
    response = _passage_post(
        os.environ["PLATFORM_API_URL"].rstrip("/") + f"/v1/ai-chats/{package_id}/passages/extraction-snapshot",
        json={"citation": citation, "scope": citation["scope"], "run_id": run_id, "binding": binding},
    )
    if not response.is_success:
        raise SnapshotUnavailable(f"The approved chat snapshot could not be checked (HTTP {response.status_code})")


def _open_extraction_source(params: dict) -> dict:
    citation = params["citation"]
    conversation_run = (params.get("settings") or {}).get("conversation_run")
    if not conversation_run or not cache_enabled():
        return reopen_source(citation)
    opened = read_snapshot(conversation_run, citation)
    if opened is None:
        _snapshot_request(citation, conversation_run)
        opened = read_snapshot(conversation_run, citation)
    if opened is None:
        raise SnapshotUnavailable("The approved chat snapshot did not restore the selected window")
    return opened


_FAILURE_OR_LIMIT_MARKERS = (
    "Provider request failed",
    "Pass timeout before batch",
    "Unrecoverable or invalid response format",
    "No validated readings returned",
    "Selection exceeded batch limit",
    "Proposal limit reached",
    "Incomplete checks",
    "primary text exceeds this pass's coverage limit",
    "incomplete check response",
    "model request failed",
    "malformed model response",
    "model route unavailable",
    "proposal comparison exceeded the row limit",
    "classification and attribution checks covered only part of the proposals",
)


def _span_refs(opened: dict, citation: dict, spans: list[list[int]]) -> list[dict[str, str]]:
    seen: set[tuple[str, int, int]] = set()
    refs: list[dict[str, str]] = []
    pieces = opened["pieces"]
    for item in spans:
        if len(item) < 3:
            continue
        idx, left, right = item[0], item[1], item[2]
        if not 0 <= idx < len(pieces):
            continue
        piece = pieces[idx]
        abs_start, abs_end = piece.get("start", 0) + left, piece.get("start", 0) + right
        marker = (piece["turn_id"], abs_start, abs_end)
        if marker in seen:
            continue
        seen.add(marker)
        refs.append(ref(
            "analysis/main",
            f"analysis_source:{citation['occurrence_id']}#turn={piece['turn_id']}:char={abs_start},{abs_end}",
            citation["version_id"],
        ))
    return refs


def extract_approved_chat_claims(params: dict, *, connection=None) -> dict:
    """Normal Temporal activity entry point. History receives the pin and counts, never the text."""
    citation, run_id = params["citation"], params["run_id"]
    recipe = params.get("recipe", LEGACY)
    if recipe not in {LEGACY, RECIPE, SEMANTIC} or run_id != run_key(citation, recipe, params.get("settings")):
        raise ValueError("Extraction run does not match its approved source pin")
    stamp = datetime.now(UTC)
    opened = _open_extraction_source(params)
    partitioned = partition_piece_spans(opened["pieces"], citation=citation)
    candidates = source_candidates(opened, citation, run_id, params if recipe != LEGACY else None)
    passes = [params.get(name, {}).get("semantic", {}) for name in ("read_chat_units", "find_chat_omissions")]
    calls = sum(p.get("calls", 0) for p in passes)
    issues = [issue for p in passes for issue in p.get("issues", [])]
    failed_spans = [s for p in passes for s in p.get("failed_spans", [])]
    limited_spans = [s for p in passes for s in p.get("limited_spans", [])]
    failed_refs = _span_refs(opened, citation, failed_spans)
    limited_refs = _span_refs(opened, citation, limited_spans)
    omitted_refs = list(partitioned["omitted_source_refs"]) + [
        r for r in limited_refs if r not in partitioned["omitted_source_refs"]
    ]
    has_issue_gap = any(any(marker in issue for marker in _FAILURE_OR_LIMIT_MARKERS) for issue in issues)
    if failed_refs and not candidates and calls > 0:
        outcome = "failed"
    elif failed_refs or limited_refs or has_issue_gap:
        outcome = "partial"
    else:
        outcome = "completed"
    source = ref("analysis/main", citation["occurrence_id"], citation["version_id"])
    receipt = {
        "started_at": datetime_value(stamp), "completed_at": datetime_value(datetime.now(UTC)),
        "outcome": outcome, "coverage": {
            "search_or_selection_method": recipe, "included_source_refs": [source],
            "failed_source_refs": failed_refs, "omitted_source_refs": omitted_refs, "limitations": [
                "Explicit first-person accounts only" if recipe == LEGACY else "Unverified roles and dates", *issues],
        },
        "processing_identity": {"run_id": run_id, "idempotency_key": run_id, "recipe_version": recipe,
                                "input_snapshot": source},
    }
    with (connection or analysis_connection(worker=True)) as db:
        supplements, reused, links = [], [], []
        if recipe == SEMANTIC and not params["settings"].get("fresh"):
            candidates, supplements, reused, links = _reuse_readings(db, candidates, citation, run_id)
        if recipe != LEGACY:
            _registry_mentions(db, candidates)
            from server.analysis.chat_person_matches import normalized
            excluded = (params.get("settings") or {}).get("exclamations", [])
            for item in candidates:
                for mention in item["content"]["payload"].get("mentions", []):
                    if normalized(mention["text"]) in excluded:
                        mention.update(label="EXCLAMATION", person_ids=[])
        query = _SAVE_TEMPLATE.replace("__PAIR_LINKS__", _LINK_PENDING_PAIRS if links else "")
        if supplements:
            query = query.replace("FOR $item IN $candidates", _ATTACH_REVIEWS + "FOR $item IN $candidates")
        if "binding" in opened:
            _snapshot_request(citation, params["settings"]["conversation_run"], binding=opened["binding"])
        _checked_query(db, query, {"run": record_id("processing_run", run_id),
                                            "receipt": receipt, "candidates": candidates, "message_pins": [],
                                            "supplements": supplements, "links": links})
        counts = db.query(
            "SELECT count() AS total FROM analysis_candidate WHERE extraction_run_id = $run GROUP ALL",
            {"run": run_id},
        ).first()
        pending = db.query(
            "SELECT id FROM analysis_candidate WHERE extraction_run_id = $run "
            "AND status IN ['pending','deferred'] ORDER BY id", {"run": run_id},
        ).first()
    by_type: dict[str, int] = {}
    contract_gaps: set[str] = set()
    for item in candidates:
        ctype = item["content"]["candidate_type"]
        by_type[ctype] = by_type.get(ctype, 0) + 1
        contract_gaps.update(item["content"]["payload"].get("contract_gaps") or [])
    coverage_manifest = {
        "outcome": outcome,
        "counts": partitioned["counts"],
        "exclusion_ledger": partitioned["exclusions"],
        "failed_source_refs": failed_refs,
        "omitted_source_refs": omitted_refs,
        "candidate_types": by_type,
        "contract_gaps": sorted(contract_gaps),
    }
    return {"extraction_run_id": run_id, "candidates": counts[0]["total"] if counts else 0,
            "pending": [str(row["id"].id) for row in pending], "model_calls": calls,
            "first_candidate_id": str(pending[0]["id"].id) if pending else next(iter(reused), None),
            "reused": len(reused), "passes": passes[0].get("passes", []),
            "mode_id": (params.get("settings") or {}).get("active_mode"),
            "baseline_run_id": (params.get("settings") or {}).get("baseline", {}).get("run_id"),
            "settings_revision": (params.get("settings") or {}).get("revision"),
            "omissions": issues, "additions": sum(c["content"]["payload"]["pass_number"] == 2 for c in candidates),
            "coverage_outcome": outcome, "coverage_manifest": coverage_manifest}


PUBLISH_DECISION = """
BEGIN TRANSACTION;
LET $replayed = (SELECT VALUE id FROM review_decision WHERE request_key = $action.request_key LIMIT 1)[0];
IF $replayed = NONE {
    LET $current = SELECT VALUE status FROM ONLY $candidate;
    IF $current NOT IN ['pending', 'deferred'] { THROW 'candidate_already_decided'; };
    __CHECK_MESSAGE_PINS__
    CREATE ONLY $decision CONTENT $action;
    IF $claim != NONE {
        CREATE ONLY $snapshot CONTENT $snapshot_content;
        CREATE ONLY $claim CONTENT $claim_content;
        IF $prior_revision != NONE {
            CREATE ONLY $prior_revision SET item = $claim, item_table = $item_table, rev = 1,
                payload = $prior_content, cause = 'extraction', superseded_at = $action.decided_at;
        };
        CREATE ONLY $revision SET item = $claim, item_table = $item_table, rev = $claim_content.rev ?? 1,
            payload = $claim_content, cause = $revision_cause, decision = $decision;
        IF $item_table IN ['claim', 'recollection', 'interpretation'] {
            FOR $association IN $people {
                LET $person = $association.ref;
                LET $approved_person = (SELECT * FROM ONLY $person WHERE review_status = 'approved'
                    AND requires_human_review = false AND retired=false AND merged_into=NONE);
                IF $approved_person != NONE {
                    IF $association.reviewed AND $association.revision = $approved_person.ref_rev {
                        RELATE $claim->mentions->$person SET status = 'reviewed',
                            basis = 'Owner reviewed source mention and approved identity revision',
                            source_span_refs = $association.spans, run_ref = $claim_content.run_ref;
                    } ELSE IF !$association.reviewed {
                        RELATE $claim->mentions->$person SET status = 'proposed',
                            basis = 'Registered name in approved source span, identity unconfirmed',
                            source_span_refs = $association.spans, run_ref = $claim_content.run_ref;
                    };
                };
            };
            FOR $speaker IN $said_by {
                LET $person = $speaker.ref;
                LET $approved_person = (SELECT * FROM ONLY $person WHERE review_status = 'approved'
                    AND requires_human_review = false AND retired=false AND merged_into=NONE);
                IF $approved_person != NONE AND $speaker.revision = $approved_person.ref_rev {
                    RELATE $claim->said_by->$person SET status = 'reviewed',
                        speaker_role = $speaker.role,
                        basis = 'Owner reviewed attributed speaker and approved identity revision',
                        source_span_refs = $speaker.spans, run_ref = $claim_content.run_ref;
                };
            };
        };
        IF $item_table = 'event' {
            FOR $participant IN $participated {
                LET $person = $participant.ref;
                LET $approved_person = (SELECT * FROM ONLY $person WHERE review_status = 'approved'
                    AND requires_human_review = false AND retired=false AND merged_into=NONE);
                IF $approved_person != NONE AND $participant.revision = $approved_person.ref_rev
                   AND $participant.role IN ['actor', 'subject', 'recipient'] {
                    RELATE $person->participated_in->$claim SET status = 'reviewed',
                        role = $participant.role,
                        basis = 'Owner reviewed participant role and approved identity revision',
                        source_span_refs = $participant.spans, run_ref = $claim_content.run_ref;
                };
            };
        };
        IF $item_table = 'assessment' {
            FOR $link IN $assesses {
                LET $target = SELECT * FROM ONLY $link.target WHERE matter_ref = $claim_content.matter_ref;
                IF $target != NONE {
                    LET $tref = $target.id;
                    RELATE $claim->assesses->$tref SET status = 'proposed',
                        subject_rev = $claim_content.rev ?? 1, object_rev = $target.rev ?? 1,
                        reason = $link.reason,
                        source_span_refs = $claim_content.source_span_refs, run_ref = $claim_content.run_ref;
                };
            };
        };
        FOR $cref IN $case_law_refs {
            IF (SELECT VALUE id FROM ONLY $cref.id) = NONE {
                CREATE ONLY $cref.id CONTENT $cref.content;
            };
        };
        IF $related != NONE {
            LET $other = SELECT VALUE published_target FROM ONLY $related
                WHERE status IN ['accepted','edited'] AND matter_ref = $claim_content.matter_ref;
            IF $other != NONE {
                LET $account = IF $item_table = 'event' { $other } ELSE { $claim };
                LET $related_event = IF $item_table = 'event' { $claim } ELSE { $other };
                RELATE $account->describes->$related_event SET status = 'proposed',
                    basis = 'Two reviewed readings of the same source passage',
                    source_span_refs = $claim_content.source_span_refs, run_ref = $claim_content.run_ref;
            };
        };
    };
    UPDATE ONLY $candidate SET status = $status, decision = $decision, decided_by = $action.decided_by,
        decided_at = $action.decided_at, updated_at = $action.decided_at, note = $action.reason,
        published_target = $claim, edited_payload = $edit, payload.review_request = NONE;
};
COMMIT TRANSACTION;
""".replace("__CHECK_MESSAGE_PINS__", CHECK_MESSAGE_PINS)


def _claim_fields(candidate: dict, statement: str) -> dict[str, Any]:
    payload = candidate["payload"]
    reading = payload.get("reading")
    sem = (payload.get("semantic") or [{}])[0]
    form = sem.get("form")
    reported = reading == "reported" or form == "reported_statement"
    if form == "denial":
        statement_kind, stance, relation = "denial", "denied", "asserts"
    elif form == "admission":
        statement_kind, stance, relation = "admission", "affirmed", "asserts"
    elif form == "allegation" or reading == "allegation":
        statement_kind, stance, relation = "allegation", "uncertain", "asserts"
    elif form == "observation" or reading == "observation":
        statement_kind, stance, relation = "observation", "uncertain", "asserts"
    elif reported:
        statement_kind, stance, relation = "assertion", "uncertain", "reports"
    else:
        statement_kind, stance, relation = "assertion", "uncertain", "asserts"

    basis_map = {
        "firsthand": "firsthand", "reported": "reported",
        "inference": "inferred", "recalled": "unknown", "document_reference": "unknown",
    }
    knowledge_basis = basis_map.get(str(sem.get("knowledge_basis") or ""), "reported" if reported else "unknown")
    if sem.get("uncertainty") in {"hedged", "conditional", "ambiguous"} and stance == "affirmed":
        stance = "qualified"

    qualifiers = [q for q in (payload.get("mentions") or []) if q.get("label") == "QUALIFIER"]
    hedge = ", ".join(dict.fromkeys(q["text"] for q in qualifiers if q.get("text"))) or None
    places = [m["text"] for m in (payload.get("mentions") or []) if m.get("label") in {"GPE", "LOC", "FAC"} and m.get("text")]
    fields: dict[str, Any] = {
        "quote": candidate["exact_text"],
        "proposition": statement,
        "kind_label": "claim",
        "statement_kind": statement_kind,
        "stance": stance,
        "knowledge_basis": knowledge_basis,
        "attribution_note": (
            "Reported speech, speaker unresolved" if reported else "Account stated in the human chat turn"
        ),
        "statement_source_relation": relation,
    }
    if hedge:
        fields["hedge"] = hedge
    if len(set(places)) == 1:
        fields["place"] = {"name": places[0], "address": None, "location": None, "place": None}
    return fields


def _typed_fields(candidate, statement):
    kind = candidate["candidate_type"]
    payload = candidate["payload"]
    reading = payload.get("reading")
    wp = payload.get("work_product") or {}
    if kind == "assertion":
        return "claim", _claim_fields(candidate, statement)
    if kind == "event_candidate":
        return "event", {"description": statement, "resolution_state": "unresolved", "chronology": "proposed"}
    if kind == "recollection":
        return kind, {"account": statement, "original_words": candidate["exact_text"], "knowledge_basis": "unknown",
                      "recalled_event_time": {"precision": "unknown"}, "subject_kind": "own_experience",
                      "recorded_memory_uncertainty": "See attributed source wording"}
    if kind == "question":
        return kind, {"question": statement, "answer_state": "open",
                      "reason": "Implicit uncertainty" if reading == "implicit_question" else "Source question"}
    if kind == "lead":
        return kind, {"question": "Can the source mentioned in this passage be located?",
                      "target_information": statement, "likely_source": candidate["exact_text"],
                      "acquisition_route": "Locate the referenced original in authorized holdings",
                      "closing_criterion": "Verify the original or document the unsuccessful search", "state": "proposed"}
    if kind == "interpretation":
        return kind, {"reading": statement, "thought_function": wp.get("thought_function") or "interpretation",
                      "inferential_step": "Assistant context only" if candidate.get("source_role") == "assistant" or reading == "assistant_context" else "Speaker's reading"}
    if kind == "theory":
        return kind, {
            "proposition": statement,
            "theory_kind": wp.get("theory_kind") or "legal_theory",
            "lifecycle": wp.get("lifecycle") or "proposed",
            "assumptions": [],
            "disconfirmation_tests": [],
        }
    if kind == "strategy":
        return kind, {
            "objective": statement,
            "proposed_actions": [],
            "condition_expression": {"work_product_status": wp.get("work_product_status") or "proposal"},
            "authorization": wp.get("authorization") or "none_recorded",
            "lifecycle": wp.get("lifecycle") or "proposed",
            "selection": "unknown",
            "viability": wp.get("viability") or "unassessed",
        }
    if kind == "condition":
        return kind, {
            "predicate": statement,
            "state": wp.get("state") or "unknown",
            "evaluation_reason": "Extracted conditional statement awaiting verification",
            "recheck_trigger": "Verify predicate against governing order or source record",
        }
    if kind == "assessment":
        anchor = candidate["context_anchors"][0]
        source = ref("analysis/main", anchor["occurrence_id"], anchor["version_id"])
        return kind, {
            "assessment_kind": wp.get("assessment_kind") or "concern",
            "conclusion": statement,
            "consequence": "Pending analytical review",
            "mitigation": "Pending analytical review",
            "reasoning": "Attributed work-product evaluation from chat source",
            "target": wp.get("target") or source,
        }
    if kind == "draft_work":
        return kind, {
            "title": wp.get("title") or statement[:120],
            "work_kind": wp.get("work_kind") or "transcript_fenced_draft",
            "purpose": wp.get("purpose") or "Transcript draft block",
            "audience": wp.get("audience") or "case_review",
            "branch_names": ["main"],
        }
    if kind == "draft_revision":
        return kind, {
            "branch": wp.get("branch") or "main",
            "status": wp.get("status") or "working",
            "work": wp["work_record"],
            "approval_refs": [],
            "parent_draft_revisions": [],
            "strategy_basis": [],
        }
    if kind == "event_reconciliation":
        return kind, {
            "candidate": wp["candidate_event_record"],
            "candidate_revision": wp["candidate_event_revision"],
            "proposed_resolution": wp.get("proposed_resolution") or "defer",
            "rationale": statement,
            "compared_event_refs": wp.get("compared_event_refs") or [],
            "compared_event_revisions": wp.get("compared_event_revisions") or [],
            "selected_event_refs": wp.get("selected_event_refs") or [],
            "selected_event_revisions": wp.get("selected_event_revisions") or [],
            "match_evidence_refs": wp.get("match_evidence_refs") or [],
            "conflict_evidence_refs": wp.get("conflict_evidence_refs") or [],
        }
    raise ValueError("Unsupported chat candidate type")


def mention_ref(candidate_id, version, start, end):
    """Character selector on the candidate's versioned original field, end exclusive.

    Resolve the candidate through Review, then match the two literal offsets
    on person-matches. The candidate citation supplies the turn and field.
    """
    return ref("analysis/main", f"analysis_candidate:{candidate_id}#char={start},{end}", version)


def _people(payload, candidate_id, version, text):
    # mentions_pair is unique by claim/person. Preserve every applicable
    # occurrence on the edge. A reviewed link never upgrades an unchecked one.
    spans = payload["citation"]["spans"]
    if len(spans) != 1:
        return [], [], []
    base = spans[0]["start"]
    latest = {(r["start"], r["end"]): r for r in payload.get("person_reviews") or []}
    proposals = {(m["start"], m["end"]): m for m in payload.get("mentions") or []
                 if m.get("label") in {"PERSON", "PER"} and len(m.get("person_ids") or []) == 1}
    by_person: dict[str, dict[Any, list[dict[str, str]]]] = {}
    said_by_map: dict[tuple[str, int, str], list[dict[str, str]]] = {}
    part_map: dict[tuple[str, int, str], list[dict[str, str]]] = {}
    for start, end in sorted(proposals.keys() | latest.keys()):
        choice = latest.get((start, end))
        if choice:
            if choice["choice"] != "link":
                continue
            person, revision = choice["person_id"], choice["selected"]["revision"]
            spelling = choice["spelling"]
            role = choice.get("role")
        else:
            m = proposals[start, end]
            person, revision, spelling = m["person_ids"][0], None, m["text"]
            role = None
        if not base <= start < end <= spans[0]["end"] or text[start-base:end-base] != spelling:
            raise ValueError("Person mention no longer matches the cited source")
        span_ref = mention_ref(candidate_id, version, start, end)
        by_person.setdefault(person, {}).setdefault(revision, []).append(span_ref)
        if revision is not None and role in {"speaker", "reporter"}:
            said_by_map.setdefault((person, revision, role), []).append(span_ref)
        if revision is not None and role in {"actor", "subject", "recipient"}:
            part_map.setdefault((person, revision, role), []).append(span_ref)
    people = []
    for person, groups in sorted(by_person.items()):
        reviewed = [rev for rev in groups if rev is not None]
        if len(reviewed) > 1:
            raise ValueError("Review conflicting person revisions before publication")
        revision = reviewed[0] if reviewed else None
        people.append(dict(ref=record_id("person", person), revision=revision,
                           reviewed=revision is not None, spans=groups[revision]))
    said_by = [
        dict(ref=record_id("person", person), revision=revision, role=role, spans=spans_list)
        for (person, revision, role), spans_list in sorted(said_by_map.items())
    ]
    participated = [
        dict(ref=record_id("person", person), revision=revision, role=role, spans=spans_list)
        for (person, revision, role), spans_list in sorted(part_map.items())
    ]
    return people, said_by, participated


def _time_bound_from_resolved(resolved: dict[str, Any]) -> dict[str, Any]:
    tb: dict[str, Any] = {"precision": resolved.get("precision") or "unknown"}
    if resolved.get("basis"):
        tb["basis"] = resolved["basis"]
    if resolved.get("stated_words"):
        tb["stated_words"] = resolved["stated_words"]
    if resolved.get("relative_offset"):
        tb["relative_offset"] = resolved["relative_offset"]
    if resolved.get("tz_name"):
        tb["tz_name"] = resolved["tz_name"]
    if resolved.get("tz_offset_min") is not None:
        tb["tz_offset_min"] = resolved["tz_offset_min"]
    if resolved.get("tz_source"):
        tb["tz_source"] = resolved["tz_source"]
    if resolved.get("start"):
        tb["start"] = datetime_value(resolved["start"])
    if resolved.get("end"):
        tb["end"] = datetime_value(resolved["end"])
    return tb


_RECOVERED_FROM_KEYS = frozenset({
    "account", "context_record_id", "conversation", "cp_end", "cp_start",
    "export", "generation", "generation_key", "occurrence_id", "ordinal",
    "platform", "source_role", "turn", "unit_id", "version_id",
})


def _recovered_from_anchor(anchor: dict[str, Any], source_role: Any, **overrides: Any) -> dict[str, Any]:
    merged = {**anchor, "source_role": source_role, **overrides}
    return {k: v for k, v in merged.items() if k in _RECOVERED_FROM_KEYS}


def _case_law_entries(candidate: dict, candidate_id: str) -> list[dict[str, Any]]:
    anchor = candidate["context_anchors"][0]
    payload = candidate["payload"]
    citation_spans = payload["citation"]["spans"]
    if len(citation_spans) != 1:
        return []
    base_start = citation_spans[0]["start"]
    base_end = citation_spans[0]["end"]
    text = candidate["exact_text"]
    entries = []
    for item in payload.get("case_law_references") or []:
        start, end = item.get("start"), item.get("end")
        if type(start) is not int or type(end) is not int or not (base_start <= start < end <= base_end):
            continue
        if text[start - base_start:end - base_start] != item.get("citation_as_written"):
            raise ValueError("Legal citation span no longer matches the cited source")
        ref_id = record_id("case_law_reference", key([candidate_id, start, end, item["citation_as_written"]]))
        recovered_anchor = _recovered_from_anchor(
            anchor,
            candidate["source_role"],
            cp_start=anchor["cp_start"] + (start - base_start),
            cp_end=anchor["cp_start"] + (end - base_start),
        )
        entries.append({
            "id": ref_id,
            "content": {
                "citation_as_written": item["citation_as_written"],
                "recovered_from": [recovered_anchor],
                "source_span_refs": [mention_ref(candidate_id, anchor["version_id"], start, end)],
                "ref_rev": 1,
                "verification_status": "unverified",
            },
        })
    return entries


def publication(candidate: dict, candidate_id: str, moment: datetime, decision, edit: str | None) -> dict:
    """Materialize an attributed candidate and retain its immutable first revision."""
    anchor = candidate["context_anchors"][0]
    run_id = candidate["extraction_run_id"]
    claim = record_id("claim", [[anchor["platform"], anchor.get("account") or "", anchor["conversation"], anchor["turn"]],
                                anchor["cp_start"], anchor["cp_end"], anchor["ordinal"]])
    table, fields = _typed_fields(candidate, candidate["statement"])
    if candidate["payload"].get("rule") in (RECIPE, SEMANTIC):
        claim = record_id(table, candidate_id)
    snapshot = record_id("knowledge_snapshot", candidate_id)
    revision = record_id("item_revision", [claim, 1])
    source = ref("analysis/main", anchor["occurrence_id"], anchor["version_id"])
    payload = candidate["payload"]
    if table in {"draft_work", "draft_revision"}:
        recovered_anchor = _recovered_from_anchor(anchor, candidate["source_role"])
        content: dict[str, Any] = {
            **fields,
            "recovered_from": [recovered_anchor],
            "ref_rev": 1,
            "reference_revision": source,
        }
        if table == "draft_work" and edit is not None:
            content["title"] = edit[:120]
    else:
        content = {
            "matter_ref": candidate["matter_ref"], "container_id": candidate["container_id"],
            "package_id": candidate["package_id"], "context_anchors": [anchor],
            **fields, "source_role": candidate["source_role"],
            "said_at": datetime_value(payload.get("said_at")),
            "said_at_source": "Exact chat turn timestamp", "occurred": {"precision": "unknown"},
            "occurred_stated": {"precision": "unknown"}, "unresolved_time": ["Occurrence date is unresolved"],
            "author_ref": ref("analysis/main", anchor["turn"], anchor["generation"]),
            "knowledge_snapshot_ref": ref("analysis/main", str(snapshot), anchor["generation"]),
            "source_span_refs": [source], "statement_time_refs": [source], "input_revision_refs": [source],
            "run_ref": ref("analysis/main", run_id, anchor["generation"]),
            "provenance": candidate["provenance"], "rev": 1, "stage": "analysis",
            "review_state": "reviewed", "kept": decision,
        }
        if table == "assessment":
            content["as_of"] = datetime_value(moment)
        temporal = [t for detail in payload.get("semantic", []) for t in detail.get("times", [])
                    if t.get("clock") == "occurrence" and t.get("turn_id") == anchor["turn"]
                    and anchor["cp_start"] <= t["start"] < t["end"] <= anchor["cp_end"]]
        if not temporal and payload.get("temporal_proposals"):
            temporal = [t for t in payload["temporal_proposals"] if t.get("clock") == "occurrence"]
        if temporal:
            content["unresolved_time"] = list(dict.fromkeys(t["text"] for t in temporal))
            if len(content["unresolved_time"]) == 1:
                stamp = temporal[0]
                resolved = stamp.get("resolved_time")
                if resolved:
                    content["occurred_stated"] = _time_bound_from_resolved(resolved)
                else:
                    content["occurred_stated"] = {"precision": stamp["precision"], "stated_words": stamp["text"],
                                                  "basis": "Source wording, unresolved " + stamp.get("relationship", "unknown")}
    prior = None
    if edit is not None:
        if table in {"draft_work", "draft_revision"}:
            prior = {**content}
            content["ref_rev"] = 2
            revision = record_id("item_revision", [claim, 2])
        else:
            prior = {**content, "stage": "context", "review_state": "candidate", "kept": None}
            content.update(_typed_fields(candidate, edit)[1], rev=2)
            revision = record_id("item_revision", [claim, 2])
    related = payload.get("account_id") if table == "event" else payload.get("event_id")
    people, said_by, participated = _people(payload, candidate_id, anchor["version_id"], candidate["exact_text"])
    if candidate.get("source_role") == "assistant":
        said_by = []
    if table != "event":
        participated = []
    assesses = []
    if table == "assessment" and (payload.get("work_product") or {}).get("assessment_target"):
        raw_target = payload["work_product"]["assessment_target"]
        if isinstance(raw_target, str) and ":" in raw_target:
            tbl, key_part = raw_target.split(":", 1)
            target_ref = record_id(tbl, key_part)
        else:
            target_ref = raw_target
        assesses.append({
            "target": target_ref,
            "reason": candidate["statement"][:240],
        })
    return {
        "related": record_id("analysis_candidate", related) if related else None,
        "people": people,
        "said_by": said_by,
        "participated": participated,
        "assesses": assesses,
        "case_law_refs": _case_law_entries(candidate, candidate_id),
        "claim": claim, "item_table": table, "revision": revision, "snapshot": snapshot,
        "prior_revision": record_id("item_revision", [claim, 1]) if prior else None, "prior_content": prior,
        "claim_content": content, "snapshot_content": {"as_of": datetime_value(moment),
            "generations": [anchor["generation"]], "included": [anchor["occurrence_id"]], "limitations": []},
    }
