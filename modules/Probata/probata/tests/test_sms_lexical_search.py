"""Lexical query contract with a real optional SurrealDB 4.0.1 memory fixture."""

import asyncio
import json
import os
import subprocess
import tomllib
from pathlib import Path

import pytest
from fastapi import HTTPException

from server.api import sms_routes


def test_raw_indexed_and_explicit_fallback_query_contract():
    standard = sms_routes._message_filters("sms_raw", None, None, "blue fox")[0]
    assert 'body @1@ "blue fox"' in standard
    assert 'parts.text @2@ "blue fox"' in standard
    assert "search::analyze('case_text'" in standard and "text/plain" in standard
    literal = sms_routes._message_filters("sms_raw", None, None, "blue fox", "literal")[0]
    fallback = sms_routes._message_filters("sms_raw", None, None, "blue fox", indexed=False)[0]
    assert literal == fallback and "string::contains" in literal and "text/plain" in literal
    assert "string::matches" in sms_routes._message_filters("sms_raw", None, None, "blue fox", "fuzzy")[0]
    assert sms_routes._message_filters("message", None, None, "blue fox") == ['body @1@ "blue fox"']
    assert "string::contains" in sms_routes._message_filters("message", None, None, "blue fox", "literal")[0]
    score = sms_routes._lexical_score("sms_raw", "blue fox", "bm25")
    assert "search::score(1)" in score and "search::score(2)" in score and "text/plain" in score
    assert sms_routes._search_order("relevance", "date_sort", score) == "lexical_score DESC, date_sort, id"
    assert sms_routes._search_order("desc", "date_sort", score) == "date_sort DESC, id DESC"
    with pytest.raises(HTTPException):
        sms_routes._search_order("relevance", "date_sort", None)


def test_search_backend_checks_live_ready_state(monkeypatch):
    states = ["ready", "started"]
    calls = []

    async def sql(*queries):
        calls.append(queries)
        if queries[0].startswith("INFO FOR TABLE"):
            return [{"indexes": {"sms_raw_body_fts": "exists", "sms_raw_parts_fts": "exists"}}]
        return [{"building": {"status": status}} for status in states]

    monkeypatch.setattr(sms_routes, "_sql", sql)

    def run(table, q, mode):
        return asyncio.run(sms_routes._search_backend(table, q, mode))

    assert run("sms_raw", "word", "standard") == "literal_fallback"
    states[1] = "ready"
    assert run("sms_raw", "word", "standard") == "bm25"
    assert calls[-1] == ("INFO FOR INDEX sms_raw_body_fts ON sms_raw;", "INFO FOR INDEX sms_raw_parts_fts ON sms_raw;")
    assert run("sms_raw", "word", "fuzzy") == "fuzzy_indexed"
    states[1] = "started"
    assert run("sms_raw", "word", "fuzzy") == "fuzzy"
    assert run("sms_raw", "two words", "fuzzy") == "fuzzy"
    assert run("message", "word", "standard") == "bm25"
    assert run("sms_raw", "", "standard") is None


