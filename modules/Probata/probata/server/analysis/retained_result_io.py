"""Open portable derived results without imposing canonical case or evidence pins.

Inputs: explicit storage root, exact operation and source bindings. Outputs:
immutable bounded bundles or verified bytes. Effects: retained file I/O only.
Authorization and collection membership belong to the caller, never this module.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname
from uuid import uuid4

from server.analysis.ai_content import ContentInvalid

# Preserve the existing portable bridge envelope and canonical fingerprint bytes.
# This legacy format tag identifies serialization only: portable pins are the
# request/extractor pair and full request source, never ai_content.pins admission.
VERSION = "ai-content-native-v3"
MAX_BUNDLE_BYTES = 32 * 1024 * 1024


class ResultInvalid(ContentInvalid):
    """Reject an invalid result binding; inputs diagnostic, output exception, no effects."""


def _json(value) -> bytes:
    """Encode canonical JSON; inputs value, output UTF-8 bytes, no side effects."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _key(value) -> str:
    """Fingerprint derived JSON; inputs value, output SHA-256, no source admission effects."""
    return hashlib.sha256(_json(value)).hexdigest()


def parse(raw: bytes):
    """Decode unambiguous finite JSON; inputs bytes, output value, no effects or duplicate-key loss."""

    def pairs(values):
        """Reject duplicate object keys; inputs pairs, output object, no effects."""
        result = {}
        for key, value in values:
            if key in result:
                raise ResultInvalid("duplicate result JSON key")
            result[key] = value
        return result

    def constant(value):
        """Reject nonfinite JSON; input literal, output exception, no effects."""
        raise ResultInvalid("nonfinite result JSON value")

    try:
        return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise ResultInvalid("result JSON is invalid or excessively nested") from None


def _checked(path: Path, *, create=False) -> Path:
    """Reject links in every ancestor; inputs absolute path, output path, optional mkdir effects.

    Use only in a private worker-owned tree. This does not grant safety against
    another process maliciously replacing ancestors during the operation.
    """
    if not path.is_absolute() or path != Path(os.path.abspath(path)):
        raise ResultInvalid("result path must be absolute and normalized")
    for item in (*reversed(path.parents), path):
        try:
            info = item.lstat()
        except FileNotFoundError:
            if create:
                try:
                    item.mkdir(mode=0o700)
                except FileExistsError:
                    pass
                info = item.lstat()
            else:
                raise ResultInvalid("result path is unavailable") from None
        if stat.S_ISLNK(info.st_mode) or getattr(item, "is_junction", lambda: False)():
            raise ResultInvalid("result path contains a link or junction")
        if item != path and not stat.S_ISDIR(info.st_mode):
            raise ResultInvalid("result ancestor is not a directory")
    return path


def _root() -> Path:
    """Read explicit AI_CONTENT_ROOT; output checked absolute root, no fallback or writes."""
    value = os.environ.get("AI_CONTENT_ROOT", "")
    if not value or not Path(value).is_absolute():
        raise ResultInvalid("AI_CONTENT_ROOT must explicitly name portable result storage")
    path = Path(value)
    # Existing ancestors must be safe even before the first result is written.
    parent = path
    while not parent.exists() and not parent.is_symlink():
        parent = parent.parent
    _checked(parent)
    if path != Path(os.path.abspath(path)):
        raise ResultInvalid("result root must be normalized")
    return path


def _confined(path: Path, root: Path) -> None:
    """Check strict root membership; inputs paths, output none/error, no effects."""
    if path == root or not path.is_relative_to(root):
        raise ResultInvalid("result reference escaped configured root")


