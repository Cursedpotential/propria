"""Decision-backed grouping for existing Analysis merge candidates.

Never rewrite Reference, invent a ref_rev, move a source edge or delete a
person. A grouping is a read projection. It expires on a Reference change.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from server.analysis.chat_claim_runs import analysis_connection, key
from server.api.chat_claim_review import Owner
from server.decider import owner_check
from server.temporal.package_analysis_projection import datetime_value, record_id

FIELD = "person_group"


class GroupChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected: str = Field(pattern=r"^[a-f0-9]{64}$")
    request_id: UUID
    action: Literal["merge", "separate", "undo"]
    survivor: Literal["a", "b"] | None = None
    reason: str = Field(min_length=1, max_length=2000)


def _token(ref):
    return key(str(ref))


def _pairs(db):
    pairs = list(db.query("""
        SELECT id, a, b, rule, evidence, decision,
          a.name AS an, a.ref_rev AS ar, a.retired AS ax, a.merged_into AS am,
          b.name AS bn, b.ref_rev AS br, b.retired AS bx, b.merged_into AS bm,
          a.contact_sources AS ac, b.contact_sources AS bc
        FROM merge_candidate WHERE type::is_record(a, 'person') AND type::is_record(b, 'person')
        ORDER BY id
    """).rows())
    actions = db.query("""
        SELECT target, decided_value.v AS entry, decided_by, decided_at, reason
        FROM review_decision WHERE target_field=$field ORDER BY decided_at
    """, {"field": FIELD}).rows()
    history = {}
    for action in actions:
        history.setdefault(_token(action["target"]), []).append(dict(
            action["entry"], reviewer=action["decided_by"], at=str(action["decided_at"]),
            reason=action["reason"]))
    result = {}
    for p in pairs:
        uid = _token(p["id"])
        changes = sorted(history.get(uid, []), key=lambda x: x["sequence"])
        last = changes[-1] if changes else {}
        rev = [p.get("ar"), p.get("br")]
        valid = all(rev) and p["a"] != p["b"] and not any(p.get(k) for k in ("ax", "bx", "am", "bm"))
        current = valid and last.get("revisions") == rev and p["decision"] == "accept" and last.get("action") == "merge"
        members = {side: dict(id=_token(p[side]), name=p.get(side+"n"), revision=p.get(side+"r"),
                              sources=p.get(side+"c") or []) for side in ("a", "b")}
        group = None
        if current:
            primary = members[last["survivor"]]
            group = dict(id=primary["id"], name=primary["name"],
                         members=[m["id"] for m in members.values()],
                         sources=sorted({s for m in members.values() for s in m["sources"]}))
        result[uid] = (p, dict(id=uid, members=members, group=group, rule=p["rule"], evidence=p.get("evidence"),
            status=p["decision"], survivor=last.get("survivor") if current else None,
            active=bool(current), eligible=bool(valid), history=changes,
            expected=key([uid, rev, p["decision"], last.get("request_id"), members, p["rule"], p.get("evidence")])))
    return result


# One reversible association at a time for either member. Overlapping pairs are
# touched in the transaction to force write conflicts on parallel merges.
def _prepare(db, uid, choice, actor):
    pairs = _pairs(db)
    if uid not in pairs:
        raise HTTPException(404, "No such person pair")
    p, view = pairs[uid]
    request = choice.model_dump(mode="json")
    fingerprint = key([uid, request, actor])
    for old in view["history"]:
        if old["request_id"] == request["request_id"]:
            if old["fingerprint"] != fingerprint:
                raise HTTPException(409, "Review key already used")
            return view, None, None
    if view["expected"] != choice.expected:
        raise HTTPException(409, "Person or decision changed. Refresh first.")
    if not choice.reason.strip() or (choice.action == "merge") != (choice.survivor is not None):
        raise HTTPException(422, "Supply a reason. Choose a survivor only for a merge.")
    undo = choice.action == "undo"
    if undo:
        if not view["history"] or view["status"] == "pending":
            raise HTTPException(409, "Only an existing reviewed grouping decision can be undone")
    elif not view["eligible"] or view["status"] != "pending":
        raise HTTPException(409, "This pair needs refreshed Reference data or an undo first")
    overlap = [other["id"] for other, _ in pairs.values()
               if {str(p["a"]), str(p["b"])} & {str(other["a"]), str(other["b"])}]
    previous = view["history"][-1] if view["history"] else {}
    stamp = datetime_value(datetime.now(timezone.utc))
    status = {"merge":"accept", "separate":"reject", "undo":"pending"}[choice.action]
    entry = dict(sequence=len(view["history"])+1, action=choice.action, survivor=choice.survivor, request_id=request["request_id"],
                 fingerprint=fingerprint, revisions=[p.get("ar"), p.get("br")])
    event = dict(target=p["id"], target_field=FIELD, surface="association_check",
                 request_key="person-group:"+request["request_id"], reason=choice.reason.strip(),
                 decided_by=actor, decided_at=stamp, verdict={"merge":"approve","undo":"correct","separate":"reject"}[choice.action],
                 decided_value={"v":entry}, previous_value={"v":{"status":view["status"],"request_id":previous.get("request_id")}})
    args = dict(pair=p["id"], old=view["status"], new_state=status, stamp=stamp,
                actor=actor, ar=p.get("ar"), br=p.get("br"), field=FIELD, n=len(view["history"]),
                locks=overlap, audit=event, audit_id=record_id("review_decision", [p["id"],FIELD,len(view["history"])+1]))
    sql = """
      BEGIN TRANSACTION;
      LET $existing = SELECT VALUE id FROM review_decision WHERE target=$pair AND target_field=$field;
      IF array::len($existing)!=$n { THROW 'group_changed'; };
      IF $new_state='accept' {
        LET $locked = UPDATE $locks SET decision=decision RETURN AFTER;
        IF array::len($locked.filter(|$pair_row| $pair_row.decision='accept'))>0 { THROW 'overlapping_group'; };
      };
      LET $changed = UPDATE $pair SET decision=$new_state, decided_by=$actor, decided_at=$stamp
        WHERE decision=$old AND ($new_state='pending' OR
          (a.ref_rev=$ar AND b.ref_rev=$br AND a.retired!=true AND b.retired!=true
           AND a.merged_into=NONE AND b.merged_into=NONE)) RETURN AFTER;
      IF array::len($changed)!=1 { THROW 'group_stale'; };
      CREATE ONLY $audit_id CONTENT $audit;
    """
    return sql, args, fingerprint


def _command(db, uid, choice, actor):
    sql, args, fingerprint = _prepare(db, uid, choice, actor)
    if args is None:
        return sql
    from server.temporal.surreal_cbor import compact_datetimes
    result = db.query_raw(sql + "COMMIT TRANSACTION;", compact_datetimes(args))
    if not isinstance(result, dict) or result.get("error") or not result.get("result") or any(
            r.get("status")!="OK" for r in result["result"]):
        raise HTTPException(409, "Decision conflict. Check overlapping groups and refresh.")
    saved = _pairs(db)[uid][1]
    if not any(h["fingerprint"] == fingerprint for h in saved["history"]):
        raise HTTPException(409, "Could not verify the decision. Refresh first.")
    return saved


def _enabled(actor):
    return (os.getenv("CHAT_PERSON_GROUP_REVIEW", "").lower() in {"1", "true", "yes"}
            and not actor.is_test and owner_check()(actor.subject, actor.principal))


def register_groups(router):
    @router.get("/review/person-groups", operation_id="reviewPersonGroups")
    def groups(actor: Owner) -> dict:
        with analysis_connection() as db:
            return {"editable": _enabled(actor), "items":[view for _, view in _pairs(db).values()]}

    @router.post("/review/person-groups/{uid}", operation_id="decidePersonGroup")
    def decide(uid: str, choice: GroupChoice, actor: Owner) -> dict:
        if not _enabled(actor):
            raise HTTPException(403, "Person group decisions disabled")
        with analysis_connection() as db:
            return _command(db,uid,choice,actor.principal or actor.subject)
