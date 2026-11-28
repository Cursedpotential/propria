"""Bounded replay adapter for the recovered Unity files snapshot."""

from __future__ import annotations


def replay_unity_files(
    catalog, parquet_part, *, snapshot, snapshot_time, source_part, registered_roots,
    limit, after=None,
):
    """Replay one immutable Parquet part with an exclusive legacy file-ID cursor.

    The caller supplies the exact Delta part URI and its locally resolved or scoped
    S3 path. Missing provider root registrations remain unresolved in the catalog.
    """
    if type(limit) is not int or limit < 1:
        raise ValueError("Replay requires a positive batch size")
    with catalog.lock:
        connection = catalog.connection
        file_ids = connection.execute("""
            SELECT file_id FROM read_parquet(?)
            WHERE file_id IS NOT NULL AND (?::VARCHAR IS NULL OR file_id > ?)
            GROUP BY file_id ORDER BY file_id LIMIT ?
        """, [str(parquet_part), after, after, limit + 1]).fetchall()
        keys = [item[0] for item in file_ids[:limit]]
        result = connection.execute("""
            SELECT * FROM read_parquet(?)
            WHERE file_id IN (SELECT unnest(?::VARCHAR[]))
            ORDER BY file_id
        """, [str(parquet_part), keys])
        columns = [column[0] for column in result.description]
        rows = [dict(zip(columns, row)) for row in result.fetchall()]
        receipt = catalog.import_observations(
            _unity_observation(row, snapshot, snapshot_time, source_part, registered_roots)
            for row in rows
        )
    return {
        **receipt,
        "rows": len(rows),
        "unresolved_roots": sum((row["provider"], row["bucket"]) not in registered_roots for row in rows),
        "next_after": keys[-1] if len(file_ids) > limit else None,
    }


def _unity_observation(row, snapshot, snapshot_time, source_part, registered_roots):
    provider, bucket = row.get("provider"), row.get("bucket")
    account, root = registered_roots.get((provider, bucket), (None, None))
    version = row.get("object_version_id") or None
    # The Delta files relation provides a B2 object version, with no independent
    # Drive file-ID field. Preserve it without fabricating identities from paths.
    native_id = version if provider == "b2" else None
    digests = []
    for algorithm in ("sha1", "md5", "sha256", "quickxor"):
        if row.get(algorithm):
            digests.append({
                "algorithm": algorithm, "value": row[algorithm], "scope": "full",
                "source": "casevault.index.files", "verified": False,
            })
    aliases = [
        {"kind": field, "value": row[field]}
        for field in ("original_location", "current_location")
        if row.get(field)
    ]
    return {
        "occurrence_id": row["file_id"],
        "provider": provider,
        "account": account,
        "root": root,
        "native_id": native_id,
        "native_version": version,
        "locator": row.get("current_location") or row.get("key"),
        "observed_at": snapshot_time,
        "source_dataset": "casevault.index.files",
        "source_version": str(snapshot),
        "source_row": row["file_id"],
        "source_ref": {"part": source_part, "legacy_row": row},
        "size": row.get("size"),
        "quality": row.get("copy_quality"),
        "quality_evidence": {
            "basis": row.get("quality_basis"), "good_copy_sha1": row.get("good_copy_sha1"),
        },
        "digests": digests,
        "aliases": aliases,
    }
