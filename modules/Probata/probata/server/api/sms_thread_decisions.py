"""Load the owner's reviewed SMS thread decisions through the Platform API."""

import json
from collections.abc import Awaitable, Callable
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from server.api.cell_routes import owner


class ReviewedThread(BaseModel):
    thread_key: str = Field(min_length=1)


class ReviewedThreads(BaseModel):
    keep: list[ReviewedThread]
    always_remove: list[ReviewedThread]


class PhoneConfirmation(BaseModel):
    phone: str = Field(pattern=r"^\+[1-9][0-9]{6,14}$")
    person: str = Field(pattern=r"^person:.+$")
    all_dates: bool = False


class TimelineReview(BaseModel):
    counterpart: str = Field(pattern=r"^person:.+$")
    threads: dict[str, int] = Field(min_length=1)
    apply: bool = False


class AliasReview(PhoneConfirmation):
    aliases: list[str] = Field(min_length=1)


def register_sms_thread_decisions(app: FastAPI, sql: Callable[[str], Awaitable[list[Any]]]) -> None:
    @app.post("/v1/sms/timeline/withdraw", tags=["sms"])
    async def withdraw(body: TimelineReview, request: Request) -> dict:
        """Withdraw reviewed projections only. RAW, saved rules and original receipts stay intact."""
        actor = owner(request)
        selected = [{"key": key, "expected": count} for key, count in body.threads.items()]
        if any(not k.startswith("thread:") or n <= 0 for k, n in body.threads.items()):
            raise HTTPException(422, "Select exact conversations with current counts")
        result, = await sql(
            "{ "
            f"LET $person = type::record({json.dumps(body.counterpart)}); "
            f"LET $review = {json.dumps(selected)}; "
            f"LET $apply = {json.dumps(body.apply)}; "
            """
            LET $ids = $review.map(|$row| type::record($row.key));
            LET $threads = SELECT id, counterparts, platform, is_group, conversation_key FROM $ids;
            LET $rows = SELECT id, thread, raw FROM message WHERE thread IN $ids;
            LET $marks = SELECT VALUE id FROM context_source_annotation
                WHERE source_key IN $rows.id.map(|$id| type::string($id));
            LET $tracked = SELECT VALUE id FROM thread WHERE counterparts = [$person] AND is_group = false;
            IF array::len($tracked) = 0 OR array::len($marks) > 0 OR array::len($threads) != array::len($ids)
                OR array::len($threads.filter(|$t| $t.is_group != false OR $t.platform NOTINSIDE ['sms','imessage']
                    OR $person IN $t.counterparts OR $person IN fn::resolve_identifier(fn::sbr_identifier($t.conversation_key), NONE).persons)) > 0
                OR array::len($review.filter(|$r| array::len($rows.filter(|$m| $m.thread = type::record($r.key))) != $r.expected)) > 0
                OR array::len($rows.filter(|$m| !record::exists($m.raw) OR $m.raw.thread_key != $m.thread.conversation_key)) > 0
            { {conflict:true} } ELSE {
                IF $apply {
                    LET $remove = $rows.id;
                    DELETE $remove RETURN NONE;
                    DELETE $ids RETURN NONE;
                };
                {applied:$apply, threads:$ids, rows:$rows}
            } }"""
        )
        if result.get("conflict"):
            raise HTTPException(409, "Review current participants, annotations, counts and RAW links")
        return result | {"actor": actor.subject}

    @app.put("/v1/sms/runs/{run_id}/alias-confirmations", tags=["sms"])
    async def confirm_aliases(run_id: str, body: AliasReview, request: Request) -> dict:
        actor = owner(request)
        from server.analysis.chat_person_matches import normalized

        aliases = {normalized(label): label.strip() for label in body.aliases}
        if "" in aliases:
            raise HTTPException(422, "Empty alias")
        pairs = [{"key": key, "label": label} for key, label in aliases.items()]
        result, = await sql(
            "{ "
            f"LET $run = type::record('run', {json.dumps(run_id)}); "
            f"LET $phone = {json.dumps(body.phone)}; "
            f"LET $person = type::record({json.dumps(body.person)}); "
            f"LET $actor = {json.dumps(actor.subject)}; "
            f"LET $aliases = {json.dumps(pairs)}; "
            """
            IF $run.status != 'completed' OR $phone NOTINSIDE $run.selected_threads
                OR fn::resolve_identifier(fn::sbr_identifier($phone), NONE).persons != [$person]
            { {conflict:true} } ELSE {
                FOR $alias IN $aliases {
                    LET $id = type::record('identifier', ['name', $alias.key]);
                    IF !record::exists($id) {
                        CREATE $id SET kind='name', normalized_value=$alias.key, label=$alias.label,
                            raw_values=[$alias.label], labels_seen=[$alias.label], created_by='matt';
                    };
                    LET $prior = SELECT VALUE id FROM identifies WHERE in=$id AND out=$person
                        AND state='confirmed' AND source_status='confirmed';
                    IF array::len($prior) = 0 {
                        RELATE $id->identifies->$person SET state='confirmed', source=$run,
                            source_kind='owner_confirmation', source_status='confirmed', basis='Owner confirmed alias',
                            raw_value=$alias.label, asserted_by=$actor, asserted_at=time::now(), recorded_at=time::now();
                    };
                };
                {person:$person, aliases:$aliases}
            } }"""
        )
        if result.get("conflict"):
            raise HTTPException(409, "Confirm the phone and person on this run first")
        return result


    @app.put("/v1/sms/runs/{run_id}/phone-confirmations", tags=["sms"])
    async def confirm_phone(run_id: str, body: PhoneConfirmation, request: Request) -> dict:
        """Record the owner's explicit attribution of a line seen in this backup."""
        actor = owner(request)
        result, = await sql(
            "{ "
            f"LET $run = type::record('run', {json.dumps(run_id)}); "
            f"LET $phone = {json.dumps(body.phone)}; "
            f"LET $person = type::record({json.dumps(body.person)}); "
            "IF !record::exists($person) OR $run.status != 'completed' OR "
            "($phone NOTINSIDE $run.own_lines_used_for_key AND $phone NOTINSIDE $run.selected_threads) "
            "{ {status:'missing'} } ELSE { "
            "LET $id = fn::sbr_identifier($phone); "
            "LET $prior = fn::resolve_identifier($id, NONE); "
            f"LET $all = {json.dumps(body.all_dates)}; "
            "LET $open = SELECT VALUE id FROM identifies WHERE in = $id AND out = $person "
            "AND state = 'confirmed' AND valid_from = NONE AND valid_to = NONE; "
            "IF $prior.persons = [$person] AND (!$all OR array::len($open) > 0) "
            "{ {status:'confirmed'} } ELSE IF "
            "$prior.persons != [$person] AND $prior.status NOTINSIDE ['unknown','unlinked'] "
            "{ {status:'conflict'} } ELSE { "
            "IF !record::exists($id) { CREATE $id SET kind='phone', normalized_value=$phone, "
            "class='person_line', created_by='matt' }; "
            "RELATE $id->identifies->$person SET state='confirmed', source=$run, "
            "source_kind='owner_confirmation', basis=IF $all { 'Owner confirmed the phone across all dates' } "
            "ELSE { 'Owner confirmed the phone on this SMS backup' }, "
            f"asserted_by={json.dumps(actor.subject)}, asserted_at=time::now(), recorded_at=time::now(); "
            "{status:fn::resolve_identifier($id,NONE).status} } } }"
        )
        if result["status"] == "missing":
            raise HTTPException(404, "Person or completed backup line not found")
        if result["status"] not in {"resolved", "confirmed"}:
            raise HTTPException(409, "Review the existing phone attribution first")
        return {"status": "confirmed"}

    @app.put("/v1/sms/thread-decisions", tags=["sms"], summary="Load Matt's reviewed SMS decisions")
    async def load_thread_decisions(body: ReviewedThreads, request: Request, append: bool = False,
                                    expected_decision: Literal["keep", "always_remove"] | None = None) -> dict[str, int]:
        owner(request)
        decisions = [{"thread_key": row.thread_key, "decision": disposition}
                     for disposition, rows in (("keep", body.keep), ("always_remove", body.always_remove))
                     for row in rows]
        if not decisions or (not append and not body.keep):
            raise HTTPException(422, "Provide reviewed decisions and a Keep list for a full import")
        if len({row["thread_key"] for row in decisions}) != len(decisions):
            raise HTTPException(422, "Each exact SMS thread key must have one reviewed decision")
        if expected_decision is not None and (not append or len(decisions) != 1):
            raise HTTPException(422, "Change one reviewed thread at a time with append enabled.")
        previous = ([dict(decisions[0], decision=expected_decision)] if expected_decision else [])
        # One atomic block through the same JSON-encoding SDK as the other SMS routes.
        result, = await sql(
            "{ "
            f"LET $decisions = {json.dumps(decisions, ensure_ascii=False)}; "
            f"LET $append = {json.dumps(append)}; "
            f"LET $previous = {json.dumps(previous)}; "
            "LET $existing = SELECT thread_key, decision FROM sms_thread_decision; "
            "LET $conflicts = $existing.filter(|$row| $row NOTINSIDE $decisions AND "
            "(!$append OR $row.thread_key IN $decisions.thread_key)); "
            "IF $conflicts != $previous { {conflict:true} } ELSE { "
            "FOR $row IN $decisions { UPSERT type::record('sms_thread_decision', $row.thread_key) CONTENT $row; }; "
            "{ keep: count((SELECT VALUE id FROM sms_thread_decision WHERE decision = 'keep')), "
            "always_remove: count((SELECT VALUE id FROM sms_thread_decision WHERE decision = 'always_remove')) } } }"
        )
        if result.get("conflict"):
            raise HTTPException(409, "A thread already has a different decision. Reload before reviewing.")
        return result
