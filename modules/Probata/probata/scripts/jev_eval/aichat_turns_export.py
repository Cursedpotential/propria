"""Export every decodable AI-chat turn from Container Studio's candidate packages as JSON lines on stdout.

Byline: Claude Code · Opus 5.5 · 2026-11-12. Decision-model test (owner approved 2026-11-11 23:31): the AI-chat router
test needs real turns. Record: docs/receipts/jev-eval/RUNLOG.md (2026-11-12).

Runs INSIDE the ovh-app Platform API container (it has the kit, Probata's decoder and the read-only vault mount):
    docker exec -i -w /app <platform-api> python3 - < aichat_turns_export.py | ssh ovh-files 'cat > <devbox raw>/turns.jsonl'
Inputs: the container's own CS_DB_* settings (password read from CS_DB_PASSWORD_FILE), CS_SCAN_ROOTS_JSON and
CS_SUPERINDEX_PREFIXES_JSON. Candidate packages of kind ``ai_conversation`` with a JSON record pointer are read with
``propria_containerkit.package_turns.read_conversation`` and decoded by ``server.studio.documents.decode_conversation``
(Probata's ``server.analysis.ai_content.decode_native_conversations``), exactly as the /v1/studio turns route does.
Each export file is read once per package (the kit's bounded read); no file is written anywhere.
Output (stdout): one JSON object per turn = one user message plus the assistant text that follows it, carrying
turn_id (the user record's decoder ID), package/container IDs, source URI, record pointer, conversation ID and title.
Conversations seen in more than one package (json and zip copies, b2:// and file:// views) are emitted once, keyed by
the native conversation ID. A summary goes to stderr. Read-only; context only, never evidence.
Packages without a JSON record pointer (Markdown and Gemini transcripts) are counted, not decoded: no second parser.
"""

import collections
import hashlib
import json
import os
import sys
import zipfile

with open(os.environ["CS_DB_PASSWORD_FILE"], encoding="utf-8") as _pw:
    os.environ.setdefault("CS_DB_PASSWORD", _pw.read().strip())

from propria_containerkit.api import configured_roots, superindex_prefixes
from propria_containerkit.package_turns import read_conversation
from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig

from server.studio.documents import decode_conversation

ws = SurrealWorkspace(WorkspaceConfig.load()).connect()
rows = (
    ws._query(
        "SELECT unit_id, container_id, payload.identity AS ident, payload.members AS members FROM cs_package "
        "WHERE (kind ?? payload.kind) = 'ai_conversation' ORDER BY unit_id;",
        {},
    )
    or []
)
roots = {str(k): v for k, v in configured_roots(os.environ).items()}
prefixes = superindex_prefixes()
stats: collections.Counter = collections.Counter()
seen_conv: set = set()
for r in rows:
    members = r.get("members") or []
    if not members or not members[0].get("record_pointer"):
        stats["skipped_no_json_pointer"] += 1
        continue
    pkg = {"package_id": r["unit_id"], "container_id": r["container_id"], "members": members[:1]}
    try:
        read = read_conversation(pkg, roots, prefixes)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:  # recorded, never hidden
        stats["read_error"] += 1
        print(f"read_error {r['unit_id']}: {type(exc).__name__}: {str(exc)[:200]}", file=sys.stderr)
        continue
    conv = read["conversation"]
    conv_id = conv.get("id") or conv.get("conversation_id") or conv.get("uuid")
    if conv_id in seen_conv:
        stats["duplicate_conversation"] += 1
        continue
    seen_conv.add(conv_id)
    src = read["source"]
    pin = {
        "original_object_id": src["uri"],
        "original_sha256": src["sha256"],
        "source_version_id": src.get("version_id") or "sha256:" + src["sha256"],
        "version_id": src.get("version_id"),
        "export_json_pointer": read["export_json_pointer"],
        "zip_member": src.get("zip_member"),
    }
    try:
        recs = decode_conversation(conv, pin, 20000)
    except (ValueError, KeyError, TypeError) as exc:
        stats["decode_error"] += 1
        print(f"decode_error {r['unit_id']}: {type(exc).__name__}: {str(exc)[:200]}", file=sys.stderr)
        continue
    stats["conversations"] += 1
    turn, n = None, 0

    def emit(t: dict) -> None:
        """Write one finished turn as a JSON line."""
        t["assistant_text"] = "\n\n".join(t.pop("_assistant"))
        t["text_sha256"] = hashlib.sha256((t["user_text"] + "\x00" + t["assistant_text"]).encode()).hexdigest()
        sys.stdout.write(json.dumps(t, ensure_ascii=False) + "\n")
        stats["turns"] += 1

    for rec in recs:
        role = rec.get("role")
        if role == "user":
            if turn:
                emit(turn)
            turn = {
                "turn_id": rec.get("record_id"),
                "turn_ordinal": n,
                "package_id": r["unit_id"],
                "container_id": r["container_id"],
                "source_uri": src["uri"],
                "record_pointer": members[0].get("record_pointer"),
                "native_json_pointer": rec.get("native_json_pointer"),
                "conversation_id": conv_id,
                "title": (r.get("ident") or {}).get("title") or conv.get("title"),
                "platform": (r.get("ident") or {}).get("platform"),
                "occurred_at": rec.get("occurred_at"),
                "user_text": rec.get("body") or "",
                "_assistant": [],
                "other_roles": [],
            }
            n += 1
        elif turn is not None and role == "assistant":
            turn["_assistant"].append(rec.get("body") or "")
        elif turn is not None:
            turn["other_roles"].append(role)
    if turn:
        emit(turn)
print(json.dumps({"candidate_ai_packages": len(rows), **stats}), file=sys.stderr)
