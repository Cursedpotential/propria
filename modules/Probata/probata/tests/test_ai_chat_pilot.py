"""Tests for the AI-chat pilot runner's own logic (server/ai_chat_pilot).

Byline: Claude Code · Opus 5.5 · 2026-11-11

Pure-logic tests of rendering, splitting, packing, meta rules, header read-back, turn parsing and the stamp
statement, plus one live test against the real tool-runtime facade's Chonkie tool (``integration``). Nothing here
stands in for Container Studio or the Brain: those are proven only by the live gates (dry run, then one package).
"""

from __future__ import annotations

import pytest

from server.ai_chat_pilot.brain_extract import build_document_request, origin_uri
from server.ai_chat_pilot.chunk_conversation import chunk_conversation, generation_id, occurred_at
from server.ai_chat_pilot.meta import MAX_VALUE_CHARS, MetaError, chunk_meta, joined_turn_ids, validate_meta
from server.ai_chat_pilot.models import (
    Chunk,
    ChunkPlan,
    Conversation,
    FacadeEndpoint,
    Turn,
    from_dict,
    to_dict,
)
from server.ai_chat_pilot.read_conversation import parse_turn
from server.ai_chat_pilot.render import (
    check_spans,
    chunk_id,
    chunk_text,
    header,
    header_date,
    headers_in,
    is_thinking,
    pack_spans,
    segments_for,
    split_text,
    turns_for_span,
)
from server.ai_chat_pilot.report import collect_fact_ids, document_text
from server.ai_chat_pilot.select_unprocessed import package_ref, unprocessable_reason
from server.ai_chat_pilot.stamp_processed import stamp_statement


def turn(ordinal: int, role: str = "user", text: str = "hello", at: str | None = "2024-03-05T14:07:09Z", **kw) -> Turn:
    return Turn(turn_id=f"pkg_a#{ordinal}", ordinal=ordinal, role=role, text=text, at=at, **kw)


def conversation(turns: list[Turn], created_at: str | None = "2024-03-05T00:00:00Z") -> Conversation:
    return Conversation(
        "pkg_a", "ctr_b", "Custody schedule", "chatgpt", "json:/[3]", "s3://x/conversations.json", created_at, turns
    )


# ------------------------------------------------------------------------------------------------ rendering


def test_header_has_ordinal_date_and_role():
    assert header(turn(4)) == "[#4 · 2024-03-05 14:07 · user]"
    assert header(turn(4, role="assistant", at=None)) == "[#4 · assistant]"
    assert header(turn(4), 2, 3) == "[#4 part 2/3 · 2024-03-05 14:07 · user]"


def test_header_date_forms():
    assert header_date("2024-03-05") == "2024-03-05"
    assert header_date("2024-03-05 09:01:00") == "2024-03-05 09:01"
    assert header_date("not a date") is None
    assert header_date(None) is None


def test_thinking_is_recognised_by_role_or_content_type():
    assert is_thinking(turn(1, role="thinking"))
    assert is_thinking(turn(1, role="assistant", content_type="thoughts"))
    assert not is_thinking(turn(1, role="assistant", content_type="text"))
    assert not is_thinking(turn(1, role="tool"))


def test_split_text_respects_limit_and_prefers_breaks():
    text = ("para one words here.\n\n" * 50).strip()
    pieces = split_text(text, 100)
    assert all(len(p) <= 100 for p in pieces)
    assert "".join(p.replace("\n", "").replace(" ", "") for p in pieces) == text.replace("\n", "").replace(" ", "")
    assert split_text("short", 100) == ["short"]
    assert split_text("x" * 250, 100) == ["x" * 100, "x" * 100, "x" * 50]  # no break: hard cut


def test_long_turn_becomes_headed_parts_of_the_same_turn():
    long = turn(7, text="word " * 3000)  # ~15,000 chars
    segs = segments_for([turn(6, text="short"), long], 5000)
    parts = [s for s in segs if s.ordinal == 7]
    assert len(parts) >= 3
    assert all(len(s.text) <= 5000 for s in segs)
    assert all(s.turn_id == "pkg_a#7" and s.parts == len(parts) for s in parts)
    assert parts[0].text.startswith(f"[#7 part 1/{len(parts)} · 2024-03-05 14:07 · user]\n")


# ------------------------------------------------------------------------------------------- spans, packing


