"""Copies of one content and copy quality by key, from Unity's file list (``casevault.index.files``).

``copies_sync`` answers the copies lookup (``/v1/search/copies``): every copy of a sha1/md5, known-bad copies
(scrambled, zero_filled, empty) left out unless asked, an intact twin's copies first. ``quality_by_key_sync`` answers
``/v1/search/quality`` for callers that know B2 keys but not hashes (Container Studio's mount scan). Both read the
local cache (``search_cache``) when built, else the Delta table. Copy quality: Matt 2026-11-23,
docs/planning/copy-quality-20261123/PROPOSAL.md §4. Split out of search_catalog.py.

Byline: Claude Code · Opus 5.5 · 2026-11-24
"""

from __future__ import annotations

from typing import Any

from app.config import settings
from app.service import search_cache
from app.service.search_catalog import (
    _QUALITY_COLUMNS,
    excluded_qualities,
    _delta_options,
    _file_row,
    _locator,
    _required,
    _table_location,
)

__all__ = ["copies_sync", "quality_by_key_sync"]


def _copy_row(item: dict[str, Any]) -> dict[str, Any]:
    """One copies-lookup row: the search shape plus ``md5``, ``content_id`` and the three copy-quality fields."""
    return {**_file_row(item), "md5": item.get("md5"), "content_id": item.get("content_id")}


def _raw_copies(sha1s: list[str], md5: str | None, limit: int, label: str, unity: str) -> list[dict[str, Any]]:
    """Every catalog row holding one of *sha1s* (or *md5*): from the cache through content/copies, else a Delta scan."""
    cached = search_cache.cursor(_locator(unity))
    if cached is not None:
        rows: list[dict[str, Any]] = []
        for index, sha1 in enumerate(sha1s or [None]):
            rows += search_cache.copies(cached, sha1, md5 if index == 0 else None, limit)
        return rows
    try:
        import pyarrow.compute as pc
        from deltalake import DeltaTable  # lazy, as in name_rows_sync
    except ImportError as error:
        raise RuntimeError(f"{label}: deltalake and pyarrow are required ({error}); install them") from error
    location = _table_location(unity, "files", label)
    if location is None:
        raise RuntimeError(f"{label}: Unity table casevault.index.files is not registered at {unity}")
    rows = []
    try:
        dataset = DeltaTable(location, storage_options=_delta_options()).to_pyarrow_dataset()
        columns = ["provider", "bucket", "key", "size", "sha1", "md5", "media_type"]
        columns += [c for c in _QUALITY_COLUMNS if c in dataset.schema.names]
        wanted = [h.lower() for h in sha1s if h]
        for batch in dataset.scanner(columns=columns, batch_size=65536).to_batches():
            mask = None
            if wanted:
                mask = pc.is_in(batch.column("sha1"), value_set=_pa_array(wanted))
            if md5:
                md5_mask = pc.equal(batch.column("md5"), md5)
                mask = md5_mask if mask is None else pc.or_kleene(mask, md5_mask)
            mask = pc.fill_null(mask, False)
            if pc.any(mask).as_py():
                rows += batch.filter(mask).to_pylist()
            if len(rows) >= limit * len(sha1s or [None]):
                break
    except Exception as error:
        raise RuntimeError(f"{label}: reading Delta table {location} failed: {error}") from error
    return rows


def _pa_array(values: list[str]) -> Any:
    """A pyarrow string array (lazy import, as the Delta readers)."""
    import pyarrow as pa

    return pa.array(values, pa.string())


