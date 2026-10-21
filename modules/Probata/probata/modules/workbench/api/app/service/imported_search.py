"""Search conversation chunks and read previews waiting for review.

Byline: Codex · GPT-6.1-Sol · 2026-10-05.
Provenance: behavior-preserving split of the 2026-10-02 Imported read facade.

The facade owns shared cache, configuration and upstream injection seams.
Inputs/outputs remain the existing Imported read contract; no writes occur here.
"""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any

from app.service import imported


def _snippet(text: str, query: str, width: int = 420) -> str:
    """The lines of a chunk around the first line that holds a query word (or its first lines), one line per message."""
    lines = [line for line in (text or "").split("\n") if line.strip()]
    words = [w.lower() for w in query.split() if len(w) > 1]
    at = next((i for i, line in enumerate(lines) if any(w in line.lower() for w in words)), 0)
    out = "\n".join(lines[max(0, at - 1):at + 3])
    return out if len(out) <= width else out[:width].rsplit(" ", 1)[0] + "..."


def _names_label(names: list[str]) -> str:
    """Search conversation chunks and read previews waiting for review.
    """
    unique = list(dict.fromkeys(n for n in names if n))
    if not unique:
        return "Unknown"
    return ", ".join(unique[:3]) + (f" +{len(unique) - 3}" if len(unique) > 3 else "")


