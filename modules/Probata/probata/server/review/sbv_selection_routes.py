"""Bind owner-selected whole SBV threads to one verified Intake generation."""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import PurePosixPath
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .journal import JournalUnavailable, PostgresDecisionJournal
from ..studio.processing_input import flat_messenger_part
from .routes import PREFIX, _check_workflow_id, authorize_decision
from .temporal_client import SELECTED_MESSAGES_WORKFLOW, SendError, TemporalReviewClient

Pin = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)]
CONVERSATION_KEY_RULE = "07-B0 fn::sbr_conversation_key"
MESSENGER_KEY_RULE = "messenger-adopted-thread-v1"
MESSENGER_FORMATS = {"facebook_messenger_json", "facebook_messenger_html"}
MESSENGER_ROLES = {"transcript_json", "transcript_html"}
SMS_MOVED = "SMS selection moved: copy the chosen threads with POST /v1/sms/runs (see docs/contracts/sms-raw-copy.md)"


class ConversationSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversation_key: Pin
    verdict: Literal["select", "noise"]


class MessengerParticipants(BaseModel):
    model_config = ConfigDict(extra="forbid")
    owner_sender: Pin
    peer_sender: Pin
    owner_id: Pin
    peer_id: Pin
    export_account: Pin | None = None
    thread_path: Pin | None = None


class SBVSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_key: Pin
    package_id: Pin
    matter_id: Pin
    occurrence_id: Pin
    version_id: Pin
    generation_id: Pin
    conversation_key_rule: Literal["07-B0 fn::sbr_conversation_key", "messenger-adopted-thread-v1"]
    own_lines: list[Pin]
    messenger_participants: MessengerParticipants | None = None
    conversations: list[ConversationSelection] = Field(min_length=1, max_length=20)


class SBVAnalysisRead(BaseModel):
    model_config = ConfigDict(extra="forbid")
    package_id: Pin
    matter_id: Pin
    occurrence_id: Pin
    version_id: Pin
    generation_id: Pin
    conversation_key: Pin | None = None
    conversation_key_rule: Literal["07-B0 fn::sbr_conversation_key", "messenger-adopted-thread-v1"] = CONVERSATION_KEY_RULE
    offset: int = Field(default=0, ge=0)
    page_request_key: Pin | None = None


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def _package_thread_key(package_id: str) -> str:
    return "messenger-package:" + package_id


def _messenger_catalog_pin(member: dict) -> tuple[str, str, str | None]:
    receipt = member.get("location_receipt") or {}
    indexed = receipt.get("indexed_source") or (member.get("membership_source") or {}).get("catalog") or {}
    # ProcessingInput already verifies the placed original against its completed move.
    algorithm = "sha1" if indexed.get("sha1") else "sha256"
    digest = indexed.get(algorithm) or receipt.get(algorithm)
    size = 40 if algorithm == "sha1" else 64
    if (
        not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{" + str(size) + "}", digest)
        or receipt and receipt.get(algorithm) != digest
    ):
        raise HTTPException(409, "A Messenger transcript is missing its verified catalog hash")
    return algorithm, digest, indexed.get("file_id")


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


