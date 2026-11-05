"""Exercise native mapping preservation against real DuckDB, without mocked stores."""

import io
import json

import duckdb
import pytest

from server.analysis.ai_context_native import NativeDecodeInvalid, iter_chatgpt_mapping

SOURCE = {
    key: f"synthetic-{key}"
    for key in (
        "source_occurrence_id",
        "source_version_id",
        "source_uri",
        "unit_id",
        "membership_revision",
        "processing_generation",
        "account_scope",
    )
}


def project(raw):
    """Run the decoder with actual DuckDB and an in-memory synthetic source stream."""
    with duckdb.connect(":memory:") as connection:
        return list(iter_chatgpt_mapping(io.BytesIO(raw), SOURCE, connection))


def test_all_slots_parts_and_original_pointers_survive():
    conversation = {
        "id": "conversation",
        "current_node": "other",
        "unknown": None,
        "mapping": {
            "a/~": {
                "parent": None,
                "children": ["other"],
                "message": {
                    "id": "native-id",
                    "author": {"role": "system"},
                    "create_time": None,
                    "content": {
                        "parts": ["", "  verbatim  ", {"text": "part"}, {"asset_pointer": "file://missing"}, 17, None]
                    },
                    "metadata": {"unknown": {"keep": True}},
                },
            },
            "other": {
                "parent": "a/~",
                "children": [],
                "message": {"id": "empty", "author": {"role": "assistant"}, "content": {"parts": []}},
            },
            "orphan": {"parent": "absent", "message": None},
            "cycle": {"parent": "cycle", "message": None},
            "null": None,
        },
    }
    raw = json.dumps([conversation], ensure_ascii=False).encode()
    rows = project(raw)
    assert len(rows) == 6
    assert json.loads(rows[0]["native_json"]) == conversation
    assert rows[0]["mapping_slot_count"] == 5
    nodes = {row["node_key"]: row for row in rows[1:]}
    assert {key: json.loads(row["native_node_json"]) for key, row in nodes.items()} == conversation["mapping"]
    assert nodes["a/~"]["native_json_pointer"] == "/0/mapping/a~1~0"
    assert nodes["a/~"]["native_message_id"] == "native-id"
    assert nodes["a/~"]["role"] == "system"
    assert nodes["a/~"]["part_count"] == 6
    assert nodes["a/~"]["text_part_count"] == 3
    assert nodes["null"]["record_status"] == "malformed_node"
    assert nodes["other"]["record_status"] == "message"
    assert all(row["source_version_id"] == SOURCE["source_version_id"] for row in rows)
    assert project(raw) == rows


def test_conversation_larger_than_read_block_and_unicode_bom():
    raw = ('\ufeff[ {"id":"é", "mapping":{}, "text":' + json.dumps("😀" * 70000, ensure_ascii=False) + "} ]").encode()
    rows = project(raw)
    assert len(rows) == 1
    assert json.loads(rows[0]["native_json"])["text"] == "😀" * 70000
    assert rows[0]["mapping_slot_count"] == 0


@pytest.mark.parametrize(
    "raw",
    [
        b'[{"mapping":{}},]',
        b'[{"mapping":{}}] trailing',
        b'[{"mapping":{}}',
        b'[{"mapping":{},"mapping":{}}]',
        b'[{"mapping":[]}]',
        b"{}",
    ],
)
def test_invalid_input_never_completes(raw):
    with pytest.raises(NativeDecodeInvalid):
        project(raw)


def test_provenance_required_before_reading():
    with duckdb.connect(":memory:") as connection, pytest.raises(NativeDecodeInvalid, match="references"):
        list(iter_chatgpt_mapping(io.BytesIO(b"[]"), {}, connection))