def copies_sync(sha1: str | None, md5: str | None, limit: int, include_bad: bool = False) -> dict[str, Any]:
    """Every copy of one content (by sha1 and/or md5), known-bad copies left out unless asked, its intact twin beside.

    Inputs: a sha1 and/or md5 (at least one required), a row cap and ``include_bad``. Output: ``{items, omitted_bad,
    copy_quality, good_copy_sha1, intact_twin}``. ``items`` are this content's copies only, rows in the one search
    shape plus ``md5``, ``content_id``, ``copy_quality``, ``quality_basis`` and ``good_copy_sha1``. When the content is
    scrambled and the 2026-10-02 survey found its intact twin, ``intact_twin`` is ``{sha1, items}``: the twin's good
    copies, each marked ``twin_of`` (the asked hash). They are different bytes, a replacement to look at, never the
    same file, so they are kept out of ``items``: a caller that reads only ``items`` (any client deployed before
    2026-11-24) can never take a twin for a copy. Copies whose ``copy_quality`` is scrambled, zero_filled or empty
    (the registry's excluded set, ``excluded_qualities``) are counted in ``omitted_bad`` (among the rows read, at most ``limit``) and left out unless
    ``include_bad``; unchecked (NULL) and scrambled_suspect copies are always returned. ``copy_quality`` is the asked
    content's quality (one value: quality is keyed by content). From the cache it resolves through
    casevault.index.content and .copies, so copies recorded under a different hash of the same bytes are found too;
    while the cache is cold it scans the file list for the hashes directly. A missing hash is never treated as a match.
    Raises RuntimeError naming the failing step. Copy quality: Claude Code · Opus 5.5 · 2026-11-24.
    """
    label = "copies lookup"
    if not sha1 and not md5:
        raise RuntimeError(f"{label}: pass sha1 or md5")
    unity = _required(settings.search_unity_url, label, "search_unity_url")
    sha1 = (sha1 or "").lower() or None
    md5 = (md5 or "").lower() or None
    best: dict[str, dict[str, Any]] = {}
    for item in _raw_copies([sha1] if sha1 else [], md5, limit, label, unity):
        key = item.get("file_id") or f"{item.get('provider')}:{item.get('bucket')}/{item.get('key')}"
        if key not in best or item.get("content_id"):  # a file found both ways keeps its content_id
            best[key] = item
    own = list(best.values())
    bad = set(excluded_qualities())
    quality = next((r.get("copy_quality") for r in own if r.get("copy_quality")), None)
    twins = sorted({r["good_copy_sha1"].lower() for r in own if r.get("good_copy_sha1")})
    twin_rows: list[dict[str, Any]] = []
    if twins:
        seen = set(best)
        for item in _raw_copies(twins, None, limit, label, unity):
            key = item.get("file_id") or f"{item.get('provider')}:{item.get('bucket')}/{item.get('key')}"
            if key in seen or item.get("copy_quality") in bad:
                continue
            seen.add(key)
            twin_rows.append({**_copy_row(item), "twin_of": sha1 or md5})
    kept = [_copy_row(r) for r in own if include_bad or r.get("copy_quality") not in bad]
    return {"items": kept[:limit], "omitted_bad": len(own) - len(kept), "copy_quality": quality,
            "good_copy_sha1": twins[0] if twins else None,
            "intact_twin": {"sha1": twins[0], "items": twin_rows[:limit]} if twins else None}


def quality_by_key_sync(bucket: str, keys: list[str]) -> list[dict[str, Any]]:
    """Copy quality of the B2 catalog rows at *keys* in *bucket*: ``[{key, copy_quality, quality_basis, good_copy_sha1}]``.

    For callers that know a file's B2 key but not its hash (Container Studio's mount scan marks its members with it).
    Keys not in the catalog are absent from the answer; a present row with ``copy_quality`` None is unchecked, not
    proven good. Reads the cache when built, else a filtered read of the Delta table. Raises RuntimeError naming the
    step. Byline: Claude Code · Opus 5.5 · 2026-11-24
    """
    label = "quality lookup"
    keys = sorted(set(keys))
    if not keys:
        return []
    unity = _required(settings.search_unity_url, label, "search_unity_url")
    cached = search_cache.cursor(_locator(unity))
    if cached is not None:
        return search_cache.quality_by_key(cached, bucket, keys)
    try:
        import pyarrow.dataset as ds
        from deltalake import DeltaTable
    except ImportError as error:
        raise RuntimeError(f"{label}: deltalake and pyarrow are required ({error}); install them") from error
    location = _table_location(unity, "files", label)
    if location is None:
        raise RuntimeError(f"{label}: Unity table casevault.index.files is not registered at {unity}")
    try:
        dataset = DeltaTable(location, storage_options=_delta_options()).to_pyarrow_dataset()
        present = [c for c in _QUALITY_COLUMNS if c in dataset.schema.names]
        expression = (ds.field("provider") == "b2") & (ds.field("bucket") == bucket) & ds.field("key").isin(keys)
        rows = dataset.to_table(columns=["key", *present], filter=expression).to_pylist()
    except Exception as error:  # deltalake raises its own error types
        raise RuntimeError(f"{label}: reading Delta table {location} failed: {error}") from error
    return [{"key": r["key"], **{c: r.get(c) for c in _QUALITY_COLUMNS}} for r in rows]
