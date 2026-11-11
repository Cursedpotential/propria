"""Atomic on-demand access to Brain backed by hosted SurrealDB; no agent framework.

Transport is the deployment's Brain address: BRAIN_BASE_URL, default the standalone Brain app on ovh-files
(http://100.91.190.107:8096, owner 2026-11-11). Native request/response contracts and attribution remain
intact; no caller payload may select a URL or key.
"""

from __future__ import annotations

import json
import os
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from server.tools.registry import register

_DEFAULT_BASE = "http://100.91.190.107:8096"
_METADATA = {"_operation_id", "_execution_mode", "_input_sha256"}
_SEARCH_FIELDS = {
    "query",
    "limit",
    "entityTypes",
    "predicates",
    "entityIds",
    "asOf",
    "knownAt",
    "atInstant",
    "userId",
    "minConfidence",
    "includeContested",
    "includeRetracted",
    "includeStale",
    "searchMode",
    "confidenceFloor",
    "requireProvenance",
    "tokenBudget",
    "outputShape",
    "queryLang",
    "disableLangFilter",
}
_MENTION_FIELDS = {"text", "contextRef", "knownEntities", "userId", "emittedAt", "timezone"}
_PROVENANCE = "INITE Brain native REST contract at pinned upstream 5ee96b159f31d3830187c4e784bc5acbe763ba17"