def test_check_spans_accepts_a_partition_only():
    assert check_spans([[0, 1], [2, 4]], 5) == [(0, 1), (2, 4)]
    with pytest.raises(ValueError):
        check_spans([[0, 2], [2, 4]], 5)  # overlap
    with pytest.raises(ValueError):
        check_spans([[0, 1], [3, 4]], 5)  # gap
    with pytest.raises(ValueError):
        check_spans([[0, 1]], 5)  # short


def test_pack_merges_chonkie_spans_up_to_budget_cutting_only_on_their_boundaries():
    segs = segments_for([turn(i, text="a" * 70) for i in range(10)], 10_000)  # each ~100 chars
    spans = [(i, i) for i in range(10)]
    packed = pack_spans(spans, segs, 350)
    assert packed[0][0] == 0 and packed[-1][1] == 9
    assert all(len(chunk_text(segs, first, last)) <= 350 for first, last in packed)
    starts = {f for f, _ in spans}
    assert all(f in starts for f, _ in packed)
    assert pack_spans(spans, segs, 0) == spans


def test_pack_keeps_an_oversize_span_whole():
    segs = segments_for([turn(0, text="a" * 500), turn(1, text="b")], 10_000)
    assert pack_spans([(0, 0), (1, 1)], segs, 100) == [(0, 0), (1, 1)]


def test_chunk_id_is_deterministic_and_content_bound():
    assert chunk_id("pkg_a", 0, "abc") == chunk_id("pkg_a", 0, "abc")
    assert chunk_id("pkg_a", 0, "abc") != chunk_id("pkg_a", 0, "abd")
    assert chunk_id("pkg_a", 3, "abc").startswith("pkg_a-c0003-")


def test_occurred_at_prefers_first_dated_turn_then_conversation_then_fails():
    segs = segments_for([turn(0, at=None), turn(1, at="2024-02-01T00:00:00Z")], 10_000)
    assert occurred_at(segs, 0, 1, "2020-01-01", "pkg_a") == "2024-02-01T00:00:00Z"
    undated = segments_for([turn(0, at=None)], 10_000)
    assert occurred_at(undated, 0, 0, "2020-01-01", "pkg_a") == "2020-01-01"
    with pytest.raises(ValueError):
        occurred_at(undated, 0, 0, None, "pkg_a")


# --------------------------------------------------------------------------------------------------- meta


def test_validate_meta_refuses_what_the_brain_would_drop():
    validate_meta({"package_id": "pkg_a", "n": 3, "ok": True})
    for bad in (
        {"PackageId": "x"},
        {"ids": ["a", "b"]},
        {"long": "x" * (MAX_VALUE_CHARS + 1)},
        {f"k{i}": i for i in range(17)},
        {"nan": float("nan")},
    ):
        with pytest.raises(MetaError):
            validate_meta(bad)


def test_turn_ids_join_or_fall_back_to_a_range():
    assert joined_turn_ids(["a", "b"]) == "a,b"
    many = [f"pkg_a#{i:05d}" for i in range(100)]
    assert joined_turn_ids(many) == "pkg_a#00000..pkg_a#00099"


def plan_with(chunks: list[Chunk]) -> ChunkPlan:
    return ChunkPlan(
        "pkg_a", "ctr_b", "chunking.chonkie-recursive", "recursive_1000|-|chonkie-1.7.0", 10_000, "gen-abc", [], chunks
    )


def test_document_request_carries_provenance_and_sync_mode():
    conv = conversation([turn(0), turn(1, role="assistant")])
    segs = segments_for(conv.turns, 10_000)
    text = chunk_text(segs, 0, 1)
    chunk = Chunk(chunk_id("pkg_a", 0, text), 0, text, ["pkg_a#0", "pkg_a#1"], 0, 1, "2024-03-05T14:07:09Z", len(text))
    body = build_document_request(conv, plan_with([chunk]), chunk)
    assert body["mode"] == "sync" and body["kind"] == "ai_chat"
    assert body["indexers"] == "auto"  # the Brain's router picks the domain packs
    assert body["occurredAt"] == "2024-03-05T14:07:09Z"
    assert body["originUri"] == origin_uri(conv, chunk) == "propria://containers/ctr_b/packages/pkg_a#turns=0-1"
    meta = body["meta"]
    assert meta["container_id"] == "ctr_b" and meta["package_id"] == "pkg_a" and meta["chunk_id"] == chunk.chunk_id
    assert meta["turn_ids"] == "pkg_a#0,pkg_a#1" and meta["turn_first"] == 0 and meta["turn_last"] == 1
    assert len(meta) <= 16
    assert meta["generation_id"] == "gen-abc" and "pack_chars" not in meta and meta["pipeline"] == "ai_chat_pilot/1"
    assert chunk_meta(conv, plan_with([chunk]), chunk) == meta


