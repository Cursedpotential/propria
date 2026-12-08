import asyncio
from io import BytesIO

import pytest
from fastapi import HTTPException

from server.studio.chat_passage_source import (
    ApprovedChatSource,
    ChatPassageSource,
    _applied,
    _source_conversations,
    _source_map,
    _turns,
)


def test_claude_trimmed_multipart_offsets_and_statement_time():
    doc = {"chat_messages": [{"uuid": "turn", "sender": "human", "created_at": "2026-01-01T12:00:00Z",
                               "content": [{"type": "text", "text": "  abc"},
                                           {"type": "image"}, {"type": "text", "text": "🌈x  "}]}]}
    turn = _turns(doc, "/0")["turn"]
    out = _source_map(turn, "abc\n🌈x", 1, 5, 3, "c")
    assert [(p["start"], p["end"], p["turn_start"], p["chunk_start"], p["chunk_end"]) for p in out] == [
        (3, 5, 1, 3, 5), (0, 1, 4, 6, 7)]
    assert [p["field_pointer"] for p in out] == ["/0/chat_messages/0/content/0/text", "/0/chat_messages/0/content/2/text"]
    assert out[0]["time"]["said_at"] == "2026-01-01T12:00:00+00:00"
    with pytest.raises(HTTPException):
        _source_map(turn, "abc 🌈x", 1, 5, 3, "c")


def test_chatgpt_mapping_uses_native_key_not_message_id_or_cousin():
    node = {"id": "node-id", "message": {"id": "message-id", "author": {"role": "assistant"},
                                         "content": {"parts": ["one", {"image": "x"}, {"text": "🌍"}]}}}
    turn = _turns({"mapping": {"x~/": node}}, "/1")["x~/"]
    assert turn.key == "x~/" and turn.message_id == "message-id" and turn.branched
    assert turn.at is None
    out = _source_map(turn, "one\n\n🌍", 0, 6, 0, "c")
    assert [p["field_pointer"] for p in out] == [
        "/1/mapping/x~0~1/message/content/parts/0", "/1/mapping/x~0~1/message/content/parts/2/text"]
    assert out[1]["turn_start"] == 5 and out[1]["end"] == 1 and not out[1]["time"]


def test_source_selection_and_applied_decision_exactness():
    data = BytesIO(b'[{"id":"a"},{"id":"b"}]')
    assert _source_conversations(data, {"b"}) == {"b": ({"id": "b"}, "/1")}
    with pytest.raises(HTTPException):
        _source_conversations(BytesIO(b'[{"id":"b"},{"id":"b"}]'), {"b"})
    member = {"source_type": "ai_chat", "output_state": "current", "file_key": "f", "committed_by": "decision"}
    row = {"pause": "chunks", "delivery_state": "applied", "is_test": False,
           "payload": {"approve": True}, "outcome": {"outcome": "released", "actor_kind": "owner",
           "decision_id": "decision", "file_key": "f"}, "decision_id": "decision", "workflow_id": "wf",
           "target_key": "f"}
    assert _applied(member, row, "wf")
    assert not _applied(member, {**row, "is_test": True}, "wf")
    assert not _applied(member, {**row, "delivery_state": "rejected"}, "wf")
    assert not _applied(member, row, "another-workflow")
    assert not _applied({**member, "committed_by": "other"}, row, "wf")


def test_reopen_source_excludes_neighbors_unless_requested():
    doc = {"chat_messages": [{"uuid": str(i), "sender": "human", "text": word}
                             for i, word in enumerate(["before", "bo🌈at", "after"])]}
    turns = _turns(doc, "/0")
    native = {"c": turns}
    mapped = _source_map(turns["1"], "bo🌈at", 0, 5, 0, "c")
    row = {"text": "bo🌈at", "chunk_id": "chunk", "pieces": mapped}
    class Source(ChatPassageSource):
        async def _materialize(self, approved, chunks):
            return [row], native
    reader = Source(None)
    approved = ApprovedChatSource({}, "decision", {}, {"chunk": {"conversation_id": "c"}}, {}, {}, None)
    selected = [{**mapped[0], "chunk_start": 2, "chunk_end": 3, "start": 2, "end": 3}]
    out = asyncio.run(reader.reopen(approved, "chunk", exact_pieces=selected))
    assert out["pieces"][0]["text"] == "🌈" and out["neighbors"] == []
    full = asyncio.run(reader.reopen(approved, "chunk", include_neighbors=True))
    assert [(t["side"], t["text"]) for t in full["neighbors"]] == [("before", "before"), ("after", "after")]
    with pytest.raises(HTTPException):
        asyncio.run(reader.reopen(approved, "chunk", exact_pieces=[{**selected[0], "chunk_end": 4}]))


