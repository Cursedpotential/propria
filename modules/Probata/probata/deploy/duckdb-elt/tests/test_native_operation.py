"""Exercise the real DuckDB SQL and HTTP boundary with complete synthetic native graphs."""

import hashlib
import importlib.util
import json
import os
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

import pytest


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    token_file = tmp_path_factory.mktemp("native-operation") / "token"
    token_file.write_text("synthetic-devbox-token-for-native-operations-only")
    previous = os.environ.get("DUCKDB_ELT_TOKEN_FILE")
    os.environ["DUCKDB_ELT_TOKEN_FILE"] = str(token_file)
    try:
        path = Path(__file__).parents[1] / "server.py"
        spec = importlib.util.spec_from_file_location("native_elt_server_under_test", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        yield module
    finally:
        if previous is None:
            os.environ.pop("DUCKDB_ELT_TOKEN_FILE", None)
        else:
            os.environ["DUCKDB_ELT_TOKEN_FILE"] = previous


def test_memory_http_operations_match_retained_whole_export_sql_and_keep_native_graph(server):
    conversations = [
        {
            "id": "first",
            "title": "Native graph",
            "unknown": {"keep": [None, "😀"]},
            "mapping": {
                "null-slot": None,
                "root": {"parent": None, "children": ["orphan"], "message": None},
                "orphan": {
                    "parent": "missing",
                    "unknown": 7,
                    "message": {
                        "id": "m1",
                        "author": {"role": "assistant"},
                        "create_time": 0,
                        "content": {"parts": ["Keep exact text", {"text": "second part", "unknown": True}]},
                    },
                },
                "cycle": {
                    "parent": "cycle",
                    "message": {
                        "id": "tool1",
                        "author": {"role": "tool"},
                        "create_time": None,
                        "content": {"parts": ["Tool result"]},
                    },
                },
            },
        },
        {"id": "empty", "mapping": {}, "unknown": "preserved"},
        None,
    ]
    canonical = server.TEMPLATES["chatgpt_json_array"].replace(
        "SELECT content::JSON AS document FROM read_text('__PROPRIA_SOURCE_URL__')",
        "SELECT $native_document::JSON AS document",
    )
    with server.connect(memory_only=True) as connection:
        result = connection.execute(canonical, {"native_document": json.dumps(conversations, ensure_ascii=False)})
        columns = [c[0] for c in result.description]
        expected = [dict(zip(columns, r, strict=True)) for r in result.fetchall()]
    listener = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    thread = threading.Thread(target=listener.serve_forever, daemon=True)
    thread.start()
    actual = []
    direct = build_opener(ProxyHandler({}))
    try:
        for index, native in enumerate(conversations):
            body = json.dumps(
                {"native_document": json.dumps([native], ensure_ascii=False), "conversation_offset": index}
            ).encode()
            request = Request(
                f"http://127.0.0.1:{listener.server_port}/operations/native-chatgpt",
                data=body,
                headers={"Authorization": "Bearer " + server.TOKEN, "Content-Type": "application/json"},
            )
            with direct.open(request, timeout=180) as response:
                rows = [json.loads(line) for line in response]
            footer = rows.pop()
            assert footer["complete"] is True and footer["disk_staging"] is False
            assert footer["native_number_contract"] == "decimal-lexeme/v1"
            assert footer["count"] == len(rows)
            assert footer["input_sha256"] == hashlib.sha256(body).hexdigest()
            assert (
                footer["canonical_template_sha256"]
                == hashlib.sha256(server.TEMPLATES["chatgpt_json_array"].encode()).hexdigest()
            )
            actual.extend(item["record"] for item in rows)
    finally:
        listener.shutdown()
        listener.server_close()
        thread.join(timeout=5)
    assert [{k: v for k, v in row.items() if k != "native_number_lexemes"} for row in actual] == expected
    assert all(isinstance(row["native_number_lexemes"], dict) for row in actual)
    assert len(actual) == 7  # Three envelopes, including null, plus every one of four mapping slots.
    native_rows = [json.loads(row["native_metadata"]) for row in actual]
    assert native_rows[0]["source_row"]["unknown"] == {"keep": [None, "😀"]}
    by_slot = {r.get("mapping_key"): r["source_row"] for r in native_rows if "mapping_key" in r}
    assert by_slot["null-slot"] is None
    assert by_slot["orphan"]["parent"] == "missing"
    assert by_slot["orphan"]["message"]["create_time"] == 0
    assert by_slot["cycle"]["parent"] == "cycle"


def test_memory_connection_cannot_spill_source_data_to_disk(server):
    with server.connect(memory_only=True) as connection:
        assert connection.execute("SELECT current_setting('temp_directory')").fetchone()[0] == ""


def test_empty_export_retains_zero_rows_and_unknown_numeric_lexemes_survive(server):
    sql = server.native_operation_sql()
    with server.connect(memory_only=True) as connection:
        assert connection.execute(sql, {"native_document": "[]", "conversation_offset": 0}).fetchall() == []
        precise = "0.12345678901234567890123456789"
        large = "123456789012345678901234567890"
        document = '[{"id":"native","mapping":{},"unknown":{"precise":' + precise + ',"large":' + large + "}}]"
        result = connection.execute(sql, {"native_document": document, "conversation_offset": 0})
        columns = [column[0] for column in result.description]
        row = dict(zip(columns, result.fetchone(), strict=True))
        preserved = server.preserve_native_numbers(
            row, json.loads(document, parse_int=server.NumberLexeme, parse_float=server.NumberLexeme)
        )
        assert preserved["native_number_lexemes"]["/unknown/precise"] == precise
        assert large in preserved["stored_bytes"]


@pytest.mark.parametrize(
    "payload",
    [
        {"native_document": [], "conversation_offset": 0},
        {"native_document": "[]", "conversation_offset": True},
        {"native_document": "[]", "conversation_offset": -1},
        {"native_document": "[]", "conversation_offset": 0, "sql": "SELECT 1"},
    ],
)
def test_operation_refuses_arbitrary_sql_and_ambiguous_input(server, payload):
    with server.connect(memory_only=True) as connection, pytest.raises(ValueError):
        server.prepare_operation(connection, server.NATIVE_OPERATION, payload)
