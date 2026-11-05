"""Build sealed native ChatGPT Delta tables in an isolated worker directory."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, BinaryIO

from server.analysis.ai_context_native import NativeDecodeInvalid, iter_chatgpt_mapping

_SOURCE_COLUMNS = """
    source_occurrence_id VARCHAR, source_version_id VARCHAR, source_uri VARCHAR,
    unit_id VARCHAR, membership_revision VARCHAR, processing_generation VARCHAR,
    account_scope VARCHAR, conversation_index BIGINT, native_conversation_id VARCHAR
"""
_SOURCE_FIELDS = """
    row->>'source_occurrence_id', row->>'source_version_id', row->>'source_uri',
    row->>'unit_id', row->>'membership_revision', row->>'processing_generation',
    row->>'account_scope', (row->>'conversation_index')::BIGINT, row->>'native_conversation_id'
"""
_TABLES = {
    "conversations": (
        "native_json_pointer VARCHAR, title VARCHAR, current_node VARCHAR, mapping_slot_count BIGINT, native_json VARCHAR",
        """row->>'native_json_pointer', row->>'title', row->>'current_node',
        (row->>'mapping_slot_count')::BIGINT, row->>'native_json'""",
        "WHERE row->>'record_kind' = 'conversation'",
    ),
    "mapping_nodes": (
        """native_json_pointer VARCHAR, node_key VARCHAR, native_message_id VARCHAR, role VARCHAR,
        parent_json VARCHAR, children_json VARCHAR, native_time_json VARCHAR, record_status VARCHAR,
        native_message_pointer VARCHAR, native_node_json VARCHAR, attachment_resolution VARCHAR""",
        """row->>'native_json_pointer', row->>'node_key', row->>'native_message_id', row->>'role',
        row->>'parent_json', row->>'children_json', row->>'native_time_json', row->>'record_status',
        row->>'native_message_pointer', row->>'native_node_json', row->>'attachment_resolution'""",
        "WHERE row->>'record_kind' = 'mapping_node'",
    ),
    "message_parts": (
        """native_message_pointer VARCHAR, native_json_pointer VARCHAR, node_key VARCHAR,
        part_index BIGINT, native_part_json VARCHAR, body VARCHAR""",
        """row->>'native_message_pointer', (row->>'native_message_pointer') || '/content/parts/' || part.key,
        row->>'node_key', part.key::BIGINT, part.value::VARCHAR,
        CASE WHEN json_type(part.value) = 'VARCHAR' THEN json_extract_string(part.value, '$')
             WHEN json_type(json_extract(part.value, '$.text')) = 'VARCHAR' THEN json_extract_string(part.value, '$.text')
        END""",
        """CROSS JOIN LATERAL json_each(CASE
            WHEN json_type(json_extract((row->>'content_json')::JSON, '$.parts')) = 'ARRAY'
            THEN json_extract((row->>'content_json')::JSON, '$.parts') ELSE json_array() END) part
        WHERE row->>'record_status' = 'message'""",
    ),
}


def stage_chatgpt_delta(
    stream: BinaryIO, source: dict[str, str], directory: Path, connection: Any
) -> dict[str, dict[str, int]]:
    """Seal a fully decoded export as local append-only Delta tables and return their counts and versions.

    Inputs: exact-version binary stream, native source pins, a new empty caller-owned
    worker directory, and an isolated DuckDB connection with Delta loaded. Output:
    table names and verified local snapshot versions. Effects: writes only local
    staging files and a temporary DuckDB relation. Pick before upload. Publish only
    a successfully returned generation and verify its objects independently after upload.
    """
    directory = directory.resolve(strict=True)
    if not directory.is_dir() or any(directory.iterdir()):
        raise ValueError("Native Delta staging requires an empty worker directory")
    # Stage the complete stream before writing any publishable table. The decoder
    # can fail on trailing bytes, so an early row must never establish completeness.
    connection.execute("CREATE TEMP TABLE native_input(row JSON)")
    rows: list[str] = []
    conversations = 0
    # Keep the decoder's active query separate from staging inserts.
    with connection.cursor() as decoder:
        for row in iter_chatgpt_mapping(stream, source, decoder):
            rows.append(json.dumps(row, ensure_ascii=False, allow_nan=False))
            conversations += row["record_kind"] == "conversation"
            if len(rows) == 256:
                connection.execute("INSERT INTO native_input SELECT unnest(?)::JSON", [rows])
                rows.clear()
    if rows:
        connection.execute("INSERT INTO native_input SELECT unnest(?)::JSON", [rows])
    if not conversations:
        raise NativeDecodeInvalid("ChatGPT export has no native conversations")

    result = {}
    for name, (columns, fields, suffix) in _TABLES.items():
        uri = (directory / name).as_uri().replace("'", "''")
        connection.execute(f"ATTACH '{uri}' AS {name} (TYPE delta)")
        connection.execute(
            f"CREATE TABLE {name}.{name} ({_SOURCE_COLUMNS}, {columns}) WITH ('delta.appendOnly' = 'true')"
        )
        expected = connection.execute(f"SELECT count(*) FROM native_input {suffix}").fetchone()[0]
        if expected:
            connection.execute(
                f"INSERT INTO {name}.{name} SELECT {_SOURCE_FIELDS}, {fields} FROM native_input {suffix}"
            )
        version = 1 if expected else 0
        actual = connection.execute(
            "SELECT count(*) FROM delta_scan(?, version => ?)", [(directory / name).as_uri(), version]
        ).fetchone()[0]
        if actual != expected:
            raise NativeDecodeInvalid(f"Local Delta snapshot coverage differs for {name}")
        result[name] = {"rows": actual, "delta_version": version}
    return result
