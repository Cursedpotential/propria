"""Extract native AI text fields with bounded in-memory DuckDB projections.

Inputs: original UTF-8 JSON and a native format. Outputs: literal fields and
JSON pointers; effects: one ephemeral DuckDB connection, no PostgreSQL or files.
Pick for the context decode Activity. Projection CTEs reuse the source-native
semantics of engine/postgres/elt_templates/chatgpt_json_array_v2.sql and
claude_ai_export_json_v1.sql; original bytes remain the byte-identity authority.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any, BinaryIO


class NativeDecodeInvalid(ValueError):
    """Reject an unsupported or ambiguous native shape without parser fallback.

    Inputs: safe reason. Output: permanent decode error; effects: none. Pick
    instead of silently changing decoder or selecting a guessed conversation.
    """


_CONVERSATIONS = """
WITH document AS (SELECT ?::JSON AS value), conversations AS (
 SELECT try_cast(entry.key AS BIGINT) AS ci, entry.value AS conversation,
 CASE WHEN json_type(document.value)='ARRAY' THEN '/' || entry.key
      WHEN json_type(json_extract(document.value,'$.conversations'))='ARRAY'
      THEN '/conversations/' || entry.key ELSE '' END AS pointer
 FROM document,json_each(CASE WHEN json_type(document.value)='ARRAY' THEN document.value
 WHEN json_type(json_extract(document.value,'$.conversations'))='ARRAY'
 THEN json_extract(document.value,'$.conversations')
 WHEN json_type(document.value)='OBJECT' THEN json_array(document.value)
 ELSE error('native source requires conversations') END) entry
)
"""

_CHATGPT = (
    _CONVERSATIONS
    + """
SELECT ci,pointer,
 coalesce(json_extract_string(conversation,'$.conversation_id'),
          json_extract_string(conversation,'$.id'),json_extract_string(conversation,'$.uuid')) AS conversation_id,
 coalesce(json_extract_string(conversation,'$.title'),json_extract_string(conversation,'$.name')) AS title,
 json_extract_string(conversation,'$.current_node') AS current_node,
 node.key AS node_key,json_extract_string(node.value,'$.parent') AS parent,
 json_type(node.value) AS node_type,
 json_extract_string(node.value,'$.message.author.role') AS role,
 json_extract(node.value,'$.message.create_time')::VARCHAR AS native_time,
 try_cast(part.key AS BIGINT) AS part_index,
 CASE WHEN json_type(part.value)='VARCHAR' THEN json_extract_string(part.value,'$')
      WHEN json_type(json_extract(part.value,'$.text'))='VARCHAR'
      THEN json_extract_string(part.value,'$.text') END AS body,
 CASE WHEN json_type(part.value)='OBJECT' THEN '/text' ELSE '' END AS part_suffix
FROM conversations
LEFT JOIN LATERAL json_each(CASE WHEN json_type(json_extract(conversation,'$.mapping'))='OBJECT'
 THEN json_extract(conversation,'$.mapping') ELSE error('ChatGPT requires mapping') END) node ON true
LEFT JOIN LATERAL json_each(CASE WHEN json_type(json_extract(node.value,'$.message.content.parts'))='ARRAY'
 THEN json_extract(node.value,'$.message.content.parts') ELSE json_array() END) part ON true
ORDER BY ci,node_key,part_index
"""
)

_CLAUDE = (
    _CONVERSATIONS
    + """
SELECT ci,pointer,
 coalesce(json_extract_string(conversation,'$.conversation_id'),json_extract_string(conversation,'$.id'),
          json_extract_string(conversation,'$.uuid')) AS conversation_id,
 coalesce(json_extract_string(conversation,'$.title'),json_extract_string(conversation,'$.name')) AS title,
 try_cast(message.key AS BIGINT) AS message_index,
 coalesce(json_extract_string(message.value,'$.uuid'),json_extract_string(message.value,'$.id')) AS message_id,
 json_extract_string(message.value,'$.sender') AS role,
 json_extract(message.value,'$.created_at')::VARCHAR AS native_time,
 part.key AS part_index,
 CASE WHEN json_type(json_extract(message.value,'$.text'))='VARCHAR'
           AND json_extract_string(message.value,'$.text')<>'' THEN '/text'
      ELSE '/content/' || part.key || '/text' END AS field_pointer,
 CASE WHEN json_type(json_extract(message.value,'$.text'))='VARCHAR'
           AND json_extract_string(message.value,'$.text')<>'' THEN json_extract_string(message.value,'$.text')
      WHEN json_extract_string(part.value,'$.type')='text'
           AND json_type(json_extract(part.value,'$.text'))='VARCHAR'
      THEN json_extract_string(part.value,'$.text') END AS body
