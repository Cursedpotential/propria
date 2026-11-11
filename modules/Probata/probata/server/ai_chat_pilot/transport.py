"""Minimal JSON-over-HTTP for the pilot units (standard library only, UTF-8 always).

Byline: Claude Code · Opus 5.5 · 2026-11-11

Errors name the endpoint and the status and carry the start of the response body, never request headers (they may
hold a key). A secret is read from its file at call time and never returned or printed.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


class HttpError(RuntimeError):
    """A non-2xx answer or an unreachable endpoint; ``status`` is None when nothing answered."""

    def __init__(self, method: str, url: str, status: int | None, detail: str):
        self.status = status
        super().__init__(f"{method} {url} -> {status if status is not None else 'unreachable'}: {detail[:600]}")


def read_secret(path: str) -> str:
    """The stripped contents of a secret file; raises naming the path (never the value) if missing or empty."""
    if not path:
        raise RuntimeError("no secret file configured")
    try:
        value = Path(path).read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise RuntimeError(f"secret file {path} is unreadable ({exc.__class__.__name__})") from None
    if not value:
        raise RuntimeError(f"secret file {path} is empty")
    return value


def join_url(base: str, route: str, query: dict[str, Any] | None = None) -> str:
    """``base`` + ``route`` with ``query`` (None values dropped; booleans as true/false) url-encoded."""
    url = base.rstrip("/") + "/" + route.lstrip("/")
    if query:
        pairs = []
        for key, value in query.items():
            if value is None:
                continue
            pairs.append((key, ("true" if value else "false") if isinstance(value, bool) else str(value)))
        if pairs:
            url += "?" + urllib.parse.urlencode(pairs)
    return url


def request_json(
    method: str,
    url: str,
    *,
    body: Any = None,
    headers: dict[str, str] | None = None,
    timeout_s: float = 60.0,
    raw_body: bytes | None = None,
) -> Any:
    """Send one request and decode the JSON answer. ``body`` is JSON-encoded as UTF-8; ``raw_body`` is sent as is."""
    data = raw_body if raw_body is not None else (None if body is None else json.dumps(body).encode("utf-8"))
    all_headers = {"Accept": "application/json"}
    if data is not None and raw_body is None:
        all_headers["Content-Type"] = "application/json; charset=utf-8"
    all_headers.update(headers or {})
    req = urllib.request.Request(url, data=data, method=method, headers=all_headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            payload = resp.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise HttpError(method, url, exc.code, detail) from None
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        raise HttpError(method, url, None, str(getattr(exc, "reason", exc))) from None
    if not payload:
        return None
    try:
        return json.loads(payload.decode("utf-8"))
    except json.JSONDecodeError:
        raise HttpError(method, url, 200, "answer is not JSON: " + payload[:300].decode("utf-8", "replace")) from None
