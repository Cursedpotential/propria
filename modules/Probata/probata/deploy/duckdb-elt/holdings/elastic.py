"""Authenticated REST access to the shared Elasticsearch Holdings projection."""

from __future__ import annotations

import json
import os
import re
import ssl
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, HTTPSHandler, build_opener

from .catalog import HoldingsError

_NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,199}")
MAX_BULK_BYTES = 8 * 1024 * 1024
_MAX_RESPONSE_BYTES = 16 * 1024 * 1024

MAPPINGS = {
    "dynamic": "strict",
    "properties": {
        **{field: {"type": "keyword"} for field in (
            "occurrence_id", "observation_id", "projection", "exact_filename", "extension",
            "native_id", "auth_root", "quality",
        )},
        "filename": {"type": "text"},
        "body": {"type": "text", "index_options": "offsets"},
        "coordinates": {"type": "object", "enabled": False},
    },
}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _index_name(value):
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        raise HoldingsError("incomplete_index", "Invalid Holdings Elasticsearch index or alias")
    return value


class Elasticsearch:
    def __init__(self, url, alias, api_key, context):
        self.url = url
        self.alias = _index_name(alias)
        self._api_key = api_key
        self._opener = build_opener(ProxyHandler({}), _NoRedirect(), HTTPSHandler(context=context))

    @classmethod
    def from_env(cls, *, writer=False):
        try:
            url = os.environ["HOLDINGS_ELASTICSEARCH_URL"].rstrip("/")
            address = urlsplit(url)
            if (address.scheme != "https" or not address.hostname or address.username is not None
                    or address.password is not None or address.path or address.query or address.fragment):
                raise ValueError("an HTTPS origin is required")
            key_setting = ("HOLDINGS_ELASTICSEARCH_WRITER_API_KEY_FILE" if writer
                           else "HOLDINGS_ELASTICSEARCH_API_KEY_FILE")
            api_key = Path(os.environ[key_setting]).read_text(encoding="ascii").strip()
            if not re.fullmatch(r"[A-Za-z0-9+/=_-]{1,4096}", api_key):
                raise ValueError("invalid API key")
            context = ssl.create_default_context(cafile=os.environ.get("HOLDINGS_ELASTICSEARCH_CA_FILE") or None)
            alias = os.environ["HOLDINGS_ELASTICSEARCH_INDEX"]
        except (KeyError, OSError, ValueError):
            raise HoldingsError("incomplete_index", "Holdings Elasticsearch configuration is unavailable") from None
        return cls(url, alias, api_key, context)

    def request(self, method, path, body=None, *, ndjson=False, missing_ok=False, invalid_query=False):
        data = body if ndjson or body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
        if data is not None and len(data) > MAX_BULK_BYTES:
            raise HoldingsError("incomplete_index", "Holdings Elasticsearch request exceeds its size limit")
        request = Request(self.url + path, data=data, method=method, headers={
            "Authorization": "ApiKey " + self._api_key,
            "Content-Type": "application/x-ndjson" if ndjson else "application/json",
        })
        try:
            with self._opener.open(request, timeout=15) as response:
                payload = response.read(_MAX_RESPONSE_BYTES + 1)
            if len(payload) > _MAX_RESPONSE_BYTES:
                raise ValueError("oversized response")
            result = json.loads(payload)
            if not isinstance(result, dict):
                raise ValueError("unexpected response")
            return result
        except HTTPError as error:
            error.close()
            if error.code == 404 and missing_ok:
                return None
            if error.code == 400 and invalid_query:
                raise HoldingsError("invalid_query", "Malformed Holdings search expression") from None
            raise HoldingsError("incomplete_index", f"Holdings Elasticsearch request failed (HTTP {error.code})") from None
        except (URLError, OSError, ValueError):
            raise HoldingsError("incomplete_index", "Holdings Elasticsearch response is unavailable") from None

    def resolve_alias(self):
        aliases = self.request("GET", f"/_alias/{self.alias}", missing_ok=True)
        if not aliases or len(aliases) != 1:
            raise HoldingsError("incomplete_index", "Holdings search has no single published generation")
        target, definition = next(iter(aliases.items()))
        if target == self.alias or self.alias not in definition.get("aliases", {}):
            raise HoldingsError("incomplete_index", "Holdings search requires a published alias")
        return _index_name(target)

    def ensure_index(self, target):
        target = _index_name(target)
        if not target.startswith(self.alias + "-"):
            raise HoldingsError("incomplete_index", "Holdings writer requires an unpublished generation")
        current = self.request("GET", f"/{target}", missing_ok=True)
        if current is None:
            created = self.request("PUT", f"/{target}", {"mappings": MAPPINGS})
            if created.get("acknowledged") is not True:
                raise HoldingsError("incomplete_index", "Holdings generation creation was not acknowledged")
            return
        if set(current) != {target} or current[target].get("aliases") != {}:
            raise HoldingsError("incomplete_index", "Holdings writer requires an unpublished generation")
        mapping = current[target].get("mappings", {})
        if mapping.get("dynamic") != "strict" or mapping.get("properties") != MAPPINGS["properties"]:
            raise HoldingsError("incomplete_index", "Holdings generation mapping does not match the writer")

    def previous(self, target, ids):
        result = self.request("POST", f"/{_index_name(target)}/_mget", {
            "docs": [{"_id": key, "_source": ["projection", "observation_id"]} for key in ids],
        })
        documents = result.get("docs", [])
        if ([item.get("_id") for item in documents] != ids
                or any("error" in item or type(item.get("found")) is not bool for item in documents)):
            raise HoldingsError("incomplete_index", "Holdings generation did not resolve the projection batch")
        return {item["_id"]: item["_source"] for item in documents if item["found"]}

    def bulk(self, target, operations):
        payload = b"".join(data for _, _, data in operations)
        result = self.request("POST", f"/{_index_name(target)}/_bulk?refresh=wait_for", payload, ndjson=True)
        items = result.get("items", [])
        if len(items) != len(operations):
            raise HoldingsError("incomplete_index", "Holdings bulk response did not account for each item")
        failed = 0
        for (action, key, _), item in zip(operations, items):
            receipt = item.get(action, {})
            expected = (200, 404) if action == "delete" else (200, 201)
            if (receipt.get("_id") != key or receipt.get("_index") != target
                    or receipt.get("status") not in expected or "error" in receipt):
                failed += 1
        if failed or result.get("errors") is not False:
            raise HoldingsError("incomplete_index", f"Holdings bulk was not fully acknowledged ({failed} rejected items)")
