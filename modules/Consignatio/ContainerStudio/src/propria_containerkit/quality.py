"""Copy quality from Unity's file index: bad copies stay out of Container Studio; one good copy is used.

Matt 2026-11-24 16:05 (docs/OWNER-RULES.md): "I need. One good fucking copy. Isolate the fucking rest. ... when in
fucking Container Studio it should not fucking pull those up. And why in the fuck would I want? A damaged file or a
zero filled file or an empty file." Unity ``casevault.index.files`` carries ``copy_quality`` per file, keyed by
content; ``good_copy_sha1`` names a scrambled copy's intact twin (different bytes, same name and size).

Which values keep a copy out is read from ONE place, the registry file ``copy_quality.yaml`` (Matt 2026-11-24 08:27:
"Don't hard code. ... Use variables."), located by ``COPY_QUALITY_REGISTRY_FILE`` or, in a source checkout, at
``modules/Probata/probata/registry/copy_quality.yaml``. A missing or malformed file raises: nothing falls back to a
set written in code. ``copy_quality_policy`` is the one reader; Container Studio, placement (Probata
``server/studio/source_index``) and the main search (Workbench ``search_catalog``) all call it.

Container Studio's use: ``filter_storage`` (a folder scan through ``LocalStorage``) and ``VaultListing.rows`` (the
mount listing) drop excluded files before any detector sees them, so they are never listed, offered or placed; the
scan answer carries only a count of what was left out, never the files. ``mark_members`` writes the quality of what
remains (unchecked, scrambled_suspect, verified_good) into the scanned rows. Byline: Claude Code · Opus 5.5 · 2026-11-24
"""
from __future__ import annotations

import contextlib
import os
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from .models import DiscoveryReport

ENV = "COPY_QUALITY_REGISTRY_FILE"
QUALITY_FIELDS = ("copy_quality", "quality_basis", "good_copy_sha1")
# The source checkout's registry: <repo>/modules/Probata/probata/registry/copy_quality.yaml.
_CHECKOUT_REGISTRY = Path(__file__).resolve().parents[4] / "Probata" / "probata" / "registry" / "copy_quality.yaml"

# keys -> {key: {copy_quality, quality_basis, good_copy_sha1}} (``WorkbenchSearchClient.quality``)
QualityLookup = Callable[[list[str]], dict[str, dict[str, Any]]]


@dataclass(frozen=True)
class CopyQualityPolicy:
    """The copy-quality values that keep a copy out (``excluded``) and those only flagged (``flagged``)."""

    excluded: frozenset[str]
    flagged: frozenset[str]
    source: str

    def is_excluded(self, quality: object) -> bool:
        """True when a copy with this ``copy_quality`` stays out. None (unchecked) never does."""
        return isinstance(quality, str) and quality in self.excluded


def registry_path(env: Mapping[str, str] | None = None) -> Path:
    """The policy file: ``COPY_QUALITY_REGISTRY_FILE`` when set, else the source checkout's registry file."""
    config = os.environ if env is None else env
    chosen = config.get(ENV)
    if chosen is not None and not chosen.strip():
        raise RuntimeError(f"{ENV} is empty")
    return Path(chosen).resolve() if chosen else _CHECKOUT_REGISTRY


def copy_quality_policy(env: Mapping[str, str] | None = None) -> CopyQualityPolicy:
    """Read the policy (re-read when the file changes). Raises RuntimeError naming the file when it is missing or bad."""
    path = registry_path(env)
    try:
        stamp = path.stat().st_mtime_ns
    except OSError as exc:
        raise RuntimeError(f"copy-quality registry {path} cannot be read ({exc}); set {ENV}") from None
    return _load(path, stamp)


@lru_cache(maxsize=4)
def _load(path: Path, _stamp: int) -> CopyQualityPolicy:
    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise RuntimeError(f"copy-quality registry {path} cannot be read: {exc}") from None
    item = document.get("copy_quality") if isinstance(document, dict) else None
    excluded = item.get("excluded") if isinstance(item, dict) else None
    flagged = item.get("flagged", []) if isinstance(item, dict) else None
    lists = (excluded, flagged)
    if not all(isinstance(v, list) and all(isinstance(x, str) and x.strip() == x and x for x in v) for v in lists):
        raise RuntimeError(f"copy-quality registry {path} needs copy_quality.excluded and .flagged as lists of names")
    if not excluded or set(excluded) & set(flagged):
        raise RuntimeError(f"copy-quality registry {path}: excluded must be non-empty and share nothing with flagged")
    return CopyQualityPolicy(frozenset(excluded), frozenset(flagged), str(path))


