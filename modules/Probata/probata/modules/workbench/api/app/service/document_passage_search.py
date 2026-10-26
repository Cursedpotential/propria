"""Search one actor-authorized retained document without broadening its source scope.

Inputs: existing Go document readback and bounded keyword/page. Outputs: exact
Unicode passage citations. Effects: one Weaviate read; no provider, PG body,
index creation or mutation. Use after the existing actor-owned document reader,
not for global document discovery or AI/human-message adaptation.
"""

from __future__ import annotations

import base64
import json
import math
import os
import re
from typing import Any

import httpx

from app.config import settings
from app.service.imported import ImportedError


def document_binding(document: dict, workflow_id: str) -> dict:
    """Validate an authorized reader response before index access.

    Inputs: actor-owned body response and requested workflow. Output: exact
    workflow/source/body binding. Effects: none. A body ref is an opaque receipt
    identity here, never a path this service opens or a master generation.
    """
    if document.get("workflow_id") != workflow_id or not isinstance(
        document.get("text"), str
    ):
        raise ImportedError("The document reader returned another source.", 502)
    if any(
        not isinstance(document.get(key), str)
        or not document[key]
        or len(document[key]) > 4096
        for key in ("source_version_ref", "body_ref")
    ):
        raise ImportedError(
            "The retained document has no complete source binding.", 502
        )
    if len(document["text"].encode("utf-8")) > 2 * 1024 * 1024:
        raise ImportedError("The document reader exceeded its body bound.", 502)
    binding = {
        key: document[key] for key in ("workflow_id", "source_version_ref", "body_ref")
    }
    if document.get("source_workflow_id") is not None:
        original = document["source_workflow_id"]
        if not isinstance(original, str) or not original or len(original) > 160:
            raise ImportedError(
                "The original document workflow binding is invalid.", 502
            )
        binding["source_workflow_id"] = original
    return binding


def _offset(cursor: str | None, scope: list) -> int:
    """Bind pagination to the exact authorized body, collection and query.

    Inputs: opaque cursor and current scope. Output: bounded offset. Effects:
    none. Changed retained bodies require a fresh search rather than mixed pages.
    """
    if not cursor:
        return 0
    try:
        previous, offset = json.loads(
            base64.b64decode(
                cursor + "=" * (-len(cursor) % 4), altchars=b"-_", validate=True
            )
        )
        if previous != scope or type(offset) is not int or not 0 <= offset <= 1000:
            raise ValueError()
        return offset
    except (ValueError, TypeError, UnicodeError):
        raise ImportedError(
            "The document or search changed. Search again.", 409
        ) from None


def passage(row: dict, document: dict, binding: dict) -> dict:
    """Resolve actual document producer coordinates against the complete retained body.

    Inputs: scoped index row and authorized body. Output: exact text/locator.
    Effects: none. Missing, conflicting or stale provenance fails explicitly;
    no request ID is converted into a workflow or generation identifier.
    """
    if (
        row.get("source_version_id") != binding["source_version_ref"]
        or row.get("record_kind") != "document"
        or row.get("extractor") != "document-context-v1"
    ):
        raise ValueError("document source escaped query scope")
    provenance = row.get("provenance")
    if (
        not isinstance(provenance, list)
        or len(provenance) != 1
        or not isinstance(provenance[0], str)
    ):
        raise ValueError("ambiguous document provenance")
    source = json.loads(provenance[0])
    if (
        not isinstance(source, dict)
        or source.get("source_version_id") != binding["source_version_ref"]
        or source.get("body_ref") != binding["body_ref"]
        or source.get("offset_unit") != "unicode_codepoint"
        or (
            source.get("workflow_id") is not None
            and source["workflow_id"]
            != binding.get("source_workflow_id", binding["workflow_id"])
        )
        or (
            source.get("source_workflow_id") is not None
            and source["source_workflow_id"]
            != binding.get("source_workflow_id", binding["workflow_id"])
        )
        or source.get("source_kind")
        not in {"narrative", "document", "ai_derived_document"}
        or source.get("source_format") not in {"plain_text", "markdown"}
    ):
        raise ValueError("document body/source binding differs")
    start, end = source.get("start"), source.get("end")
    text = row.get("body")
    if (
        type(start) is not int
        or type(end) is not int
        or not 0 <= start < end <= len(document["text"])
        or not isinstance(text, str)
        or len(text) > 7000
        or document["text"][start:end] != text
    ):
        raise ValueError("document passage differs from retained text")
    additional = row["_additional"]
    object_id = additional["id"]
    score = float(additional.get("score") or 0)
    if not isinstance(object_id, str) or not object_id or not math.isfinite(score):
        raise ValueError("invalid index identity or score")
    return {
        "object_id": object_id,
        "text": text,
        "score": score,
        "locator": {
            "contract": "context-document-passage/v1",
            **binding,
            "coordinate_system": "unicode_codepoints",
            "start": start,
            "end": end,
            "quote": text,
            "source_ref": source.get("source_ref"),
            "provider_version_id": source.get("provider_version_id"),
            "source_kind": source["source_kind"],
            "source_format": source["source_format"],
            "attribution": source.get("attribution", "unspecified"),
            "prepared_ref": source.get("prepared_ref"),
        },
    }


