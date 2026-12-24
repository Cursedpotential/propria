"""Exact typo search and one-scan page contract, with an isolated 4.1.5 fixture."""

import asyncio
import json
import os
import re
import subprocess
from collections import Counter

import pytest

from server.api import sms_routes


def test_fuzzy_candidates_and_native_fallback():
    variants = sms_routes._fuzzy_variants("helo")
    assert len(variants) == 333
    assert {"helo", "hello", "hel", "help", "hleo", "h3lo", "he_lo"} <= set(variants)
    assert "hexx" not in variants

    indexed = sms_routes._message_filters("sms_raw", None, None, "helo", "fuzzy")[0]
    scan = sms_routes._message_filters("sms_raw", None, None, "helo", "fuzzy", indexed=False)[0]
    assert 'body @@ "hello"' in indexed and 'parts.text @@ "hello"' in indexed
    assert indexed.endswith(scan) and "string::matches" in scan
    assert "string::similarity::fuzzy" not in indexed
    assert "text/plain" in scan and "application/smil" not in scan
    assert "(?-u:" in scan

    for query in ("h\u00e9lo", "hello world", "hi", "abcdefghijklmnop", "foo/bar"):
        assert not sms_routes._indexed_fuzzy_word(query)
        assert "@@" not in sms_routes._message_filters("sms_raw", None, None, query, "fuzzy")[0]
    # Non-ASCII query uses Unicode word matching, not the bounded ASCII gate.
    assert "(?-u:" not in sms_routes._fuzzy_pattern("h\u00e9lo")
    assert "\\x{2f}" in sms_routes._fuzzy_pattern("foo/bar")
    assert sms_routes._fuzzy_pattern("hi") == r"(?i)\b(?-u:hi)\b"


def test_single_scan_exact_window_contract():
    selection = "WHERE thread_key = 'one' AND string::matches(body, <regex> 'hello')"
    sql = sms_routes._single_scan_page(
        "sms_raw", "id, <int>date AS date_sort", selection, "date_sort DESC, id DESC", 200, 201
    )
    assert "array::len(ids) AS total" in sql
    assert "array::slice($parent.ids, 200..401)" in sql
    assert sql.count("FROM sms_raw") == 1
    assert sql.count(selection) == 1
    assert sql.count("ORDER BY date_sort DESC, id DESC") == 2


def test_packed_page_preserves_import_enrichment(monkeypatch):
    from server.analysis import message_sdk

    async def read(statements, config, *, window):
        assert statements[0] == "SELECT synthetic;"
        assert statements[1].startswith("SELECT run_id,")
        return [[{"rows": [{"id": "sms_raw:fixture"}], "total": 353}], []]

    monkeypatch.setattr(message_sdk, "read_message_sdk", read)
    monkeypatch.setattr(sms_routes, "_analysis_config", lambda: None)
    rows, count = asyncio.run(sms_routes._message_sql("SELECT synthetic;", packed_page=True))
    assert rows == [{"id": "sms_raw:fixture", "xml_files": []}]
    assert count == [353]


