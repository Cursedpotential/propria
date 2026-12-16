"""Shared source roots and credential registry for Platform readers."""

import json
import os
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

STORES_ENV = "OBJECT_STORES_JSON"
ROOTS_ENV = "SOURCE_ROOTS_JSON"
_SCHEME = re.compile(r"^[a-z][a-z0-9]{0,15}$")
ACTIVE_STORAGE_SCHEMES = ("gdrive", "linode")


def is_backblaze_endpoint(endpoint: str) -> bool:
    host = (urlsplit(endpoint).hostname or "").rstrip(".").lower()
    return "backblazeb2" in host.split(".")


_RESERVED_SCHEMES = {"upload", "file", "http", "https", "s3"}


@dataclass(frozen=True)
class SourceRoot:
    """One configured browser root: ``<scheme>://<bucket>/<key_prefix>``.

    Browser keys are relative to ``key_prefix``; the repo layer prepends it on
    every request and strips it from every response, so the browser can never
    leave the root. ``scheme`` names a configured object store.
    """

    root_id: str
    label: str
    bucket: str
    root_ref: str
    temporary: bool = True
    scheme: str = ""
    key_prefix: str = ""

    def source_ref(self, key: str) -> str:
        """The locator Proffer receives for a browser-relative key."""
        return f"{self.scheme}://{self.bucket}/{self.key_prefix}{key}"


def parse_source_roots(raw: str) -> dict[str, SourceRoot]:
    """Parse only explicitly registered roots."""
    entries = json.loads(raw) if raw.strip() else []
    if not isinstance(entries, list) or not entries:
        raise ValueError(f"{ROOTS_ENV} must be a non-empty JSON array")
    roots: dict[str, SourceRoot] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("every source root must be an object")
        root_id, label, url = (str(entry.get(name, "")).strip() for name in ("id", "label", "url"))
        scheme, separator, rest = url.partition("://")
        bucket, _, prefix = rest.partition("/")
        if not root_id or not label or not separator or not bucket or root_id in roots:
            raise ValueError("every source root needs a unique id, a label and a <scheme>://<bucket>/<prefix/> url")
        if not _SCHEME.fullmatch(scheme) or "@" in bucket or "?" in url or "#" in url:
            raise ValueError(f"source root {root_id} has an invalid url")
        segments = prefix.split("/")
        if prefix and (not prefix.endswith("/") or ".." in segments or "." in segments):
            raise ValueError(f"source root {root_id} prefix must end in / and hold no dot segments")
        roots[root_id] = SourceRoot(
            root_id=root_id,
            label=label,
            bucket=bucket,
            root_ref=f"{scheme}://{bucket}/{prefix}",
            scheme=scheme,
            temporary=bool(entry.get("temporary", False)),
            key_prefix=prefix,
        )
    return roots


def parse_object_stores(raw: str, *, legacy_r2_path: str = "") -> dict[str, str]:
    """Parse explicit credential paths and refuse the retired R2 fallback.

    Inputs: raw OBJECT_STORES_JSON and an optional legacy R2 path from older callers.
    Outputs: configured schemes mapped to absolute credential paths.
    Side effects: none; legacy fallback use or malformed config raises ValueError.
    When to choose it: use for credential config; choose ``parse_source_roots`` for locator roots.
    """
    if not raw.strip():
        if legacy_r2_path:
            raise ValueError("legacy R2 credential fallback is retired; configure an active object store explicitly")
        return {}
    stores = json.loads(raw)
    if not isinstance(stores, dict) or not stores:
        raise ValueError(f"{STORES_ENV} must be a non-empty JSON object")
    for scheme, path in stores.items():
        if not _SCHEME.fullmatch(str(scheme)) or scheme in _RESERVED_SCHEMES:
            raise ValueError(f"{STORES_ENV} scheme {scheme!r} must be lower-case letters and digits and not reserved")
        if not isinstance(path, str) or not path.startswith("/") or path != path.strip():
            raise ValueError(f"{STORES_ENV} credential path for {scheme!r} must be absolute")
    return stores


def configured_source_roots() -> dict[str, SourceRoot]:
    """Load the same authorized roots for Workbench and Intake."""
    return {
        root_id: root
        for root_id, root in parse_source_roots(os.environ.get(ROOTS_ENV, "")).items()
        if root.scheme in ACTIVE_STORAGE_SCHEMES
    }


def configured_object_stores(*, legacy_r2_path: str = "") -> dict[str, str]:
    """Read explicit object-store credentials from the process environment.

    Inputs: OBJECT_STORES_JSON environment value and an optional legacy R2 path.
    Outputs: configured stores, or an empty mapping when unset.
    Side effects: reads process environment only; requesting the retired fallback raises ValueError.
    When to choose it: use for environment config; choose ``parse_object_stores`` for supplied JSON.
    """
    stores = parse_object_stores(os.environ.get(STORES_ENV, ""), legacy_r2_path=legacy_r2_path)
    return {scheme: path for scheme, path in stores.items() if scheme in ACTIVE_STORAGE_SCHEMES}
