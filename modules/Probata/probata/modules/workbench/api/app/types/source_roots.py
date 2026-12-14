"""Workbench source authorization against the shared Platform registry."""
from __future__ import annotations

import re
from urllib.parse import parse_qsl, unquote, urlsplit

from propria_containerkit.storage_config import (
    ROOTS_ENV as ROOTS_ENV,
    STORES_ENV as STORES_ENV,
    SourceRoot as SourceRoot,
    configured_object_stores as configured_object_stores,
    configured_source_roots as configured_source_roots,
    parse_object_stores as parse_object_stores,
    parse_source_roots as parse_source_roots,
)


# Byline: Codex · GPT-6 · 2026-10-05.
def valid_object_version_query(raw: str) -> bool:
    """Admit one exact retained provider version while rejecting ambiguous locator queries.

    Inputs: undecoded query string. Outputs: validity boolean. Side effects: none.
    Choose at configured acquisition boundaries; an empty query retains legacy unversioned reads.
    """
    if not raw:
        return True
    if re.search(r"%(?![0-9A-Fa-f]{2})", raw):
        return False
    try:
        items = parse_qsl(raw, keep_blank_values=True, strict_parsing=True, errors="strict")
    except (ValueError, UnicodeError):
        return False
    if len(items) != 1 or items[0][0] != "versionId":
        return False
    value = items[0][1]
    return bool(value) and value != "null" and len(value.encode("utf-8")) <= 2048 and not any(c in value for c in "\r\n\x00")


def in_configured_root(value: str) -> bool:
    """Check whether a locator names an object inside an explicit source root.

    Inputs: an object locator string.
    Outputs: true only when its scheme, bucket, and key are inside a configured root.
    Side effects: reads SOURCE_ROOTS_JSON from the process environment.
    When to choose it: use for generic root membership; choose ``validate_authorized_source_ref``
    for acquisition validation that also rejects retired R2 references.
    """
    parsed = urlsplit(value)
    if not valid_object_version_query(parsed.query) or parsed.fragment or "@" in parsed.netloc or not parsed.netloc:
        return False
    key = unquote(parsed.path.removeprefix("/"))
    if not key or key.startswith("/") or "\\" in key or ".." in key.split("/"):
        return False
    return any(
        root.scheme == parsed.scheme.lower()
        and root.bucket == parsed.netloc
        and key.startswith(root.key_prefix)
        and len(key) > len(root.key_prefix)
        for root in configured_source_roots().values()
    )


def locate_source_ref(value: str) -> tuple[SourceRoot, str] | None:
    """The configured root and root-relative key a plain object locator names, or None (the inverse of ``source_ref``).

    Inputs: a ``<scheme>://<bucket>/<key>`` locator without query or fragment. Output: the root with the longest
    ``key_prefix`` that contains the key (two roots can share a bucket) and the key relative to it, or None when no
    configured root holds it. Side effects: reads SOURCE_ROOTS_JSON. Choose it to open a stored member address (a
    package member's ``b2://`` URI) in a root-scoped reader such as the SBV message preview (2026-11-25).
    """
    parsed = urlsplit(value)
    if parsed.query or parsed.fragment or "@" in parsed.netloc or not parsed.netloc:
        return None
    key = unquote(parsed.path.removeprefix("/"))
    if not key or key.startswith("/") or "\\" in key or ".." in key.split("/"):
        return None
    holders = [root for root in configured_source_roots().values()
               if root.scheme == parsed.scheme.lower() and root.bucket == parsed.netloc
               and key.startswith(root.key_prefix) and len(key) > len(root.key_prefix)]
    if not holders:
        return None
    root = max(holders, key=lambda r: len(r.key_prefix))
    return root, key[len(root.key_prefix):]


def validate_authorized_source_ref(value: str) -> str:
    """Validate a current acquisition locator and reject retired R2 references.

    Inputs: an opaque upload digest locator or object locator string.
    Outputs: the unchanged authorized locator; otherwise raises ValueError.
    Side effects: reads SOURCE_ROOTS_JSON and never rewrites a source/version identity.
    When to choose it: use at current acquisition boundaries; historical R2 provenance remains
    stored as-is and is outside this validation path.
    """
    parsed = urlsplit(value)
    upload_digest = parsed.netloc.casefold()
    if (
        parsed.scheme == "upload"
        and len(upload_digest) == 64
        and all(character in "0123456789abcdef" for character in upload_digest)
        and not parsed.path
        and not parsed.query
        and not parsed.fragment
    ):
        return value
    if parsed.scheme == "r2":
        raise ValueError("r2:// is retired for new acquisitions; use the configured B2 Casevault source root")
    if in_configured_root(value):
        return value
    raise ValueError("source_ref must be an upload reference or an object inside a configured source root")