def excluded_by_key(keys: Iterable[str], lookup: QualityLookup,
                    policy: CopyQualityPolicy | None = None) -> dict[str, dict[str, Any]]:
    """The keys whose Unity row is excluded by the policy, with that row. Raises whatever ``lookup`` raises."""
    policy = policy or copy_quality_policy()
    keys = sorted(set(keys))
    found = lookup(keys) if keys else {}
    return {k: row for k, row in found.items() if policy.is_excluded(row.get("copy_quality"))}


def exclusion_summary(excluded: Mapping[str, Mapping[str, Any]], checked: int) -> dict[str, Any]:
    """Counts only (Matt 16:05: keep them out): how many were checked and left out, by quality, and with a good copy."""
    by_quality: dict[str, int] = {}
    for row in excluded.values():
        by_quality[row["copy_quality"]] = by_quality.get(row["copy_quality"], 0) + 1
    return {"checked": checked, "excluded": len(excluded), "by_quality": by_quality,
            "with_good_copy": sum(1 for row in excluded.values() if row.get("good_copy_sha1"))}


class QualityFilteredStorage:
    """A read-only view of a Storage without the excluded files: they are not listed, stat'ed or opened."""

    def __init__(self, inner, hidden: Iterable[str]):
        self._inner = inner
        self._hidden = frozenset(hidden)

    def __getattr__(self, name: str):  # root, identity, recursive, open_seekable... of the wrapped storage
        if name == "open_seekable":
            inner = getattr(self._inner, name)

            def guarded(key, *args, **kwargs):
                if key in self._hidden:
                    raise FileNotFoundError(key)
                return inner(key, *args, **kwargs)
            return guarded
        return getattr(self._inner, name)

    def list(self, prefix: str = "") -> Iterator:
        return (info for info in self._inner.list(prefix) if info.key not in self._hidden)

    def stat(self, key: str):
        return None if key in self._hidden else self._inner.stat(key)

    def open(self, key: str) -> contextlib.AbstractContextManager:
        if key in self._hidden:
            raise FileNotFoundError(key)
        return self._inner.open(key)

    def write(self, key: str, body, length: int):
        raise PermissionError("QualityFilteredStorage is read only")


def filter_storage(storage, key_prefix: str, lookup: QualityLookup,
                   policy: CopyQualityPolicy | None = None) -> tuple[QualityFilteredStorage, dict[str, Any]]:
    """The storage without the files Unity marks excluded, and the counts. Paths are relative to the scanned folder;
    ``key_prefix`` is the B2 key that folder stands for. Raises when the lookup fails (a scan never runs half-checked).
    """
    paths = [info.key for info in storage.list("")]
    hidden = excluded_by_key((key_prefix + p for p in paths), lookup, policy)
    relative = {k[len(key_prefix):] for k in hidden}
    return QualityFilteredStorage(storage, relative), exclusion_summary(hidden, len(paths))


def mark_members(report: DiscoveryReport, key_prefix: str, lookup: QualityLookup) -> dict[str, Any]:
    """Write Unity's copy quality into every scanned file and package member, by B2 key. Marks only.

    Inputs: a report whose paths are relative to the scanned folder, the folder's B2 key prefix and the lookup.
    Effects: rows Unity holds get ``metadata.copy_quality``, ``quality_basis`` and ``good_copy_sha1`` (after the
    exclusion these are unchecked, scrambled_suspect or verified_good). Output: ``{keys, in_index, by_quality, error}``;
    a lookup failure is reported, never raised (the exclusion already ran).
    """
    files = [r for r in report.inventory if r.kind == "file" and r.path and not r.record_pointer]
    members = [m for p in report.packages for m in p.members if m.path and not m.record_pointer]
    keys = sorted({key_prefix + x.path for x in [*files, *members]})
    stats: dict[str, Any] = {"keys": len(keys), "in_index": 0, "by_quality": {}, "error": None}
    if not keys:
        return stats
    try:
        found = lookup(keys)
    except Exception as exc:  # noqa: BLE001 - marks are information; the exclusion already ran
        stats["error"] = f"Unity quality lookup failed: {exc}"
        return stats
    stats["in_index"] = len(found)
    for key in keys:
        if key in found:
            quality = found[key].get("copy_quality") or "unchecked"
            stats["by_quality"][quality] = stats["by_quality"].get(quality, 0) + 1
    for item in [*files, *members]:
        row = found.get(key_prefix + item.path)
        if row is not None:
            item.metadata.update({k: row.get(k) for k in QUALITY_FIELDS})
    return stats
