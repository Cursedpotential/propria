"""Decode retained source versions into fresh context without legacy PG normalization.

Source reads, pure parsing and persistence stay separate operations. No original
is copied, no model is called and no context is promoted to evidence.
"""

from __future__ import annotations

import asyncio
import json
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from typing import Literal

from pydantic import model_validator

from .models import ContextBatch, ContextModel, ContextRecord, Generation, Identity, SourceVersion
from .sources import PinnedSourceReader
from .store import ContextStore

PROFILES = {
    "chatgpt-official-json": ("ai_conversation", "chatgpt"),
    "claude-ai-json": ("ai_conversation", "claude"),
    "gemini-json": ("ai_conversation", "gemini"),
    "claude-code-jsonl": ("ai_conversation", "claude"),
    "smsbackuprestore-xml": ("human_messaging", None),
    "utf8-text": ("document", None),
}
PARSER_ID = "propria-native-context"
PARSER_VERSION = "1.0.0"


class ImportInvalid(ValueError):
    """A declared parser cannot decode the retained source; no partial success is claimed."""


class NativeImport(ContextModel):
    """Reference one original and an explicit parser generation, never embed source bytes."""

    source: SourceVersion
    generation_id: Identity
    profile: Literal[
        "chatgpt-official-json",
        "claude-ai-json",
        "gemini-json",
        "claude-code-jsonl",
        "smsbackuprestore-xml",
        "utf8-text",
    ]

    @model_validator(mode="after")
    def match_source_kind(self) -> NativeImport:
        """Reject a format/type mismatch without rerouting AI chats as human messages."""
        if self.source.source_kind != PROFILES[self.profile][0]:
            raise ValueError("Declared parser profile and source kind disagree")
        return self


def _time(raw: object) -> tuple[datetime | None, str | None]:
    """Interpret only explicit epochs or timezone-bearing dates; retain unparsed values."""
    if raw is None:
        return None, None
    text = raw if isinstance(raw, str) else json.dumps(raw, ensure_ascii=False)
    try:
        if type(raw) in {int, float}:
            return datetime.fromtimestamp(raw, tz=UTC), text
        if isinstance(raw, str):
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if parsed.tzinfo is not None:
                return parsed, text
    except (ValueError, TypeError, OverflowError, OSError):
        pass
    return None, text


def _ai_records(request: NativeImport, raw: bytes) -> tuple[list[ContextRecord], list[str]]:
    """Adapt the existing lossless export decoder, retaining every native component.

    Inputs: declared source and original bytes. Outputs: source-located context
    records and real decoder issues. Effects: pure decoding, no storage or models.
    """
    from server.analysis.portable_master.native import decode, pointer_token

    exports = decode(
        {
            "id": request.source.version_id,
            "format": request.profile,
            "platform": PROFILES[request.profile][1],
        },
        raw,
    )
    records, issues = [], []
    for export in exports:
        issues.extend(export.issues)
        native_ids = {}
        for component in export.components:
            mid = component.get("native_id")
            if isinstance(mid, str):
                native_ids.setdefault(mid, []).append(component["locator"])
        for component in export.components:
            value = component.get("value")
            node = value if isinstance(value, dict) else {}
            message = node.get("message", node)
            message = message if isinstance(message, dict) else {}
            raw_time = next(
                (message[k] for k in ("create_time", "created_at", "timestamp") if k in message),
                None,
            )
            occurred_at, raw_time_text = _time(raw_time)
            parents = []
            parent = node.get("parent", node.get("parent_uuid"))
            if isinstance(parent, str) and parent:
                if request.profile == "chatgpt-official-json":
                    parents = [export.conversation_locator + "/mapping/" + pointer_token(parent)]
                elif len(native_ids.get(parent, [])) == 1:
                    parents = native_ids[parent]
            locator = {
                "format": request.profile,
                "native_locator": component["locator"],
                "conversation_locator": export.conversation_locator,
                "conversation_id": export.conversation_id,
            }
            if component["kind"] == "conversation.metadata":
                locator["projection"] = "metadata_without_message_container"
            records.append(
                ContextRecord(
                    native_id=component["locator"] or "/@document",
                    ordinal=len(records),
                    locator=locator,
                    kind=component["kind"],
                    content=component.get("text"),
                    role=component.get("role"),
                    parent_native_ids=parents,
                    branch_id=node.get("branch_id")
                    if isinstance(node.get("branch_id"), str)
                    else None,
                    occurred_at=occurred_at,
                    raw_time=raw_time_text,
                    native={
                        key: value
                        for key, value in component.items()
                        if key not in {"text", "display", "locator", "role"}
                    },
                )
            )
    return records, issues


