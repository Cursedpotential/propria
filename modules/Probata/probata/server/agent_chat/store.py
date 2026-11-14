"""Durable owner-scoped conversations in the existing propria.platform database.

Only agent_chat_session is created, lazily. Revision CAS and a bounded run lease
prevent concurrent streams from overwriting each other across API processes.
"""

from __future__ import annotations

import json
import copy
import os
import re
import time
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from server.agent_chat.models import ChatModelError, configured_model, session_model
from server.agent_chat.protocol import pending_calls, ui_messages
from server.core.llm import LLMError


class ChatStoreError(RuntimeError):
    """The durable chat store is unavailable or incorrectly configured."""


class SessionNotFound(LookupError):
    """The session does not exist within this authenticated subject's scope."""


class SessionConflict(RuntimeError):
    """Another request owns or changed this session; reload before retrying."""


def now() -> str:
    """Return a UTC ISO timestamp for retained chat metadata; no effects."""
    return datetime.now(UTC).isoformat()


def session_title(current: str, messages: list[dict[str, Any]]) -> str:
    """Derive a default session title from the first user text; no model call or other effects."""
    if current != "New conversation":
        return current
    for message in messages:
        if message.get("role") == "user" and (message.get("content") or "").strip():
            return message["content"].strip().splitlines()[0][:80]
    return current


def _secret(env: Mapping[str, str], key: str, fallback: str = "") -> str:
    value = env.get(key) or ""
    filename = env.get(key + "_FILE") or ""
    if not value and filename:
        try:
            value = Path(filename).read_text(encoding="utf-8").rstrip("\r\n")
        except OSError as error:
            raise ChatStoreError(f"{key}_FILE is unreadable: {error}") from None
    return value or fallback


@dataclass(frozen=True)
class ChatSettings:
    """An existing hosted SurrealDB connection; credentials never enter API responses."""

    url: str
    username: str
    password: str
    auth_level: str
    namespace: str = "propria"
    database: str = "platform"


def chat_settings(env: Mapping[str, str] | None = None) -> ChatSettings:
    """Resolve explicit chat or existing search connection settings; reads secret files.

    Output: settings fixed to propria.platform. No helper database or embedded
    fallback. SEARCH_SURREAL_* supplies an existing namespace account when present;
    its index database selection is deliberately not adopted for chat content.
    """
    env = os.environ if env is None else env
    url = (env.get("AGENT_CHAT_DB_URL") or env.get("SEARCH_SURREAL_URL") or "").strip()
    username = _secret(env, "AGENT_CHAT_DB_USERNAME") or _secret(env, "SEARCH_SURREAL_USER", "propria_admin")
    password = (
        _secret(env, "AGENT_CHAT_DB_PASSWORD")
        or _secret(env, "SEARCH_SURREAL_PASSWORD")
        or _secret(env, "SEARCH_SURREAL_PASS")
    )
    # Production's existing propria_admin search login was live-verified as a
    # root-level login; a namespace sign-in with it is rejected by SurrealDB.
    auth = (env.get("AGENT_CHAT_DB_AUTH_LEVEL") or env.get("SEARCH_SURREAL_AUTH_LEVEL") or "root").strip()
    namespace = (env.get("AGENT_CHAT_DB_NAMESPACE") or "propria").strip()
    database = (env.get("AGENT_CHAT_DB_DATABASE") or "platform").strip()
    if namespace != "propria" or database != "platform":
        raise ChatStoreError("Agent Chat must use the existing propria.platform database")
    if not url or not username or not password:
        raise ChatStoreError(
            "Agent Chat database is not configured: set AGENT_CHAT_DB_URL, AGENT_CHAT_DB_USERNAME "
            "(or _FILE), AGENT_CHAT_DB_PASSWORD (or _FILE), and AGENT_CHAT_DB_AUTH_LEVEL; "
            "an existing SEARCH_SURREAL_* connection with propria.platform permissions can be reused"
        )
    if auth not in {"database", "namespace", "root"}:
        raise ChatStoreError("AGENT_CHAT_DB_AUTH_LEVEL must be database, namespace or root")
    if not re.match(r"^(https?|wss?)://[^/]+", url):
        raise ChatStoreError("AGENT_CHAT_DB_URL must be the existing hosted SurrealDB HTTP or WebSocket URL")
    return ChatSettings(url, username, password, auth, namespace, database)


def _rows(value: Any) -> list[dict[str, Any]]:
    """Normalize SDK result envelopes without flattening a session's own arrays; no effects."""
    if (
        isinstance(value, list)
        and len(value) == 1
        and isinstance(value[0], dict)
        and "status" in value[0]
        and "result" in value[0]
    ):
        value = value[0]
    if isinstance(value, dict) and "status" in value and "result" in value:
        if value["status"] != "OK":
            raise ChatStoreError(str(value.get("result", "SurrealDB query failed")))
        value = value.get("result")
    if isinstance(value, list) and len(value) == 1 and isinstance(value[0], list):
        value = value[0]
    if isinstance(value, dict):
        value = [value]
    return json.loads(json.dumps(value or [], default=str))


