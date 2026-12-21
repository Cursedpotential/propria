"""Candidate extraction and typed publication for exact approved AI-chat spans."""

from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import UTC, datetime
from typing import Any

import httpx

from server.analysis.message_revisions import CHECK_MESSAGE_PINS
from server.analysis.surreal_client import load_analysis_db_config, open_analysis_sdk
from server.temporal.package_analysis_projection import _checked_query, datetime_value, record_id, ref

WORKFLOW = "ExtractApprovedChatClaims"
RUN_PREFIX = "chat-claims-"
LEGACY = "explicit-chat-accounts/v1"
RECIPE = "typed-chat-passes/v2"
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


def run_key(citation: dict, recipe: str = RECIPE) -> str:
    return RUN_PREFIX + key([recipe, citation])


def analysis_connection(*, worker: bool = False):
    return open_analysis_sdk(load_analysis_db_config(convention="PACKAGE_ANALYSIS_SURREAL" if worker else None))


def _window(params):
    citation = params["citation"]
    if params["recipe"] != RECIPE or params["run_id"] != run_key(citation):
        raise ValueError("Wrong extraction recipe or pin")
    return reopen_source(citation)


def _fingerprint(opened):
    return key([[p["turn_id"], p["role"], p["text"]] for p in opened["pieces"] + opened["neighbors"]])


def read_chat_units(params):
    from server.analysis.chat_passes import first_read

    opened = _window(params)
    return {"pin": _fingerprint(opened), "units": first_read(opened["pieces"])}


def find_chat_omissions(params):
    import spacy
    from server.analysis.chat_passes import omissions

    opened = _window(params)
    first = params["read_chat_units"]
    if first["pin"] != _fingerprint(opened):
        raise ValueError("Chat window changed between passes")
    return omissions(opened["pieces"], first["units"], spacy.load("en_core_web_sm"))


def _legacy_units(pieces):
    for index, piece in enumerate(pieces):
        if piece["role"] not in HUMAN_ROLES:
            continue
        for match in SENTENCE.finditer(piece["text"]):
            quote = match[0].strip()
            if 18 <= len(quote) <= 1200 and not quote.endswith("?") and ACCOUNT.match(quote):
                left = match.start() + len(match[0]) - len(match[0].lstrip())
                yield index, left, left + len(quote), "assertion"


KINDS = {"reported": "assertion", "observation": "assertion", "thought": "interpretation",
         "implicit_question": "question", "assistant_context": "interpretation"}