async def search(
    document: dict,
    workflow_id: str,
    query: str,
    *,
    cursor: str | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    """Find exact passages inside one already-authorized narrative/document body.

    Inputs: Go body readback, actual workflow, keyword and bound page. Output:
    cited passages with independent source/version/retained-body coordinates.
    Effects: one bounded BM25 HTTP read only. Collection is explicitly server
    configured; absent configuration never falls back to a human or AI index.
    """
    binding = document_binding(document, workflow_id)
    query = query.strip()
    if not query or len(query) > 200 or type(limit) is not int or not 1 <= limit <= 20:
        raise ImportedError("Enter 1–200 characters to search this document.", 422)
    collection = os.environ.get("CONTEXT_SEARCH_DOCUMENT_COLLECTION", "")
    if not re.fullmatch(r"[A-Z][A-Za-z0-9_]{0,127}", collection):
        raise ImportedError("Document passage search is not configured.", 503)
    scope = [collection, binding, query, limit]
    offset = _offset(cursor, scope)
    filters = {
        "source_version_id": binding["source_version_ref"],
        "record_kind": "document",
        "extractor": "document-context-v1",
    }
    where = (
        "{operator:And,operands:["
        + ",".join(
            f"{{path:[{json.dumps(key)}],operator:Equal,valueText:{json.dumps(value)}}}"
            for key, value in filters.items()
        )
        + "]}"
    )
    graph = (
        f'{{Get{{{collection}(limit:{limit + 1},offset:{offset},bm25:{{query:{json.dumps(query)},properties:["search_text"]}},'
        f"where:{where}){{body source_version_id record_kind extractor provenance _additional{{id score}}}}}}}}"
    )
    try:
        async with (
            httpx.AsyncClient(timeout=15, follow_redirects=False) as client,
            client.stream(
                "POST",
                f"{settings.imported_weaviate_url.rstrip('/')}/v1/graphql",
                json={"query": graph},
            ) as response,
        ):
            response.raise_for_status()
            raw = bytearray()
            async for chunk in response.aiter_bytes():
                raw.extend(chunk)
                if len(raw) > 2 * 1024 * 1024:
                    raise ValueError("document search response exceeds bound")
        payload = json.loads(raw)
        if payload.get("errors"):
            raise ValueError("document query rejected")
        rows = payload["data"]["Get"][collection] or []
        if not isinstance(rows, list) or len(rows) > limit + 1:
            raise ValueError("invalid document page")
        items = [passage(row, document, binding) for row in rows]
    except (
        httpx.HTTPError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        OverflowError,
    ):
        raise ImportedError(
            "Document passage search is unavailable or the indexed body changed. Retry the search.",
            503,
        ) from None
    next_offset = offset + limit
    more = len(items) > limit
    next_cursor = (
        base64.urlsafe_b64encode(json.dumps([scope, next_offset]).encode())
        .decode()
        .rstrip("=")
    )
    return {
        "contract": "context-document-search/v1",
        "binding": binding,
        "query": query,
        "collection": collection,
        "items": items[:limit],
        "next_cursor": next_cursor if more and next_offset <= 1000 else None,
        "window_limit_reached": more and next_offset > 1000,
        "note": "Passages from this exact retained document. Attribution remains source metadata, not verification of its claims.",
    }
