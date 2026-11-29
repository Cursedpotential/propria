"""Private read-only provider boundary for the existing Holdings catalog API."""

import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re

from direct_providers import B2Root, DriveRoot
from provider_credentials import credential, dav_login_key

from holdings_access import (
    AccessError,
    Occurrence,
    Root,
    open_occurrence,
)


ERROR_STATUS = {
    "auth_required": 401,
    "forbidden": 403,
    "not_found": 404,
    "stale_version": 409,
    "ambiguous_identity": 409,
    "invalid_path": 422,
    "invalid_range": 416,
}
NATIVE_ID = re.compile(r"[A-Za-z0-9_.-]{1,1024}")


def _segments(parts):
    if (
        not isinstance(parts, list) or len(parts) > 32
        or any(not isinstance(p, str) or not p or len(p) > 1024
               or p in (".", "..") or any(c in p for c in "/\\\0") for p in parts)
    ):
        raise AccessError("invalid_path")
    return tuple(parts)


def _root(payload):
    values = [payload.get(k) for k in ("provider", "account", "root")]
    if any(not isinstance(v, str) or not v or len(v) > 1024 for v in values):
        raise AccessError("not_found")
    return Root(*values)


def _relative_locator(prefix, locator):
    if not isinstance(prefix, str) or not isinstance(locator, str):
        raise AccessError("not_found")
    root = prefix.rstrip("/")
    scoped_prefix = root + "/" if root else ""
    if not locator.startswith(scoped_prefix):
        raise AccessError("not_found")
    return _segments(locator.removeprefix(scoped_prefix).split("/"))


