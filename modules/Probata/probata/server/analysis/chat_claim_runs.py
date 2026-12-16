"""Candidate extraction and typed publication for exact approved AI-chat spans."""

from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import UTC, datetime
from typing import Any

import httpx

from server.analysis.surreal_client import load_analysis_db_config, open_analysis_sdk
from server.temporal.package_analysis_projection import _checked_query, datetime_value, record_id, ref

WORKFLOW = "ExtractApprovedChatClaims"
RUN_PREFIX = "chat-claims-"
RECIPE = "explicit-chat-accounts/v1"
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


def run_key(citation: dict) -> str:
    return RUN_PREFIX + key([RECIPE, citation])


def analysis_connection(*, worker: bool = False):
    return open_analysis_sdk(load_analysis_db_config(convention="PACKAGE_ANALYSIS_SURREAL" if worker else None))


def source_candidates(opened: dict, citation: dict, run_id: str) -> list[dict]:
    """Copy exact first-person sentences and their field coordinates. This makes no model calls."""
    candidates: dict[str, dict] = {}
    for piece in opened["pieces"]:
        if piece["role"] not in HUMAN_ROLES:
            continue
        body = piece["text"]
        for match in SENTENCE.finditer(body):
            quote = match[0].strip()
            if len(quote) < 18 or len(quote) > 1200 or quote.endswith("?") or not ACCOUNT.match(quote):
                continue
            left = match.start() + len(match[0]) - len(match[0].lstrip())
            right = left + len(quote)
            span = {field: piece[field] for field in ("conversation_id", "turn_id", "field_pointer")}
            span.update(start=piece["start"] + left, end=piece["start"] + right)
            exact = {**citation, "spans": [span]}
            candidate_id = key([RECIPE, {k: citation[k] for k in ("package_id", "occurrence_id", "version_id")}, span])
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
                    "candidate_type": "assertion", "statement": quote, "exact_text": quote,
                    "status": "pending", "context_anchors": [anchor],
                    "payload": {"citation": exact, "said_at": (piece.get("time") or {}).get("said_at"),
                                "rule": RECIPE},
                    "provenance": {"origin": "deterministic_check", "author": RECIPE, "run": run_id},
                },
            }
    return list(candidates.values())


SAVE_CANDIDATES = """
BEGIN TRANSACTION;
LET $prior = SELECT VALUE id FROM ONLY $run;
IF $prior = NONE {
    CREATE ONLY $run CONTENT $receipt;
    FOR $item IN $candidates {
        LET $target = $item.id;
        IF (SELECT VALUE id FROM ONLY $target) = NONE {
            CREATE ONLY $target CONTENT $item.content;
        };
    };
};
COMMIT TRANSACTION;
"""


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
    if run_id != run_key(citation):
        raise ValueError("Extraction run does not match its approved source pin")
    stamp = datetime.now(UTC)
    opened = reopen_source(citation)
    candidates = source_candidates(opened, citation, run_id)
    source = ref("analysis/main", citation["occurrence_id"], citation["version_id"])
    receipt = {
        "started_at": datetime_value(stamp), "completed_at": datetime_value(datetime.now(UTC)),
        "outcome": "completed", "coverage": {
            "search_or_selection_method": RECIPE, "included_source_refs": [source],
            "failed_source_refs": [], "omitted_source_refs": [], "limitations": ["Explicit first-person accounts only"],
        },
        "processing_identity": {"run_id": run_id, "idempotency_key": run_id, "recipe_version": RECIPE,
                                "input_snapshot": source},
    }
    with analysis_connection(worker=True) as db:
        _checked_query(db, SAVE_CANDIDATES, {"run": record_id("processing_run", run_id),
                                            "receipt": receipt, "candidates": candidates})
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
    CREATE ONLY $decision CONTENT $action;
    IF $claim != NONE {
        CREATE ONLY $snapshot CONTENT $snapshot_content;
        CREATE ONLY $claim CONTENT $claim_content;
        IF $prior_revision != NONE {
            CREATE ONLY $prior_revision SET item = $claim, item_table = 'claim', rev = 1,
                payload = $prior_content, cause = 'extraction', superseded_at = $action.decided_at;
        };
        CREATE ONLY $revision SET item = $claim, item_table = 'claim', rev = $claim_content.rev,
            payload = $claim_content, cause = $revision_cause, decision = $decision;
    };
    UPDATE ONLY $candidate SET status = $status, decision = $decision, decided_by = $action.decided_by,
        decided_at = $action.decided_at, updated_at = $action.decided_at, note = $action.reason,
        published_target = $claim, edited_payload = $edit, payload.review_request = NONE;
};
COMMIT TRANSACTION;
"""


def publication(candidate: dict, candidate_id: str, moment: datetime, decision, edit: str | None) -> dict:
    """Materialize a claim as an attributed assertion and retain its immutable first revision."""
    anchor = candidate["context_anchors"][0]
    run_id = candidate["extraction_run_id"]
    claim = record_id("claim", [[anchor["platform"], anchor.get("account") or "", anchor["conversation"], anchor["turn"]],
                                anchor["cp_start"], anchor["cp_end"], anchor["ordinal"]])
    snapshot = record_id("knowledge_snapshot", candidate_id)
    revision = record_id("item_revision", [claim, 1])
    source = ref("analysis/main", anchor["occurrence_id"], anchor["version_id"])
    content = {
        "matter_ref": candidate["matter_ref"], "container_id": candidate["container_id"],
        "package_id": candidate["package_id"], "context_anchors": [anchor],
        "quote": candidate["exact_text"], "proposition": candidate["statement"], "kind_label": "claim",
        "statement_kind": "assertion", "stance": "uncertain", "knowledge_basis": "unknown",
        "attribution_note": "Account stated in the human chat turn", "source_role": candidate["source_role"],
        "statement_source_relation": "asserts", "said_at": datetime_value(candidate["payload"].get("said_at")),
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
        content.update(proposition=edit, rev=2)
        revision = record_id("item_revision", [claim, 2])
    return {
        "claim": claim, "revision": revision, "snapshot": snapshot,
        "prior_revision": record_id("item_revision", [claim, 1]) if prior else None, "prior_content": prior,
        "claim_content": content, "snapshot_content": {"as_of": datetime_value(moment),
            "generations": [anchor["generation"]], "included": [anchor["occurrence_id"]], "limitations": []},
    }
