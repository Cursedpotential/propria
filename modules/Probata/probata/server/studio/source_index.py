"""Resolve adopted source occurrences through Unity's B2 file index, without crawling mounts.

Inputs: saved membership source refs and Unity metadata. Outputs: exact indexed
object versions for a reviewed placement plan, or (``resolve_each``) one result per
source for adoption pinning and the location repair. Reads only; never edits membership.
Codex · GPT-6 · 2026-11-13; ``resolve_each`` and ``unity_source_resolver``: Claude Code · Opus 5.5 · 2026-11-16
(task studioproc: adoption pins members to their real B2 key and version, never a mount path).
"""
from __future__ import annotations

from urllib.parse import unquote, urlsplit

import httpx
from fastapi import HTTPException

COLUMNS = ("file_id, bucket, key, object_version_id, size, sha1, sha256, current_location, original_location, "
           "copy_quality, quality_basis, good_copy_sha1")
# Which copy_quality values are never placed comes from the one registry file (copy_quality.yaml, read by
# propria_containerkit.quality.copy_quality_policy; Matt 2026-11-24 08:27 "Don't hard code", 16:05 "One good copy").


class UnitySourceIndex:
    """Read the registered Delta file index across the entire B2 bucket."""

    def __init__(self, env: dict[str, str]):
        self.env = env

    def resolve(self, sources: list[dict]) -> dict[str, dict]:
        """Resolve exact IDs/locations or unique legacy path suffixes, retaining the match basis.

        Uses the catalog's pinned version, never a fabricated version or a live-listing
        replacement. Ambiguous or stale catalog matches stop planning for review (the
        first failure raises its HTTPException). Pick ``resolve_each`` to get one result
        per source instead.
        """
        result: dict[str, dict] = {}
        for observation, row in self._lookup(sources, stop_on_error=True).items():
            result[observation] = row
        return result

    def resolve_each(self, sources: list[dict]) -> dict[str, dict]:
        """Resolve every source independently: its indexed row, or ``{"error": reason}`` for that source alone.

        Inputs: sources as ``resolve`` takes them (``observation_id``, ``source_locator``, ``catalog_path``,
        ``size``, ``provider_version``, ``source_occurrence_id``). Output: ``{observation_id: row | {"error"}}``.
        One Delta table open and one DuckDB session for the batch. Reads only. Used by Container Studio adoption
        and its location repair (``propria_containerkit.pins``). Byline: Claude Code · Opus 5.5 · 2026-11-16.
        """
        return self._lookup(sources, stop_on_error=False)

    def _lookup(self, sources: list[dict], *, stop_on_error: bool) -> dict[str, dict]:
        """Open the Unity Delta table once and match each source (shared by ``resolve`` and ``resolve_each``)."""
        import duckdb
        from casebible_index.object_store import configured_credentials
        from deltalake import DeltaTable

        base = self.env.get("PROPRIA_PLACEMENT_UNITY_URL", "").rstrip("/")
        if not base:
            raise HTTPException(503, "Unity file index is not configured")
        with httpx.Client(timeout=20) as client:
            response = client.get(base + "/api/2.1/unity-catalog/tables/casevault.index.files")
            response.raise_for_status()
            location = response.json()["storage_location"]
        credentials = configured_credentials("b2")
        table = DeltaTable(location, storage_options={
            "AWS_ACCESS_KEY_ID": credentials.access_key_id,
            "AWS_SECRET_ACCESS_KEY": credentials.secret_access_key,
            "AWS_ENDPOINT_URL": credentials.endpoint_url,
            "AWS_REGION": credentials.region,
        })
        from propria_containerkit.quality import copy_quality_policy

        policy = copy_quality_policy()  # read once per batch; raises when the registry is missing
        result: dict[str, dict] = {}
        matches: dict[tuple, dict] = {}
        with duckdb.connect(":memory:") as db:
            db.execute("SET memory_limit='512MB'")
            db.execute("SET threads=2")
            db.execute("SET temp_directory=''")
            db.register("candidate_rows", _candidate_rows(table.to_pyarrow_dataset(), sources))
            db.execute("CREATE VIEW indexed_files AS SELECT DISTINCT * FROM candidate_rows")
            for source in sources:
                observation = source["observation_id"]
                if observation in result:
                    continue
                signature = (source.get("source_locator"), source.get("catalog_path"), source.get("size"),
                             source.get("provider_version"))
                if signature in matches:
                    result[observation] = matches[signature]
                    continue
                try:
                    row = self._match(db, source, policy)
                except HTTPException as exc:
                    if stop_on_error:
                        raise
                    result[observation] = {"error": str(exc.detail)}
                    continue
                result[observation] = {**row, "catalog": "casevault.index.files", "catalog_version": table.version()}
                matches[signature] = result[observation]
        return result

    @staticmethod
    def _match(db, source: dict, policy=None) -> dict:
        """Find the one indexed row for a source; HTTPException (409/422) when it is missing, ambiguous, stale or bad.

        Copy quality (Matt 2026-11-24 16:05, "One good fucking copy"): a source whose ``copy_quality`` the policy
        excludes (registry ``copy_quality.yaml``: scrambled, zero-filled, empty) is never placed. When its intact twin
        (``good_copy_sha1``) is indexed in the bucket with a version and is not itself excluded, the twin is placed in
        its stead: the row returned is the twin's (shortest key, then alphabetical), with ``resolution_basis``
        ``intact_twin_of_excluded_source`` and ``replaced_key``, ``replaced_sha1``, ``replaced_quality``. Otherwise the
        source is refused (409) and the message says why and where the twin is, if anywhere. Claude Code · Opus 5.5 ·
        2026-11-24."""
        if policy is None:
            from propria_containerkit.quality import copy_quality_policy

            policy = copy_quality_policy()
        uri = source.get("source_locator") or ""
        parsed = urlsplit(uri)
        key = unquote(parsed.path).lstrip("/")
        source_id = source.get("source_occurrence_id") or ""
        where = "provider='b2' AND bucket='salem-data'"
        if parsed.scheme in ("b2", "s3"):
            if parsed.netloc != "salem-data":
                raise HTTPException(422, "Selected source is outside the indexed B2 bucket")
            condition = "(key=? OR original_location=? OR current_location=? OR file_id=?)"
            args = [key, "b2:salem-data/" + key, "b2:salem-data/" + key, source_id]
            basis = "indexed_location_or_identity"
        else:
            # A mount-backed observation carries the detector's relative path.
            # This is a search constraint only: the result supplies the location.
            suffix = source.get("catalog_path") or ""
            if not suffix or ".." in suffix.split("/"):
                raise HTTPException(409, "Source needs an indexed file selection before consolidation")
            condition = "(file_id=? OR key=? OR ends_with(key, ?))"
            args = [source_id, suffix, "/" + suffix]
            basis = "unique_indexed_path"
        rows = db.execute(f"SELECT {COLUMNS} FROM indexed_files WHERE {where} AND {condition} LIMIT 3", args).fetchall()
        if len(rows) != 1:
            raise HTTPException(409, f"Source index returned {len(rows)} matches; select the exact indexed occurrence")
        row = dict(zip(COLUMNS.split(", "), rows[0]))
        if not row["object_version_id"] or row["object_version_id"] == "null":
            raise HTTPException(409, "Indexed source has no B2 version; refresh the index")
        if source.get("size") is not None and source["size"] != row["size"]:
            raise HTTPException(409, "Indexed size differs from adopted source; review membership")
        if policy.is_excluded(row.get("copy_quality")):
            return _intact_twin(db, where, row, policy)
        if source.get("provider_version") and source["provider_version"] != row["object_version_id"]:
            raise HTTPException(409, "Indexed version differs from adopted source; review membership")
        return {**row, "resolution_basis": basis}