def read_exact(ref: str, *, root: Path, sha256: str, byte_length: int, maximum=MAX_BUNDLE_BYTES) -> bytes:
    """Open exact authorized derived bytes; inputs root/ref/digest/length, output bytes, bounded read.

    Caller supplies registered membership and version authorization separately.
    Pick instead of accepting a browser-provided path or latest-object lookup.
    """
    if (
        not isinstance(ref, str)
        or len(ref) > 4096
        or type(byte_length) is not int
        or not 0 < byte_length <= maximum <= MAX_BUNDLE_BYTES
        or not isinstance(sha256, str)
        or len(sha256) != 64
        or any(c not in "0123456789abcdef" for c in sha256)
    ):
        raise ResultInvalid("invalid exact result pin or byte bound")
    uri = urlsplit(ref)
    path = Path(url2pathname(uri.path))
    if uri.scheme != "file" or uri.netloc or uri.query or uri.fragment or path.as_uri() != ref:
        raise ResultInvalid("result reference must be a canonical local file URI")
    root = _checked(Path(root))
    _confined(path, root)
    _checked(path)
    with path.open("rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size != byte_length:
            raise ResultInvalid("result file length or type differs")
        raw = stream.read(byte_length + 1)
    if len(raw) != byte_length or hashlib.sha256(raw).hexdigest() != sha256:
        raise ResultInvalid("result bytes differ from the exact pin")
    return raw


def _pin(pin: dict) -> dict:
    """Validate the portable operation pair; inputs pin, output exact pair, no fabricated case IDs."""
    if not isinstance(pin, dict) or set(pin) != {"request_id", "extractor"}:
        raise ResultInvalid("portable result requires exact operation/extractor pins")
    if any(not isinstance(v, str) or not v or len(v) > 300 or any(ord(c) <= 32 for c in v) for v in pin.values()):
        raise ResultInvalid("portable operation identity is invalid")
    return dict(pin)


def _binding(bundle: dict, pin: dict, stage: str) -> None:
    """Check envelope and complete request binding; inputs bundle/pin/stage, no effects."""
    request = bundle.get("request")
    if (
        bundle.get("version") != VERSION
        or bundle.get("stage") != stage
        or bundle.get("pins") != pin
        or not isinstance(request, dict)
        or any(request.get(k) != v for k, v in pin.items())
        or request.get("operating_mode") != "LIVE"
        or not isinstance(request.get("source"), dict)
        or not request["source"]
        or not isinstance(request.get("unit_ids"), list)
        or not request["unit_ids"]
    ):
        raise ResultInvalid("portable result source/operation envelope differs")
    if bundle.get("bundle_fingerprint") != _key({k: v for k, v in bundle.items() if k != "bundle_fingerprint"}):
        raise ResultInvalid("portable result fingerprint differs")
    if bundle.get("profile") == "retained-native-semantica/v1":
        from server.analysis.native_semantica import validate_bundle

        validate_bundle(bundle)


def _read(ref: str, pin: dict, stage: str) -> dict:
    """Reopen a portable operation result; inputs exact operation, output validated bundle, bounded read."""
    pin = _pin(pin)
    if stage != "retained_extraction":
        raise ResultInvalid("unsupported portable result stage")
    root = _root()
    uri = urlsplit(ref)
    path = Path(url2pathname(uri.path))
    expected = root / stage / (_key(pin) + ".json")
    if ref != expected.as_uri():
        raise ResultInvalid("portable operation result path differs")
    _checked(path)
    size = path.stat().st_size
    if not 0 < size <= MAX_BUNDLE_BYTES:
        raise ResultInvalid("portable result exceeds bounded representation")
    with path.open("rb") as stream:
        raw = stream.read(MAX_BUNDLE_BYTES + 1)
    if len(raw) != size:
        raise ResultInvalid("portable result length changed")
    bundle = parse(raw)
    if not isinstance(bundle, dict):
        raise ResultInvalid("portable result is not an object")
    _binding(bundle, pin, stage)
    if raw != _json(bundle):
        raise ResultInvalid("portable result serialization differs from its exact receipt bytes")
    return bundle


def _save(path: Path, pin: dict, stage: str, data: dict) -> str:
    """Publish immutable portable output; inputs operation/source bundle, output URI, retained writes only.

    Synced pending files remain owner-cleanable. Exact replay verifies existing
    bytes; concurrent different source or selection bindings cannot overwrite.
    """
    pin = _pin(pin)
    root = _root()
    expected = root / stage / (_key(pin) + ".json")
    if path != expected or stage != "retained_extraction":
        raise ResultInvalid("portable output path or stage differs")
    if any(
        key in data and data[key] != value for key, value in {"version": VERSION, "pins": pin, "stage": stage}.items()
    ):
        raise ResultInvalid("portable payload attempts to replace envelope identity")
    bundle = {**data, "version": VERSION, "pins": pin, "stage": stage}
    bundle.pop("bundle_fingerprint", None)
    bundle["bundle_fingerprint"] = _key(bundle)
    _binding(bundle, pin, stage)
    raw = _json(bundle)
    if len(raw) > MAX_BUNDLE_BYTES:
        raise ResultInvalid("portable result exceeds bounded representation")
    _checked(path.parent, create=True)
    if path.exists() or path.is_symlink():
        if _json(_read(path.as_uri(), pin, stage)) != raw:
            raise ResultInvalid("immutable portable result differs")
        return path.as_uri()
    pending = path.with_name(path.name + "." + uuid4().hex + ".pending")
    with pending.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.link(pending, path)
    except FileExistsError:
        if _json(_read(path.as_uri(), pin, stage)) != raw:
            raise ResultInvalid("concurrent immutable portable result differs") from None
    if os.name != "nt":
        directory = path.parent
        while True:
            descriptor = os.open(directory, os.O_RDONLY)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
            if directory == root.parent:
                break
            directory = directory.parent
    return path.as_uri()
