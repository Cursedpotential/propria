"""Workbench transport for a scope-filtered Holdings search backend."""

import hmac
import json
import logging
from pathlib import Path
from socket import timeout as SocketTimeout


SEARCH_PATH = "/v1/holdings/search"
GATEWAY_OPERATIONS = frozenset({"search", "metadata", "copies", "history", "duplicates"})
GATEWAY_PREFIX = "/v1/holdings/gateway/"
MAX_REQUEST_BYTES = 64 * 1024
LOG = logging.getLogger(__name__)
ERROR_STATUS = {"unavailable": 503, "incomplete_index": 503, "not_found": 404, "stale_version": 409,
                "stale_cursor": 409, "invalid_query": 422, "conflict": 409}


class SearchError(RuntimeError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _reply(handler, status, payload):
    body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def _read_request(handler):
    length = int(handler.headers.get("Content-Length", "0"))
    if not 0 < length <= MAX_REQUEST_BYTES:
        raise ValueError("invalid request length")
    body = json.loads(handler.rfile.read(length))
    if not isinstance(body, dict):
        raise ValueError("invalid request body")
    return body


def _search_request(body):
    if "query" not in body or not body.keys() <= {"query", "mode", "limit", "quality", "cursor"}:
        raise ValueError("invalid search fields")
    query, mode, limit, quality, cursor = (
        body["query"], body.get("mode", "both"), body.get("limit", 20), body.get("quality", "good"), body.get("cursor")
    )
    if (
        not isinstance(query, str) or not query.strip() or len(query) > 4096
        or mode not in ("name", "body", "both")
        or type(limit) is not int or not 1 <= limit <= 100
        or quality not in ("good", "bad", "all")
        or (cursor is not None and (not isinstance(cursor, str) or not 1 <= len(cursor) <= 8192))
    ):
        raise ValueError("invalid search values")
    return {"query": query, "mode": mode, "limit": limit, "quality": quality, "cursor": cursor}


def _catalog_request(operation, body):
    if operation == "search":
        return _search_request(body)
    permitted = {"occurrence_id", "observation_id"} if operation == "metadata" else {"occurrence_id"}
    if "occurrence_id" not in body or not body.keys() <= permitted or any(
        not isinstance(value, str) or not 1 <= len(value) <= 1024 for value in body.values()
    ):
        raise ValueError("invalid occurrence reference")
    return body


def _root_grants(grants_file, subject):
    grants = json.loads(Path(grants_file).read_text(encoding="utf-8"))
    if not isinstance(grants, dict):
        raise ValueError("invalid Holdings access configuration")
    roots = grants.get(subject, [])
    if not isinstance(roots, list) or any(
        not isinstance(root, list) or len(root) != 3
        or any(not isinstance(part, str) or not part for part in root)
        for root in roots
    ):
        raise ValueError("invalid Holdings root grant")
    return frozenset(tuple(root) for root in roots)


def serve_holdings(handler, *, operation, token_file, grants_file, lookup, gateway_subject=None):
    """Verify service identity before resolving grants and calling the catalog."""
    if not token_file or not grants_file:
        _reply(handler, 503, {"code": "unavailable"})
        return
    try:
        token = Path(token_file).read_text(encoding="utf-8").strip()
        if len(token) < 32:
            raise ValueError("invalid Holdings service credential")
    except (OSError, ValueError):
        _reply(handler, 503, {"code": "unavailable"})
        return
    provided = handler.headers.get("Authorization", "")
    if not hmac.compare_digest(provided.encode("utf-8"), f"Bearer {token}".encode("utf-8")):
        _reply(handler, 401, {"code": "auth_required"})
        return
    try:
        handler.connection.settimeout(15)
        body = _read_request(handler)
        subject = body.pop("subject", None) if gateway_subject is None else gateway_subject
        if not isinstance(subject, str) or not 1 <= len(subject) <= 512:
            raise ValueError("invalid subject")
        request = _catalog_request(operation, body)
    except SocketTimeout:
        handler.close_connection = True
        _reply(handler, 408, {"code": "request_timeout"})
        return
    except (OSError, ValueError):
        _reply(handler, 422, {"code": "invalid_query"})
        return
    try:
        roots = _root_grants(grants_file, subject)
    except (OSError, ValueError):
        _reply(handler, 503, {"code": "unavailable"})
        return
    if not roots:
        _reply(handler, 403, {"code": "forbidden"})
        return
    try:
        result = lookup(operation, authorized_roots=roots, **request)
    except SearchError as error:
        code = error.code if error.code in ERROR_STATUS else "unavailable"
        _reply(handler, ERROR_STATUS[code], {"code": code})
        return
    except Exception as error:
        LOG.warning("Holdings backend failed (%s)", type(error).__name__)
        _reply(handler, 503, {"code": "unavailable"})
        return
    _reply(handler, 200, result)
