"""Read AI ZIP packages and retain every member through the portable envelope.

Inputs: explicitly supplied retained ZIP path and source-version receipt. Outputs:
worker-local inventory, native exports, attachment bindings or verification reports.
Effects: bounded reads only; composition is pure. Use these separate operations at
the existing retained-source seam, never legacy normalized archive ingestion.
"""

from __future__ import annotations

import base64
import copy
import mimetypes
import posixpath
import re
import stat
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from server.analysis.chat_archive import _is_conversation_log, _METADATA_BASENAMES

from .compose import MasterDraft, compose, encoded, identity
from .native import NativeExport, decode, pointer_token, verify_export
from .reopen import MAX_CLOSURE_BYTES, MAX_FILE_BYTES, MAX_FILES, MasterInvalid, ReopenedMaster, _json


@dataclass
class ZipMember:
    """Hold one physical entry; inputs/outputs: ordinal, metadata, bytes or issue; effects: none."""

    index: int
    metadata: dict
    data: bytes | None
    issue: str | None = None


@dataclass
class ZipSnapshot:
    """Hold bounded package context within a worker, not a workflow payload.

    Inputs/outputs: source, archive comment, entries and enumeration issues.
    Effects: none. Select for package operations; retain references across Activities.
    """

    source: dict
    metadata: dict
    members: list[ZipMember]
    issues: list[str]


def _metadata(info: zipfile.ZipInfo, index: int) -> dict:
    """Preserve central-directory attributes; inputs: ZipInfo/ordinal; outputs: JSON; effects: none."""
    result = {
        key: getattr(info, key)
        for key in (
            "filename",
            "orig_filename",
            "compress_type",
            "create_system",
            "create_version",
            "extract_version",
            "reserved",
            "flag_bits",
            "volume",
            "internal_attr",
            "external_attr",
            "header_offset",
            "CRC",
            "compress_size",
            "file_size",
        )
    }
    result.update(
        index=index,
        date_time=list(info.date_time),
        directory=info.is_dir(),
        comment_base64=base64.b64encode(info.comment).decode(),
        extra_base64=base64.b64encode(info.extra).decode(),
    )
    return result


def _read_member(archive, info, remaining):
    """Read a bounded entry without extraction; inputs: ZIP/entry/budget; outputs: bytes; effects: read."""
    if info.file_size > MAX_FILE_BYTES or info.file_size > remaining:
        raise MasterInvalid("member exceeds available byte budget; original remains retained")
    with archive.open(info) as stream:
        raw = stream.read(min(MAX_FILE_BYTES, remaining) + 1)
    if len(raw) != info.file_size or len(raw) > min(MAX_FILE_BYTES, remaining):
        raise MasterInvalid("member length differs or exceeds budget")
    return raw


