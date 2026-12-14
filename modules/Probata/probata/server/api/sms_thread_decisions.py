"""Load the owner's reviewed SMS thread decisions through the Platform API."""

import json
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from server.api.cell_routes import owner


class ReviewedThread(BaseModel):
    thread_key: str = Field(min_length=1)


class ReviewedThreads(BaseModel):
    keep: list[ReviewedThread] = Field(min_length=1)
    always_remove: list[ReviewedThread]


class PhoneConfirmation(BaseModel):
    phone: str = Field(pattern=r"^\+[1-9][0-9]{6,14}$")
    person: str = Field(pattern=r"^person:.+$")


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
            "IF $prior.persons = [$person] { {status:'confirmed'} } ELSE IF "
            "$prior.status NOTINSIDE ['unknown','unlinked'] { {status:'conflict'} } ELSE { "
            "IF !record::exists($id) { CREATE $id SET kind='phone', normalized_value=$phone, "
            "class='person_line', created_by='matt' }; "
            "RELATE $id->identifies->$person SET state='confirmed', source=$run, "
            "source_kind='owner_confirmation', basis='Owner confirmed the phone on this SMS backup', "
            f"asserted_by={json.dumps(actor.subject)}, asserted_at=time::now(), recorded_at=time::now(); "
            "{status:fn::resolve_identifier($id,NONE).status} } } }"
        )
        if result["status"] == "missing":
            raise HTTPException(404, "Person or completed backup line not found")
        if result["status"] not in {"resolved", "confirmed"}:
            raise HTTPException(409, "Review the existing phone attribution first")
        return {"status": "confirmed"}

    @app.put("/v1/sms/thread-decisions", tags=["sms"], summary="Load Matt's reviewed SMS decisions")
    async def load_thread_decisions(body: ReviewedThreads, request: Request) -> dict[str, int]:
        owner(request)
        decisions = [{"thread_key": row.thread_key, "decision": disposition}
                     for disposition, rows in (("keep", body.keep), ("always_remove", body.always_remove))
                     for row in rows]
        if len({row["thread_key"] for row in decisions}) != len(decisions):
            raise HTTPException(422, "Each exact SMS thread key must have one reviewed decision")
        result = await sql(
            "BEGIN TRANSACTION; "
            f"LET $decisions = {json.dumps(decisions, ensure_ascii=False)}; "
            "LET $existing = (SELECT thread_key, decision FROM sms_thread_decision); "
            "LET $conflicts = $existing.filter(|$row| $row NOTINSIDE $decisions); "
            "IF array::len($conflicts) > 0 { THROW 'Existing SMS decisions differ from the reviewed list'; }; "
            "FOR $row IN $decisions { UPSERT type::record('sms_thread_decision', $row.thread_key) CONTENT $row; }; "
            "COMMIT TRANSACTION; "
            "RETURN { keep: count((SELECT VALUE id FROM sms_thread_decision WHERE decision = 'keep')), "
            "always_remove: count((SELECT VALUE id FROM sms_thread_decision WHERE decision = 'always_remove')) }; "
        )
        return next(item for item in result if isinstance(item, dict) and "keep" in item)
