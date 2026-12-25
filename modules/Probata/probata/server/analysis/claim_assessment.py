"""Typed commands for the existing review decision and draft assessment tables."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from server.analysis.chat_claim_runs import (
    PUBLISH_DECISION,
    analysis_connection,
    key,
    publication,
    reopen_source,
)
from server.analysis.human_message_review import TYPES as HUMAN_TYPED_TYPES
from server.analysis.human_message_review import typed_message_publication, verify_typed_message
from server.analysis.message_revisions import MESSAGE_PIN
from server.analysis.message_stretch_review import (
    KIND,
    SOURCE_KIND,
    message_stretch_publication,
    verify_message_stretch,
)
from server.temporal.package_analysis_projection import _checked_query, datetime_value, record_id, ref

ACTION_STATUS = {"accept": "accepted", "edit": "edited", "defer": "deferred", "reject": "rejected"}
ACTION_VERDICT = {"accept": ("keep", "keep"), "edit": ("correct", "modify_to_keep"),
                  "defer": ("tick", "not_now"), "reject": ("reject", "drop")}

class DecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_key: UUID
    action: Literal["accept", "edit", "defer", "reject"]
    edited: str | None = Field(default=None, min_length=1, max_length=1200, pattern=r"\S")
    note: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def edit_matches_action(self):
        if (self.action == "edit") != (self.edited is not None):
            raise ValueError("Edit requires a replacement proposition")
        return self



def _decision_for_key(db, key: str):
    return next(iter(db.query("SELECT * FROM review_decision WHERE request_key = $key LIMIT 1", {"key": key}).first()), None)



def _apply_decision(candidate_id: str, command: dict) -> None:
    candidate_ref = record_id("analysis_candidate", candidate_id)
    body = DecisionInput.model_validate(command["body"])
    owner = command["owner"]
    key = str(body.request_key)
    stamped = datetime.fromisoformat(command['time'])
    request_value = body.model_dump(mode="json", exclude={"request_key"}, exclude_none=True)
    with analysis_connection(worker=True) as db:
        candidate = _load(db, candidate_id)
        previous = _decision_for_key(db, key)
        status = ACTION_STATUS[body.action]
        verdict, disposition = ACTION_VERDICT[body.action]
        decision = record_id("review_decision", [candidate_ref, "disposition", datetime_value(stamped)])
        if not previous:
            if candidate["status"] not in {"pending", "deferred"}:
                raise ValueError("This candidate already has a final decision")
            action = {"target": candidate_ref, "target_field": "disposition", "verdict": verdict,
                      "candidate_disposition": disposition, "surface": "P3", "request_key": key,
                      "reason": body.note, "decided_value": {"v": request_value},
                      "decided_by": owner, "decided_at": datetime_value(stamped)}
            target: dict[str, Any] = {"item_table": None, "claim": None, "revision": None, "snapshot": None, "claim_content": None,
                                      "snapshot_content": None, "prior_revision": None, "prior_content": None}
            pins = []
            if body.action in {"accept", "edit"}:
                if candidate["source_kind"] == SOURCE_KIND:
                    publish = message_stretch_publication if candidate["candidate_type"] == KIND else typed_message_publication
                    target = publish(candidate, candidate_id, stamped, decision, body.edited)
                    pins = candidate["payload"]["message_pins"]
                else:
                    target = publication(candidate, candidate_id, stamped, decision, body.edited)
            target.setdefault("related", None)
            target.setdefault("people", [])
            target.setdefault("said_by", [])
            target.setdefault("participated", [])
            target.setdefault("assesses", [])
            target.setdefault("case_law_refs", [])
            _checked_query(db, PUBLISH_DECISION, {
                "candidate": candidate_ref, "decision": decision, "action": action, "status": status, "message_pins": pins,
                "edit": {"statement": body.edited} if body.edited is not None else None,
                "revision_cause": "correction" if body.action == "edit" else "review", **target,
            })
            previous = _decision_for_key(db, key)
            candidate = db.query("SELECT * FROM ONLY $candidate", {"candidate": candidate_ref}).first()
        if (not previous or str(previous["target"]) != str(candidate_ref)
                or previous.get("decided_by") != owner
                or (previous.get("decided_value") or {}).get("v") != request_value):
            raise ValueError("This request key belongs to a different decision")


def _load(db, candidate_id: str):
    cid = record_id("analysis_candidate", candidate_id)
    row = db.query("SELECT * FROM ONLY $id", {"id": cid}).first()
    if not row or (row["source_kind"] != "ai_conversation" and not (
        row["source_kind"] == SOURCE_KIND and row["candidate_type"] in {KIND, *HUMAN_TYPED_TYPES}
    )):
        raise ValueError("Review source unavailable")
    return row


def _claim(db, row, rev=None):
    if row["status"] not in {"accepted", "edited"} or not row.get("published_target"):
        raise ValueError("Review has no published claim")
    claim = db.query("SELECT * FROM ONLY $target", {"target": row["published_target"]}).first()
    if (not claim or claim["review_state"] != "reviewed" or str(claim["kept"]) != str(row["decision"])
            or claim["matter_ref"] != row["matter_ref"] or claim["quote"] != row["exact_text"]
            or (rev is not None and claim["rev"] != rev)):
        raise ValueError("The approved claim or its source changed")
    return claim


def _verify(row):
    if row["source_kind"] == SOURCE_KIND:
        verify = verify_message_stretch if row["candidate_type"] == KIND else verify_typed_message
        verify(row, worker=True)
        return
    opened = reopen_source(row["payload"]["citation"])
    if ([p["text"] for p in opened["pieces"]] != [row["exact_text"]]
            or opened["pieces"][0]["role"] != row["source_role"]
            or opened["matter_id"] != row["matter_ref"] or opened["container_id"] != row["container_id"]):
        raise ValueError("The approved source no longer matches this exact passage")


def resolve_claim_review(params: dict) -> dict:
    cid = params["candidate"]
    with analysis_connection(worker=True) as db:
        row = _load(db, cid)
        command = row["payload"].get("review_request")
        request_key = params.get("request_key")
        if request_key is not None and (
            not command or command["body"]["request_key"] != request_key
        ):
            return {"status": row["status"], "rev": 0}
        if command and row["status"] in {"pending", "deferred"}:
            if command["body"]["action"] in {"accept", "edit"}:
                _verify(row)
            _apply_decision(cid, command)
            row = _load(db, cid)
        if (row["candidate_type"] != "assertion" or row["source_kind"] == SOURCE_KIND) and row["status"] in {"accepted", "edited"}:
            return {"status": "published", "rev": 0}
        rev = _claim(db, row)["rev"] if row["status"] in {"accepted", "edited"} else 0
        return {"status": row["status"], "rev": rev}


def verify_claim_source(params: dict) -> dict:
    with analysis_connection(worker=True) as db:
        row = _load(db, params["candidate"])
        _claim(db, row, params["rev"])
    _verify(row)
    return {"verified": True}



RECIPE = "ragflow-message-context/v1"
SCOPE = "Normalized messages only. Up to 64 lexical candidates and eight ranked results. GPS and attachments were not searched."
CONTEXT = "Shared wording can refer to a different event. These messages have not been assessed for support or contradiction."

SAVE_ASSESSMENT = """
BEGIN TRANSACTION;
IF (SELECT VALUE id FROM ONLY $card) = NONE {
    LET $checked = SELECT VALUE id FROM ONLY $claim WHERE rev = $rev AND kept = $decision
        AND review_state = 'reviewed' AND proposition = $prop_content.text;
    IF $checked = NONE { THROW 'review_changed'; };
    IF (SELECT VALUE decision FROM ONLY $candidate) != $decision { THROW 'decision_changed'; };
    CREATE ONLY $run CONTENT $receipt;
    CREATE ONLY $prop CONTENT $prop_content;
    CREATE ONLY $prop_revision SET item = $prop, item_table = 'proposition', rev = 1,
        payload = $prop_content, cause = 'extraction';
    FOR $link IN $links {
        LET $msg = type::record($link.pin.item_id);
        LET $check = SELECT VALUE id FROM ONLY $msg WHERE raw.id != NONE AND __DIGEST__ = $link.pin.revision_id;
        IF $check = NONE { THROW 'message_changed'; };
        RELATE $msg->evidence_relation->$prop SET id = $link.edge, rev = 1,
            evaluated_question = 'interpretation', evidence_revision = $link.pin,
            target_revision = $content.proposition_revision, target_rev = 1,
            stance = 'context_for', rationale = $link.reason, independence = 'unknown',
            limitations = $content.uncertainties, review_state = 'candidate',
            run_ref = $content.run_ref, knowledge_snapshot_ref = $content.knowledge_snapshot_ref;
    };
    CREATE ONLY $card CONTENT $content;
    CREATE ONLY $card_revision SET item = $card, item_table = 'evidence_assessment',
        rev = 1, payload = $history, cause = 'extraction';
};
COMMIT TRANSACTION;
""".replace("__DIGEST__", MESSAGE_PIN)


def _card_id(cid, rev):
    return record_id("evidence_assessment", key([cid, rev, RECIPE]))


def save_claim_assessment(params: dict) -> dict:
    cid, rev, result = params["candidate"], params["rev"], params["retrieval"]
    hits = result["hits"]
    if (result["tool"] != "rank_message_sources" or result["terms"] < 1
            or not 0 <= len(hits) <= min(result["scanned"], 8)
            or len({h["id"] for h in hits}) != len(hits)
            or any(not h["id"].startswith("message:") or len(h["digest"]) != 64 for h in hits)):
        raise ValueError("Invalid RAGFlow source receipt")
    card = _card_id(cid, rev)
    prop = record_id("proposition", card.id)
    run = record_id("processing_run", card.id)
    with analysis_connection(worker=True) as db:
        row = _load(db, cid)
        claim = _claim(db, row, rev)
        source = ref("analysis/main", str(claim["id"]), str(rev))
        fields = ("matter_ref", "container_id", "package_id", "author_ref", "context_anchors",
                  "said_at", "said_at_source", "occurred", "occurred_stated", "applies",
                  "statement_time_refs", "occurrence_time_refs", "applicability_time_refs",
                  "knowledge_as_of", "discovered_at", "knowledge_snapshot_ref", "unresolved_time",
                  "source_span_refs", "source_chunk_refs", "source_role", "domain", "sensitivity")
        common = {field: claim[field] for field in fields if claim.get(field) is not None}
        common.update(rev=1, stage="analysis", review_state="candidate",
                      run_ref=ref("analysis/main", str(run), RECIPE),
                      provenance={"origin": "deterministic_check", "author": RECIPE, "run": params["workflow"]})
        links = [{"edge": record_id("evidence_relation", key([card.id, h["id"]])),
                  "pin": ref("analysis/main", h["id"], h["digest"]),
                  "reason": "RAGFlow lexical match. Review the wording and speaker in context."} for h in hits]
        inputs = [source] + [link["pin"] for link in links]
        missing = list(claim.get("unresolved_time", []))
        if not claim.get("discovered_at"):
            missing.append("When was this first learned?")
        if not claim.get("knowledge_as_of"):
            missing.append("What was known at the time?")
        content = {
            **common, "assessment": "unassessed", "proposition": prop,
            "proposition_revision": ref("analysis/main", str(prop), "1"),
            "input_revision_refs": inputs,
            "evidence_relation_refs": [ref("analysis/main", str(link["edge"]), "1") for link in links],
            "reasoning": ("Review these possible matches against the original account." if hits else
                          "No matching text in this search. The account remains unassessed."),
            "missing_information": missing, "uncertainties": [CONTEXT, SCOPE],
        }
        receipt = {
            "started_at": datetime_value(params["started"]), "completed_at": datetime_value(datetime.now(UTC)),
            "outcome": "completed", "coverage": {
                "search_or_selection_method": RECIPE, "included_source_refs": inputs,
                "failed_source_refs": [], "omitted_source_refs": [], "limitations": [SCOPE, CONTEXT],
            },
            "processing_identity": {"run_id": params["workflow"], "idempotency_key": str(run),
                                    "recipe_version": RECIPE, "input_snapshot": source},
        }
        _checked_query(db, SAVE_ASSESSMENT, {
            "candidate": row["id"], "claim": claim["id"], "decision": row["decision"], "rev": rev,
            "prop": prop, "prop_content": {**common, "text": claim["proposition"], "input_revision_refs": [source]},
            "card": card, "content": content, "run": run, "receipt": receipt, "links": links,
            "prop_revision": record_id("item_revision", [prop, 1]),
            "card_revision": record_id("item_revision", [card, 1]),
            "history": {**content, "retrieval": result},
        })
        saved = read_assessment(db, cid)
        if not saved or saved["state"] != "ready":
            raise RuntimeError("The saved assessment could not be verified")
        return {"card_id": str(card), "rev": rev, "matches": len(saved["messages"]), "model_calls": 0}


def assessment_revision(db, cid):
    row = _load(db, cid)
    if row["candidate_type"] != "assertion" or row["source_kind"] == SOURCE_KIND:
        raise ValueError("Comparative assessment requires a reviewed AI-chat assertion; native evidence comparison must identify an independent source")
    return _claim(db, row)["rev"]


def read_assessment(db, cid, rev=None):
    row = _load(db, cid)
    claim = _claim(db, row, rev)
    card = _card_id(cid, claim["rev"])
    saved = db.query("SELECT * FROM ONLY $card", {"card": card}).first()
    if not saved:
        return None
    revision = db.query("SELECT VALUE payload FROM ONLY $id",
                        {"id": record_id("item_revision", [card, 1])}).first()
    if (not revision or saved["input_revision_refs"][0] != ref("analysis/main", str(claim["id"]), str(claim["rev"]))
            or saved["knowledge_snapshot_ref"] != claim["knowledge_snapshot_ref"]
            or str(saved["proposition"]) != str(record_id("proposition", card.id))
            or saved["input_revision_refs"] != revision["input_revision_refs"]):
        raise ValueError("Assessment revision no longer matches the reviewed claim")
    prop = db.query("SELECT * FROM ONLY $id", {"id": saved["proposition"]}).first()
    if not prop or prop["rev"] != 1 or prop["text"] != claim["proposition"]:
        raise ValueError("The saved proposition changed")
    retrieval = revision["retrieval"]
    messages = []
    for pin, edge, hit in zip(saved["input_revision_refs"][1:], saved["evidence_relation_refs"],
                              retrieval["hits"], strict=True):
        if (not pin["item_id"].startswith("message:") or hit["id"] != pin["item_id"]
                or hit["digest"] != pin["revision_id"]):
            raise ValueError("Message reference mismatch")
        relation = db.query("SELECT * FROM ONLY type::record($id)", {"id": edge["item_id"]}).first()
        if (not relation or relation["evidence_revision"] != pin or str(relation["out"]) != str(saved["proposition"])
                or relation["stance"] != "context_for" or relation["rev"] != 1):
            raise ValueError("Assessment relation no longer matches this revision")
        message = db.query(
            f"SELECT <string>id AS source_id, body, date, direction, sender.name AS speaker, "
            f"<string>thread AS thread_id, <string>raw AS raw_id FROM ONLY $id "
            f"WHERE raw.id != NONE AND {MESSAGE_PIN} = $digest",
            {"id": relation["in"], "digest": pin["revision_id"]},
        ).first()
        if not message or message["source_id"] != pin["item_id"]:
            raise ValueError("A linked message changed or is unavailable")
        messages.append({**message, "revision": pin["revision_id"]})
    return {"card_id": str(card), "state": "ready", "stage": "Draft ready", "rev": claim["rev"],
            "workflow_id": (saved.get("provenance") or {}).get("run") or f"claim-review-{cid}",
            "proposition": prop["text"], "assessment": saved["assessment"], "reasoning": saved["reasoning"],
            "said_at": saved.get("said_at"), "occurred": saved["occurred"], "occurred_stated": saved["occurred_stated"],
            "knowledge_as_of": saved.get("knowledge_as_of"), "discovered_at": saved.get("discovered_at"),
            "missing": saved["missing_information"], "limits": saved["uncertainties"],
            "scanned": retrieval["scanned"], "messages": messages, "recipe": RECIPE}

def review_command(cid, body, owner, *, stage):
    """Record only an authenticated request here. Temporal owns disposition and publication."""
    token = str(body.request_key)
    value = body.model_dump(mode="json", exclude_none=True)
    with analysis_connection() as db:
        row = _load(db, cid)
        previous = _decision_for_key(db, token)
        if previous:
            if (str(previous["target"]) != str(row["id"]) or previous["decided_by"] != owner
                    or previous["decided_value"]["v"] != {k: v for k, v in value.items() if k != "request_key"}):
                raise ValueError("This request key belongs to another decision")
            return {"candidate_id": cid, "decision_id": str(previous["id"]), "status": ACTION_STATUS[body.action],
                    "published_target": str(row["published_target"]) if row.get("published_target")
                    and body.action in {"accept", "edit"} else None}
        if not stage:
            return None
        if row["status"] not in {"pending", "deferred"}:
            raise ValueError("This candidate already has a final decision")
        command = {"body": value, "owner": owner, "time": datetime.now(UTC).isoformat()}
        _checked_query(db, "UPDATE $id SET payload.review_request = $command "
                       "WHERE status IN ['pending', 'deferred'] AND payload.review_request = NONE",
                       {"id": row["id"], "command": command})
        latest = _load(db, cid)
        current = latest["payload"].get("review_request")
        if current and (current["body"] != value or current["owner"] != owner):
            raise ValueError("A different decision is already being processed")
        if not current and not _decision_for_key(db, token):
            raise ValueError("Decision could not be staged. Reopen this claim.")
    return None