def _candidate_rows(dataset, sources: list[dict]):
    """The few index rows the batch's sources can match, read in one streamed pass over the needed columns only.

    Loading the whole index (3.2 million rows, 727 MB of Parquet) and scanning it once per source killed the move step
    under its 1 GiB cap (2026-11-25: "memory allocation of 31419433 bytes failed"). Here each source's key, location,
    file ID or path suffix becomes one filter, the scan keeps only matching rows, and a second pass adds the intact twins
    (``good_copy_sha1``) those rows name. ``_match`` and ``_intact_twin`` then query this small table unchanged.
    """
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.dataset as pads

    keys, locations, ids, suffixes = set(), set(), set(), set()
    for source in sources:
        parsed = urlsplit(source.get("source_locator") or "")
        if source.get("source_occurrence_id"):
            ids.add(source["source_occurrence_id"])
        if parsed.scheme in ("b2", "s3"):
            key = unquote(parsed.path).lstrip("/")
            keys.add(key)
            locations.add("b2:salem-data/" + key)
        elif suffix := source.get("catalog_path") or "":
            keys.add(suffix)
            suffixes.add("/" + suffix)
    columns = [*COLUMNS.split(", "), "provider"]
    def text(values: set[str]):
        return pa.array(sorted(values), pa.string())

    wanted = (pads.field("key").isin(text(keys)) | pads.field("file_id").isin(text(ids))
              | pads.field("original_location").isin(text(locations))
              | pads.field("current_location").isin(text(locations)))
    for suffix in sorted(suffixes):
        wanted = wanted | pc.ends_with(pads.field("key"), pattern=suffix)
    rows = dataset.to_table(columns=columns, filter=wanted, use_threads=False)
    twins = sorted({sha for sha in rows.column("good_copy_sha1").to_pylist() if sha})
    if twins:
        rows = pa.concat_tables([rows, dataset.to_table(columns=columns, filter=pads.field("sha1").isin(text(set(twins))),
                                                        use_threads=False)])
    return rows


