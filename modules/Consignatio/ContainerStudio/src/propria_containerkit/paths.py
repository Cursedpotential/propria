"""Path validation and deterministic identities for portable sidecars and storage keys."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import PurePosixPath


def safe_key(value: str, *, allow_empty: bool = False) -> str:
    """Accept a relative POSIX key and reject traversal, absolute, encoded and ambiguous keys."""
    if not isinstance(value, str) or "\\" in value or "\x00" in value or value.startswith("/"):
        raise ValueError("Storage keys must be relative, POSIX-style paths")
    if re.match(r"^[A-Za-z]:", value):
        raise ValueError("Drive-prefixed storage key not allowed")
    if any(part in {"", ".", ".."} for part in value.split("/")):
        if allow_empty and value == "":
            return ""
        raise ValueError("Empty, current-dir or parent-dir path components are not allowed")
    return value


def join_key(*parts: str) -> str:
    """Join validated relative key components without changing their content."""
    return "/".join(safe_key(p) for p in parts if p)


def stable_id(prefix: str, *parts: str) -> str:
    """Return deterministic opaque ID from a canonical JSON tuple, not just a filename."""
    digest = hashlib.sha256(json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    return f"{prefix}_{digest[:24]}"


def readable_stem(path: str) -> str:
    """Read basename from source-relative paths (never an account identifier)."""
    return PurePosixPath(path).name


def sha256_stream(reader, chunk_size: int = 4 * 1024 * 1024) -> str:
    """Hash streams incrementally; ETags and multipart checksums do not substitute SHA-256."""
    digest = hashlib.sha256()
    while chunk := reader.read(chunk_size):
        digest.update(chunk)
    return digest.hexdigest()
