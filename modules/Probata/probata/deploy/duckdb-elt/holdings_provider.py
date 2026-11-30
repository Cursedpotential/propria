"""Call the private provider broker with catalog-resolved identities."""

import base64
import hashlib
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from holdings_http import SearchError


MAX_BROWSE_REPLY = 2 * 1024 * 1024
MAX_RESOLVE_REPLY = 64 * 1024
NATIVE_ID = re.compile(r"[A-Za-z0-9_.-]{1,1024}")
RESOLVE_ERROR_CODES = {
    403: {"forbidden"}, 404: {"not_found"},
    409: {"stale_version", "ambiguous_identity"},
    416: {"invalid_range"}, 422: {"invalid_path", "invalid_request"},
    501: {"unsupported_capability"}, 503: {"unavailable"},
}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _post(operation, payload):
    origin = os.environ.get("HOLDINGS_PROVIDER_BROKER_URL", "").rstrip("/")
    token_file = os.environ.get("HOLDINGS_PROVIDER_BROKER_TOKEN_FILE", "")
    if not origin or not token_file:
        raise SearchError("unavailable")
    token = Path(token_file).read_text(encoding="utf-8").strip()
    if len(token) < 32:
        raise SearchError("unavailable")
    request = Request(f"{origin}/{operation}", data=json.dumps(payload).encode(),
                      headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        return build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=60)
    except HTTPError as error:
        code = {403: "forbidden", 404: "not_found", 409: "stale_version", 416: "invalid_range",
                501: "unsupported_capability"}.get(error.code)
        try:
            if operation == "resolve-current":
                code = None
                raw = error.read(1025)
                payload = json.loads(raw) if len(raw) <= 1024 else None
                typed_code = payload.get("code") if isinstance(payload, dict) else None
                if isinstance(typed_code, str) and typed_code in RESOLVE_ERROR_CODES.get(error.code, ()):
                    code = typed_code
        except (OSError, ValueError):
            pass
        finally:
            error.close()
        raise SearchError(code or "unavailable") from None
    except (URLError, TimeoutError):
        raise SearchError("unavailable") from None


def browse(roots, *, provider, account, root, directory):
    if (provider, account, root) not in roots:
        raise SearchError("not_found")
    request = {"provider": provider, "account": account, "root": root, "directory": directory}
    with _post("browse", request) as response:
        raw = response.read(MAX_BROWSE_REPLY + 1)
    if len(raw) > MAX_BROWSE_REPLY:
        raise SearchError("unavailable")
    return json.loads(raw)


def resolve_current(row, *, roots):
    """Verify one authorized catalog identity through the existing private broker."""
    if tuple(row[key] for key in ("provider", "account", "root")) not in roots:
        raise SearchError("not_found")
    if row["provider"] not in ("b2", "gdrive"):
        raise SearchError("unsupported_capability")
    occurrence = {key: row[key] for key in ("provider", "account", "root", "native_id", "locator")}
    occurrence["version"] = row["native_version"]
    if any(not isinstance(occurrence[key], str) or not occurrence[key]
           for key in ("native_id", "version", "locator")):
        raise SearchError("incomplete_index")
    if any(not NATIVE_ID.fullmatch(occurrence[key]) for key in ("native_id", "version")):
        raise SearchError("ambiguous_identity")
    try:
        with _post("resolve-current", {"occurrence": occurrence}) as response:
            if response.status != 200:
                raise SearchError("unavailable")
            raw = response.read(MAX_RESOLVE_REPLY + 1)
        if len(raw) > MAX_RESOLVE_REPLY:
            raise SearchError("unavailable")
        current = json.loads(raw)
    except (OSError, ValueError):
        raise SearchError("unavailable") from None
    fields = ("native_id", "version", "locator")
    if (not isinstance(current, dict) or current.get("state") not in ("current", "changed")
            or any(not isinstance(current.get(key), str) or not current[key] for key in fields)
            or any(not NATIVE_ID.fullmatch(current[key]) for key in ("native_id", "version"))
            or any(char in current["locator"] for char in "\\\0")):
        raise SearchError("unavailable")
    matches = all(current[key] == occurrence[key] for key in fields)
    if (current["state"] == "current") != matches:
        raise SearchError("unavailable")
    if row["provider"] == "b2":
        if current["native_id"] != current["version"] or current["locator"] != occurrence["locator"]:
            raise SearchError("unavailable")
    elif current["native_id"] != occurrence["native_id"]:
        raise SearchError("unavailable")
    result = {key: current[key] for key in ("state", *fields)}
    for key, values in (
        ("kind", ("file", "directory", "google_document")),
        ("version_source", ("b2_file_id", "drive_head_revision", "drive_file_version")),
    ):
        if key in current:
            if not isinstance(current[key], str) or current[key] not in values:
                raise SearchError("unavailable")
            result[key] = current[key]
    if "can_download" in current:
        if type(current["can_download"]) is not bool:
            raise SearchError("unavailable")
        result["can_download"] = current["can_download"]
    return result


def read(catalog, roots, *, occurrence_id, observation_id, offset, length):
    row = catalog.metadata(occurrence_id, roots=roots, observation_id=observation_id)
    if not row["native_id"] or not row["native_version"] or type(row["size"]) is not int:
        raise SearchError("incomplete_index")
    if offset >= row["size"]:
        raise SearchError("invalid_range")
    length = min(length, row["size"] - offset)
    occurrence = {key: row[key] for key in ("occurrence_id", "observation_id", "provider", "account", "root",
                                           "native_id", "locator")}
    occurrence["version"] = row["native_version"]
    expected_range = f"bytes {offset}-{offset + length - 1}/{row['size']}"
    with _post("read", {"occurrence": occurrence, "offset": offset, "length": length}) as response:
        if (response.status != 206 or response.headers.get("Content-Range") != expected_range
                or response.headers.get("X-Holdings-Source-Version") != occurrence["version"]):
            raise SearchError("stale_version")
        raw = response.read(length + 1)
    if len(raw) != length:
        raise SearchError("unavailable")
    return {"occurrence_ref": occurrence, "content_range": expected_range, "content_length": length,
            "encoding": "base64", "data": base64.b64encode(raw).decode("ascii"),
            "range_sha256": hashlib.sha256(raw).hexdigest()}