def test_moved_placement_requires_exact_predecessor_and_independent_membership_identity():
    from types import SimpleNamespace
    from server.studio.chat_passage_source import _same_source

    identity = {"observation_id": "placed-member", "source_occurrence_id": "selected-original"}
    reg = SimpleNamespace(unit_id="package", source_ref="b2://bucket/old.zip", provider_version_id="before",
                          metadata={"byte_length": 20, "package_member_metadata": {"membership_source": identity}})
    moved = {"source_ref": "b2://bucket/relocated.zip", "b2_version": "after", "byte_length": 20,
             "membership_source": dict(identity),
             "location_receipt": {"package_id": "package", "bucket": "bucket", "key": "old.zip",
                                  "b2_version": "before", "size": 20}}
    assert _same_source(reg, moved)
    assert not _same_source(reg, {**moved, "membership_source": {**identity, "observation_id": "other"}})
    assert not _same_source(reg, {**moved, "location_receipt": {**moved["location_receipt"], "key": "similar.zip"}})
    assert not _same_source(reg, {**moved, "location_receipt": {**moved["location_receipt"], "b2_version": "after"}})
    assert _same_source(reg, {**moved, "byte_length": 19})
    assert not _same_source(reg, {**moved, "location_receipt": {**moved["location_receipt"], "size": 19}})


def test_original_checks_historical_b2_version_and_its_own_size():
    from contextlib import asynccontextmanager
    from types import SimpleNamespace

    contents = b'[{"id":"one"}]'

    class Objects:
        bucket = "test-bucket"

        async def stream(self, key, *, version_id):
            assert (key, version_id) == ("export.json", "v1")
            yield contents

    @asynccontextmanager
    async def object_store():
        yield Objects()

    filesystem = SimpleNamespace(placement=SimpleNamespace(object_store=object_store))
    studio = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(container_filesystem=filesystem)))
    registered = SimpleNamespace(source_ref="b2://test-bucket/export.json", provider_version_id="v1",
                                 metadata={"byte_length": len(contents)})
    placement = {"source_ref": registered.source_ref, "b2_version": "v2", "byte_length": 100,
                 "location_receipt": {"size": len(contents)}}
    a = ApprovedChatSource({"archive_member": ""}, "decision", {}, {}, {}, placement, registered)
    reader = ChatPassageSource(studio)
    assert asyncio.run(reader._original(a, {"one"}))["one"] == ({"id": "one"}, "/0")
    a.member["location_receipt"]["size"] = a.registered.metadata["byte_length"] = 100
    with pytest.raises(HTTPException, match="recorded source version"):
        asyncio.run(reader._original(a, {"one"}))


def test_full_chatgpt_original_keeps_forks_structured_content_and_exact_citation():
    doc = {"id": "c", "title": "Native source", "mapping": {
        "root": {"message": None, "children": ["a"]},
        "a": {"message": {"id": "a", "author": {"role": "user"}, "content": {"parts": ["one🌈"]}},
              "parent": "root", "children": ["b", "c"]},
        "b": {"message": {"id": "b", "author": {"role": "assistant"},
                          "content": {"content_type": "code", "text": "print(1)"}}, "parent": "a"},
        "c": {"message": {"id": "c", "author": {"role": "assistant"},
                          "content": {"parts": [{"asset_pointer": "original-ref"}]}}, "parent": "a"}}}

    class Reader(ChatPassageSource):
        async def _original(self, approved, wanted):
            assert wanted == {"c"}
            return {"c": (doc, "/0")}

    selected = ApprovedChatSource({}, "decision", {}, {"chunk": {"conversation_id": "c"}}, {}, {}, None)
    piece = {"conversation_id": "c", "turn_id": "a", "field_pointer": "/0/mapping/a/message/content/parts/0",
             "start": 3, "end": 4}
    result = asyncio.run(Reader(None).conversation(selected, "chunk", [piece]))
    assert result["title"] == "Native source"
    assert [t["turn_id"] for t in result["turns"]] == ["a", "b", "c"]
    assert result["turns"][0]["child_ids"] == ["b", "c"]
    assert result["turns"][1]["text"] == "print(1)" and result["turns"][1]["parent_id"] == "a"
    assert result["turns"][2]["native_content"]["parts"][0]["asset_pointer"] == "original-ref"
    with pytest.raises(HTTPException):
        asyncio.run(Reader(None).conversation(selected, "chunk", [{**piece, "conversation_id": "another"}]))