def _intact_twin(db, where: str, row: dict, policy) -> dict:
    """The indexed intact twin to place instead of an excluded source; HTTPException 409 naming why when there is none."""
    quality = str(row["copy_quality"]).replace("_", "-")
    text = (f"Indexed source b2://{row['bucket']}/{row['key']} is {quality} "
            f"({row.get('quality_basis') or 'no basis recorded'}); not placed.")
    twin = row.get("good_copy_sha1")
    if not twin:
        raise HTTPException(409, text + " No intact copy is known.")
    hit = db.execute(
        f"SELECT {COLUMNS} FROM indexed_files WHERE {where} AND sha1=? AND object_version_id IS NOT NULL "
        "AND object_version_id <> 'null' "
        "AND (copy_quality IS NULL OR copy_quality NOT IN (SELECT unnest(?::VARCHAR[]))) "
        "ORDER BY length(key), key LIMIT 1", [twin, sorted(policy.excluded)]).fetchone()
    if hit is None:
        raise HTTPException(409, text + f" Its intact twin (sha1 {twin}) is not in the index with a B2 version.")
    return {**dict(zip(COLUMNS.split(", "), hit)), "resolution_basis": "intact_twin_of_excluded_source",
            "replaced_key": row["key"], "replaced_sha1": row.get("sha1"), "replaced_quality": row["copy_quality"]}


def unity_source_resolver(env: dict[str, str]):
    """The Container Studio source resolver for this host: ``UnitySourceIndex(env).resolve_each``, or None.

    Input: the Platform environment. Output: a callable ``resolver(sources) -> {observation_id: row | {"error"}}``
    (contract in ``propria_containerkit.pins``), or None when ``PROPRIA_PLACEMENT_UNITY_URL`` is unset, so adoption
    keeps members unpinned with that reason instead of failing. Byline: Claude Code · Opus 5.5 · 2026-11-16.
    """
    if not env.get("PROPRIA_PLACEMENT_UNITY_URL"):
        return None
    return UnitySourceIndex(env).resolve_each