def read_zip(source: dict, path: Path) -> ZipSnapshot:
    """Read physical ZIP members without hashing originals or extracting names.

    Inputs: source-version receipt and retained path. Outputs: bounded inventory
    with bytes or per-member issues, including directories and duplicate names.
    Effects: local reads only. Choose before decoding; unavailable bytes never
    discard successfully read siblings. An unreadable central directory is an error.
    """
    if not source.get("id") or not source.get("platform"):
        raise MasterInvalid("package source-version ID and provider are required")
    if Path(path).stat().st_size > MAX_CLOSURE_BYTES:
        raise MasterInvalid("archive exceeds bounded reader size; retain original context")
    source = copy.deepcopy(source)
    source.update(kind="ai_export", format="ai-export-zip", classification="ai_context")
    source.setdefault("availability", "active")
    members, issues, remaining = [], [], MAX_CLOSURE_BYTES
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        metadata = {"comment_base64": base64.b64encode(archive.comment).decode(), "entry_count": len(infos)}
        # Each entry needs five record shards and, conservatively, one byte object.
        if len(infos) > (MAX_FILES - 8) // 6:
            issues.append("package entry count exceeds this bounded adapter; enumeration is partial")
        for index, info in enumerate(infos[: (MAX_FILES - 8) // 6]):
            member = ZipMember(index, _metadata(info, index), None)
            try:
                member.data = _read_member(archive, info, remaining)
                remaining -= len(member.data)
            except (
                OSError,
                ValueError,
                RuntimeError,
                NotImplementedError,
                EOFError,
                zlib.error,
                zipfile.BadZipFile,
            ) as exc:
                member.issue = type(exc).__name__ + ": " + str(exc)
                issues.append(f"zip-entry:{index}: {member.issue}")
            members.append(member)
    return ZipSnapshot(source, metadata, members, issues)


def member_source(snapshot: ZipSnapshot, member: ZipMember, format_id: str) -> dict:
    """Name a member source version within its exact package version.

    Inputs: snapshot, physical entry and profile. Outputs: derived source receipt
    with package/source/ordinal linkage. Effects: none. Never use basename as identity.
    """
    return {
        "id": identity("source", snapshot.source["id"], "zip-entry", member.index),
        "kind": "ai_export",
        "format": format_id,
        "platform": snapshot.source["platform"],
        "classification": "ai_context",
        "availability": snapshot.source["availability"],
        "native_ids": copy.deepcopy(snapshot.source.get("native_ids", {})),
        "package_id": snapshot.source["id"],
        "member_path": member.metadata["orig_filename"],
        "extensions": {"propria.zip-entry": {"source_version_id": snapshot.source["id"], "index": member.index}},
    }


def decode_members(
    snapshot: ZipSnapshot, profiles: dict[int, str] | None = None
) -> tuple[list[NativeExport], list[dict]]:
    """Decode supported transcript members while retaining other members as context.

    Inputs: read snapshot and optional explicit per-entry profiles. Outputs: exports
    and per-entry outcomes. Effects: none. Reuses existing native decoders and ZIP
    classification; it never invokes the sibling normalized ingest/materializer.
    """
    exports, outcomes = [], []
    for member in snapshot.members:
        name = member.metadata["filename"]
        profile = (profiles or {}).get(member.index)
        if not profile and _is_conversation_log(name) and snapshot.source["platform"] == "chatgpt":
            profile = "chatgpt-official-json"
        if not profile:
            kind = "metadata" if posixpath.basename(name).lower() in _METADATA_BASENAMES else "opaque"
            outcomes.append(
                {
                    "entry": member.index,
                    "status": "retained_" + kind if member.data is not None else "unavailable",
                    "issue": member.issue,
                }
            )
            continue
        try:
            if member.data is None:
                raise MasterInvalid("transcript bytes unavailable")
            decoded = decode(member_source(snapshot, member, profile), member.data)
            exports.extend(decoded)
            outcomes.append({"entry": member.index, "status": "decoded", "conversations": len(decoded)})
        except (ValueError, TypeError, AttributeError, KeyError, RecursionError) as exc:
            outcomes.append({"entry": member.index, "status": "unparsed", "issue": str(exc)})
    return exports, outcomes


def package_draft(snapshot: ZipSnapshot, *, created_at: str) -> MasterDraft:
    """Compose a package-context closure preserving all physical member bytes.

    Inputs: read snapshot/time. Outputs: existing portable envelope, separate from
    conversation masters. Effects: none. Use to retain sidecars/unknown files and
    duplicate entries; unresolved members stay explicit, never a completeness claim.
    """
    components = [
        {"locator": "/zip", "native_id": None, "kind": "archive.metadata", "value": snapshot.metadata, "text": None}
    ]
    attachments = []
    for member in snapshot.members:
        locator = f"/zip/entries/{member.index}"
        components.append(
            {"locator": locator, "native_id": None, "kind": "archive.member", "value": member.metadata, "text": None}
        )
        attachments.append(
            {
                "source_ref": {"source_id": snapshot.source["id"], "locator": locator + "/bytes"},
                "node_locator": locator,
                "name": member.metadata["orig_filename"],
                "media_type": "application/octet-stream",
                "role": "archive_member",
                "data": member.data,
                "reason": member.issue or "unavailable",
            }
        )
    export = NativeExport(snapshot.source, None, "/zip", components, list(snapshot.issues))
    draft = compose([export], created_at=created_at, attachments=attachments)
    draft.manifest["profiles"] = ["propria.ai-zip:0.1"]
    draft.manifest["title"] = "AI export package"
    return draft


def _safe_reference(name: str) -> bool:
    """Test a native member reference; inputs: text; outputs: safe-relative flag; effects: none."""
    path = PurePosixPath(name)
    return bool(
        name
        and not path.is_absolute()
        and name == path.as_posix()
        and not any(p in (".", "..") for p in path.parts)
        and not re.search(r"[\\:\x00-\x1f]", name)
    )


def _references(value, pointer=""):
    """Find explicit ChatGPT file pointers without interpreting arbitrary prose.

    Inputs: native JSON node/pointer. Outputs: field pointer, value and native
    metadata. Effects: none. Unsupported reference shapes stay in the raw node.
    """
    stack = [(value, pointer)]
    while stack:
        current, at = stack.pop()
        if isinstance(current, dict):
            for key, item in current.items():
                where = at + "/" + pointer_token(key)
                if key in ("asset_pointer", "file_id") and isinstance(item, str):
                    yield where, item, current
                elif key == "attachments" and isinstance(item, list):
                    for index, attachment in enumerate(item):
                        if isinstance(attachment, dict) and "id" in attachment and "file_id" not in attachment:
                            if isinstance(attachment["id"], str):
                                yield where + f"/{index}/id", attachment["id"], attachment
                stack.append((item, where))
        elif isinstance(current, list):
            stack.extend((item, at + f"/{index}") for index, item in enumerate(current))
        elif isinstance(current, str):
            for match in re.finditer(r"\[[^\]\n]*\]\((sandbox:/mnt/data/[^)\s]+)\)", current):
                yield at + f"/@link:{match.start(1)}:{match.end(1)}", match.group(1), {}


def discover_attachments(snapshot: ZipSnapshot, export: NativeExport) -> tuple[list[dict], list[dict]]:
    """Bind explicit native file references only to unique package members.

    Inputs: snapshot and decoded member export. Outputs: compose-compatible
    attachments and versioned binding observations. Effects: none, no URL fetching.
    Missing/ambiguous pointers yield unresolved occurrences while context survives.
    """
    entry = export.source.get("extensions", {}).get("propria.zip-entry", {})
    if entry.get("source_version_id") != snapshot.source["id"]:
        raise MasterInvalid("export is not bound to this package version")
    attachments, observations = [], []
    for component in export.components:
        if component["kind"] != "chat.node":
            continue
        for pointer, reference, metadata in _references(component["value"]):
            token = reference
            scheme = next(
                (
                    prefix
                    for prefix in ("file-service://", "sediment://", "sandbox:/mnt/data/")
                    if token.startswith(prefix)
                ),
                None,
            )
            if scheme:
                token = token[len(scheme) :]
            candidates, methods = [], {}
            if _safe_reference(token):
                exact = {token, posixpath.join(posixpath.dirname(export.source["member_path"]), token)}
                for member in snapshot.members:
                    name = member.metadata["filename"]
                    mode = member.metadata["external_attr"] >> 16
                    if member.metadata["directory"] or stat.S_ISLNK(mode) or not _safe_reference(name):
                        continue
                    base = posixpath.basename(name)
                    if name in exact or ("/" not in token and base == token):
                        candidates.append(member)
                        methods[member.index] = "exact_path_or_basename"
                    elif token.startswith("file-") and "/" not in token and base.startswith(token + "-"):
                        candidates.append(member)
                        methods[member.index] = "native_file_id_filename_prefix"
            chosen = candidates[0] if len(candidates) == 1 else None
            locator = component["locator"] + pointer
            reason = "ambiguous native file reference" if len(candidates) > 1 else "native file bytes unavailable"
            if chosen and chosen.issue:
                reason = chosen.issue
            native_name = metadata.get("name") or metadata.get("filename")
            name = native_name if isinstance(native_name, str) and native_name else reference
            media_type = metadata.get("mime_type") or metadata.get("media_type")
            if not isinstance(media_type, str) or not media_type:
                media_type = (
                    mimetypes.guess_type(chosen.metadata["filename"] if chosen else name)[0]
                    or "application/octet-stream"
                )
            ref = {"source_id": export.source["id"], "locator": locator}
            attachments.append(
                {
                    "source_ref": ref,
                    "node_locator": component["locator"],
                    "name": name,
                    "media_type": media_type,
                    "data": chosen.data if chosen else None,
                    "reason": reason,
                }
            )
            observations.append(
                {
                    "contract": "ai-zip-binding/v1",
                    "source_ref": ref,
                    "native_reference": reference,
                    "package_source_version_id": snapshot.source["id"],
                    "candidate_entries": [m.index for m in candidates],
                    "entry": chosen.index if chosen else None,
                    "resolution_basis": methods.get(chosen.index) if chosen else None,
                    "status": "resolved" if chosen and chosen.data is not None else "unresolved",
                }
            )
    return attachments, observations


def verify_zip(path: Path, source: dict, package: ReopenedMaster, conversations: list[ReopenedMaster]) -> dict:
    """Independently compare original ZIP membership/bytes and every JSON conversation.

    Inputs: retained original, source receipt, reopened package and conversation
    masters. Outputs: separate retention/known-conversation coverage and blockers.
    Effects: bounded original reads; no writes. Never trust producer coverage rows
    as the expected inventory, never authorize quarantine or evidence promotion.
    """
    errors, semantic_errors, binding_errors, checked = [], [], [], 0
    observed_members, expected_exports = [], []
    transcript_count = 0
    if Path(path).stat().st_size > MAX_CLOSURE_BYTES:
        raise MasterInvalid("independent archive check exceeds bounded input budget")
    units = {}
    for unit in package.records["units"]:
        for ref in unit["source_refs"]:
            if ref["source_id"] == source["id"]:
                if ref["locator"] in units:
                    errors.append("duplicate package member contribution")
                units[ref["locator"]] = unit
    remaining = MAX_CLOSURE_BYTES
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        expected = {"/zip"} | {f"/zip/entries/{index}" for index in range(len(infos))}
        if set(units) != expected:
            errors.append("independent ZIP member inventory differs")
        expected_meta = {"comment_base64": base64.b64encode(archive.comment).decode(), "entry_count": len(infos)}
        if encoded(units.get("/zip", {}).get("extensions", {}).get("propria.native")) != encoded(expected_meta):
            errors.append("archive metadata differs")
        if len(infos) > (MAX_FILES - 8) // 6:
            errors.append("independent check exceeds member budget")
            infos = infos[: (MAX_FILES - 8) // 6]
        for index, info in enumerate(infos):
            locator = f"/zip/entries/{index}"
            unit = units.get(locator, {})
            if encoded(unit.get("extensions", {}).get("propria.native")) != encoded(_metadata(info, index)):
                errors.append(f"entry {index}: native metadata differs")
            try:
                raw = _read_member(archive, info, remaining)
                remaining -= len(raw)
            except (OSError, ValueError, RuntimeError, NotImplementedError, EOFError, zlib.error, zipfile.BadZipFile):
                errors.append(f"entry {index}: independent bytes unavailable")
                continue
            observed_members.append(ZipMember(index, _metadata(info, index), raw))
            asset_ids = [b["asset_id"] for b in unit.get("content", []) if b.get("type") == "asset"]
            if len(asset_ids) != 1 or package.asset_bytes.get(asset_ids[0]) != raw:
                errors.append(f"entry {index}: retained bytes differ or missing")
            checked += 1
            if _is_conversation_log(info.filename):
                transcript_count += 1
                if source["platform"] != "chatgpt":
                    semantic_errors.append(f"entry {index}: unsupported conversation profile")
                    continue
                try:
                    value = _json(raw)
                    items = value if isinstance(value, list) else [value]
                    if not items:
                        semantic_errors.append(f"entry {index}: no conversations available")
                    sid = identity("source", source["id"], "zip-entry", index)
                    for ordinal, item in enumerate(items):
                        prefix = f"/{ordinal}" if isinstance(value, list) else ""
                        if not isinstance(item, dict) or not isinstance(item.get("mapping"), dict):
                            semantic_errors.append(f"entry {index}: unsupported conversation {ordinal}")
                            continue
                        targets = [
                            master
                            for master in conversations
                            if any(
                                ref == {"source_id": sid, "locator": prefix + "/@metadata"}
                                for row in master.records["units"]
                                for ref in row["source_refs"]
                            )
                        ]
                        if len(targets) != 1:
                            semantic_errors.append(
                                f"entry {index}: conversation {ordinal} missing or multiply represented"
                            )
                        elif not verify_export(targets[0], sid, raw, "chatgpt-official-json", prefix)["passed"]:
                            semantic_errors.append(f"entry {index}: conversation {ordinal} content differs")
                        else:
                            # Enumerate raw nodes afresh; producer attachment/coverage
                            # lists are not the expected set of references.
                            expected_exports.append((index, prefix, item, targets[0]))
                except (ValueError, TypeError, KeyError):
                    semantic_errors.append(f"entry {index}: conversation log unreadable")
    if not transcript_count:
        semantic_errors.append("no supported conversation log identified; opaque bytes are retained separately")
    snapshot = ZipSnapshot(
        {**source, "availability": source.get("availability", "active")}, expected_meta, observed_members, []
    )
    by_index = {member.index: member for member in observed_members}
    for index, prefix, item, target in expected_exports:
        components = [
            {"locator": prefix + "/mapping/" + pointer_token(key), "kind": "chat.node", "value": value}
            for key, value in item["mapping"].items()
        ]
        export = NativeExport(
            member_source(snapshot, by_index[index], "chatgpt-official-json"), None, prefix, components, []
        )
        attachments, _ = discover_attachments(snapshot, export)
        for expected_attachment in attachments:
            ref = expected_attachment["source_ref"]
            matches = [
                (asset, occurrence)
                for asset in target.manifest["assets"]
                for occurrence in asset["occurrences"]
                if occurrence["source_ref"] == ref
            ]
            if expected_attachment["data"] is None:
                binding_errors.append("unresolved native file reference: " + ref["locator"])
            elif len(matches) != 1:
                binding_errors.append("missing or duplicate attachment occurrence: " + ref["locator"])
            else:
                asset, occurrence = matches[0]
                if (
                    target.asset_bytes.get(asset["id"]) != expected_attachment["data"]
                    or occurrence["original_name"] != expected_attachment["name"]
                    or occurrence.get("native_media_type") != expected_attachment["media_type"]
                ):
                    binding_errors.append("attachment bytes or native occurrence differ: " + ref["locator"])
                parents = [
                    unit
                    for unit in target.records["units"]
                    if {"source_id": ref["source_id"], "locator": expected_attachment["node_locator"]}
                    in unit["source_refs"]
                ]
                if len(parents) != 1 or not any(
                    block.get("asset_id") == asset["id"] for block in parents[0]["content"]
                ):
                    binding_errors.append("attachment parent link differs: " + ref["locator"])
    return {
        "contract": "ai-zip-coverage/v1",
        "source_version_id": source["id"],
        "checked_entries": checked,
        "retention_complete": not errors,
        "known_conversations_complete": not errors and not semantic_errors,
        "known_attachment_bindings_complete": not errors and not semantic_errors and not binding_errors,
        "errors": errors,
        "conversation_errors": semantic_errors,
        "attachment_errors": binding_errors,
        "quarantine_authorized": False,
        "limitations": [
            "Unknown sidecars are retained bytes, not interpreted semantics",
            "Reference discovery covers explicit ChatGPT pointers and sandbox Markdown links only",
            "No exact original ZIP byte identity or authenticated inventory authority asserted",
        ],
    }