FROM conversations
LEFT JOIN LATERAL json_each(CASE WHEN json_type(json_extract(conversation,'$.chat_messages'))='ARRAY'
 THEN json_extract(conversation,'$.chat_messages') ELSE error('Claude requires chat_messages') END) message ON true
LEFT JOIN LATERAL json_each(CASE WHEN json_type(json_extract(message.value,'$.text'))='VARCHAR'
 AND json_extract_string(message.value,'$.text')<>'' THEN json_array(NULL)
 WHEN json_type(json_extract(message.value,'$.content'))='ARRAY'
 THEN json_extract(message.value,'$.content') ELSE json_array() END) part ON true
ORDER BY ci,message_index,try_cast(part_index AS BIGINT)
"""
)


def _pointer(value: str) -> str:
    """Escape a literal native key for a JSON pointer.

    Inputs: mapping key. Output: escaped segment; effects: none. Pick before
    appending DuckDB-projected mapping identifiers to source coordinates.
    """
    return value.replace("~", "~0").replace("/", "~1")


# Preserve every mapping slot, following engine/postgres/elt_templates/chatgpt_json_array_v2.sql.
# This projection deliberately does not walk current_node or reuse ChatMiner display rows.
_CHATGPT_MAPPING = """
WITH conversation AS (SELECT ?::JSON AS value)
SELECT node.key AS node_key, node.value::VARCHAR AS native_node_json,
 json_extract_string(node.value, '$.message.id') AS native_message_id,
 json_extract_string(node.value, '$.message.author.role') AS role,
 json_extract(node.value, '$.parent')::VARCHAR AS parent_json,
 json_extract(node.value, '$.children')::VARCHAR AS children_json,
 json_extract(node.value, '$.message.create_time')::VARCHAR AS native_time_json,
 json_extract(node.value, '$.message.content')::VARCHAR AS content_json,
 CASE WHEN json_type(node.value) != 'OBJECT' THEN 'malformed_node'
      WHEN json_type(json_extract(node.value, '$.message')) = 'OBJECT' THEN 'message'
      WHEN json_extract(node.value, '$.message') IS NULL
        OR json_type(json_extract(node.value, '$.message')) = 'NULL' THEN 'structural_node'
      ELSE 'malformed_message' END AS record_status
