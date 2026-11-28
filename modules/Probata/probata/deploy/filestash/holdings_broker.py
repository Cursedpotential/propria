"""Private read-only provider boundary for the existing Holdings catalog API."""

import base64
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
from urllib.parse import quote

from holdings_access import (
    AccessError,
    Occurrence,
    Root,
    _open,
    browse,
    connect,
    open_b2_version,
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
SHA256 = re.compile(r"[a-f0-9]{64}")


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


class ProviderBroker:
    def __init__(self, config, secrets_dir):
        self.filestash = config["filestash_origin"]
        self.dav = config["dav_url"]
        self.bindings = {_root(item): item for item in config["roots"]}
        if not self.bindings or len(self.bindings) != len(config["roots"]):
            raise ValueError("Invalid root bindings")
        self.secrets_dir = secrets_dir

    def _secret(self, filename):
        return json.loads((self.secrets_dir / filename).read_text(encoding="utf-8"))

    def listing(self, payload):
        root = _root(payload)
        if root not in self.bindings:
            raise AccessError("not_found")
        directory = _segments(payload.get("directory", []))
        secret = self._secret(f"{root.provider}-dav.json")
        session = connect(
            "holdings-api", frozenset({root}), root, self.filestash, "/",
            username=secret["username"], password=secret["password"], dav_url=self.dav,
        )
        # Only return the fields needed by the catalog caller's browse view.
        return {"entries": [
            {k: entry[k] for k in ("name", "type", "size", "time") if k in entry}
            for entry in browse("holdings-api", frozenset({root}), root, session, directory)
        ]}

    def _read_attested_drive(self, root, ref, relative_path, offset, length):
        """Serve only bytes that match an independently observed native revision."""
        try:
            attestation = self._secret("gdrive-revisions.json")
        except FileNotFoundError:
            raise AccessError("unsupported_capability") from None
        if _root(attestation) != root:
            raise AccessError("forbidden")
        records = [
            item for item in attestation["records"]
            if item["native_id"] == ref["native_id"]
            and item["locator"] == ref["locator"]
        ]
        if len(records) != 1:
            raise AccessError("not_found" if not records else "ambiguous_identity")
        record = records[0]
        if record["revision"] != ref["version"]:
            raise AccessError("stale_version")
        size, digest = record["size"], record["sha256"]
        if type(size) is not int or size <= 0 or not SHA256.fullmatch(digest):
            raise AccessError("unavailable")
        if offset >= size:
            raise AccessError("invalid_range")
        end = min(size, offset + length)

        creds = self._secret("gdrive-dav.json")
        auth = base64.b64encode(f"{creds['username']}:{creds['password']}".encode()).decode()
        path = "/".join(quote(part, safe="") for part in relative_path)
        actual = hashlib.sha256()
        selected = bytearray()
        position = 0
        with _open(
            f"{self.dav.rstrip('/')}/{path}",
            {"Authorization": f"Basic {auth}", "Accept-Encoding": "identity"},
        ) as media:
            if (
                media.status != 200
                or (media.headers.get("Content-Length") or str(size)) != str(size)
            ):
                raise AccessError("stale_version")
            while chunk := media.read(min(256 * 1024, size - position + 1)):
                next_position = position + len(chunk)
                if next_position > size:
                    raise AccessError("stale_version")
                actual.update(chunk)
                if position < end and offset < next_position:
                    selected.extend(chunk[max(0, offset - position):end - position])
                position = next_position
        if position != size or not hmac.compare_digest(actual.hexdigest(), digest):
            raise AccessError("stale_version")
        return record["revision"], f"bytes {offset}-{end - 1}/{size}", bytes(selected)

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
        if not isinstance(locator, str) or not key_prefix or not locator.startswith(key_prefix):
            raise AccessError("not_found")
        relative_path = _segments(locator.removeprefix(key_prefix).split("/"))
        if root.provider == "gdrive":
            return self._read_attested_drive(root, ref, relative_path, offset, length)
        if root.provider != "b2":
            raise AccessError("unsupported_capability")
        if native_id != version:
            raise AccessError("stale_version")
        key = self._secret("b2-native.json")
        if key["bucket"] != root.account or key["name_prefix"] != key_prefix:
            raise AccessError("forbidden")
        credentials = base64.b64encode(
            f"{key['application_key_id']}:{key['application_key']}".encode()
        ).decode()
        with _open(
            "https://api.backblazeb2.com/b2api/v4/b2_authorize_account",
            {"Authorization": f"Basic {credentials}"},
        ) as response:
            grant = json.load(response)
        api = grant["apiInfo"]["storageApi"]
        allowed = api["allowed"]
        if (
            set(allowed["capabilities"]) != {"listFiles", "readFiles"}
            or allowed["namePrefix"] != key_prefix
            or [(bucket["id"], bucket["name"]) for bucket in allowed["buckets"]]
            != [(key["bucket_id"], root.account)]
        ):
            raise AccessError("forbidden")
        row = Occurrence(ref["occurrence_id"], root, native_id, version)
        def open_native(occurrence, byte_range):
            media = open_b2_version(
                api["downloadUrl"], grant["authorizationToken"], occurrence.version, locator, byte_range,
            )
            # B2 may reply 200 when the requested range covers the whole object.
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
        if self.path not in ("/browse", "/read"):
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
            version, content_range, body = self.server.broker.read(payload)
            verification = (
                "drive_revision_sha256"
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