class ProviderBroker:
    def __init__(self, config, secrets_dir):
        self.bindings = {_root(item): item for item in config["roots"]}
        if (
            not self.bindings or len(self.bindings) != len(config["roots"])
            or any(root.provider not in {"b2", "gdrive"} for root in self.bindings)
            or len({dav_login_key(item) for item in self.bindings.values()}) != len(self.bindings)
        ):
            raise ValueError("Invalid root bindings")
        self.secrets_dir = secrets_dir
        self.drive_roots = {
            root: DriveRoot(credential(secrets_dir, item), item["folder_id"])
            for root, item in self.bindings.items() if root.provider == "gdrive"
        }

    def _provider(self, root):
        if root.provider == "gdrive":
            return self.drive_roots[root]
        binding = self.bindings[root]
        return B2Root(credential(self.secrets_dir, binding), binding.get("bucket", root.account),
                      binding["locator_prefix"])

    def listing(self, payload):
        root = _root(payload)
        if root not in self.bindings:
            raise AccessError("not_found")
        directory = _segments(payload.get("directory", []))
        return {"entries": self._provider(root).list(directory)}

    def resolve_current(self, payload):
        ref = payload.get("occurrence")
        if not isinstance(ref, dict):
            raise ValueError("Invalid occurrence reference")
        root = _root(ref)
        binding = self.bindings.get(root)
        if binding is None:
            raise AccessError("not_found")
        native_id, version, locator = (ref.get(key) for key in ("native_id", "version", "locator"))
        if any(not isinstance(value, str) or not NATIVE_ID.fullmatch(value) for value in (native_id, version)):
            raise AccessError("ambiguous_identity")
        prefix = binding["locator_prefix"]
        _relative_locator(prefix, locator)
        provider = self._provider(root)
        if root.provider == "b2":
            if native_id != version:
                raise AccessError("stale_version")
            current = provider.current(locator)
        else:
            current = provider.current(native_id)
            root_prefix = prefix.rstrip("/")
            current["locator"] = "/".join(part for part in (
                root_prefix, "/".join(_segments(current.pop("relative_path"))),
            ) if part)
        current["state"] = "current" if (current["native_id"], current["version"], current["locator"]) == (
            native_id, version, locator,
        ) else "changed"
        return current

    def lookup_current(self, payload):
        root = _root(payload)
        binding = self.bindings.get(root)
        if binding is None:
            raise AccessError("not_found")
        locator = payload.get("locator")
        path = _relative_locator(binding["locator_prefix"], locator)
        provider = self._provider(root)
        if root.provider == "b2":
            return provider.current(locator)
        current = provider.lookup_path(path)
        current.pop("relative_path")
        current["locator"] = locator
        return current

    def read(self, payload):
        ref = payload.get("occurrence")
        if not isinstance(ref, dict):
            raise ValueError("Invalid occurrence reference")
        root = _root(ref)
        binding = self.bindings.get(root)
        if binding is None:
            raise AccessError("not_found")
        offset, length = payload.get("offset"), payload.get("length")
        if type(offset) is not int or type(length) is not int or not 0 <= offset < 2**64 or not 1 <= length <= 65536:
            raise AccessError("invalid_range")
        native_id, version, locator = (ref.get(k) for k in ("native_id", "version", "locator"))
        if any(not isinstance(v, str) or not NATIVE_ID.fullmatch(v) for v in (native_id, version)):
            raise AccessError("ambiguous_identity")
        key_prefix = binding["locator_prefix"]
        relative_path = _relative_locator(key_prefix, locator)
        provider = self._provider(root)
        provider_locator = relative_path if root.provider == "gdrive" else locator
        row = Occurrence(ref["occurrence_id"], root, native_id, version)
        def open_native(occurrence, byte_range):
            media = provider.open(occurrence, provider_locator, byte_range)
            # Providers may reply 200 when the range covers the whole object.
            # Use its verified whole response only if it fits the requested span.
            size = media.content_length
            if media.status == 200 and offset == 0 and size is not None and 0 < size <= length:
                return type(media)(media.body, 206, f"bytes 0-{size - 1}/{size}", size)
            return media
        media = open_occurrence(
            "holdings-api", frozenset({root}), row, version, open_native, (offset, offset + length - 1),
        )
        with media.body:
            body = media.body.read(length + 1)
        if not body or len(body) != media.content_length or len(body) > length:
            raise AccessError("unavailable")
        return media.occurrence.version, media.content_range, body


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, content_type, headers=()):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status, payload):
        self._send(status, json.dumps(payload).encode(), "application/json")

    def do_POST(self):
        self.connection.settimeout(15)
        provided = self.headers.get("Authorization", "")
        if not hmac.compare_digest(provided.encode(), self.server.authorization):
            self._json(401, {"code": "auth_required"})
            return
        if self.path not in ("/browse", "/read", "/resolve-current", "/lookup-current"):
            self._json(404, {"code": "not_found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 64 * 1024:
                raise ValueError("Invalid request length")
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError("Invalid request body")
            if self.path == "/browse":
                self._json(200, self.server.broker.listing(payload))
                return
            if self.path == "/resolve-current":
                self._json(200, self.server.broker.resolve_current(payload))
                return
            if self.path == "/lookup-current":
                self._json(200, self.server.broker.lookup_current(payload))
                return
            version, content_range, body = self.server.broker.read(payload)
            verification = (
                "gdrive_file_revision"
                if payload["occurrence"]["provider"] == "gdrive"
                else "b2_file_id"
            )
            self._send(206, body, "application/octet-stream", (
                ("Content-Range", content_range), ("X-Holdings-Source-Version", version),
                ("X-Holdings-Source-Verification", verification),
            ))
        except AccessError as error:
            self._json(ERROR_STATUS.get(error.code, 503), {"code": error.code})
        except (KeyError, TypeError, ValueError):
            self._json(422, {"code": "invalid_request"})
        except OSError:
            self._json(503, {"code": "unavailable"})

    def log_message(self, format, *args):
        return  # Provider identities and auth material belong outside access logs.


def main():
    directory = Path(os.environ["HOLDINGS_PROVIDER_SECRET_DIR"])
    config = json.loads(Path(os.environ["HOLDINGS_PROVIDER_CONFIG"]).read_text(encoding="utf-8"))
    token = Path(os.environ["HOLDINGS_PROVIDER_BROKER_TOKEN_FILE"]).read_text(encoding="utf-8").strip()
    if len(token) < 32:
        raise ValueError("Invalid broker token")
    bind = os.environ.get("HOLDINGS_PROVIDER_BIND", "127.0.0.1")
    port = int(os.environ.get("HOLDINGS_PROVIDER_PORT", "8314"))
    with ThreadingHTTPServer((bind, port), Handler) as server:
        server.broker = ProviderBroker(config, directory)
        server.authorization = f"Bearer {token}".encode()
        server.serve_forever()


if __name__ == "__main__":
    main()
