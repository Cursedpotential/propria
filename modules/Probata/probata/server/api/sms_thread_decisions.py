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


def register_sms_thread_decisions(app: FastAPI, sql: Callable[[str], Awaitable[list[Any]]]) -> None:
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