@pytest.mark.skipif(not os.getenv("PROPRIA_TEST_SURREAL_415_BIN"), reason="requires isolated SurrealDB 4.1.5 CLI")
def test_real_415_fuzzy_bitmap_and_exact_windows():
    binary = os.environ["PROPRIA_TEST_SURREAL_415_BIN"]
    assert subprocess.check_output([binary, "version"], text=True).startswith("4.1.5")
    queries = [
        "DEFINE TABLE sms_raw SCHEMALESS;",
        "DEFINE TABLE message SCHEMALESS;",
        "DEFINE ANALYZER case_text TOKENIZERS BLANK,CLASS,PUNCT FILTERS LOWERCASE,ASCII,SNOWBALL(ENGLISH);",
        "DEFINE INDEX sms_raw_body_fts ON sms_raw FIELDS body FULLTEXT ANALYZER case_text BM25;",
        "DEFINE INDEX sms_raw_parts_fts ON sms_raw FIELDS parts.text FULLTEXT ANALYZER case_text BM25;",
    ]
    # 350 exact/insert matches plus three distinct one-edit examples. The
    # 353rd row must appear on the second page, not disappear due to slicing.
    rows = [{"body": "hello there", "date": i, "thread_key": "one"} for i in range(350)]
    rows += [
        {"body": "hleo", "date": 350, "thread_key": "one"},
        {"body": "help", "date": 351, "thread_key": "one"},
        {"parts": [{"ct": "text/plain", "text": "hel"}], "date": 352, "thread_key": "one"},
        {"body": "h e l o", "date": 353, "thread_key": "one"},
        {"body": "hexx", "date": 354, "thread_key": "one"},
        {"body": "shello", "date": 355, "thread_key": "one"},
        {"parts": [{"ct": "application/smil", "text": "hello"}], "date": 356, "thread_key": "one"},
        {"body": "hello", "date": 357, "thread_key": "two"},
        {"body": "h\u00e9lo", "date": 358, "thread_key": "one"},
    ]
    queries.append("INSERT INTO sms_raw " + json.dumps(rows, ensure_ascii=False) + " RETURN NONE;")
    queries.append("CREATE message:unicode SET body = 'cafe'; CREATE message:other SET body = 'distant';")
    indexed = sms_routes._message_filters("sms_raw", None, None, "helo", "fuzzy")[0]
    scan = sms_routes._message_filters("sms_raw", None, None, "helo", "fuzzy", indexed=False)[0]
    unicode = sms_routes._message_filters("message", None, None, "caf\u00e9", "fuzzy")[0]
    predicate = f"WHERE thread_key='one' AND {indexed}"
    columns, order = "id, <int>date AS date_sort", "date_sort DESC, id DESC"
    first = sms_routes._single_scan_page("sms_raw", columns, predicate, order, 0, 200).rstrip(";")
    second = sms_routes._single_scan_page("sms_raw", columns, predicate, order, 200, 200).rstrip(";")
    queries.append(
        f"RETURN {{fixture: {{first: ({first}), second: ({second}), "
        f"scan: (SELECT {columns} FROM sms_raw WHERE thread_key='one' AND {scan} ORDER BY {order}), "
        f"plan: (SELECT id FROM sms_raw WHERE {indexed} EXPLAIN), "
        f"addressed_plan: (SELECT id FROM sms_raw {predicate} EXPLAIN), "
        f"unicode: (SELECT VALUE id FROM message WHERE {unicode})}}}};"
    )
    result = subprocess.run(
        [
            binary,
            "sql",
            "--endpoint",
            "mem://",
            "--namespace",
            "synthetic",
            "--database",
            "fuzzy",
            "--json",
            "--hide-welcome",
        ],
        input="\n".join(queries) + "\n",
        text=True,
        capture_output=True,
        timeout=120,
        check=True,
    )
    actual = []
    for line in result.stdout.splitlines():
        try:
            data = json.loads(line)
        except ValueError:
            continue
        for item in data if isinstance(data, list) else [data]:
            if isinstance(item, dict) and "fixture" in item:
                actual.append(item["fixture"])
    assert len(actual) == 1, result.stdout[-2500:]
    actual = actual[0]
    first, second = actual["first"][0], actual["second"][0]
    assert first["total"] == second["total"] == 353, (first["total"], second["total"])
    assert len(first["rows"]) == 200 and len(second["rows"]) == 153, (len(first["rows"]), len(second["rows"]))
    assert first["rows"] + second["rows"] == actual["scan"], "paged record IDs differed from the full scan"
    assert len({row["id"] for row in actual["scan"]}) == 353
    assert [row["date_sort"] for row in actual["scan"]] == list(range(352, -1, -1))
    assert actual["unicode"] == ["message:unicode"], actual["unicode"]
    operators = Counter(re.findall(r'"operator":\s*"([^"]+)"', json.dumps(actual["plan"])))
    assert operators.get("BitmapFullTextScan") and not operators.get("TableScan"), operators
    addressed = Counter(re.findall(r'"operator":\s*"([^"]+)"', json.dumps(actual["addressed_plan"])))
    assert (addressed.get("BitmapFullTextScan") or addressed.get("UnionIndexScan")) and not addressed.get(
        "TableScan"
    ), addressed
