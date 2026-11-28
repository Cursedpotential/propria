"""Call the private provider broker with catalog-resolved identities."""

import base64
import hashlib
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from holdings_http import SearchError


MAX_BROWSE_REPLY = 2 * 1024 * 1024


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
        return build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=12)
    except HTTPError as error:
        code = {403: "forbidden", 404: "not_found", 409: "stale_version", 416: "invalid_range",
                501: "unsupported_capability"}.get(error.code)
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
