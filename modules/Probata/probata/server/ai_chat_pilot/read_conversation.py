"""Unit 2: read one package's conversation turns through Container Studio's package-turns route.

Byline: Claude Code · Opus 5.5 · 2026-11-11
"""

from __future__ import annotations

from typing import Any

from server.ai_chat_pilot.models import Conversation, StudioEndpoint, Turn
from server.ai_chat_pilot.select_unprocessed import package_ref
from server.ai_chat_pilot.transport import join_url, request_json

_ID_KEYS = ("turn_id", "id", "message_id")
_ORDINAL_KEYS = ("ordinal", "index", "message_index", "position")
_TEXT_KEYS = ("text", "content")
_AT_KEYS = ("at", "timestamp", "created_at", "create_time")
_TYPE_KEYS = ("content_type", "type")


def _first(row: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for key in keys:
        if row.get(key) is not None:
            return row[key]
    return None


def parse_turn(row: dict[str, Any], package_id: str) -> Turn:
    """One ``Turn`` from a route row; raises naming the missing field rather than guessing a role or an order."""
    ordinal = _first(row, _ORDINAL_KEYS)
    role = row.get("role")
    text = _first(row, _TEXT_KEYS)
    if ordinal is None or role is None or text is None:
        raise ValueError(f"package {package_id}: turn row lacks ordinal/role/text (keys: {sorted(row)})")
    turn_id = _first(row, _ID_KEYS)
    at = _first(row, _AT_KEYS)
    return Turn(
        turn_id=str(turn_id) if turn_id is not None else f"{package_id}#{int(ordinal)}",
        ordinal=int(ordinal),
        role=str(role),
        text=text if isinstance(text, str) else str(text),
        at=str(at) if at is not None else None,
        content_type=_first(row, _TYPE_KEYS),
    )


def read_conversation(studio: StudioEndpoint, package_id: str) -> Conversation:
    """Read a package's identity and every one of its turns, in order, from Container Studio.

    Inputs: the Studio endpoint and one package id. Output: ``Conversation`` (container, package, title, platform,
    record pointer, export URI, turns sorted by ordinal). Side effects: none (read-only GETs); Studio resolves the
    package's record range inside its export with its own decoders, so this unit never touches the export itself.
    Follows ``next_cursor`` when the route pages. Raises if a turn lacks its ordinal, role or text, or if two turns
    share an ordinal: the role is what keeps the owner's words apart from the assistant's.
    """
    doc = request_json(
        "GET",
        join_url(studio.base_url, studio.package_route.format(package_id=package_id), {"member_limit": 0}),
        timeout_s=studio.timeout_s,
    )
    ref = package_ref(doc)
    rows: list[dict[str, Any]] = []
    created_at = (doc.get("identity") or {}).get("created_at") or (doc.get("stats") or {}).get("created_at")
    after = ""
    while True:
        page = request_json(
            "GET",
            join_url(studio.base_url, studio.turns_route.format(package_id=package_id), {"after": after or None}),
            timeout_s=studio.timeout_s,
        )
        if isinstance(page, list):
            rows.extend(page)
            break
        rows.extend(page.get("turns") or [])
        created_at = created_at or page.get("created_at")
        after = page.get("next_cursor") or ""
        if not after:
            break
    turns = sorted((parse_turn(row, package_id) for row in rows), key=lambda t: t.ordinal)
    ordinals = [t.ordinal for t in turns]
    if len(set(ordinals)) != len(ordinals):
        raise ValueError(f"package {package_id}: duplicate turn ordinals from the turns route")
    return Conversation(
        package_id=ref.package_id,
        container_id=ref.container_id,
        title=ref.title,
        platform=ref.platform,
        record_pointer=ref.record_pointer,
        source_uri=ref.source_uri,
        created_at=str(created_at) if created_at else None,
        turns=turns,
    )
