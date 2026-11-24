"""Catalog-first detection of native AI exports the owner selects (POST /api/reassemble/ai-chat).

Auto scans also sniff AI chats through the registered ai_chat provider (owner 2026-11-04); this route is the
explicit path for chosen exports, not a restriction on auto-detection.

> _Byline: Claude Code · Opus 5.5 · 2026-11-13 (one package per selected export, conversations as entries)_
"""
from __future__ import annotations

import hashlib
import io
import json
from dataclasses import replace
from typing import BinaryIO, Callable, ContextManager

from .detectors.ai_chat import AiChatDetector, classify_json
from .grouping import group_containers
from .models import DiscoveryReport, InventoryRow
from .paths import safe_key
from .reader import SourceReader
from .reassembly import CatalogStorage


def selected_json_paths(paths: list[str]) -> list[str]:
    """Validate exact relative JSON paths without silently normalizing or deduplicating them."""
    if not paths or len(paths) != len(set(paths)):
        raise ValueError("Select at least one JSON path, with no duplicates")
    for path in paths:
        safe_key(path)
        if not path.lower().endswith(".json"):
            raise ValueError("Select original JSON files, not ZIP or rendered companion files")
    return sorted(paths)


def _native_records(data: object, path: str) -> int:
    """Validate a native ChatGPT export while preserving every mapping branch and native field."""
    if not isinstance(data, list) or not data:
        raise ValueError(f"{path}: expected a nonempty native ChatGPT conversation array")
    for index, record in enumerate(data):
        if not isinstance(record, dict) or not isinstance(record.get("mapping"), dict):
            raise ValueError(f"{path}: record {index} has no native conversation mapping")
        # Null messages, empty content, unknown roles, orphan nodes and cycles are retained.
        for node in record["mapping"].values():
            if node is None:
                continue
            if not isinstance(node, dict):
                raise ValueError(f"{path}: record {index} contains a non-object mapping node")
            message = node.get("message")
            if message is not None and not isinstance(message, dict):
                raise ValueError(f"{path}: record {index} contains a non-object message")
    return len(data)


def reassemble_selected_ai_chat(
    rows: list[InventoryRow],
    *,
    selected_paths: list[str],
    opener: Callable[[str], ContextManager[BinaryIO]],
    identity: str,
    root_name: str,
    scope: str,
) -> tuple[DiscoveryReport, dict]:
    """Detect only selected native ChatGPT JSON exports inside one intact folder scope.

    Inputs: all catalog rows for one explicitly selected export folder, exact relative
    JSON paths, and a read-only byte opener. Output: a complete container inventory and
    one whole context-only package per selected export; its conversation count is this function's own count
    of the validated JSON (owner, 2026-11-13: an export is one package; conversations are split in processing). Other files,
    including original ZIPs and rendered companions, remain container members and are
    never probed for duplicate packages. No persistence, source writes or registry changes.
    Malformed, unavailable, stale or partially detected inputs fail before any report is saved.
    """
    selected = selected_json_paths(selected_paths)
    files = [row for row in rows if row.kind == "file"]
    by_path = {}
    for row in files:
        safe_key(row.path)
        if row.path in by_path:
            raise ValueError("Ambiguous duplicate catalog path: " + row.path)
        by_path[row.path] = row
    if not files:
        raise ValueError("The selected export folder has no catalog files")
    for path in selected:
        row = by_path.get(path)
        if row is None:
            raise ValueError("Selected JSON is absent from the catalog scope: " + path)
        if not row.version_id:
            raise ValueError("Refresh the catalog to pin the selected source version: " + path)

    # Reuse existing generic-folder identity rather than minting a second container.
    grouped = group_containers(
        list(by_path), provider="generic", source_identity=identity, root_name=root_name
    )
    if (len(grouped.containers) != 1 or grouped.containers[0].provider != "generic"
            or set(grouped.containers[0].members) != set(by_path)):
        raise ValueError("Choose one unambiguous AI export folder; source grouping conflicts")
    container = grouped.containers[0]
    source = CatalogStorage(files, opener, identity=identity)
    source_reader = SourceReader(source)
    payloads: dict[str, bytes] = {}
    counts: dict[str, int] = {}
    checked_hashes: dict[str, list[str]] = {}
    for path in selected:
        row = by_path[path]
        raw = source_reader.read(path)
        if row.size is not None and len(raw) != row.size:
            raise ValueError("Source size changed since the catalog scan: " + path)
        checked_hashes[path] = []
        for algorithm, expected in (("sha1", row.metadata.get("sha1")),
                                    ("md5", row.metadata.get("md5"))):
            if expected:
                actual = hashlib.new(algorithm, raw, usedforsecurity=False).hexdigest()
                if actual.lower() != str(expected).lower():
                    raise ValueError("Source checksum differs from the catalog: " + path)
                checked_hashes[path].append(algorithm)
        signature = classify_json(raw[:16384])
        if not signature or signature[0] != "chatgpt_native_json":
            raise ValueError("Only native ChatGPT conversation-array JSON is supported: " + path)
        try:
            data = json.loads(raw.decode("utf-8-sig"))
        except (ValueError, UnicodeError) as exc:
            raise ValueError("Invalid UTF-8 JSON export: " + path) from exc
        counts[path] = _native_records(data, path)
        payloads[path] = raw

    def selected_opener(path: str) -> io.BytesIO:
        """Replay the validated bytes, refusing all unselected members."""
        if path not in payloads:
            raise PermissionError("Detector requested an unselected source: " + path)
        return io.BytesIO(payloads[path])

    storage = CatalogStorage(files, selected_opener, identity=identity)
    # The detector may update metadata, but cannot shrink the durable container inventory.
    view = replace(container, members=selected, metadata=dict(container.metadata))
    packages, issues = AiChatDetector().detect(view, SourceReader(storage))
    # The detector only detects: one whole package per selected export. The record counts above are this
    # function's own reading of the bytes it validated, so completeness is checked against the selection.
    package_paths = sorted(m.path for p in packages for m in p.members if m.role == "ai_chat_export")
    if (issues or len(packages) != len(selected) or package_paths != selected
            or sorted(counts) != selected):
        raise ValueError("Selected export detection was incomplete; no report was saved")
    for package in packages:
        if (package.kind != "ai_conversation" or not package.identity.get("context_only")
                or package.identity.get("evidence_eligible") is not False):
            raise ValueError("Detector returned a non-context AI package")
        package.identity["conversation_count"] = counts[package.group_key]
        package.members = [
            replace(member, metadata={**member.metadata,
                                      "version_id": by_path[member.path].version_id})
            for member in package.members
        ]
    container.metadata.update(view.metadata)
    container.metadata["manual_ai_selection"] = {
        "selected_paths": selected, "record_counts": counts,
        "catalog_checksums_checked": checked_hashes,
        "other_members": "retained_without_package_detection",
    }
    report = DiscoveryReport(
        containers=[container], packages=packages, inventory=rows,
        source_observations=len(files), status="index_confirmed_selected_ai_proposal",
    )
    stats = {
        "scope": scope, "rows": len(files), "objects_read": len(source.opened),
        "selected_paths": selected, "record_counts": counts,
        "containers": 1, "packages": len(packages),
    }
    return report, stats
