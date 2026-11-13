"""Read one AI-conversation package's conversation from its export and shape its turns, tracing each to its source.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11; record_pointer selection 2026-11-13_

CHAT-INFRA plan Step 6: given a ``package`` ID, return the conversation's turns by resolving the package's record
range (``json:/[i]``, ``json:/conversations/[i]``, ``zip:/<member>#json:/[i]``) inside its export. Container Studio
does not parse conversations itself: the host hands in a decoder. In the Platform API that is Probata's existing
``server.analysis.ai_content.decode_native_conversations`` (ChatGPT ``mapping`` and Claude ``chat_messages``),
wrapped by ``server/studio/documents.py``; a host without one (the desktop build) answers 501.

Read-only and bounded: the export is read once from the read-only vault mount (``preview.locate``), at most
``MAX_SOURCE_BYTES``, hashed while read, never copied to disk. A package without a JSON record range (a Markdown or
HTML transcript, a ``lines:a-b`` range) is refused with ``UnsupportedPackage`` (HTTP 422).
"""
from __future__ import annotations

import hashlib
import json
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping

from .preview import locate

MAX_SOURCE_BYTES = 32 * 1024 * 1024
POINTER = re.compile(r"^(?:zip:/(?P<member>[^#]+)#)?json:/(?P<path>(?:[^\[\]/]+/)*)\[(?P<index>\d+)\]$")

# decode(conversation, source, max_records) -> records with conversation-relative ``native_json_pointer``.
Decoder = Callable[[dict, dict, int], list[dict]]


class UnsupportedPackage(ValueError):
    """The package is not a JSON record range a decoder can read (HTTP 422)."""


class RecordPointerRequired(UnsupportedPackage):
    """The package holds several conversations (one shared export); the caller must name one (HTTP 422)."""

    def __init__(self, pointers: list[str]):
        self.pointers = pointers
        shown = ", ".join(pointers[:5]) + (", ..." if len(pointers) > 5 else "")
        super().__init__(f"Package holds {len(pointers)} conversations; pass record_pointer (one of: {shown})")


def conversation_members(package: Mapping[str, Any]) -> list[dict]:
    """The members of a package that point at one conversation a decoder can read (a JSON record pointer)."""
    return [m for m in package.get("members") or [] if POINTER.match(m.get("record_pointer") or "")]


def select_member(package: Mapping[str, Any], record_pointer: str | None = None) -> dict:
    """Pick the member holding the conversation to read.

    A shared export is one package with one member per conversation (owner, 2026-11-13). With ``record_pointer`` the
    member with that exact pointer is returned (UnsupportedPackage when the package has none). Without it, a package
    with exactly one conversation member returns it; one with several raises RecordPointerRequired; one with none
    raises UnsupportedPackage naming the first member's pointer.
    """
    members = package.get("members") or []
    if not members:
        raise UnsupportedPackage("Package has no members")
    if record_pointer:
        for member in members:
            if member.get("record_pointer") == record_pointer:
                return member
        raise UnsupportedPackage(f"Package has no conversation at record_pointer={record_pointer!r}")
    found = conversation_members(package)
    if len(found) == 1:
        return found[0]
    if found:
        raise RecordPointerRequired([m["record_pointer"] for m in found])
    parse_pointer(members[0].get("record_pointer"))  # raises UnsupportedPackage with the pointer it found
    raise UnsupportedPackage("Package has no JSON record range a decoder can read")


def parse_pointer(pointer: str | None) -> tuple[str | None, list[str]]:
    """Split a record pointer into its ZIP member (or None) and JSON Pointer tokens to the conversation.

    ``json:/[3]`` -> ``(None, ['3'])``; ``json:/conversations/[3]`` -> ``(None, ['conversations', '3'])``;
    ``zip:/x/conversations.json#json:/[3]`` -> ``('x/conversations.json', ['3'])``. Raises UnsupportedPackage for
    anything else (no pointer, ``lines:a-b``).
    """
    match = POINTER.match(pointer or "")
    if not match:
        raise UnsupportedPackage(f"Package has no JSON record range a decoder can read (record_pointer={pointer!r})")
    tokens = [t for t in match.group("path").split("/") if t] + [match.group("index")]
    return match.group("member"), tokens


def _bounded(handle, limit: int) -> bytes:
    """Read at most ``limit`` bytes; raise ValueError when the source is larger."""
    data = handle.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"Export is larger than the {limit // (1024 * 1024)} MB read limit")
    return data