def _xml_value(element: ET.Element) -> dict:
    """Retain XML attributes, text, tails and unknown child nodes without flattening MMS."""
    return {
        "tag": element.tag,
        "attributes": dict(element.attrib),
        "text": element.text,
        "tail": element.tail,
        "children": [_xml_value(c) for c in element],
    }


def _human_records(raw: bytes) -> list[ContextRecord]:
    """Reuse the existing SMS/MMS/call projection and retain the complete XML values."""
    from ..message_sources import _record

    root = ET.fromstring(raw)
    if root.tag.rsplit("}", 1)[-1].lower() not in {"smses", "calls"}:
        raise ImportInvalid("Expected an SMS Backup & Restore root")
    records = [
        ContextRecord(
            native_id="/@metadata",
            ordinal=0,
            kind="export.metadata",
            locator={"format": "smsbackuprestore-xml", "path": "/", "projection": "root_metadata"},
            native={"tag": root.tag, "attributes": dict(root.attrib), "text": root.text},
        )
    ]
    for ordinal, element in enumerate(root, 1):
        projected = _record(element)
        message = projected[1] if projected else None
        native = _xml_value(element)
        if projected:
            native["source_stated_thread"] = projected[0]
            native["source_stated_sender"] = message.sender
        records.append(
            ContextRecord(
                native_id=f"/children/{ordinal - 1}",
                ordinal=ordinal,
                locator={
                    "format": "smsbackuprestore-xml",
                    "child_index": ordinal - 1,
                    "tag": element.tag,
                },
                kind=message.kind if message else "xml.element",
                content=message.body if message else element.text,
                occurred_at=message.at if message else None,
                raw_time=element.attrib.get("date"),
                native=native,
            )
        )
    return records


def decode_import(request: NativeImport, raw: bytes) -> ContextBatch:
    """Produce a whole decoded batch before persistence; originals remain the byte authority."""
    try:
        issues = []
        if request.source.source_kind == "ai_conversation":
            records, issues = _ai_records(request, raw)
        elif request.profile == "smsbackuprestore-xml":
            records = _human_records(raw)
        else:
            text = raw.decode("utf-8-sig")
            records = [
                ContextRecord(
                    native_id="/@document",
                    ordinal=0,
                    kind="document.text",
                    content=text,
                    locator={
                        "format": "utf8-text",
                        "start": 0,
                        "end": len(text),
                        "unit": "unicode_codepoint",
                    },
                )
            ]
    except (ValueError, TypeError, UnicodeError, ET.ParseError) as exc:
        raise ImportInvalid("Source does not match the declared parser profile") from exc
    return ContextBatch(
        source=request.source,
        generation=Generation(
            generation_id=request.generation_id,
            parser_id=PARSER_ID,
            parser_version=PARSER_VERSION,
            metadata={"profile": request.profile, "issues": issues},
        ),
        records=records,
    )


async def import_source(
    request: NativeImport, store: ContextStore, reader: PinnedSourceReader
) -> dict:
    """Read one pinned source, decode with retained parsers and atomically persist context.

    Inputs are references only. Outputs identify the stored generation and actual
    component count, not search/index/evidence completion. No bytes are copied to disk.
    """
    reader.validate(request.source)
    await store.register_source(request.source)
    from server.analysis.portable_master.reopen import MAX_FILE_BYTES

    raw = await reader.read(request.source, maximum_bytes=MAX_FILE_BYTES)
    batch = await asyncio.to_thread(decode_import, request, raw)
    receipt = await store.ingest_batch(batch)
    return {
        **receipt,
        "status": "stored",
        "profile": request.profile,
        "source_ref": request.source.source_ref,
        "generation_id": request.generation_id,
        "issues": batch.generation.metadata["issues"],
    }
