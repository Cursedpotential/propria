"""Copies lookup and key lookup with copy quality (Matt 2026-11-23; PROPOSAL.md §4), over the real DuckDB cache SQL.

The cache tables are built in an in-memory DuckDB with the cache's own column list, so the SQL in
``search_cache`` runs as in production. Byline: Claude Code · Opus 5.5 · 2026-11-24
"""
from __future__ import annotations

import duckdb
import pytest

from app.config import settings
from app.service import search_cache, search_catalog, search_copies

SCR = "aa" * 20
TWIN = "bb" * 20
ZERO = "cc" * 20


@pytest.fixture
def cache(monkeypatch):
    con = duckdb.connect(":memory:")
    cols = ", ".join(f"{c} {'BIGINT' if c == 'size' else 'VARCHAR'}" for c in search_cache._FILES_COLUMNS)
    con.execute(f"CREATE TABLE files ({cols}, name_lower VARCHAR, key_lower VARCHAR)")
    rows = [
        ("f1", "b2", "salem-data", "casevault/x/a.jpg", SCR, 10, "scrambled", "survey A", TWIN),
        ("f2", "b2", "salem-data", "archive/_quarantine/scrambled-1/a.jpg", SCR, 10, "scrambled", "survey A", TWIN),
        ("f3", "b2", "salem-data", "vault/v1/a.jpg", TWIN, 10, None, None, None),
        ("f4", "onedrive", "od", "Pictures/a.jpg", TWIN, 10, "verified_good", "si_integrity", None),
        ("f5", "b2", "salem-data", "vault/z.bin", ZERO, 5, "zero_filled", "all-zero hash", None),
        ("f6", "b2", "salem-data", "vault/s.p7s", "dd" * 20, 7, "scrambled_suspect", "survey C", None),
    ]
    for fid, provider, bucket, key, sha1, size, q, basis, twin in rows:
        con.execute("INSERT INTO files (file_id, provider, bucket, key, sha1, size, copy_quality, quality_basis, "
                    "good_copy_sha1) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", [fid, provider, bucket, key, sha1, size, q,
                                                                          basis, twin])
    con.execute("CREATE TABLE content (content_id VARCHAR, sha1 VARCHAR, md5 VARCHAR)")
    con.execute("CREATE TABLE copies (file_id VARCHAR, content_id VARCHAR)")
    monkeypatch.setattr(search_cache, "cursor", lambda locate: con.cursor())
    monkeypatch.setattr(settings, "search_unity_url", "http://unity.test")
    return con


def test_a_scrambled_hash_returns_its_intact_twin_beside_and_hides_the_bad_copies(cache):
    answer = search_copies.copies_sync(SCR, None, 50)
    assert answer["items"] == [] and answer["omitted_bad"] == 2
    assert answer["copy_quality"] == "scrambled" and answer["good_copy_sha1"] == TWIN
    twin = answer["intact_twin"]
    assert twin["sha1"] == TWIN and all(r["twin_of"] == SCR and r["sha1"] == TWIN for r in twin["items"])
    assert {r["path"] for r in twin["items"]} == {"b2:salem-data/vault/v1/a.jpg", "onedrive:od/Pictures/a.jpg"}


def test_include_bad_returns_the_bad_copies_and_never_a_twin_in_items(cache):
    answer = search_copies.copies_sync(SCR, None, 50, include_bad=True)
    assert len(answer["items"]) == 2 and {r["copy_quality"] for r in answer["items"]} == {"scrambled"}
    assert not any(r.get("twin_of") for r in answer["items"]) and answer["omitted_bad"] == 0
    assert len(answer["intact_twin"]["items"]) == 2


def test_zero_filled_is_hidden_and_suspect_is_kept(cache):
    assert search_copies.copies_sync(ZERO, None, 50)["items"] == []
    kept = search_copies.copies_sync("dd" * 20, None, 50)["items"]
    assert len(kept) == 1 and kept[0]["copy_quality"] == "scrambled_suspect"


def test_quality_by_key_answers_only_held_keys(cache):
    rows = search_copies.quality_by_key_sync("salem-data", ["vault/z.bin", "vault/v1/a.jpg", "not/held"])
    by_key = {r["key"]: r["copy_quality"] for r in rows}
    assert by_key == {"vault/z.bin": "zero_filled", "vault/v1/a.jpg": None}


def test_name_search_hides_bad_copies_by_default_and_the_switches_show_them(cache):
    """Matt 2026-11-24 16:05: bad copies out of the main search, with a quick switch to find them."""
    cache.execute("UPDATE files SET name_lower = lower(regexp_extract(key, '[^/]+$')), key_lower = lower(key)")
    assert search_catalog.name_rows_sync("z.bin", 10) == []
    bad = search_catalog.name_rows_sync("z.bin", 10, "bad")
    assert [r["copy_quality"] for r in bad] == ["zero_filled"] and bad[0]["quality_basis"] == "all-zero hash"
    assert len(search_catalog.name_rows_sync("vault", 10, "all")) == 4  # casevault/x, vault/v1, z.bin, s.p7s
    kept = {r["copy_quality"] for r in search_catalog.name_rows_sync("vault", 10)}
    assert kept == {None, "scrambled_suspect"}
    with pytest.raises(ValueError):
        search_catalog.keeps("some")