async def search(query: str, *, limit: int, offset: int, human_only: bool = False) -> dict[str, Any]:
    """Search the conversation chunks (and the call-log files) of the live case.

    One hit is a chunk: a run of consecutive messages that the Proffer chunker kept together, each line one message.
    Verified human corpus hits open their source reader; unclassified native hits retain excerpts without inferred handles.
    A call-log file is one entry per file and opens no legacy thread.
    Inputs are query text and bounded pagination; outputs include every source
    version and known original locator alongside the display preview. Reads
    Weaviate and PostgreSQL without writes. Use this for ingested conversations,
    not catalog discovery. Provenance amendment: Codex · 2026-10-06.
    Optional human_only prefilters confirmed native human corpus and legacy human
    message/call kinds before ranking, with independent readback validation.
    """
    text = " ".join(query.split())[:200]
    if not text:
        raise imported.ImportedError("Type something to search for", 422)
    # Native source discovery is source-version scoped; an absent fixed case must not fabricate a matter ID.
    # Keep ordinary case results restricted to their existing actual matter when one is configured.
    try:
        matter = imported.live_matter()
    except imported.ImportedError:
        matter = None
    native_filter = '{path: ["origin_system"], operator: Equal, valueText: "probata-native-context"}'
    scope = '{operator: Or, operands: [{path: ["matter_id"], operator: Equal, valueText: ' + json.dumps(matter) + '}, ' + native_filter + ']}' if matter else native_filter
    if human_only:
        native_human = ('{operator:And,operands:[' + native_filter + ','
                        '{path:["corpus"],operator:Equal,valueText:"native_human_context"},'
                        '{path:["record_kind"],operator:NotEqual,valueText:"ai_chat"}]}')
        legacy_human = ('{operator:And,operands:['
                        '{path:["matter_id"],operator:Equal,valueText:' + json.dumps(matter) + '},'
                        '{operator:Or,operands:['
                        '{path:["record_kind"],operator:Equal,valueText:"conversation_chunk"},'
                        '{path:["record_kind"],operator:Equal,valueText:"call_log_file"}]}]}')
        scope = '{operator:Or,operands:[' + legacy_human + ',' + native_human + ']}' if matter else native_human
    graph = (
        "{ Get { %s(limit: %d, offset: %d, "
        "hybrid: {query: %s, alpha: 0, properties: [\"text\"]}, "
        "where: %s) "
        "{ text matter_id origin_system corpus participant_names start_at first_message_id source_version_ids source_version_id record_kind "
        "message_count _additional { id score } } } }"
    ) % (imported.settings.imported_weaviate_class, limit + 1, offset, json.dumps(text), scope)
    try:
        async with imported.httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(f"{imported.settings.imported_weaviate_url.rstrip('/')}/v1/graphql", json={"query": graph})
        payload = response.json()
        if response.status_code >= 400 or payload.get("errors"):
            raise ValueError("search rejected")
        hits = payload["data"]["Get"][imported.settings.imported_weaviate_class] or []
        if human_only:
            for hit in hits:
                native = hit.get("origin_system") == "probata-native-context"
                valid = (hit.get("corpus") == "native_human_context" and hit.get("record_kind") != "ai_chat") if native else (
                    bool(matter) and hit.get("matter_id") == matter and hit.get("record_kind") in {"conversation_chunk", "call_log_file"})
                if not valid:
                    raise ValueError("Human search returned another corpus")
    except (imported.httpx.HTTPError, ValueError, KeyError, TypeError):
        raise imported.ImportedError("Message search is unavailable right now") from None
    more = len(hits) > limit
    hits = hits[:limit]

    def versions_of(hit: dict[str, Any]) -> list[str]:
        """Retain every reported source version of one chunk in upstream order.

        Input is a retrieved chunk; output is unique nonempty version IDs.
        No I/O or mutations occur. Prefer this to selecting only the first
        version when carrying a chunk's provenance into downstream analysis.
        """
        versions = hit.get("source_version_ids") or []
        return list(dict.fromkeys(v for v in [*versions, hit.get("source_version_id")]
                                  if isinstance(v, str) and v))

    legacy_versions = sorted({v for hit in hits if hit.get("origin_system") != "probata-native-context"
                              for v in versions_of(hit)})
    where = await asyncio.to_thread(imported.pg.versions_to_threads, matter, legacy_versions) if legacy_versions else []
    people = await asyncio.to_thread(imported._people) if legacy_versions else {}
    place = {row["id"]: row for row in where}
    items = []
    for hit in hits:
        is_native = hit.get("origin_system") == "probata-native-context"
        native_human = is_native and hit.get("corpus") == "native_human_context" and hit.get("record_kind") != "ai_chat"
        is_calls = hit.get("record_kind") == "call_log_file"
        versions = versions_of(hit)
        first_version = versions[0] if versions else None
        row = None if is_native else place.get(first_version)
        desc = imported.describe_export(row["export_key"], people) if row else None
        items.append({
            "id": hit.get("first_message_id") or first_version or "",
            "collection": imported.settings.imported_weaviate_class,
            "origin_system": hit.get("origin_system"),
            "corpus": hit.get("corpus"),
            "record_kind": hit.get("record_kind"),
            "source_version_id": first_version,
            "preview_handle": "human-" + first_version if native_human and first_version else None,
            "object_id": (hit.get("_additional") or {}).get("id"),
            "source_version_ids": versions,
            "source_versions": [{"id": version,
                                 "source_uri": place[version]["export_key"] if version in place else None}
                                for version in versions],
            "body": imported._snippet(hit.get("text") or "", text),
            "sender": ("Call log: " if is_calls else "") + imported._names_label(hit.get("participant_names") or []),
            "at": hit.get("start_at"),
            "score": float((hit.get("_additional") or {}).get("score") or 0),
            "thread_id": None if is_native or is_calls or not row else imported.encode_id(row["export_key"], row["conv"]),
            "source": desc["file_name"] if desc else None, "format": "Calls" if is_calls else desc["format"] if desc else None,
            "device": desc["device"] if desc else None,
            "kind": "call_log" if is_calls else "conversation",
            "message_count": hit.get("message_count"),
        })
    return {"query": text, "mode": "keyword", "items": items, "next_offset": offset + limit if more else None,
            "note": "Keyword match on indexed conversation text. Verified human sources open in their source reader; other native passages retain excerpts and source coordinates without a guessed human-reader link. "
                    "Meaning-based matching needs an embedding credential the Workbench does not hold yet."}


async def review_queue() -> dict[str, Any]:
    """Previews waiting for a decision. Read-only: the decision itself is the existing Review route."""
    matter = imported.live_matter()
    people = await asyncio.to_thread(imported._people)
    rows = await asyncio.to_thread(imported.pg.review_queue, matter)
    items = []
    for row in rows:
        desc = imported.describe_export(row["export_key"], people)
        conv = row["conv"]
        items.append({
            "preview_handle": row["preview_handle"],
            "title": imported._pretty_phone(conv) if re.fullmatch(r"\d{10}", conv) else conv,
            "file_name": desc["file_name"], "format": desc["format"], "device": desc["device"], "owner": desc["owner"],
            "records": row["records"], "waiting_since": imported._iso(row["waiting_since"]),
        })
    return {"items": items, "total": len(items)}
