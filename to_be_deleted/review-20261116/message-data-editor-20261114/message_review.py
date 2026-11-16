"""Persist source-anchored message corrections without changing parser records.

Inputs: authorized exact source/record pins, actor and revisioned edits. Outputs:
original/effective participant fields and paged review history. Effects: additive
SurrealDB review writes only; use from the canonical reader and processing adapters.
"""

from __future__ import annotations

import json
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from surrealdb import RecordID

from ..context.store import ContextStoreError
from .unit_catalog import identity

SCHEMA = """
DEFINE TABLE IF NOT EXISTS context_message_review SCHEMALESS;
DEFINE INDEX IF NOT EXISTS message_review_revision ON context_message_review
    FIELDS anchor_key, entry_kind, revision UNIQUE;
"""

Participant = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=512, pattern=r"^[^\x00-\x1f\x7f]*$")
]
Recipient = Annotated[
    str, StringConstraints(
        strip_whitespace=True, min_length=1, max_length=512, pattern=r"^[^\x00-\x1f\x7f]+$"
    )
]
Direction = Literal["incoming", "outgoing", "unknown"]
Validation = Literal["unreviewed", "confirmed", "needs_review"]


class MessageOverrides(BaseModel):
    """Carry explicit replacements; null restores that field's retained source value."""

    model_config = ConfigDict(extra="forbid")
    sender: Participant | None = None
    recipients: list[Recipient] | None = Field(default=None, max_length=64)
    direction: Direction | None = None