FROM conversation, json_each(json_extract(value, '$.mapping')) node
"""


def _array_documents(stream: BinaryIO) -> Iterator[tuple[int, str, dict[str, Any]]]:
    """Stream a native JSON array one conversation at a time, retaining its original JSON text.

    Input: caller-owned UTF-8 binary stream. Output: index, raw JSON and decoded value.
    Effects: reads the stream only; never closes it or writes files. Pick for export-sized
    inputs; memory scales with the largest conversation, not the entire export. Malformed
    trailing input raises after provisional rows, so callers must not publish before EOF.
    """
    import codecs

    decoder = codecs.getincrementaldecoder("utf-8-sig")()
    parser = json.JSONDecoder()
    buffer, eof = "", False

    def fill() -> None:
        nonlocal buffer, eof
        block = stream.read(65536)
        eof = not block
        try:
            buffer += decoder.decode(block, final=eof)
        except UnicodeDecodeError:
            raise NativeDecodeInvalid("ChatGPT export is not valid UTF-8") from None

    def nonblank() -> None:
        nonlocal buffer
        buffer = buffer.lstrip()
        while not buffer and not eof:
            fill()
            buffer = buffer.lstrip()

    nonblank()
    if not buffer.startswith("["):
        raise NativeDecodeInvalid("ChatGPT export requires a native conversation array")
    buffer = buffer[1:]
    index = 0
    after_comma = False
    while True:
        nonblank()
        if buffer.startswith("]"):
            if after_comma:
                raise NativeDecodeInvalid("ChatGPT export has a trailing comma")
            buffer = buffer[1:]
            nonblank()
            if buffer:
                raise NativeDecodeInvalid("ChatGPT export has trailing content")
            return
        while True:
            try:
                value, end = parser.raw_decode(buffer)
                break
            except json.JSONDecodeError:
                if eof:
                    raise NativeDecodeInvalid(f"Malformed ChatGPT conversation at /{index}") from None
                fill()
        if not isinstance(value, dict) or not isinstance(value.get("mapping"), dict):
            raise NativeDecodeInvalid(f"ChatGPT conversation /{index} requires an object mapping")

        # Duplicate keys cannot be represented by a mapping without loss. Retain source
        # and report the ambiguity rather than silently publishing the last value.
        def unique(pairs: list[tuple[str, Any]], conversation_index: int = index) -> dict[str, Any]:
            result: dict[str, Any] = {}
            for key, item in pairs:
                if key in result:
                    raise NativeDecodeInvalid(f"Duplicate JSON key in ChatGPT conversation /{conversation_index}")
                result[key] = item
            return result

        raw = buffer[:end]
        json.loads(raw, object_pairs_hook=unique)
        yield index, raw, value
        buffer = buffer[end:]
        index += 1
        nonblank()
        if buffer.startswith(","):
            buffer = buffer[1:]
            after_comma = True
        elif buffer.startswith("]"):
            after_comma = False
        else:
            raise NativeDecodeInvalid(f"Expected comma or array end after conversation /{index - 1}")


def iter_chatgpt_mapping(stream: BinaryIO, source: dict[str, str], connection: Any) -> Iterator[dict[str, Any]]:
    """Decode every native ChatGPT mapping slot with exact source pointers through DuckDB.

    Inputs: caller-owned binary export stream, immutable source/occurrence, unit, membership,
    generation and account-scope references, and a caller-owned DuckDB connection. Output:
    provisional conversation and mapping-node rows with ordered native content and loss counts.
    Effects: reads stream and executes SELECTs only; no catalog, table, hash or model writes.
    Pick over project_records for durable all-branch export preparation; the latter remains
    the active-path text consumer. Exhaust this iterator successfully before publishing a batch.
    """
    required = (
        "source_occurrence_id",
        "source_version_id",
        "source_uri",
        "unit_id",
        "membership_revision",
        "processing_generation",
        "account_scope",
    )
    if any(not isinstance(source.get(key), str) or not source[key].strip() for key in required):
        raise NativeDecodeInvalid(
            "Native export requires explicit source, unit, generation and account-scope references"
        )
    provenance = {key: source[key] for key in required}
    for index, raw, conversation in _array_documents(stream):
        pointer = f"/{index}"
        mapping = conversation["mapping"]
        common = {
            **provenance,
            "conversation_index": index,
            "native_conversation_id": conversation.get("conversation_id", conversation.get("id")),
            "context_only": True,
        }
        yield {
            **common,
            "record_kind": "conversation",
            "native_json_pointer": pointer,
            "native_json": raw,
            "mapping_slot_count": len(mapping),
            "current_node": conversation.get("current_node"),
            "title": conversation.get("title"),
        }
        query = connection.execute(_CHATGPT_MAPPING, [raw])
        columns = [column[0] for column in query.description]
        emitted = 0
        while rows := query.fetchmany(256):
            for values in rows:
                node = dict(zip(columns, values))
                key = node["node_key"]
                node_pointer = f"{pointer}/mapping/{_pointer(key)}"
                content = json.loads(node["content_json"]) if node["content_json"] is not None else None
                parts = content.get("parts") if isinstance(content, dict) else None
                node["part_count"] = len(parts) if isinstance(parts, list) else 0
                node["text_part_count"] = (
                    sum(
                        isinstance(part, str) or (isinstance(part, dict) and isinstance(part.get("text"), str))
                        for part in parts
                    )
                    if isinstance(parts, list)
                    else 0
                )
                yield {
                    **common,
                    **node,
                    "record_kind": "mapping_node",
                    "native_json_pointer": node_pointer,
                    "native_message_pointer": node_pointer + "/message" if node["record_status"] == "message" else None,
                    "attachment_resolution": "not_attempted",
                }
                emitted += 1
        if emitted != len(mapping):
            raise NativeDecodeInvalid(f"Native mapping coverage mismatch at {pointer}")


def project_records(raw: bytes, source_format: str, maximum: int) -> list[dict[str, Any]]:
    """Project native JSON fields through DuckDB and order the explicit active path.

    Inputs: bounded original bytes, ChatGPT/Claude format and record ceiling.
    Output: exact text-field records; effects: ephemeral DuckDB only. Pick before
    chunking; malformed SQL/source fails closed without a Python JSON fallback.
    """
    import duckdb

    if source_format not in {"chatgpt", "claude"}:
        raise NativeDecodeInvalid("native JSON format is unsupported")
    if len(raw) > 32 << 20 or not 0 < maximum <= 1024:
        raise NativeDecodeInvalid("native JSON exceeds decode bounds")
    try:
        text = raw.decode("utf-8-sig")
        with duckdb.connect(
            ":memory:", config={"threads": 2, "memory_limit": "256MB", "enable_external_access": "false"}
        ) as connection:
            query = connection.execute(_CHATGPT if source_format == "chatgpt" else _CLAUDE, [text])
            names = [column[0] for column in query.description]
            native = [dict(zip(names, row)) for row in query.fetchmany(32769)]
            if len(native) > 32768:
                raise NativeDecodeInvalid("native projection exceeds field bound")
    except NativeDecodeInvalid:
        raise
    except (UnicodeError, duckdb.Error):
        raise NativeDecodeInvalid("native DuckDB projection rejected source shape") from None
    records = []
    grouped: dict[int, list[dict[str, Any]]] = {}
    for row in native:
        grouped.setdefault(row["ci"], []).append(row)
    for ci, rows in grouped.items():
        ordered: list[tuple[int, dict[str, Any]]] = []
        if source_format == "chatgpt":
            nodes: dict[str, list[dict[str, Any]]] = {}
            for row in rows:
                if row["node_key"] is None:
                    raise NativeDecodeInvalid("ChatGPT active path is incomplete")
                nodes.setdefault(row["node_key"], []).append(row)
            current = rows[0]["current_node"]
            if current is not None and current not in nodes:
                raise NativeDecodeInvalid("ChatGPT explicit active path is incomplete")
            if current not in nodes:
                parents = {items[0]["parent"] for items in nodes.values()}
                leaves = [key for key in nodes if key not in parents]
                if len(leaves) != 1:
                    raise NativeDecodeInvalid("ChatGPT active path is ambiguous")
                current = leaves[0]
            selected, seen = [], set()
            while current is not None:
                if current in seen or current not in nodes or nodes[current][0]["node_type"] != "OBJECT":
                    raise NativeDecodeInvalid("ChatGPT active path is incomplete")
                seen.add(current)
                selected.append(nodes[current])
                current = nodes[current][0]["parent"]
            for mi, items in enumerate(reversed(selected)):
                ordered.extend((mi, row) for row in items)
        else:
            ordered = [(row["message_index"], row) for row in rows]
        for mi, row in ordered:
            body = row["body"]
            if not body:
                continue
            if source_format == "chatgpt":
                pointer = f"{row['pointer']}/mapping/{_pointer(row['node_key'])}/message/content/parts/{row['part_index']}{row['part_suffix']}"
                message_id = row["node_key"]
            else:
                pointer = f"{row['pointer']}/chat_messages/{mi}{row['field_pointer']}"
                message_id = row["message_id"]
            records.append(
                {
                    "conversation_index": ci,
                    "conversation_id": row["conversation_id"],
                    "conversation_title": row["title"],
                    "record_id": pointer,
                    "native_message_index": mi,
                    "native_message_id": message_id,
                    "role": row["role"],
                    "native_time": json.loads(row["native_time"]) if row["native_time"] else None,
                    "native_json_pointer": pointer,
                    "body": body,
                    "source_span": {"start": 0, "end": len(body), "unit": "unicode_codepoint"},
                }
            )
            if len(records) > maximum:
                raise NativeDecodeInvalid("native text fields exceed record bound")
    if not records:
        raise NativeDecodeInvalid("native export contains no supported text fields")
    return records
