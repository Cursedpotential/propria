"""Placement refuses a known-bad source and names the intact twin (Matt 2026-11-23; copy-quality PROPOSAL.md §4).

``UnitySourceIndex._match`` runs against an in-memory DuckDB ``indexed_files`` table with the catalog's columns, so its
SQL runs as in production. Byline: Claude Code · Opus 5.5 · 2026-11-24
"""
from __future__ import annotations

import duckdb
import pytest
from fastapi import HTTPException

from server.studio.source_index import COLUMNS, UnitySourceIndex

SCR, TWIN = "aa" * 20, "bb" * 20


@pytest.fixture
def db():
    con = duckdb.connect(":memory:")
    cols = ", ".join(f"{c} {'BIGINT' if c == 'size' else 'VARCHAR'}" for c in COLUMNS.split(", "))
    con.execute(f"CREATE TABLE indexed_files (provider VARCHAR, {cols})")
    rows = [
        ("f1", "casevault/x/a.jpg", SCR, "scrambled", "survey A", TWIN),
        ("f2", "vault/v1/long/folder/a.jpg", TWIN, None, None, None),
        ("f3", "vault/a.jpg", TWIN, None, None, None),
        ("f4", "vault/z.bin", "cc" * 20, "zero_filled", "all-zero hash", None),
        ("f5", "vault/s.p7s", "dd" * 20, "scrambled_suspect", "survey C", None),
        ("f6", "casevault/y/b.jpg", "ee" * 20, "scrambled", "survey A", "ff" * 20),
        ("f7", "vault/empty.txt", "da39a3ee5e6b4b0d3255bfef95601890afd80709", "empty", "size 0", None),
    ]
    for fid, key, sha1, q, basis, twin in rows:
        con.execute("INSERT INTO indexed_files (provider, file_id, bucket, key, object_version_id, size, sha1, "
                    "copy_quality, quality_basis, good_copy_sha1) VALUES ('b2', ?, 'salem-data', ?, 'v1', 10, ?, ?, "
                    "?, ?)", [fid, key, sha1, q, basis, twin])
    return con


def source(key: str) -> dict:
    return {"observation_id": "o", "source_locator": f"b2://salem-data/{key}"}


def test_a_scrambled_source_is_placed_as_its_intact_twin(db):
    """Matt 2026-11-24 16:05: one good copy. The twin with the shortest key is placed instead, and says so."""
    row = UnitySourceIndex._match(db, source("casevault/x/a.jpg"))
    assert row["key"] == "vault/a.jpg" and row["sha1"] == TWIN
    assert row["resolution_basis"] == "intact_twin_of_excluded_source"
    assert row["replaced_key"] == "casevault/x/a.jpg" and row["replaced_sha1"] == SCR


def test_a_twin_missing_from_the_index_is_refused_plainly(db):
    with pytest.raises(HTTPException) as err:
        UnitySourceIndex._match(db, source("casevault/y/b.jpg"))
    assert err.value.status_code == 409 and "is not in the index" in err.value.detail


def test_zero_filled_and_empty_are_refused_suspect_and_unchecked_resolve(db):
    with pytest.raises(HTTPException, match="zero-filled"):
        UnitySourceIndex._match(db, source("vault/z.bin"))
    with pytest.raises(HTTPException, match="is empty"):
        UnitySourceIndex._match(db, source("vault/empty.txt"))
    assert UnitySourceIndex._match(db, source("vault/s.p7s"))["copy_quality"] == "scrambled_suspect"
    assert UnitySourceIndex._match(db, source("vault/a.jpg"))["key"] == "vault/a.jpg"