def test_meta_with_every_optional_key_stays_within_sixteen():
    conv = conversation([turn(0)])
    text = chunk_text(segments_for(conv.turns, 10_000), 0, 0)
    chunk = Chunk(chunk_id("pkg_a", 0, text), 0, text, ["pkg_a#0"], 0, 0, "2024-03-05T14:07:09Z", len(text))
    meta = chunk_meta(conv, plan_with([chunk]), chunk)
    assert {"platform", "record_pointer", "generation_id"} <= set(meta)
    assert len(meta) == 16


def test_generation_id_is_deterministic_and_changes_with_construction_or_output():
    chunks = [Chunk("pkg_a-c0000-aaa", 0, "t", ["x"], 0, 0, "2024-01-01", 1)]
    base = generation_id("pkg_a", "chunking.chonkie-recursive", "v1", 10_000, 10_000, chunks)
    assert base.startswith("gen-") and len(base) == 28
    assert base == generation_id("pkg_a", "chunking.chonkie-recursive", "v1", 10_000, 10_000, chunks)
    assert base != generation_id("pkg_a", "chunking.chonkie-recursive", "v1", 10_000, 8_000, chunks)
    assert base != generation_id("pkg_a", "chunking.chonkie-sentence", "v1", 10_000, 10_000, chunks)
    other = [Chunk("pkg_a-c0000-bbb", 0, "u", ["x"], 0, 0, "2024-01-01", 1)]
    assert base != generation_id("pkg_a", "chunking.chonkie-recursive", "v1", 10_000, 10_000, other)


# ------------------------------------------------------------------------------------------- read-back


def test_turns_for_span_finds_nearest_header_and_every_occurrence():
    conv = conversation(
        [
            turn(0, text="We met at the park on Friday."),
            turn(1, role="assistant", text="Noted: the park."),
            turn(2, text="Then the park closed."),
        ]
    )
    text = chunk_text(segments_for(conv.turns, 10_000), 0, 2)
    found = turns_for_span(text, "the park on Friday")
    assert [(h["ordinal"], h["role"]) for h in found] == [("0", "user")]
    assert [(h["ordinal"], h["role"]) for h in turns_for_span(text, "the park")] == [
        ("0", "user"),
        ("1", "assistant"),
        ("2", "user"),
    ]
    assert turns_for_span(text, "not there") == []
    assert [h["date"] for _, h in headers_in(text)] == ["2024-03-05 14:07"] * 3


def test_headers_parse_parts_and_undated():
    found = headers_in("[#12 part 2/3 · tool]\nx\n[#13 · 2024-01-01 · user]")
    assert [(h["ordinal"], h["part"], h["parts"], h["date"], h["role"]) for _, h in found] == [
        ("12", "2", "3", None, "tool"),
        ("13", None, None, "2024-01-01", "user"),
    ]


def test_collect_fact_ids_walks_any_shape():
    answer = {
        "items": [{"kind": "fact", "commitRef": "knowledge_fact:a1"}, {"commitRef": "knowledge_entity:e"}],
        "x": {"y": ["knowledge_fact:b2", "knowledge_fact:a1"]},
    }
    assert collect_fact_ids(answer) == ["knowledge_fact:a1", "knowledge_fact:b2"]


def test_document_text_from_text_or_ordered_chunks():
    assert document_text({"text": "abc"}) == "abc"
    assert document_text({"chunks": [{"ordinal": 1, "text": "b"}, {"ordinal": 0, "text": "a"}]}) == "a\nb"


# ------------------------------------------------------------------------------------- studio rows, stamp


def test_parse_turn_requires_role_order_and_text():
    t = parse_turn({"turn_id": "t9", "ordinal": 9, "role": "user", "text": "hi", "at": "2024-01-01"}, "pkg_a")
    assert (t.turn_id, t.ordinal, t.role, t.at) == ("t9", 9, "user", "2024-01-01")
    assert parse_turn({"index": 2, "role": "assistant", "content": "x"}, "pkg_a").turn_id == "pkg_a#2"
    with pytest.raises(ValueError):
        parse_turn({"ordinal": 1, "text": "no role"}, "pkg_a")