class _NoRedirect(HTTPRedirectHandler):
    """Refuse every redirect so the Brain credential is never forwarded to another address."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        """Raise instead of following a redirect."""
        raise ValueError("Brain redirects are prohibited")


def _base_url() -> str:
    """Return the Brain base URL from BRAIN_BASE_URL (default the ovh-files app); refuse credentials or paths."""
    base = os.environ.get("BRAIN_BASE_URL", "").strip() or _DEFAULT_BASE
    parsed = urlparse(base)
    if (parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password
            or parsed.path.strip("/") or parsed.query or parsed.fragment):
        raise RuntimeError("BRAIN_BASE_URL must be an explicit http(s) origin without credentials or path")
    return base.rstrip("/")


def _native_payload(payload: dict[str, Any], allowed: set[str]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("Brain payload must be an object")
    unknown = set(payload) - allowed - _METADATA
    if unknown:
        raise ValueError("Unsupported Brain payload fields: " + ", ".join(sorted(unknown)))
    return {key: value for key, value in payload.items() if key in allowed}


def _request(method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    key = os.environ.get("BRAIN_OPERATOR_API_KEY", "").strip()
    if not key or any(character in key for character in "\r\n"):
        raise RuntimeError("BRAIN_OPERATOR_API_KEY must configure a scoped Brain operator credential")
    body = None if payload is None else json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
    request = Request(
        _base_url() + path,
        data=body,
        method=method,
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    # No ambient HTTP_PROXY routing and no credential forwarding through redirects.
    opener = build_opener(ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(request, timeout=120) as response:
            result = json.load(response)
    except HTTPError as exc:
        exc.close()
        raise RuntimeError(f"Brain native request failed with HTTP {exc.code}") from None
    except (URLError, TimeoutError, OSError):
        raise RuntimeError("Brain backend is unavailable") from None
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise RuntimeError("Brain backend returned invalid JSON") from None
    if not isinstance(result, dict):
        raise RuntimeError("Brain native response must be a JSON object")
    return result


@register(
    id="brain.status",
    capability="brain.status",
    provenance=_PROVENANCE,
    side_effect="read_only",
    tool_version="1.0.0",
    contract_version="brain-native-v1",
    input_schema_version="brain-status-v1",
    output_schema_version="brain-native-v1",
)
def brain_status(payload: dict[str, Any]) -> dict[str, Any]:
    """Read Brain's native health response using its scoped server credential with input {}.

    Input is {}. Calls GET /health on the configured Brain and returns the native JSON
    object unchanged. This is process health, not proof that providers, packs,
    source ingestion or every dependency are ready. No database/model writes.
    """
    _native_payload(payload, set())
    return _request("GET", "/health")


@register(
    id="brain.search",
    capability="brain.search",
    provenance=_PROVENANCE,
    side_effect="read_only",
    tool_version="1.0.0",
    contract_version="brain-native-v1",
    input_schema_version="brain-search-dto-v1",
    output_schema_version="brain-native-v1",
)
def brain_search(payload: dict[str, Any]) -> dict[str, Any]:
    """Search Brain's native knowledge with {query: string, searchMode?: lexical|vector|hybrid, limit?: 1..100, userId?: string, predicates?: string[], entityIds?: string[], asOf?: ISO time, requireProvenance?: boolean} and return the complete native response.

    Input is the native SearchDto: required query (1..8000 characters), optional
    limit (1..100), searchMode lexical/vector/hybrid, entityTypes, predicates,
    entityIds, asOf, userId, minConfidence, includeContested, includeRetracted,
    includeStale, confidenceFloor, requireProvenance, tokenBudget, outputShape,
    queryLang and disableLangFilter. Native knownAt/atInstant requests are passed
    through so the backend can explicitly reject unsupported replay. Calls POST
    /v1/search with brain:read authority. Absent userId preserves tenant-global
    scope; caller URLs, credentials and tenant overrides are rejected. Vector or
    hybrid modes can invoke configured embedding/reranking providers. No content
    write is performed; native audit/usage accounting remains backend-owned.
    """
    native = _native_payload(payload, _SEARCH_FIELDS)
    query = native.get("query")
    if not isinstance(query, str) or not 1 <= len(query) <= 8000:
        raise ValueError("query must contain 1..8000 characters")
    return _request("POST", "/v1/search", native)


@register(
    id="brain.remember",
    capability="brain.remember",
    provenance=_PROVENANCE,
    side_effect="context_write",
    tool_version="1.0.0",
    contract_version="brain-native-v1",
    input_schema_version="brain-ingest-mention-dto-v1",
    output_schema_version="brain-native-v1",
)
def brain_remember(payload: dict[str, Any]) -> dict[str, Any]:
    """Capture Brain context with {text: string, contextRef: {vertical: string, recorder: string, conversationId?: string, messageId?: string, eventId?: string}, emittedAt: ISO source time, userId?: string, timezone?: string, knownEntities?: [{vertical: string, id: string, role?: string, name?: string}]} through native mention/episode ingestion and return its unchanged response.

    Calls POST /v1/ingest/mention with brain:write authority and returns the
    native response unchanged, including background/document-lane state when
    enabled. Requires text (1..16000 characters), emittedAt (actual ISO source
    event time) and contextRef with explicit vertical and recorder, plus optional
    conversationId/messageId/eventId. Optional native knownEntities anchors carry
    vertical/id and speaker/addressee role/name; optional userId and timezone pass
    through unchanged. Unknown source coordinates must not be invented. Keep
    user assertions, assistant text and tool results separately attributed in
    text and recorder; never present generated claims as verified human facts.
    This writes context/episodes and may extract candidate facts using the
    configured model. It does not admit evidence, run custody, choose a case or
    create a source connection. No caller URL/key/tenant/admin operation exists.
    """
    native = _native_payload(payload, _MENTION_FIELDS)
    text = native.get("text")
    context = native.get("contextRef")
    if not isinstance(text, str) or not 1 <= len(text) <= 16000:
        raise ValueError("text must contain 1..16000 characters")
    if not isinstance(context, dict) or not all(
        isinstance(context.get(k), str) and context[k].strip() for k in ("vertical", "recorder")
    ):
        raise ValueError("contextRef requires explicit source vertical and recorder")
    if set(context) - {"vertical", "recorder", "conversationId", "messageId", "eventId"}:
        raise ValueError("contextRef contains unsupported native source fields")
    if not isinstance(native.get("emittedAt"), str) or not native["emittedAt"].strip():
        raise ValueError("emittedAt must supply the actual ISO source event time")
    return _request("POST", "/v1/ingest/mention", native)
