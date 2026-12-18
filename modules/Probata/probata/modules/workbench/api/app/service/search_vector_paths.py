"""Where a vector hit's file is now: resolve propria.index.chunk_file keys through the Unity file list.

``fn::vector_search`` returns, per hit, rename-stable catalog keys (``catalog_original_location`` and ``sha1``) from
``propria.index.chunk_file``; ``current_locations_sync`` turns them into today's ``provider:bucket/key``. Split from
``search_catalog`` so each module stays under the Workbench API's file-size limit.

Byline: Claude Code · Opus 5.5 · 2026-11-12
"""

from __future__ import annotations

import hashlib
from typing import Any

from app.config import settings
from app.service import search_cache
from app.service.search_catalog import _QUALITY_COLUMNS, _delta_options, _file_row, _locator, _table_location, catalog_configured


def current_locations_sync(originals: list[str], sha1s: list[str]) -> dict[str, dict[str, dict[str, Any]]]:
    """Resolve the rename-stable keys that ``fn::vector_search`` returns to where each file is now.

    Inputs: ``catalog_original_location`` values and content sha1s from ``propria.index.chunk_file`` (either list may
    be empty). Output: ``{"original": {original_location: row}, "sha1": {sha1: row}}``, each row in the one search
    shape (``path`` = ``provider:bucket/key`` today) plus ``file_id``; B2 rows win over other providers, then the
    smallest location. A key the catalog no longer lists is simply absent. Side effects: one filtered read of
    casevault.index.files. The catalog's file_id is a hash of the current location, so it is never the join key.
    Pick this over ``copies_sync`` when many hits need their current path at once. Raises RuntimeError naming the step.
    Byline: Claude Code · Opus 5.5 · 2026-11-12
    """
    label = "vector paths"
    wanted = sorted({value for value in originals if value})
    hashes = sorted({value.lower() for value in sha1s if value})
    found: dict[str, dict[str, dict[str, Any]]] = {"original": {}, "sha1": {}}
    if not wanted and not hashes:
        return found
    unity = settings.search_unity_url
    cached = search_cache.cursor(_locator(unity)) if unity else None
    if cached is not None:  # the local copy of the catalog (search_cache); Delta on B2 only while it is cold
        items = search_cache.current_locations(cached, wanted, hashes)
    elif not catalog_configured():
        # Keep each hit's recorded locator. Only the catalog can certify a current location.
        return found
    else:
        try:
            import pyarrow.dataset as ds
            from deltalake import DeltaTable
        except ImportError as error:
            raise RuntimeError(f"{label}: deltalake and pyarrow are required ({error}); install them") from error
        location = _table_location(unity, "files", label)
        if location is None:
            raise RuntimeError(f"{label}: Unity table casevault.index.files is not registered at {unity}")
        expression = None
        if wanted:
            expression = ds.field("original_location").isin(wanted)
        if hashes:
            by_hash = ds.field("sha1").isin(hashes)
            expression = by_hash if expression is None else (expression | by_hash)
        # Five columns, not nine: the table is read whole on every call (nothing prunes an isin on these columns), and
        # provider/bucket/key and file_id (sha256 of the location) all follow from current_location. Measured on
        # ovh-files 2026-11-12: 2.5 s for these five against 5.3 s for nine.
        columns = ["original_location", "current_location", "sha1", "size", "media_type"]
        try:
            dataset = DeltaTable(location, storage_options=_delta_options()).to_pyarrow_dataset()
            columns += [c for c in _QUALITY_COLUMNS if c in dataset.schema.names]  # the main search's quality view
            items = dataset.to_table(columns=columns, filter=expression).to_pylist()
        except Exception as error:  # deltalake raises its own error types
            raise RuntimeError(f"{label}: reading Delta table {location} failed: {error}") from error
    wanted_set, hash_set = set(wanted), set(hashes)
    for item in sorted(items, key=lambda item: (not item["current_location"].startswith("b2:"),
                                                             item["current_location"])):
        provider, _, rest = item["current_location"].partition(":")
        bucket, _, key = rest.partition("/")
        row = _file_row({**item, "provider": provider, "bucket": bucket, "key": key})
        row["file_id"] = hashlib.sha256(item["current_location"].encode()).hexdigest()
        if item["original_location"] in wanted_set:
            found["original"].setdefault(item["original_location"], row)
        if item["sha1"] and item["sha1"].lower() in hash_set:
            found["sha1"].setdefault(item["sha1"].lower(), row)
    return found
