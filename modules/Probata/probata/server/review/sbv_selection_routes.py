"""Bind owner-selected whole SBV threads to one verified Intake generation."""

from __future__ import annotations

import hashlib
import json
import os
import re
from typing import Annotated, Literal
from urllib.parse import urlencode

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .journal import JournalUnavailable, PostgresDecisionJournal
from .routes import PREFIX, _check_workflow_id, authorize_decision
from .temporal_client import SELECTED_MESSAGES_WORKFLOW, SendError, TemporalReviewClient

Pin = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)]
CONVERSATION_KEY_RULE = "07-B0 fn::sbr_conversation_key"


class ConversationSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversation_key: Pin
    verdict: Literal["select", "noise"]


class SBVSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_key: Pin
    package_id: Pin
    matter_id: Pin
    occurrence_id: Pin
    version_id: Pin
    generation_id: Pin
    conversation_key_rule: Literal["07-B0 fn::sbr_conversation_key"]
    own_lines: list[Pin] = Field(min_length=1, max_length=1)
    conversations: list[ConversationSelection] = Field(min_length=1, max_length=20)


class SBVAnalysisRead(BaseModel):
    model_config = ConfigDict(extra="forbid")
    package_id: Pin
    matter_id: Pin
    occurrence_id: Pin
    version_id: Pin
    generation_id: Pin
    conversation_key: Pin | None = None


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def _analysis_rows(result: object) -> list[dict]:
    # The deployed SDK wraps a single statement's rows in an outer list.
    if isinstance(result, list) and len(result) == 1 and isinstance(result[0], list):
        result = result[0]
    if not isinstance(result, list) or not all(isinstance(row, dict) for row in result):
        raise HTTPException(502, "Analysis returned an invalid selected conversation result")
    return result


async def _approved_device(journal: PostgresDecisionJournal, workflow_id: str, member: dict) -> str:
    # The existing P1 device proposal is blank until the owner supplies a correction.
    for decision_id in reversed(member.get("decisions") or []):
        row = await journal.get(decision_id)
        if (
            not row
            or row["workflow_id"] != workflow_id
            or row["pause"] != "metadata"
            or row["target_key"] != member.get("file_key")
            or row["delivery_state"] != "applied"
            or row["is_test"]
        ):
            continue
        approved = {
            correction["value"]
            for correction in row["payload"].get("corrections", [])
            if correction.get("field") == "device_id" and isinstance(correction.get("value"), str)
        }
        if len(approved) == 1 and (device := approved.pop().strip()):
            return device.removeprefix("device:")
        break
    raise HTTPException(409, "This Intake member needs an approved P1 device before its conversation can be sent")