class MessageReviewEdit(BaseModel):
    """Bound one complete working overlay and its optimistic revision, never native text."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    expected_revision: int = Field(ge=0, le=2**53 - 1, strict=True)
    overrides: MessageOverrides
    validation: Validation
    reason: str = Field(min_length=1, max_length=2000)


def _object(value) -> dict:
    return value if isinstance(value, dict) else {}


def _label(value) -> str:
    if isinstance(value, str):
        return value
    obj = _object(value)
    return next(
        (
            obj[k]
            for k in ("name", "identity", "Identity", "address", "id")
            if isinstance(obj.get(k), str) and obj[k]
        ),
        "",
    )


def source_fields(record: dict) -> dict:
    """Project only explicit native participant/direction fields without resolving identities.

    Input: retained ContextRecord. Output: sender, recipients and direction. Effects:
    none; missing recipients stay unknown, including outgoing SMS with no self identity.
    """
    native = _object(record.get("native"))
    sbv = _object(native.get("sbv_record"))
    fields = _object(native.get("fields"))
    sender = next(
        (
            _label(v)
            for v in (
                native.get("sender_name"),
                native.get("sender"),
                native.get("author"),
                sbv.get("Sender"),
                fields.get("sender"),
            )
            if _label(v)
        ),
        "",
    )
    recipients = next(
        (
            v
            for v in (native.get("recipients"), sbv.get("Recipients"), fields.get("recipients"))
            if isinstance(v, list)
        ),
        [],
    )
    recipients = [_label(v) for v in recipients if _label(v)]
    raw_direction = native.get("direction") or fields.get("direction")
    sms_type = _object(sbv.get("Metadata")).get("type")
    direction = (
        "outgoing"
        if raw_direction in ("sent", "outgoing", "out") or sms_type in (2, "2")
        else "incoming"
        if raw_direction in ("received", "incoming", "in") or sms_type in (1, "1")
        else "unknown"
    )
    return {"sender": sender, "recipients": recipients, "direction": direction}


def anchor_key(matter: str, selection, record: dict) -> str:
    """Anchor edits across identical reruns while isolating source versions and observations.

    Inputs: server matter, exact source pins and native locator. Output: stable key.
    Effects: none; generation, ordinal and parser version are not source coordinates.
    Unknown locator shapes retain all fields, so a changed locator requires review.
    """
    locator = dict(record["locator"])
    if locator.get("kind") == "sbv_source_position":
        locator = {"kind": "sbv_source_position", "source_pos": locator.get("source_pos")}
    return identity(
        [
            matter,
            selection.unit_id,
            selection.occurrence_id,
            selection.version_id,
            record["native_id"],
            json.dumps(locator, sort_keys=True, ensure_ascii=False, separators=(",", ":")),
        ]
    )


def head_id(key: str) -> RecordID:
    return RecordID("context_message_review", identity(["head", key]))


def projection(record: dict, row: dict | None) -> dict:
    """Compose working values and structural review issues without rewriting the native record."""
    original = source_fields(record)
    overrides = json.loads(row["overrides_json"]) if row else MessageOverrides().model_dump()
    effective = {k: overrides[k] if overrides[k] is not None else v for k, v in original.items()}
    issues = []
    if not effective["sender"].strip():
        issues.append("Sender is not recorded.")
    if not effective["recipients"]:
        issues.append("Recipients are not recorded.")
    if len(set(effective["recipients"])) != len(effective["recipients"]):
        issues.append("Recipients contain duplicates.")
    basis_changed = bool(row and json.loads(row["source_fields_json"]) != original)
    if basis_changed:
        issues.append(
            "Parser participant fields changed since this review; review this mapping again."
        )
    return {
        "original": original,
        "effective": effective,
        "overrides": overrides,
        "revision": row["revision"] if row else 0,
        "validation": "needs_review"
        if basis_changed
        else row["validation"]
        if row
        else "unreviewed",
        "reason": row["reason"] if row else "",
        "edited_by": row.get("edited_by") if row else None,
        "edited_at": row.get("edited_at") if row else None,
        "issues": issues,
    }


async def read_heads(store, matter: str, selection, records: list[dict]) -> dict[str, dict]:
    """Read at most one head per bounded record page in a single indexed-ID lookup."""
    keys = [anchor_key(matter, selection, record) for record in records]
    if not keys:
        return {}
    result = await store._query("SELECT * FROM $ids;", {"ids": [head_id(k) for k in keys]})
    return {row["anchor_key"]: row for row in result[0]}


async def decorate_records(store, matter: str, selection, records: list[dict]) -> list[dict]:
    """Expose effective human-message fields alongside immutable normalized/native records."""
    heads = await read_heads(store, matter, selection, records)
    return [
        record
        | {"message_data": projection(record, heads.get(anchor_key(matter, selection, record)))}
        for record in records
    ]


async def read_review(store, matter: str, selection, record: dict) -> dict:
    """Read one current review through its source anchor; no latest-generation substitution."""
    key = anchor_key(matter, selection, record)
    heads = await read_heads(store, matter, selection, [record])
    return projection(record, heads.get(key))


async def save_review(
    store, matter: str, subject: str, selection, record: dict, edit: MessageReviewEdit
) -> dict:
    """Atomically append history and advance the head, or reject a stale editor with 409.

    Inputs: authorized record, trusted actor and expected revision. Output: saved
    readback. Effects: one transaction, no native/source/attachment changes. Same-value
    retry is a no-op only at the current revision; simultaneous writers cannot overwrite.
    """
    key = anchor_key(matter, selection, record)
    current = await read_review(store, matter, selection, record)
    if current["revision"] != edit.expected_revision:
        raise HTTPException(409, "Message data changed. Reload the saved revision before saving.")
    overrides = edit.overrides.model_dump()
    candidate = projection(
        record,
        {
            "overrides_json": json.dumps(overrides),
            "source_fields_json": json.dumps(source_fields(record)),
            "revision": edit.expected_revision,
            "validation": edit.validation,
            "reason": edit.reason,
        },
    )
    if edit.validation == "confirmed" and candidate["issues"]:
        raise HTTPException(422, "Resolve participant issues before confirming this message.")
    if current["edited_by"] == subject and all(
        current[k] == candidate[k] for k in ("overrides", "validation", "reason")
    ):
        return current
    revision = edit.expected_revision + 1
    row = {
        "anchor_key": key,
        "revision": revision,
        "overrides_json": json.dumps(overrides),
        "source_fields_json": json.dumps(source_fields(record)),
        "validation": edit.validation,
        "reason": edit.reason,
        "edited_by": subject,
        "selection": selection.payload(),
        "native_id": record["native_id"],
        "ordinal": record["ordinal"],
        "locator": record["locator"],
    }
    try:
        await store._query(
            """
            BEGIN TRANSACTION;
            LET $current = (SELECT * FROM ONLY $head);
            IF ($current = NONE AND $expected != 0)
                OR ($current != NONE AND $current.revision != $expected) {
                THROW 'message_review_conflict';
            };
            LET $saved = object::extend($row, { edited_at: time::now(), entry_kind: 'revision' });
            CREATE ONLY $history CONTENT $saved;
            UPSERT ONLY $head CONTENT object::extend($saved, { entry_kind: 'head' });
            COMMIT TRANSACTION;
        """,
            {
                "head": head_id(key),
                "history": RecordID(
                    "context_message_review", identity(["revision", key, str(revision)])
                ),
                "expected": edit.expected_revision,
                "row": row,
            },
        )
    except ContextStoreError:
        latest = await read_review(store, matter, selection, record)
        if latest["revision"] != edit.expected_revision:
            raise HTTPException(
                409, "Message data changed. Reload the saved revision before saving."
            ) from None
        raise
    return await read_review(store, matter, selection, record)


async def read_history(
    store, matter: str, selection, record: dict, before_revision: int | None, limit: int
) -> dict:
    """Page immutable revisions newest first with bounded output and exact source anchors."""
    result = await store._query(
        "SELECT * OMIT id FROM context_message_review WHERE anchor_key = $key "
        "AND entry_kind = 'revision' AND revision < $cursor ORDER BY revision DESC LIMIT $limit;",
        {
            "key": anchor_key(matter, selection, record),
            "cursor": before_revision or 2**53 - 1,
            "limit": limit + 1,
        },
    )
    rows = result[0]
    items = [
        {k: v for k, v in row.items() if k not in ("overrides_json", "source_fields_json")}
        | {
            "overrides": json.loads(row["overrides_json"]),
            "original": json.loads(row["source_fields_json"]),
        }
        for row in rows[:limit]
    ]
    return {
        "items": items,
        "next_before_revision": items[-1]["revision"] if len(rows) > limit else None,
    }