async def _messenger_submission(
    context: Request, body: SBVSelection, workflow_id: str, progress: dict, subject: str, env: dict
) -> dict:
    conversation, *extra = body.conversations
    if extra or conversation.conversation_key != _package_thread_key(body.package_id) or body.own_lines:
        raise HTTPException(422, "Messenger selection must identify one whole adopted thread package")
    participants = body.messenger_participants
    if conversation.verdict == "select" and (
        participants is None or participants.owner_id == participants.peer_id
        or participants.owner_sender == participants.peer_sender
    ):
        raise HTTPException(422, "Bind the two verified Messenger senders to distinct Analysis people")
    reader = getattr(context.app.state, "studio_processing_input", None)
    if reader is None:
        raise HTTPException(503, "The adopted Studio thread resolver is unavailable")
    document = await reader.read(body.package_id)
    identity = document.get("thread_identity") or {}
    account, thread = identity.get("account_id"), identity.get("thread_path")
    uploaded_flat = not (account and thread)
    if uploaded_flat and participants is not None:
        account = account or participants.export_account
        thread = thread or participants.thread_path
    if not isinstance(account, str) or not account or not isinstance(thread, str) or not thread:
        raise HTTPException(409, "The adopted Messenger package needs its original account and thread path")
    thread_parts = PurePosixPath(thread).parts
    if not thread_parts or set(thread_parts) & {"/", ".."}:
        raise HTTPException(409, "The adopted Messenger thread path is invalid")

    journal = PostgresDecisionJournal.from_environment(env)
    sources = []
    devices = set()
    for member in document.get("members", []):
        path = PurePosixPath(member["path"])
        matches = [
            entry for entry in progress.get("members", [])
            if entry.get("path") == member["path"] and entry.get("b2_version") == member["b2_version"]
        ]
        transcript = member.get("adopted_role") in MESSENGER_ROLES or any(
            entry.get("detected_format") in MESSENGER_FORMATS for entry in matches
        )
        if not transcript:
            continue
        # Multipart uploads retain filenames but can lack the export folder metadata.
        # The Messenger writer independently matches every JSON envelope's embedded thread path.
        matching_path = path.parent.parts[-len(thread_parts):] == thread_parts
        uploaded_json = uploaded_flat and flat_messenger_part(member["path"])
        if (not matching_path and not uploaded_json) or len(matches) != 1:
            raise HTTPException(409, "Every adopted Messenger transcript must belong to this verified thread folder")
        verified = matches[0]
        count = verified.get("record_count")
        if (
            verified.get("route") != "sbv" or verified.get("detected_format") not in MESSENGER_FORMATS
            or verified.get("output_state") != "current" or verified.get("verify_result") not in {"verified", "partial"}
            or not all(verified.get(pin) for pin in ("occurrence_id", "version_id", "generation_id", "committed_by"))
            or type(count) is not int or count < 1
        ):
            raise HTTPException(409, "All adopted transcript parts must be verified and current before sending the thread")
        devices.add(await _approved_device(journal, workflow_id, verified))
        algorithm, digest, catalog_key = _messenger_catalog_pin(member)
        sources.append({
            "path": member["path"],
            "source_ref": member["source_ref"],
            "byte_length": member["byte_length"],
            "b2_version": member["b2_version"],
            "occurrence_id": verified["occurrence_id"],
            "version_id": verified["version_id"],
            "generation_id": verified["generation_id"],
            "format": verified["detected_format"],
            "commit_decision": verified["committed_by"],
            "record_count": count,
            "catalog_hash": digest,
            "catalog_hash_algo": algorithm,
            "catalog_key": catalog_key or "",
        })
    if len(devices) != 1 or not any(
        (source["occurrence_id"], source["version_id"], source["generation_id"])
        == (body.occurrence_id, body.version_id, body.generation_id) for source in sources
    ):
        raise HTTPException(409, "The open transcript and every adopted part must share one approved account-export device")
    return {
        "request_key": "sbv-selection:" + _digest([workflow_id, body.request_key, conversation.conversation_key]),
        "subject": subject,
        "matter_id": body.matter_id,
        "package_id": body.package_id,
        "container_id": document["container_id"],
        "device_id": devices.pop(),
        "conversation_key": "messenger:" + _digest([account, thread]),
        "thread_path": thread,
        "account_id": account,
        "verdict": conversation.verdict,
        "membership_revision": document["membership_revision"],
        "sources": sorted(sources, key=lambda source: (source["path"], source["b2_version"])),
        **(participants.model_dump(exclude={"export_account", "thread_path"})
           if participants is not None else {}),
    }