def register_sbv_selection_routes(app: FastAPI) -> None:
    @app.post(PREFIX + "/runs/{workflow_id}/sbv-analysis", tags=["review"])
    async def read_selected_conversation(workflow_id: str, request: Request, body: SBVAnalysisRead) -> dict:
        from app.repo.analysis_store import open_store, plain, store_settings
        from app.types.analysis_timeline import TimelineError

        _check_workflow_id(workflow_id)
        _, _, is_test = authorize_decision(request, workflow_id, dict(os.environ))
        if is_test:
            raise HTTPException(403, "Analysis conversations need the owner session")
        params = {
            "package": body.package_id,
            "generation": body.generation_id,
            "key": _digest([body.matter_id, body.occurrence_id, body.version_id, body.generation_id]),
            "conversation": body.conversation_key,
        }
        try:
            target = store_settings()
            if (target.namespace, target.database) != ("analysis", "main"):
                raise HTTPException(503, "The Analysis reader must target analysis/main")
            async with open_store() as store:
                if body.conversation_key is None:
                    decisions = _analysis_rows(await store.query(
                        """
                        SELECT verdict, decided_at, anchor.conversation AS conversation FROM review_decision
                        WHERE surface = 'sbv_preview' AND target_field = 'selection'
                            AND anchor.package_id = $package AND anchor.generation = $generation
                            AND anchor.generation_key = $key
                        ORDER BY decided_at DESC LIMIT 2001;
                        """,
                        params,
                    ))
                    latest = {}
                    for decision in decisions[:2000]:
                        latest.setdefault(decision["conversation"], decision["verdict"])
                    return {
                        "state": "stored",
                        "selected": sorted(key for key, verdict in latest.items() if verdict == "select"),
                        "truncated": len(decisions) > 2000,
                    }
                selections = _analysis_rows(await store.query(
                    """
                    SELECT verdict, decided_at, anchor.b2_version_id AS b2_version_id, record::id(target) AS target_key
                    FROM review_decision
                    WHERE surface = 'sbv_preview' AND target_field = 'selection'
                        AND anchor.package_id = $package AND anchor.generation = $generation
                        AND anchor.generation_key = $key AND anchor.conversation = $conversation
                    ORDER BY decided_at DESC LIMIT 1;
                    """,
                    params,
                ))
                if not selections or selections[0]["verdict"] != "select":
                    return {"state": "not_in_analysis", "records": [], "truncated": False}
                target_key = selections[0].get("target_key")
                if (
                    not isinstance(target_key, list) or len(target_key) != 3
                    or target_key[1:] != ["sms", body.conversation_key]
                    or getattr(target_key[0], "table_name", None) != "device"
                ):
                    raise HTTPException(409, "Stored selection does not match this SMS conversation")
                results = []
                for table, box, native_text in (
                    ("sms_backup_sms", "type", "body"),
                    ("sms_backup_mms", "msg_box", r"array::join(parts.filter(|$part| $part.ct = 'text/plain'"
                     r" AND $part.text != NONE).map(|$part| $part.text), '\n')"),
                ):
                    results.append(_analysis_rows(await store.query(
                        f"SELECT address, date, {box} AS box, kept_in, message.id AS message_id, record_sha256, "
                        f"IF message.id != NONE {{ message.body }} ELSE {{ {native_text} }} AS text "
                        f"FROM {table} WHERE device = $device AND conversation_key = $conversation "
                        "AND kept_in.*.generation_key CONTAINS $key ORDER BY id LIMIT 201;",
                        params | {"device": target_key[0]},
                    )))
        except TimelineError as exc:
            raise HTTPException(exc.status_code, exc.detail) from None
        records = []
        coordinates = {
            "unit_id": body.package_id, "occurrence_id": body.occurrence_id,
            "version_id": body.version_id, "generation_id": body.generation_id,
        }
        for kind, rows in zip(("sms", "mms"), results, strict=True):
            for row in rows[:200]:
                for source in row.get("kept_in", []):
                    if (
                        source.get("package_id") != body.package_id
                        or source.get("generation") != body.generation_id
                        or source.get("generation_key") != params["key"]
                        or source.get("b2_version_id") != selections[0].get("b2_version_id")
                    ):
                        continue
                    for occurrence in source.get("occurrences", []):
                        ordinal = occurrence["context_ordinal"]
                        position = occurrence["source_pos"]
                        record = {
                            "kind": kind,
                            "address": row.get("address"),
                            "native_time": row.get("date"),
                            "box": row.get("box"),
                            "text": row.get("text"),
                            "ordinal": ordinal,
                            "source_pos": position,
                        }
                        sha = row.get("record_sha256")
                        if (type(ordinal) is int and ordinal > 0 and position == f"element:{ordinal}"
                                and isinstance(sha, str) and re.fullmatch(r"[a-f0-9]{64}", sha)):
                            query = urlencode(coordinates | {"sha256": sha})
                            record["original_url"] = f"/api/context-reader/records/{ordinal}/original?{query}"
                            if row.get("message_id") is not None:
                                record["message_id"] = row["message_id"]
                        records.append(record)
        records.sort(key=lambda item: item["ordinal"])
        return {
            "state": "stored" if records else "selected",
            "records": plain(records[:400]),
            "truncated": len(records) > 400 or any(len(rows) > 200 for rows in results),
        }

    @app.post(PREFIX + "/runs/{workflow_id}/sbv-selection", tags=["review"], status_code=202)
    async def select_conversations(workflow_id: str, request: Request, body: SBVSelection) -> dict:
        _check_workflow_id(workflow_id)
        env = dict(os.environ)
        subject, _, is_test = authorize_decision(request, workflow_id, env)
        if is_test:
            raise HTTPException(403, "Only Matt sends selected conversations to Analysis")
        if len({c.conversation_key for c in body.conversations}) != len(body.conversations):
            raise HTTPException(422, "Each conversation must appear only once in a selection")
        temporal = TemporalReviewClient(env)
        try:
            progress = await temporal.progress(workflow_id)
        except SendError as exc:
            raise HTTPException(404 if exc.kind == "not_found" else 503, exc.message) from None
        if not isinstance(progress, dict) or progress.get("package_id") != body.package_id:
            raise HTTPException(409, "The package run does not match the selected Intake copy")
        members = [
            member
            for member in progress.get("members", [])
            if member.get("route") == "sbv"
            and member.get("detected_format") in {"smsbackuprestore_sms_xml", "smsbackuprestore_xml"}
            and member.get("output_state") == "current"
            and member.get("occurrence_id") == body.occurrence_id
            and member.get("version_id") == body.version_id
            and member.get("generation_id") == body.generation_id
            and member.get("verify_result") == "verified"
            and member.get("b2_version")
        ]
        if len(members) != 1:
            raise HTTPException(409, "The exact SMS/MMS generation must be verified and current in this run")
        try:
            device_id = await _approved_device(PostgresDecisionJournal.from_environment(env), workflow_id, members[0])
        except JournalUnavailable:
            raise HTTPException(503, "The P1 review journal is unavailable") from None
        key = _digest([body.matter_id, body.occurrence_id, body.version_id, body.generation_id])
        batch = []
        for conversation in body.conversations:
            request_key = "sbv-selection:" + _digest([workflow_id, body.request_key, conversation.conversation_key])
            batch.append({
                "request_key": request_key,
                "device_id": device_id,
                "verdict": conversation.verdict,
                "anchor": {
                    "package_id": body.package_id,
                    "generation": body.generation_id,
                    "conversation": conversation.conversation_key,
                    "generation_key": key,
                    "b2_version_id": members[0]["b2_version"],
                },
                "payload": {
                    "subject": subject,
                    "matter_id": body.matter_id,
                    "occurrence_id": body.occurrence_id,
                    "version_id": body.version_id,
                    "conversation_key_rule": CONVERSATION_KEY_RULE,
                    "conversation_key": conversation.conversation_key,
                    "own_lines": body.own_lines,
                },
            })
        # Temporal's job ID covers the batch contents. A changed intent that reuses
        # a submission key reaches the immutable decision check and is refused.
        publication_id = "package-selected-messages-" + _digest(batch)
        try:
            return await temporal.start_package_analysis_workflow(SELECTED_MESSAGES_WORKFLOW, publication_id, batch)
        except SendError as exc:
            raise HTTPException(503, exc.message) from None
