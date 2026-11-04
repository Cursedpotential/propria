"""Map a caller's path to the one Docstore source file and its canonical stored path.

The worker stores every document under its project's canonical prefix (scope.ROOTS and
the source registry): `propria/docs/reviews/x.md`, `docs/planning/y.md` (Probata),
`consignatio/docs/z.md`, and so on. The control tools used to build `"docs/" + path`,
the single-root rule from before multi-root indexing, so every file outside Probata
was reported missing or refused. This module is the one place that mapping lives.

Accepted input, either form:
  * the stored path, exactly as search and get show it (`propria/docs/reviews/x.md`);
  * a path relative to the docs root the control server reads (`reviews/x.md`,
    `probata/planning/y.md`).
Output: (canonical source path, absolute file path). Raises LookupError when the file
is not an indexed source and ValueError for a malformed or ambiguous path. Read-only.

Without a configured registry (DOCSTORE_PROJECT_REGISTRY + DOCSTORE_MULTI_ROOT_ENABLED)
the single-root rule applies: the docs root is the Probata root and the canonical path
is `docs/` + the relative path.

Byline: Claude Code · Opus 5.5 · 2026-11-04.
"""
from __future__ import annotations

import os
from pathlib import Path, PurePosixPath

from cdc_verify import _matches
from scope import ROOTS
from source_registry import SourceSpec, load_sources

LEGACY_PREFIX = "docs/"
CANONICAL_PREFIXES = tuple(sorted({prefix for _, prefix in ROOTS.values()}, key=len, reverse=True))


def _check_shape(name: str) -> PurePosixPath:
    if not isinstance(name, str) or not name or "\\" in name or ":" in name:
        raise ValueError("Use a relative Markdown path with forward slashes")
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or name != path.as_posix() or path.suffix.lower() != ".md":
        raise ValueError("Use a relative Markdown path with forward slashes")
    return path


def is_canonical(source_path: str) -> bool:
    """True when a stored-path string is well formed and carries a known project prefix."""
    try:
        _check_shape(source_path)
    except ValueError:
        return False
    return any(source_path.startswith(prefix) and len(source_path) > len(prefix) for prefix in CANONICAL_PREFIXES)


def relative_to_prefix(source_path: str) -> str:
    """Return the part of a canonical path after its project prefix (longest prefix wins)."""
    for prefix in CANONICAL_PREFIXES:
        if source_path.startswith(prefix):
            return source_path[len(prefix):]
    raise ValueError("Not a canonical Docstore source path")


def configured_sources() -> tuple[SourceSpec, ...] | None:
    """The registry's declared sources, or None when no registry is configured."""
    registry = os.environ.get("DOCSTORE_PROJECT_REGISTRY", "").strip()
    if not registry or os.environ.get("DOCSTORE_MULTI_ROOT_ENABLED", "").strip() != "1":
        return None
    here = Path(__file__).resolve().parent
    sources, _ = load_sources(Path(registry), here.parents[1] / "docs", multi_root_enabled=True)
    return sources


def _eligible(source: SourceSpec, path: Path) -> str | None:
    """Return the path relative to the source root when the source indexes this file."""
    root = source.root.resolve()
    try:
        resolved = path.resolve(strict=True)
    except (FileNotFoundError, OSError):
        return None
    if not resolved.is_relative_to(root) or not resolved.is_file():
        return None
    for item in (path, *path.parents):
        if item == source.root or item == root:
            break
        if item.is_symlink():
            return None
    relative = resolved.relative_to(root).as_posix()
    return relative if _matches(relative, source) else None


def resolve_source(name: str, docs_root: Path,
                   sources: tuple[SourceSpec, ...] | None = None) -> tuple[str, Path]:
    """Resolve a stored or docs-root-relative path to (canonical source path, file path)."""
    _check_shape(name)
    if sources is None:
        sources = configured_sources()
    if sources is None:
        relative = name[len(LEGACY_PREFIX):] if name.startswith(LEGACY_PREFIX) else name
        path = docs_root / relative
        if not path.is_file():
            raise LookupError("Selected source missing or unreadable")
        return LEGACY_PREFIX + relative, path
    found: dict[Path, str] = {}
    for source in sources:  # the stored form
        if name.startswith(source.canonical_prefix):
            path = source.root / name[len(source.canonical_prefix):]
            if _eligible(source, path) is not None:
                found[path.resolve()] = name
    candidate = docs_root / name  # the docs-root-relative form
    owners = [(source, rel) for source in sources if (rel := _eligible(source, candidate)) is not None]
    if len(owners) > 1:
        raise ValueError("Path belongs to more than one declared source; registry roots overlap")
    if owners:
        source, rel = owners[0]
        found.setdefault(candidate.resolve(), source.canonical_prefix + rel)
    if len(found) > 1:
        raise ValueError("Path is ambiguous between a stored path and a docs-root path; use the stored path")
    if not found:
        raise LookupError("Not an indexed Docstore source (missing, excluded or outside every declared root)")
    path, canonical = next(iter(found.items()))
    return canonical, path
