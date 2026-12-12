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


def register_sms_thread_decisions(app: FastAPI, sql: Callable[[str], Awaitable[list[Any]]]) -> None:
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