def test_package_ref_reads_processing_stamp():
    ref = package_ref(
        {
            "package_id": "pkg_a",
            "container_id": "ctr_b",
            "kind": "ai_conversation",
            "processing": {"brain_processed_at": "2026-11-11T20:00:00Z"},
        }
    )
    assert ref.brain_processed_at == "2026-11-11T20:00:00Z" and ref.kind == "ai_conversation"
    assert package_ref({"package_id": "p", "container_id": "c"}).brain_processed_at is None
    adopted = package_ref(
        {"package_id": "p", "container_id": "ctr_matt", "processable": True, "owner_container_id": "ctr_matt"}
    )
    assert (adopted.processable, adopted.owner_container_id, adopted.stage) == (True, "ctr_matt", None)


def ref_with(**kw):
    base = {"package_id": "pkg_a", "container_id": "ctr_det"}
    return package_ref({**base, **kw})


def test_only_adopted_packages_studio_marks_processable_are_processed():
    # Studio's package documents since ba3d5d9d5 (2026-11-12): `processable` + `owner_container_id`, no `stage`.
    ok = ref_with(processable=True, owner_container_id="ctr_matt")
    assert unprocessable_reason(ok, "ctr_matt") is None
    # Detector output (the 58 candidate containers / 1,312 candidate packages) is never processable: refused.
    assert "candidate" in unprocessable_reason(ref_with(), "ctr_det")
    assert "candidate" in unprocessable_reason(ref_with(processable=False, owner_container_id="ctr_matt"), "ctr_matt")
    # A stage that is present must still be 'created'.
    assert "candidate" in unprocessable_reason(
        ref_with(processable=True, stage="candidate", owner_container_id="ctr_matt"), "ctr_matt"
    )
    # Processable but with no owner container: refused.
    assert "not adopted" in unprocessable_reason(ref_with(processable=True), "ctr_det")
    # Adopted into a different created container than the one being worked: refused.
    assert "adopted into ctr_other" in unprocessable_reason(
        ref_with(processable=True, owner_container_id="ctr_other"), "ctr_matt"
    )


def test_stamp_statement_binds_ids_as_literals_and_refuses_odd_ids():
    sql = stamp_statement("pkg_a", ["source_document:x1", "source_document:x2"])
    assert sql.startswith("UPDATE type::record('package', \"pkg_a\") SET brain_processed_at = time::now(), ")
    assert 'brain_document_ids = ["source_document:x1", "source_document:x2"]' in sql
    for bad_pkg, docs in (("pkg'); DELETE package; --", ["d"]), ("pkg_a", ['d" ; x']), ("pkg_a", [])):
        with pytest.raises(ValueError):
            stamp_statement(bad_pkg, docs)


def test_models_round_trip_through_json_shapes():
    conv = conversation([turn(0)])
    assert from_dict(Conversation, to_dict(conv)) == conv
    with pytest.raises(ValueError):
        from_dict(Turn, {"turn_id": "a", "ordinal": 0, "role": "user", "text": "", "bogus": 1})


# ------------------------------------------------------------------------------------- live: real Chonkie


@pytest.mark.integration
def test_chunk_conversation_against_the_live_chonkie_tool():
    """Real facade call (tool-runtime on ovh-app): spans partition the turns, turn ids kept, chunks under budget."""
    turns = [
        turn(
            i,
            role="user" if i % 2 == 0 else "assistant",
            text=f"Paragraph {i}. " + "Some recollection of what happened that week. " * 40,
        )
        for i in range(30)
    ]
    turns.insert(5, Turn("pkg_a#think", 999, "assistant", "private reasoning", None, "thoughts"))
    plan = chunk_conversation(conversation(turns), FacadeEndpoint(), pack_chars=6000)
    assert plan.omitted_turns == [{"turn_id": "pkg_a#think", "ordinal": 999, "role": "assistant", "reason": "thinking"}]
    assert plan.chunker_version.startswith("recursive_1000|")
    assert plan.generation_id.startswith("gen-")
    assert len(plan.chunks) > 1
    assert all(c.char_count <= 6000 for c in plan.chunks)
    covered = [tid for c in plan.chunks for tid in c.turn_ids]
    assert covered == [
        t.turn_id for t in turns if t.content_type != "thoughts"
    ]  # every turn once, in order, no overlap
    assert "private reasoning" not in "".join(c.text for c in plan.chunks)