@pytest.mark.skipif(not os.getenv("PROPRIA_TEST_SURREAL_BIN"), reason="requires explicit isolated SurrealDB CLI binary")
def test_real_401_index_build_and_mms_explain():
    binary = os.environ["PROPRIA_TEST_SURREAL_BIN"]
    version = subprocess.check_output([binary, "version"], text=True)
    assert version.startswith("4.0.1")
    rollouts = Path(__file__).resolve().parents[1] / "sql/surreal/analysis-main/database/rollouts"
    manifest_path = rollouts / "20261224213404__raw_message_fulltext.toml"
    manifest = tomllib.loads(manifest_path.read_text())
    frozen = rollouts / manifest["id"]
    setup = ["DEFINE ANALYZER case_text TOKENIZERS BLANK,CLASS,PUNCT FILTERS LOWERCASE,ASCII,SNOWBALL(ENGLISH);"]
    for table in ("sms_raw", "katrina_sms_raw", "facebook_raw", "imessage_raw", "google_voice_raw", "textnow_raw"):
        setup.append(f"DEFINE TABLE {table} SCHEMALESS;")
        if table != "sms_raw":
            setup.append(f"CREATE {table}:fixture SET body='blue fox', parts=[{{ct:'text/plain',text:'blue fox'}}];")
    setup.extend(
        [
            "CREATE sms_raw:body SET body='blue fox',date_sort=1,thread_key='one';",
            "CREATE sms_raw:mms SET parts=[{ct:'text/plain',text:'blue fox'}],date_sort=2,thread_key='one';",
            "CREATE sms_raw:smil SET parts=[{ct:'application/smil',text:'blue fox'}],date_sort=3,thread_key='one';",
            "CREATE sms_raw:both SET body='blue fox',parts=[{ct:'text/plain',text:'blue fox'}],date_sort=4,thread_key='one';",
            "CREATE sms_raw:attachment SET parts=[{ct:'image/jpeg'}],date_sort=5,thread_key='one';",
            "CREATE sms_raw:other SET body='blue fox',date_sort=6,thread_key='two';",
        ]
    )
    for step in manifest["steps"]:
        if step["phase"] == "start":
            for entry in step.get("files", []):
                # SurrealKit sends a whole frozen file as a query request.
                # The CLI submits one input line per request: preserve all
                # top-level statements in the same request for this proof.
                lines = (frozen / entry["path"]).read_text().splitlines()
                setup.append(" ".join(line for line in lines if not line.lstrip().startswith("--")))
            if step["kind"] in {"run_sql", "assert_sql"}:
                setup.append(" ".join(step["sql"].splitlines()))
    predicate = sms_routes._message_filters("sms_raw", None, None, "blue fox")[0]
    score = sms_routes._lexical_score("sms_raw", "blue fox", "bm25")
    fallback = sms_routes._message_filters("sms_raw", None, None, "blue fox", indexed=False)[0]
    setup.extend(
        [
            f"RETURN {{lexical_fixture: {{hits: (SELECT VALUE id FROM sms_raw WHERE thread_key='one' AND {predicate} ORDER BY id), "
            f"literal_hits: (SELECT VALUE id FROM sms_raw WHERE thread_key='one' AND {fallback} ORDER BY id), "
            f"count: (SELECT VALUE count() FROM sms_raw WHERE thread_key='one' AND {predicate} GROUP ALL), "
            f"ranked: (SELECT id, date_sort, {score} AS lexical_score FROM sms_raw WHERE thread_key='one' AND {predicate} "
            "ORDER BY lexical_score DESC, date_sort, id LIMIT 2), "
            f"plan: (SELECT id FROM sms_raw WHERE {predicate} EXPLAIN)}}}};",
        ]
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
            "fixture",
            "--json",
            "--hide-welcome",
        ],
        input="\n".join(setup) + "\n",
        text=True,
        capture_output=True,
        timeout=180,
        check=True,
    )
    assert "Parse error" not in result.stdout + result.stderr
    matches = []
    for line in result.stdout.splitlines():
        try:
            data = json.loads(line)
        except ValueError:
            continue
        for item in data if isinstance(data, list) else [data]:
            if isinstance(item, dict) and "lexical_fixture" in item:
                matches.append(item["lexical_fixture"])
    assert len(matches) == 1, result.stdout[-4000:]
    actual = matches[0]
    assert actual["hits"] == actual["literal_hits"] == ["sms_raw:body", "sms_raw:both", "sms_raw:mms"]
    assert actual["count"] == [3]
    assert len(actual["ranked"]) == 2 and all(row["lexical_score"] > 0 for row in actual["ranked"])
    plan = json.dumps(actual["plan"])
    assert "BitmapFullTextScan" in plan and "sms_raw_body_fts" in plan and "sms_raw_parts_fts" in plan
    assert "TableScan" not in plan