def read_conversation(package: Mapping[str, Any], roots: Mapping[str, Path], prefixes: Mapping[str, str],
                      *, max_bytes: int = MAX_SOURCE_BYTES, record_pointer: str | None = None) -> dict:
    """Read the export a package points into and return one conversation object plus the source pin.

    Input: a package document (``package_document`` output: its members carry ``uri`` and ``record_pointer``), the
    host's authorized roots and Superindex prefixes, and optionally the ``record_pointer`` of the conversation to read
    (required when the package is a shared export with several conversations; see ``select_member``). Output: ``{conversation,
    export_json_pointer, source: {uri, zip_member, sha256, bytes, version_id}}``; ``sha256`` and ``bytes`` are of the
    export file, or of the ZIP member when the export sits in a ZIP. Raises UnsupportedPackage, PermissionError
    (outside the roots), FileNotFoundError, ValueError (too large, bad JSON, pointer does not resolve).
    """
    first = select_member(package, record_pointer)
    zip_member, tokens = parse_pointer(first.get("record_pointer"))
    uri = first.get("uri") or ""
    local = locate(uri, roots, prefixes)
    if zip_member:
        with zipfile.ZipFile(local) as archive, archive.open(zip_member) as handle:
            raw = _bounded(handle, max_bytes)
    else:
        with open(local, "rb") as handle:
            raw = _bounded(handle, max_bytes)
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except ValueError as exc:
        raise ValueError(f"Export is not valid JSON: {exc}") from exc
    node: Any = data
    for token in tokens:
        try:
            node = node[int(token)] if isinstance(node, list) else node[token]
        except (KeyError, IndexError, TypeError, ValueError):
            raise ValueError(f"Record pointer {first.get('record_pointer')} does not resolve in the export") from None
    if not isinstance(node, dict):
        raise ValueError("Record pointer does not point at a conversation object")
    meta = first.get("metadata") or {}
    return {"conversation": node, "export_json_pointer": "/" + "/".join(tokens), "title": meta.get("title"),
            "source": {"uri": uri, "zip_member": zip_member, "sha256": hashlib.sha256(raw).hexdigest(),
                       "bytes": len(raw), "version_id": meta.get("version_id"),
                       "record_pointer": first.get("record_pointer")}}


def _iso(value: Any) -> str | None:
    """A turn time as ISO 8601 UTC: ChatGPT gives epoch seconds, Claude an ISO string (kept as given)."""
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return datetime.fromtimestamp(float(value), tz=timezone.utc).isoformat()
    return str(value)


def package_turns(package: Mapping[str, Any], read: Mapping[str, Any], decode: Decoder, *, max_turns: int) -> dict:
    """Decode one conversation with the host's decoder and shape the turns with their trace IDs.

    Inputs: the package document, ``read_conversation`` output, the decoder and the record ceiling. Output: the
    ``PackageTurns`` shape: package and container IDs, the source pin, and ``turns`` in conversation order. Each turn
    carries ``turn_id`` (the decoder's ``record_id``: a UUIDv5 of source URI + export-absolute JSON Pointer, so the
    same text field always gets the same ID), ``native_json_pointer`` (absolute in the export file), ``package_id``,
    ``container_id`` and ``source_uri``: turn -> package -> container -> original file. Effects: none.
    """
    source = read["source"]
    pin = {"original_object_id": source["uri"], "original_sha256": source["sha256"],
           "source_version_id": source.get("version_id") or "sha256:" + source["sha256"],
           "version_id": source.get("version_id"), "export_json_pointer": read["export_json_pointer"],
           "zip_member": source.get("zip_member")}
    records = decode(read["conversation"], pin, max_turns)
    owner = package.get("owner_container_id")
    turns = [{"turn_id": r.get("record_id"), "ordinal": n, "message_index": r.get("native_message_index"),
              "native_message_id": r.get("native_message_id"), "role": r.get("role"),
              "at": _iso(r.get("occurred_at")), "at_native": r.get("occurred_at"), "text": r.get("body") or "",
              "native_json_pointer": r.get("native_json_pointer"),
              "text_sha256": (r.get("source_span") or {}).get("sha256"),
              "package_id": package.get("package_id"), "container_id": package.get("container_id"),
              "owner_container_id": owner, "source_uri": source["uri"]}
             for n, r in enumerate(records)]
    return {"package_id": package.get("package_id"), "container_id": package.get("container_id"),
            "owner_container_id": owner, "title": read.get("title") or package.get("title"), "platform": package.get("platform"),
            "format": package.get("format"), "context_only": True, "tags": package.get("tags") or [],
            "source": {**source, "export_json_pointer": read["export_json_pointer"],
                       "source_version_id": pin["source_version_id"]},
            "decoder": getattr(decode, "decoder_name", getattr(decode, "__name__", "decoder")),
            "turn_count": len(turns), "turns": turns}