def source_candidates(opened, citation, run_id, passes=None):
    candidates = {}
    recipe = RECIPE if passes else LEGACY
    pieces = opened["pieces"]
    if passes and passes["read_chat_units"]["pin"] != _fingerprint(opened):
        raise ValueError("Chat window changed before staging")
    first = passes["read_chat_units"]["units"] if passes else list(_legacy_units(pieces))
    second = passes["find_chat_omissions"] if passes else {"extra": [], "mentions": []}
    context = [{"turn_id": p["turn_id"], "role": p["role"]} for p in opened.get("neighbors", [])]
    accounts = {}
    for index, left, right, reading in first + second["extra"]:
        stage = 1 if [index, left, right, reading] in first or not passes else 2
        piece = pieces[index]
        kind = KINDS.get(reading, reading)
        if not 0 <= left < right <= len(piece["text"]):
            raise ValueError("Invalid source interval")
        quote = piece["text"][left:right]
        mentions = [{"label": label, "start": piece["start"] + a, "end": piece["start"] + b,
                     "text": piece["text"][a:b]} for j, a, b, label in second["mentions"]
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
        candidates[candidate_id] = {
            "id": record_id("analysis_candidate", candidate_id),
            "content": {
                "extraction_run_id": run_id, "processing_run": record_id("processing_run", run_id),
                "package_id": citation["package_id"], "container_id": opened["container_id"],
                "matter_ref": opened["matter_id"], "source_kind": "ai_conversation", "source_role": piece["role"],
                "candidate_type": kind, "statement": quote, "exact_text": quote,
                "status": "pending", "context_anchors": [anchor],
                "payload": {"citation": exact, "said_at": (piece.get("time") or {}).get("said_at"),
                            "rule": recipe, "reading": reading, "pass_number": stage,
                            "mentions": mentions, "context_turns": context},
                "provenance": {"origin": "deterministic_check", "author": recipe, "run": run_id},
            },
        }
        if kind in {"assertion", "recollection"}:
            accounts[index, left, right] = candidate_id
        elif (index, left, right) in accounts:
            account_id = accounts[index, left, right]
            candidates[candidate_id]["content"]["payload"]["account_id"] = account_id
            if kind == "event_candidate":
                candidates[account_id]["content"]["payload"]["event_id"] = candidate_id
    return list(candidates.values())


def _registry_mentions(db, candidates):
    """A name match is a proposal. Keep all alternative approved references."""
    people = db.query(
        "SELECT id, name, canonical_name, short_name FROM person "
        "WHERE review_status = 'approved' AND requires_human_review = false"
    ).first()
    aliases = {}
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



SAVE_CANDIDATES = """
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
};
COMMIT TRANSACTION;
""".replace("__CHECK_MESSAGE_PINS__", CHECK_MESSAGE_PINS)


def reopen_source(citation: dict) -> dict:
    """Read the approved package version through the same registered adapter as extraction."""
    package_id = citation["package_id"]
    if not re.fullmatch(r"pkg_[a-z0-9]+", package_id):
        raise ValueError("Invalid chat Package identity")
    with httpx.Client(timeout=150, trust_env=False) as client:
        response = client.post(
            os.environ["PLATFORM_API_URL"].rstrip("/") + f"/v1/ai-chats/{package_id}/passages/open",
            json={"citation": citation, "scope": citation["scope"]},
        )
        if not response.is_success:
            raise RuntimeError(f"Approved passage could not be opened (HTTP {response.status_code})")
        opened = response.json()
    if any(citation.get(field) != value for field, value in opened["source"].items()):
        raise ValueError("The reopened chat does not match the extraction pin")
    return opened


def extract_approved_chat_claims(params: dict) -> dict:
    """Normal Temporal activity entry point. History receives the pin and counts, never the text."""
    citation, run_id = params["citation"], params["run_id"]
    recipe = params.get("recipe", LEGACY)
    if recipe not in {LEGACY, RECIPE} or run_id != run_key(citation, recipe):
        raise ValueError("Extraction run does not match its approved source pin")
    stamp = datetime.now(UTC)
    opened = reopen_source(citation)
    candidates = source_candidates(opened, citation, run_id, params if recipe == RECIPE else None)
    source = ref("analysis/main", citation["occurrence_id"], citation["version_id"])
    receipt = {
        "started_at": datetime_value(stamp), "completed_at": datetime_value(datetime.now(UTC)),
        "outcome": "completed", "coverage": {
            "search_or_selection_method": recipe, "included_source_refs": [source],
            "failed_source_refs": [], "omitted_source_refs": [], "limitations": ["Explicit first-person accounts only" if recipe == LEGACY else "Local linguistic candidates, unverified roles and dates"],
        },
        "processing_identity": {"run_id": run_id, "idempotency_key": run_id, "recipe_version": recipe,
                                "input_snapshot": source},
    }
    with analysis_connection(worker=True) as db:
        if recipe == RECIPE:
            _registry_mentions(db, candidates)
        _checked_query(db, SAVE_CANDIDATES, {"run": record_id("processing_run", run_id),
                                            "receipt": receipt, "candidates": candidates, "message_pins": []})
        counts = db.query(
            "SELECT count() AS total FROM analysis_candidate WHERE extraction_run_id = $run GROUP ALL",
            {"run": run_id},
        ).first()
        pending = db.query(
            "SELECT id FROM analysis_candidate WHERE extraction_run_id = $run "
            "AND status IN ['pending','deferred'] ORDER BY id", {"run": run_id},
        ).first()
    return {"extraction_run_id": run_id, "candidates": counts[0]["total"] if counts else 0,
            "pending": [str(row["id"].id) for row in pending], "model_calls": 0}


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
        CREATE ONLY $revision SET item = $claim, item_table = $item_table, rev = $claim_content.rev,
            payload = $claim_content, cause = $revision_cause, decision = $decision;
        IF $item_table IN ['claim', 'recollection', 'interpretation'] {
            FOR $person IN $people {
                IF (SELECT VALUE id FROM ONLY $person WHERE review_status = 'approved' AND requires_human_review = false) != NONE {
                    RELATE $claim->mentions->$person SET status = 'proposed',
                        basis = 'Registered name in approved source span, identity unconfirmed',
                        source_span_refs = $claim_content.source_span_refs, run_ref = $claim_content.run_ref;
                };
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


def _typed_fields(candidate, statement):
    kind = candidate["candidate_type"]
    reading = candidate["payload"].get("reading")
    if kind == "assertion":
        reported = reading == "reported"
        return "claim", {
            "quote": candidate["exact_text"], "proposition": statement, "kind_label": "claim",
            "statement_kind": "observation" if reading == "observation" else "assertion",
            "stance": "uncertain", "knowledge_basis": "reported" if reported else "unknown",
            "attribution_note": "Reported speech, speaker unresolved" if reported else "Account stated in the human chat turn",
            "statement_source_relation": "reports" if reported else "asserts",
        }
    if kind == "event_candidate":
        return "event", {"description": statement}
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
        return kind, {"reading": statement, "thought_function": "interpretation",
                      "inferential_step": "Assistant context only" if reading == "assistant_context" else "Speaker's reading"}
    raise ValueError("Unsupported chat candidate type")


def publication(candidate: dict, candidate_id: str, moment: datetime, decision, edit: str | None) -> dict:
    """Materialize a claim as an attributed assertion and retain its immutable first revision."""
    anchor = candidate["context_anchors"][0]
    run_id = candidate["extraction_run_id"]
    claim = record_id("claim", [[anchor["platform"], anchor.get("account") or "", anchor["conversation"], anchor["turn"]],
                                anchor["cp_start"], anchor["cp_end"], anchor["ordinal"]])
    table, fields = _typed_fields(candidate, candidate["statement"])
    if candidate["payload"].get("rule") == RECIPE:
        claim = record_id(table, candidate_id)
    snapshot = record_id("knowledge_snapshot", candidate_id)
    revision = record_id("item_revision", [claim, 1])
    source = ref("analysis/main", anchor["occurrence_id"], anchor["version_id"])
    content = {
        "matter_ref": candidate["matter_ref"], "container_id": candidate["container_id"],
        "package_id": candidate["package_id"], "context_anchors": [anchor],
        **fields, "source_role": candidate["source_role"], "discovered_at": candidate["created_at"],
        "said_at": datetime_value(candidate["payload"].get("said_at")),
        "said_at_source": "Exact chat turn timestamp", "occurred": {"precision": "unknown"},
        "occurred_stated": {"precision": "unknown"}, "unresolved_time": ["Occurrence date is unresolved"],
        "author_ref": ref("analysis/main", anchor["turn"], anchor["generation"]),
        "knowledge_snapshot_ref": ref("analysis/main", str(snapshot), anchor["generation"]),
        "source_span_refs": [source], "statement_time_refs": [source], "input_revision_refs": [source],
        "run_ref": ref("analysis/main", run_id, anchor["generation"]),
        "provenance": candidate["provenance"], "rev": 1, "stage": "analysis",
        "review_state": "reviewed", "kept": decision,
    }
    prior = None
    if edit is not None:
        prior = {**content, "stage": "context", "review_state": "candidate", "kept": None}
        content.update(_typed_fields(candidate, edit)[1], rev=2)
        revision = record_id("item_revision", [claim, 2])
    payload = candidate["payload"]
    related = payload.get("account_id") if table == "event" else payload.get("event_id")
    people = {m["person_ids"][0] for m in payload.get("mentions", []) if len(m.get("person_ids", [])) == 1}
    return {
        "related": record_id("analysis_candidate", related) if related else None,
        "people": [record_id("person", person) for person in sorted(people)],
        "claim": claim, "item_table": table, "revision": revision, "snapshot": snapshot,
        "prior_revision": record_id("item_revision", [claim, 1]) if prior else None, "prior_content": prior,
        "claim_content": content, "snapshot_content": {"as_of": datetime_value(moment),
            "generations": [anchor["generation"]], "included": [anchor["occurrence_id"]], "limitations": []},
    }
