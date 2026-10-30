"""Pure helpers for retained AI topic chunk search: filters, cursors and result items.

Inputs: scope lists, offsets and independently scoped Weaviate rows. Outputs: GraphQL filter
text, opaque continuation cursors and snippet/inspection items. Effects: none. Shared by
`ai_topic_search` (keyword search) and `ai_topic_inspection` (object/vector reads).
"""

from __future__ import annotations

import base64
import json
import math
from typing import Any

from app.service import imported

FIELDS = (
    "text record_kind service conversation_id conversation_title first_turn last_turn "
    "source_key source_sha256 source_version_id matter_id conversation_digest chunk_index "
    "topics _additional { id score }"
)


def equal_filter(name: str, value: str) -> str:
    """Encode one exact GraphQL text filter without interpolating caller syntax.

    Inputs: internal field name and value. Output: filter clause. Effects: none.
    Choose over hand-quoting query or source identifiers.
    """
    return f"{{path:[{json.dumps(name)}],operator:Equal,valueText:{json.dumps(value)}}}"


def encode_cursor(scope: list[Any], offset: int) -> str:
    """Encode a continuation bound to the complete search and collection scope.

    Inputs: scope and next raw offset. Output: opaque cursor. Effects: none.
    This is pagination state, never an authorization or snapshot token.
    """
    return (
        base64.urlsafe_b64encode(json.dumps([scope, offset]).encode())
        .decode()
        .rstrip("=")
    )


def decode_offset(cursor: str | None, scope: list[Any]) -> int:
    """Reject a changed or malformed search continuation before upstream I/O.

    Inputs: optional cursor and current scope. Output: bounded offset. Effects:
    none. Choose over allowing paging from a different query/filter combination.
    """
    if cursor is None:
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
        raise imported.ImportedError(
            "Search changed or cursor expired. Search again.", 422
        ) from None


def build_item(row: dict[str, Any], query: str) -> dict[str, Any]:
    """Carry index-native provenance without inventing a master or exact-match turn.

    Inputs: independently scoped row and query. Output: snippet/inspection item.
    Effects: none. Distinct repeated turns keep their object identities; identical
    text is never a deduplication key. Missing locators remain visibly unavailable.
    """
    additional = row.get("_additional") or {}
    object_id = additional.get("id")
    if not isinstance(object_id, str) or not object_id:
        raise ValueError("missing object identity")
    score = float(additional.get("score") or 0)
    if not math.isfinite(score):
        raise ValueError("invalid score")
    first, last = row.get("first_turn"), row.get("last_turn")
    has_range = type(first) is int and type(last) is int and 0 <= first <= last
    version = row.get("source_version_id")
    uri = row.get("source_key")
    conversation = row.get("conversation_id")
    digest = row.get("conversation_digest")
    locator = None
    if has_range and all(
        isinstance(v, str) and v for v in (version, uri, conversation, digest)
    ):
        locator = {
            "contract": "ai-topic-source/v1",
            "source_version_id": version,
            "source_uri": uri,
            "source_sha256": row.get("source_sha256") or None,
            "conversation_id": conversation,
            "index_conversation_digest": digest,
            "first_turn": first,
            "last_turn": last,
            "precision": "indexed_turn_range",
            "master_generation": None,
            "branch_id": None,
            "exact_match_turn": None,
            "origin": "ai",
            "promotion_policy": "forbidden",
        }
    return {
        "object_id": object_id,
        "title": row.get("conversation_title") or "Untitled conversation",
        "body": imported._snippet(row.get("text") or "", query),
        "service": row.get("service"),
        "topics": row.get("topics") or [],
        "score": score,
        "source_version_id": version or None,
        "source_uri": uri or None,
        "locator": locator,
        "open_unavailable_reason": None
        if locator
        else "The indexed source range is incomplete.",
    }
