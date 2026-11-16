"""Postgres search path: the SQL the Superindex sends to casebible-pg, plus a live run.

Byline: Claude Code · Opus 5.5 · 2026-11-09. Covers ``pg_search.chunks_sql`` and
``message_search.pg_messages_sql`` (owner 2026-11-05: full-text plus pgvector replace the Weaviate
lanes). The builder tests check quoting and filters on the real functions, with no stand-ins. The
live tests run the real queries against the catalog when ``INTAKE_CATALOG_DSN`` is set (the
Superindex container has it, with its password file) and are skipped elsewhere.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime

import pytest

from casebible_index.catalog_source import catalog_dsn
from casebible_index.message_search import MessageSearchRequest, pg_messages_sql, search_messages_pg
from casebible_index.pg_search import CHUNKS, VECTORS, chunks_sql, search_chunks_pg

VECTOR = [0.01] * 2048


def test_keyword_only_has_no_vector_list():
    sql = chunks_sql("parenting time", None, limit=5)
    assert f"FROM {CHUNKS} c" in sql
    assert VECTORS not in sql
    assert "websearch_to_tsquery('english', 'parenting time')" in sql
    assert "websearch_to_tsquery('simple', 'parenting time')" in sql
    assert sql.endswith("LIMIT 5")


def test_hybrid_fuses_both_lists():
    sql = chunks_sql("Katrina Kinzel", VECTOR, limit=10)
    assert "kw AS (" in sql and "nn AS (" in sql
    assert "::halfvec(2048)" in sql
    assert "UNION ALL" in sql


def test_quotes_are_doubled_and_nul_refused():
    sql = chunks_sql("Katrina's phone", None, limit=3)
    assert "'Katrina''s phone'" in sql
    with pytest.raises(ValueError):
        chunks_sql("a\x00b", None, limit=3)


def test_path_prefix_escapes_like_wildcards():
    sql = chunks_sql("x", None, limit=3, path_prefix="consignatio/a_b%c")
    assert "LIKE 'consignatio/a\\_b\\%c%' ESCAPE '\\'" in sql


def test_filtered_vector_list_looks_further():
    plain = chunks_sql("x", VECTOR, limit=10)
    filtered = chunks_sql("x", VECTOR, limit=10, document_type="pdf")
    assert "LIMIT 50)" in plain
    assert "LIMIT 500)" in filtered


def test_bad_vectors_are_refused():
    for vector in ([0.0] * 2048, [0.1] * 10, [float("nan")] + [0.1] * 2047):
        with pytest.raises(ValueError):
            chunks_sql("x", vector, limit=3)
    with pytest.raises(ValueError):
        chunks_sql("x", None, limit=3, use_keyword=False)


def test_message_sql_filters_and_utc_window():
    request = MessageSearchRequest(
        query="pick up",
        sender="Katrina Kinzel",
        platform="sms_backup_xml",
        direction="received",
        record_kind="message",
        after=datetime(2024, 11, 1, 5, 0, tzinfo=UTC),
        limit=7,
    )
    sql = pg_messages_sql(request)
    assert "sender = 'Katrina Kinzel'" in sql
    assert "source_format = 'sms_backup_xml'" in sql
    assert "direction = 'received'" in sql
    assert "record_kind = 'message'" in sql
    assert "sort_ts >= '2024-11-01 05:00:00'" in sql
    assert sql.endswith("LIMIT 7")


DSN = catalog_dsn() if os.environ.get("INTAKE_CATALOG_DSN") else ""
live = pytest.mark.skipif(not DSN, reason="needs INTAKE_CATALOG_DSN (Superindex container)")


@live
def test_live_keyword_chunks_find_mcl_722_27a():
    hits = search_chunks_pg(DSN, "parenting time", None, limit=10)
    assert 0 < len(hits) <= 10
    assert all(h.row["source_id"] and h.row["version_id"] and h.row["document_id"] for h in hits)
    assert any("Parenting" in (h.row["text"] or "") for h in hits)


@live
def test_live_messages_find_the_phone_number():
    response = search_messages_pg(DSN, MessageSearchRequest(query="8102689630", limit=5))
    assert response.hits
    assert all("8102689630" in (hit.body or "") for hit in response.hits)
