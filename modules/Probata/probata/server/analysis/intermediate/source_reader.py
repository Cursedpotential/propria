"""Select conversations inside adopted whole-file packages using existing decoders.

Selection is ephemeral: no conversation becomes a package/member, no source is
moved or staged, and no alternative parser is introduced. Bounded export bytes
are read from the existing authorized object-storage view into memory only.
"""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any, BinaryIO, Mapping, cast
import zipfile

from server.analysis.intermediate.extraction import fingerprint
from server.contracts.intermediate_extraction import SourceRole, SourceTurn
from server.contracts.intermediate_graph import RevisionRef

MAX_BYTES = 32 * 1024 * 1024


def export_documents(handle: BinaryIO, *, zipped: bool, max_bytes: int = MAX_BYTES) -> list[tuple[str | None, bytes]]:
    """Read bounded native JSON exports in memory, without expanding a ZIP onto disk.

    Inputs: an authorized already-open source and byte budget. Output: original
    JSON-member bytes and names. Effects: reads only; encrypted, oversized or
    unsupported archives fail explicitly. This selects export data, not messages.
    """
    if not zipped:
        raw = handle.read(max_bytes + 1)
        if len(raw) > max_bytes:
            raise ValueError("Native export exceeds the bounded read budget")
        return [(None, raw)]
    output: list[tuple[str | None, bytes]] = []
    total = 0
    with zipfile.ZipFile(handle) as archive:
        entries = archive.infolist()
        if len(entries) > 20000:
            raise ValueError("ZIP member inventory exceeds the bounded selection limit")
        for info in entries:
            if info.is_dir() or Path(info.filename).name.lower() != "conversations.json":
                continue
            if info.flag_bits & 1:
                raise ValueError("Encrypted export member needs its existing authorized decryption processor")
            if info.file_size > max_bytes - total:
                raise ValueError("Native JSON members exceed the bounded read budget")
            with archive.open(info) as member:
                raw = member.read(max_bytes - total + 1)
            total += len(raw)
            if total > max_bytes:
                raise ValueError("Native JSON members exceed the bounded read budget")
            output.append((info.filename, raw))
    if not output:
        raise ValueError("ZIP has no conversations.json; select its format through the existing ELT processor")
    return output


def native_conversations(data: Any, pointer: str = "") -> list[tuple[str, dict[str, Any]]]:
    """Find native conversation objects while preserving their original JSON pointers."""
    if isinstance(data, dict) and (
        isinstance(data.get("mapping"), dict) or isinstance(data.get("chat_messages"), list)
    ):
        return [(pointer, data)]
    if isinstance(data, list):
        found = []
        for index, item in enumerate(data):
            found.extend(native_conversations(item, pointer + "/" + str(index)))
        return found
    if isinstance(data, dict) and isinstance(data.get("conversations"), list):
        return native_conversations(data["conversations"], pointer + "/conversations")
    raise ValueError("Source does not contain a supported native ChatGPT or Claude conversation")


def read_selected_conversation(
    package: dict[str, Any],
    roots: Mapping[str, Path],
    prefixes: Mapping[str, str],
    *,
    conversation_index: int,
    max_turns: int,
) -> dict[str, Any]:
    """Read one conversation from the existing package without changing membership.

    Inputs: server-read adopted package and authorized source roots. Output:
    existing-decoder turns plus exact export/ZIP/pointer/version pins and coverage.
    Effects: bounded original reads only. Caller verifies container/membership.
    """
    from propria_containerkit.preview import locate
    from server.studio.documents import decode_conversation

    if not 0 <= conversation_index or not 1 <= max_turns <= 1000:
        raise ValueError("Conversation index and turn ceiling are outside bounds")
    if package.get("members_truncated"):
        raise ValueError("Package member listing is incomplete; load its exact complete membership")
    members = package.get("members") or []
    if not members:
        raise ValueError("Adopted package has no source members")
    physical: dict[str, dict[str, Any]] = {}
    for member in members:
        uri = member.get("uri")
        if uri:
            physical.setdefault(uri, member)
    selected, seen = None, 0
    for uri, member in physical.items():
        local = locate(uri, roots, prefixes)
        with open(local, "rb") as handle:
            zipped = zipfile.is_zipfile(handle)
            handle.seek(0)
            documents = export_documents(handle, zipped=zipped)
        for zip_member, raw in documents:
            decoded = json.loads(raw.decode("utf-8-sig"))
            conversations = native_conversations(decoded)
            if seen <= conversation_index < seen + len(conversations):
                pointer, conversation = conversations[conversation_index - seen]
                selected = (uri, member, zip_member, raw, pointer, conversation)
            seen += len(conversations)
    if selected is None:
        raise LookupError("Conversation index does not exist in this adopted package")
    uri, member, zip_member, raw, pointer, conversation = selected
    metadata = member.get("metadata") or {}
    declared_version = metadata.get("source_version_id") or metadata.get("version_id") or member.get("version_id")
    source_version = "observed-content:" + sha256(raw).hexdigest()
    locator = ("zip:/" + zip_member + "#" if zip_member else "") + "json:" + (pointer or "/")
    original = uri + ("#zip:/" + zip_member if zip_member else "")
    pin = {
        "original_object_id": original,
        "original_sha256": sha256(raw).hexdigest(),
        "source_version_id": source_version,
        "version_id": metadata.get("version_id"),
        "declared_source_version": declared_version,
        "provider_version_verified": False,
        "export_json_pointer": pointer,
    }
    records = decode_conversation(conversation, pin, max_turns)
    turns, native_times = [], {}
    for record in records:
        native_pointer = record["native_json_pointer"]
        turn_id = record["record_id"]
        source_ref = RevisionRef(
            item_id="source_turn:" + fingerprint({"uri": uri, "zip": zip_member, "pointer": native_pointer}),
            revision_id=str(source_version),
        )
        time_ref = None
        if record.get("occurred_at") is not None:
            time_ref = RevisionRef(item_id=source_ref.item_id + ":statement_time", revision_id=str(source_version))
            native_times[time_ref.item_id] = {
                "ref": time_ref.model_dump(),
                "kind": "temporal_interval",
                "payload": {
                    "source": source_ref.model_dump(),
                    "native_value": record["occurred_at"],
                    "role": "statement",
                    "basis": "native_source_metadata",
                },
            }
        role = record.get("role") or "unknown"
        if not isinstance(role, str) or role not in {"user", "assistant", "system", "tool", "human", "unknown"}:
            role = "unknown"
        turns.append(
            SourceTurn(
                ref=source_ref,
                source_occurrence_id=uri,
                source_version_id=str(source_version),
                conversation_id=locator,
                turn_id=turn_id,
                native_locator=("zip:/" + zip_member + "#" if zip_member else "") + native_pointer,
                role=cast(SourceRole, role),
                speaker=record.get("speaker") or record.get("author_name"),
                text=record.get("body") or "",
                statement_time_ref=time_ref,
            )
        )
    return {
        "turns": turns,
        "native_times": list(native_times.values()),
        "conversation_count": seen,
        "conversation_locator": locator,
        "source_uri": uri,
        "zip_member": zip_member,
        "source_version_id": str(source_version),
        "observed_sha256": sha256(raw).hexdigest(),
        "source_pin": pin,
        "coverage": "selected_conversation",
    }