def session_public(row: dict[str, Any], *, detail: bool = True) -> dict[str, Any]:
    """Return browser metadata and optionally a TanStack UI transcript; no effects."""
    result = {key: row[key] for key in ("title", "created_at", "updated_at", "revision", "status")}
    result["id"] = row["session_id"]
    result["model"] = session_model(row)
    result["message_count"] = sum(m["role"] in {"user", "assistant"} for m in row["messages"])
    if detail:
        result["messages"] = ui_messages(row["messages"])
        result["error"] = row.get("error")
        result["context"] = row.get("context", {})
    return result


def require_model_change_idle(row: Mapping[str, Any]) -> None:
    """Reject model changes during a response or unfinished browser continuation; no effects.

    Inputs: owner-scoped saved row. Output: none or SessionConflict. Stopped/error
    messages retain their metadata and may use a new model for the next user turn.
    """
    if row.get("status") in {"running", "awaiting_tools"} or pending_calls(row.get("messages") or []):
        raise SessionConflict("Finish the current response and browser-tool continuation before changing its model")


class ChatStore:
    """One open existing-database connection; methods enforce immutable owner scope."""

    def __init__(self, db: Any):
        self.db = db

    async def query(self, sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """Execute one parameterized statement and return rows; effects depend on that statement."""
        try:
            return _rows(await self.db.query(sql, params or {}))
        except (SessionConflict, ChatStoreError):
            raise
        except Exception as error:
            raise ChatStoreError(f"Agent Chat database operation failed: {error}") from error

    async def initialize(self) -> None:
        """Lazily define only chat storage and its owner index; never runs during app startup."""
        await self.query("DEFINE TABLE IF NOT EXISTS agent_chat_session SCHEMALESS;")
        await self.query(
            "DEFINE INDEX IF NOT EXISTS agent_chat_session_owner ON agent_chat_session FIELDS owner_uid, updated_at;"
        )

    async def create(self, owner: str, title: str, context: dict[str, Any], model: str | None = None) -> dict[str, Any]:
        """Create one empty subject-owned conversation; save the supplied alias or configured default."""
        ident = uuid4().hex
        timestamp = now()
        row = {
            "session_id": ident,
            "owner_uid": owner,
            "title": title.strip() or "New conversation",
            "created_at": timestamp,
            "updated_at": timestamp,
            "revision": 0,
            "status": "idle",
            "model": model if model is not None else configured_model(),
            "messages": [],
            "context": context,
            "error": None,
            "run_id": "",
            "lease_until": 0,
        }
        rows = await self.query(
            "CREATE type::record('agent_chat_session', $id) CONTENT $row RETURN AFTER;", {"id": ident, "row": row}
        )
        if not rows:
            raise ChatStoreError("Agent Chat session creation returned no record")
        return rows[0]

    async def change_model(self, row: dict[str, Any], model: str) -> dict[str, Any]:
        """CAS-save a validated alias on an idle owner-scoped row; return durable readback.

        Inputs: scoped row and live-validated proxy alias. Effects: model, revision
        and updated timestamp only. Transcript, errors, context and tool state stay
        intact. A concurrent response or model edit wins by revision, never overwrite.
        """
        require_model_change_idle(row)
        rows = await self.query(
            "UPDATE type::record('agent_chat_session', $id) SET model=$model, revision=revision+1, updated_at=$at "
            "WHERE owner_uid=$owner AND revision=$revision AND status!='running' AND status!='awaiting_tools' "
            "RETURN AFTER;",
            {
                "id": row["session_id"],
                "owner": row["owner_uid"],
                "revision": row["revision"],
                "model": model,
                "at": now(),
            },
        )
        if not rows:
            raise SessionConflict("This session is running or changed in another tab; reload before changing its model")
        return rows[0]

    async def list(self, owner: str) -> list[dict[str, Any]]:
        """List sessions for this immutable subject only, newest first; one database read."""
        return await self.query(
            "SELECT * FROM agent_chat_session WHERE owner_uid=$owner ORDER BY updated_at DESC;", {"owner": owner}
        )

    async def get(self, owner: str, ident: str) -> dict[str, Any]:
        """Read one subject-owned session or raise SessionNotFound; one database read."""
        rows = await self.query(
            "SELECT * FROM type::record('agent_chat_session', $id) WHERE owner_uid=$owner;",
            {"id": ident, "owner": owner},
        )
        if not rows:
            raise SessionNotFound("Agent Chat session was not found")
        return rows[0]

    async def claim(
        self, row: dict[str, Any], run_id: str, messages: list[dict[str, Any]], context: dict[str, Any]
    ) -> dict[str, Any]:
        """CAS-claim a session run and persist incoming history before model I/O.

        Inputs: owner-scoped row, request run ID, merged wire snapshot and page context.
        Output: updated row. Effects: durable revision increment and 10-minute lease.
        A crashed process's lease expires; checkpoints renew it, allowing safe recovery.
        """
        rows = await self.query(
            "UPDATE type::record('agent_chat_session', $id) SET messages=$messages, context=$context, title=$title, "
            "model=$model, "
            "revision=revision+1, updated_at=$at, status='running', run_id=$run, lease_until=$lease, error=NULL "
            "WHERE owner_uid=$owner AND revision=$revision AND (status!='running' OR lease_until<$now) RETURN AFTER;",
            {
                "id": row["session_id"],
                "owner": row["owner_uid"],
                "revision": row["revision"],
                "messages": messages,
                "context": context,
                "title": session_title(row["title"], messages),
                "model": session_model(row),
                "at": now(),
                "run": run_id,
                "lease": time.time() + 600,
                "now": time.time(),
            },
        )
        if not rows:
            raise SessionConflict("This session is running or changed in another tab; reload before retrying")
        return rows[0]

    async def recover_expired(self, row: dict[str, Any]) -> bool:
        """CAS-terminalize a crashed run after its lease expires; preserve every saved message.

        Inputs: an owner-scoped session row. Output: whether recovery happened;
        the row receives canonical aborted metadata. Effects: one guarded update
        only for an expired running lease. Partial calls are never labelled executed.
        A fresh active lease is never cancelled by this recovery operation.
        """
        cutoff = time.time()
        if row["status"] != "running" or row.get("lease_until", 0) >= cutoff:
            return False
        messages = copy.deepcopy(row["messages"])
        for message in messages:
            if message["role"] == "assistant":
                metadata = message.setdefault("metadata", {}).setdefault("tanstack", {})
                if metadata.get("runId") == row["run_id"]:
                    metadata["stopReason"] = "aborted"
        rows = await self.query(
            "UPDATE type::record('agent_chat_session', $id) SET messages=$messages, revision=revision+1, "
            "updated_at=$at, status='cancelled', error=$error, lease_until=0 "
            "WHERE owner_uid=$owner AND revision=$revision AND run_id=$run "
            "AND status='running' AND lease_until<$cutoff RETURN AFTER;",
            {
                "id": row["session_id"],
                "owner": row["owner_uid"],
                "revision": row["revision"],
                "run": row["run_id"],
                "messages": messages,
                "at": now(),
                "cutoff": cutoff,
                "error": "Previous response lease expired; partial conversation retained as interrupted",
            },
        )
        if not rows:
            raise SessionConflict("This session changed while recovering an expired run; reload before retrying")
        row.update(rows[0])
        return True

    async def save(self, row: dict[str, Any], *, status: str = "running", error: str | None = None) -> None:
        """CAS-checkpoint the current run's exact history and terminal state; mutates row revision.

        Pick for streaming checkpoints, success, cancellation and failure. Owner,
        revision and run ID must still match; no other writer's data is overwritten.
        """
        rows = await self.query(
            "UPDATE type::record('agent_chat_session', $id) SET messages=$messages, revision=revision+1, "
            "updated_at=$at, status=$status, error=$error, lease_until=$lease "
            "WHERE owner_uid=$owner AND revision=$revision AND run_id=$run RETURN AFTER;",
            {
                "id": row["session_id"],
                "owner": row["owner_uid"],
                "revision": row["revision"],
                "run": row["run_id"],
                "messages": row["messages"],
                "at": now(),
                "status": status,
                "error": error,
                "lease": time.time() + 600 if status == "running" else 0,
            },
        )
        if not rows:
            raise SessionConflict("Chat checkpoint conflicted; reload this session")
        # Keep the in-memory message objects that the streaming service is editing.
        # SDK readback is a fresh JSON tree, so replacing it would detach that writer.
        row.update({key: value for key, value in rows[0].items() if key != "messages"})


@asynccontextmanager
async def open_store() -> AsyncIterator[ChatStore]:
    """Open and authenticate existing propria.platform, initialize chat tables lazily, then close.

    Inputs: configured environment/secret files. Output: one ChatStore. Effects:
    authenticated database connection and idempotent chat-only table definitions.
    """
    from surrealdb import AsyncSurreal

    settings = chat_settings()
    credentials = {"username": settings.username, "password": settings.password}
    if settings.auth_level in {"namespace", "database"}:
        credentials["namespace"] = settings.namespace
    if settings.auth_level == "database":
        credentials["database"] = settings.database
    try:
        async with AsyncSurreal(settings.url) as db:
            await db.signin(credentials)
            await db.use(settings.namespace, settings.database)
            store = ChatStore(db)
            # INFO fails for a missing database, before schemaless table DDL can
            # implicitly create a database on a permissive hosted server.
            await store.query("INFO FOR DB;")
            await store.initialize()
            yield store
    except (ChatStoreError, SessionConflict, SessionNotFound, ChatModelError, LLMError):
        raise
    except Exception as error:
        raise ChatStoreError(f"Agent Chat cannot use existing propria.platform: {error}") from error