async def _read_messenger_selection(store, body: SBVAnalysisRead) -> dict:
    from app.service.analysis_messages import original_record_url

    key = _package_thread_key(body.package_id)
    if body.conversation_key is not None and body.conversation_key != key:
        raise HTTPException(409, "The selected Messenger thread differs from the open package")
    decisions = await store.query(
        """
        SELECT verdict, target, request_key, decided_value.v AS binding
        FROM review_decision WHERE anchor.package_id = $package AND surface = 'sbv_preview'
          AND decided_value.v.matter_id = $matter
          AND target_field = 'selection' AND string::starts_with(anchor.conversation ?? '', 'messenger:')
        ORDER BY decided_at DESC LIMIT 1;
        """,
        {"package": body.package_id, "matter": body.matter_id},
    )
    if not decisions or decisions[0]["verdict"] != "select":
        if body.conversation_key is None:
            return {"state": "stored", "selected": [], "truncated": False}
        return {"state": "not_in_analysis", "records": [], "truncated": False}
    decision = decisions[0]
    if body.offset and body.page_request_key != decision["request_key"]:
        raise HTTPException(409, "The Messenger selection changed. Reopen the thread to read its current records")
    sources = (decision.get("binding") or {}).get("sources") or []
    if (
        not any(
            (source["occurrence_id"], source["version_id"], source["generation_id"])
            == (body.occurrence_id, body.version_id, body.generation_id) for source in sources
        )
    ):
        raise HTTPException(409, "The saved selection belongs to a different set of verified transcript parts")
    if body.conversation_key is None:
        return {"state": "stored", "selected": [key], "truncated": False}
    run_id = "run_" + _digest(["facebook", body.package_id, decision["request_key"]])[:12]
    runs = await store.query(
        "SELECT status FROM type::record('run', $run_id);",
        {"run_id": run_id},
    )
    runs = _analysis_rows(runs)
    if not runs or runs[0].get("status") != "completed":
        return {"state": "selected", "records": [], "truncated": False}
    records = []
    total = sum(source["record_count"] for source in sources)
    skip = body.offset
    if skip >= total:
        raise HTTPException(422, "The requested Messenger records are outside this published thread")
    for source in sources:
        if source["format"] not in MESSENGER_FORMATS:
            raise HTTPException(409, "The saved decision contains an unsupported transcript format")
        if skip >= source["record_count"]:
            skip -= source["record_count"]
            continue
        remaining = 400 - len(records)
        if remaining <= 0:
            break
        rows = await store.query(
            f"SELECT record_kind AS kind, record_status, context_ordinal AS ordinal, source_pos, record_sha256, "
            f"byte_start, byte_end FROM facebook_raw WHERE package_id = $package AND thread = $thread "
            f"AND generation = $generation AND occurrence_id = $occurrence AND version_id = $version "
            f"AND b2_version_id = $provider AND context_ordinal > $skip ORDER BY ordinal LIMIT {remaining};",
            {"package": body.package_id, "thread": decision["target"], "generation": source["generation_id"],
             "occurrence": source["occurrence_id"], "version": source["version_id"], "provider": source["b2_version"],
             "skip": skip},
        )
        skip = 0
        coordinates = {
            "unit_id": body.package_id, "occurrence_id": source["occurrence_id"],
            "version_id": source["version_id"], "generation_id": source["generation_id"],
        }
        records.extend({
            **row, "source_path": source["path"], "version_id": source["version_id"],
            "original_url": original_record_url(row["ordinal"], coordinates),
        } for row in rows)
    if len(records) != min(total - body.offset, 400):
        raise HTTPException(409, "The published Messenger receipt does not match its raw records")
    next_offset = body.offset + len(records)
    return {"state": "stored", "records": records, "truncated": next_offset < total, "total": total,
            "next_offset": next_offset if next_offset < total else None, "page_request_key": decision["request_key"]}


def _analysis_rows(result: object) -> list[dict]:
    # The deployed SDK wraps a single statement's rows in an outer list.
    if isinstance(result, list) and len(result) == 1 and isinstance(result[0], list):
        result = result[0]
    if not isinstance(result, list) or not all(isinstance(row, dict) for row in result):
        raise HTTPException(502, "Analysis returned an invalid selected conversation result")
    return result


def register_sbv_selection_routes(app: FastAPI) -> None:
    @app.post(PREFIX + "/runs/{workflow_id}/sbv-analysis", tags=["review"])
    async def read_selected_conversation(workflow_id: str, request: Request, body: SBVAnalysisRead) -> dict:
        from app.repo.analysis_store import open_store, plain, store_settings
        from app.service.analysis_messages import original_record_url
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
                if body.conversation_key_rule == MESSENGER_KEY_RULE:
                    return plain(await _read_messenger_selection(store, body))
                raise HTTPException(410, SMS_MOVED)
        except TimelineError as exc:
            raise HTTPException(exc.status_code, exc.detail) from None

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
        if body.conversation_key_rule == MESSENGER_KEY_RULE:
            try:
                submission = await _messenger_submission(request, body, workflow_id, progress, subject, env)
                batch = [{"messenger": submission}]
                publication_id = "package-selected-messages-" + _digest(batch)
                return await temporal.start_package_analysis_workflow(SELECTED_MESSAGES_WORKFLOW, publication_id, batch)
            except JournalUnavailable:
                raise HTTPException(503, "The P1 review journal is unavailable") from None
            except SendError as exc:
                raise HTTPException(503, exc.message) from None
        raise HTTPException(410, SMS_MOVED)
