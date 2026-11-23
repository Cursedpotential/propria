"""Exact retained-plan handoff using synthetic records and the real planner."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from typing import Any

import pytest

from server.context_chunks import package_plan as pp
from server.context_chunks.brain_handoff import (
    BrainPlanPin,
    HandoffInputError,
    materialize_brain_handoff,
    resolve_submitted_span,
    submitted_layout,
)

Fixture = tuple[dict[str, Any], list[pp.RowText], BrainPlanPin]


def _row(
    ordinal: int,
    conversation: str,
    message: str,
    role: str,
    text: str,
    *,
    parent: str | None = None,
    time: str | None = None,
) -> dict[str, Any]:
    return {
        "ordinal": ordinal,
        "native_id": f"/@duckdb/records/{ordinal}",
        "role": role,
        "content": text,
        "occurred_at": time,
        "branch_id": "fixture-branch",
        "locator": {"native_metadata": {"mapping_key": message, "source_row": {"parent": parent}}},
        "native": {"fields": {"conversation_id": conversation, "message_id": message}},
    }


def _sealed(plan: dict[str, Any], pin: BrainPlanPin) -> BrainPlanPin:
    plan["digest"] = pp.digest({k: v for k, v in plan.items() if k not in ("digest", "created_at")})
    return replace(pin, plan_digest=plan["digest"])


def _make(version: str = "version-fixture") -> Fixture:
    # The parent-chain order within a conversation differs from storage ordinals.
    rows, counts = pp.turns_from_rows(
        [
            _row(0, "conv-a", "reply", "assistant", "同じ 🧭", parent="opening"),
            _row(2, "conv-a", "opening", "user", "同じ 🧭", time="2025-01-01T03:00:00Z"),
            _row(3, "conv-b", "same-text-other-origin", "assistant", "同じ 🧭"),
            _row(4, "conv-c", "long-turn", "user", "a🧭bcde🙂fghi𐐀jkl", time="2026-03-01T12:00:00+02:00"),
            _row(5, "conv-d", "equal-text-distinct-origin", "user", "同じ 🧭"),
        ]
    )
    matter, occurrence, generation = "matter-fixture", "occurrence-fixture", "generation-fixture"
    state = pp.build(
        rows,
        [matter, occurrence, version, generation],
        "fixture-recipe",
        lambda text: [(0, len(text))],
        max_chars=13,
        min_chars=0,
    )
    applied, refused = pp.apply_chunk_decision(
        state,
        "fixture-decision",
        {
            "corrections": [
                {"kind": "speaker", "scope": "item", "target": "turn:2", "value": "Synthetic Reviewer"},
                {
                    "kind": "occurred_at",
                    "scope": "item",
                    "target": "turn:2",
                    "value": {"value": "2025-01-02T03:00:00Z"},
                },
                {"kind": "route_label", "scope": "item", "target": "conversation:conv-d", "value": "leave_behind"},
            ]
        },
        "file-fixture",
    )
    assert len(applied) == 3 and not refused
    pin = BrainPlanPin(
        platform_store="propria/platform",
        matter_id=matter,
        package_id="package-fixture",
        file_key="file-fixture",
        occurrence_id=occurrence,
        version_id=version,
        generation_id=generation,
        plan_ref="package_chunk_plan:" + pp.digest([matter, occurrence, version, generation]),
        plan_revision=2,
        plan_digest="",
    )
    plan = {
        "contract": pp.CONTRACT,
        "source_type": "ai_chat",
        "platform_store": pin.platform_store,
        "matter_id": matter,
        "package_id": pin.package_id,
        "file_key": pin.file_key,
        "occurrence_id": occurrence,
        "version_id": version,
        "generation_id": generation,
        "plan_ref": pin.plan_ref,
        "recipe": "fixture-recipe",
        "max_chunk_chars": 13,
        "counts": counts,
        "created_at": "2026-01-01T00:00:00Z",
        **state.document(),
    }
    return plan, rows, _sealed(plan, pin)


def test_materializes_native_order_unicode_and_separate_attribution_and_times() -> None:
    plan, rows, pin = _make()
    before = deepcopy(plan)
    result = materialize_brain_handoff(plan, 2, rows, pin=pin)
    assert result.pin == pin
    assert plan == before
    assert [chunk.chunk_id for chunk in result.chunks] == [chunk["chunk_id"] for chunk in plan["chunks"]]

    mixed = result.chunks[0]
    assert mixed.text == "同じ 🧭\n\n同じ 🧭"
    opening, reply = mixed.turns
    assert [(turn.ordinal, turn.message_id, turn.role) for turn in mixed.turns] == [
        (2, "opening", "user"),
        (0, "reply", "assistant"),
    ]
    assert opening.native_id == "/@duckdb/records/2"
    assert opening.branch_id == "fixture-branch"
    assert opening.base_occurred_at == "2025-01-01T03:00:00Z"
    assert opening.plan_occurred_at == "2025-01-02T03:00:00Z"
    assert opening.plan_speaker == "Synthetic Reviewer" and opening.raw_speaker == "user"
    assert opening.base_time_source != opening.plan_time_source
    assert reply.plan_speaker is None and reply.plan_occurred_at is None
    assert (mixed.occurred_from, mixed.occurred_to) == (opening.plan_occurred_at, opening.plan_occurred_at)
    assert (opening.document_cp_end, reply.document_cp_start) == (4, 6)

    long_parts = [chunk for chunk in result.chunks if chunk.conversation_id == "conv-c"]
    assert len(long_parts) == 2 and long_parts[1].turns[0].turn_cp_start == 13
    assert "".join(chunk.text for chunk in long_parts) == rows[3].text
    for chunk in result.chunks:
        for turn in chunk.turns:
            source = next(row for row in rows if row.turn["ordinal"] == turn.ordinal)
            assert (
                source.text[turn.turn_cp_start : turn.turn_cp_end]
                == chunk.text[turn.document_cp_start : turn.document_cp_end]
            )


def test_locator_retries_stay_stable_without_merging_distinct_origins() -> None:
    plan, rows, pin = _make()
    one = materialize_brain_handoff(plan, 2, rows, pin=pin)
    assert materialize_brain_handoff(deepcopy(plan), 2, deepcopy(rows), pin=pin) == one
    equal = [chunk for chunk in one.chunks if chunk.conversation_id in {"conv-b", "conv-d"}]
    assert equal[0].text == equal[1].text
    assert equal[0].record_locator != equal[1].record_locator
    assert equal[0].occurred_from is None and equal[0].occurred_to is None
    assert equal[1].route_label == "leave_behind"  # Handoff does not decide what to submit.
    next_plan, next_rows, next_pin = _make("new-version-fixture")
    next_result = materialize_brain_handoff(next_plan, 2, next_rows, pin=next_pin)
    assert next_result.chunks[0].record_locator != one.chunks[0].record_locator


@pytest.mark.parametrize("field", ["occurrence_id", "version_id", "generation_id", "package_id", "plan_ref"])
def test_refuses_plan_from_other_source_or_reference(field: str) -> None:
    plan, rows, pin = _make()
    with pytest.raises(HandoffInputError, match=field):
        materialize_brain_handoff(plan, 2, rows, pin=replace(pin, **{field: "other"}))


def test_refuses_stale_revision_and_tampered_digest() -> None:
    plan, rows, pin = _make()
    with pytest.raises(HandoffInputError, match="revision"):
        materialize_brain_handoff(plan, 1, rows, pin=pin)
    plan["chunks"][0]["end_offset"] -= 1
    with pytest.raises(HandoffInputError, match="digest"):
        materialize_brain_handoff(plan, 2, rows, pin=pin)
    with pytest.raises(HandoffInputError, match="inconsistent chunks"):
        materialize_brain_handoff(plan, 2, rows, pin=_sealed(plan, pin))


@pytest.mark.parametrize("field", ["native_id", "message_id", "conversation_id", "role", "base_occurred_at"])
def test_refuses_other_native_rows_and_mismatched_attribution(field: str) -> None:
    plan, rows, pin = _make()
    rows[0] = replace(rows[0], turn={**rows[0].turn, field: "other"})
    with pytest.raises(HandoffInputError, match="source identity or metadata"):
        materialize_brain_handoff(plan, 2, rows, pin=pin)


def test_refuses_reordered_missing_and_wrong_length_turns() -> None:
    plan, rows, pin = _make()
    with pytest.raises(HandoffInputError, match="source identity"):
        materialize_brain_handoff(plan, 2, list(reversed(rows)), pin=pin)
    with pytest.raises(HandoffInputError, match="turns are missing"):
        materialize_brain_handoff(plan, 2, rows[:-1], pin=pin)
    rows[0] = replace(rows[0], text="one character too many")
    with pytest.raises(HandoffInputError, match="length"):
        materialize_brain_handoff(plan, 2, rows, pin=pin)


def test_refuses_a_self_consistent_plan_whose_chunk_crosses_conversations() -> None:
    plan, rows, pin = _make()
    identity = [pin.matter_id, pin.occurrence_id, pin.version_id, pin.generation_id]
    state = pp.PlanState.from_document(plan, identity, plan["recipe"], plan["max_chunk_chars"])
    # Forge internally consistent plan sections so this exercises the independent
    # source boundary check, not just the digest and projection checks.
    state.segments[:2] = [[0, 0], [1, 2]]
    state.starts.discard((2, 0))
    state.starts.add((1, 0))
    plan.update(state.document())
    with pytest.raises(HandoffInputError, match="crosses a native conversation boundary"):
        materialize_brain_handoff(plan, 2, rows, pin=_sealed(plan, pin))


def test_submitted_text_labels_each_piece_with_its_native_role_and_maps_back_exactly() -> None:
    """The Brain sees "role: text" pieces; every submitted turn span round-trips to its native turn text exactly."""
    plan, rows, pin = _make()
    result = materialize_brain_handoff(plan, 2, rows, pin=pin)
    mixed = result.chunks[0]
    assert mixed.submitted_text == "user: 同じ 🧭\n\nassistant: 同じ 🧭"
    assert mixed.text == "同じ 🧭\n\n同じ 🧭"  # the reviewed plan coordinates are unchanged
    for chunk in result.chunks:
        assert chunk.submitted_text.count(": ") >= len(chunk.turns)
        for turn in chunk.turns:
            source = next(row for row in rows if row.turn["ordinal"] == turn.ordinal)
            assert chunk.submitted_text[turn.label_cp_start : turn.submitted_cp_start] == turn.role + ": "
            assert (
                chunk.submitted_text[turn.submitted_cp_start : turn.submitted_cp_end]
                == source.text[turn.turn_cp_start : turn.turn_cp_end]
            )
            whole = resolve_submitted_span(chunk, turn.submitted_cp_start, turn.submitted_cp_end)
            assert [(t.ordinal, t.turn_cp_start, t.turn_cp_end) for t in whole.turns] == [
                (turn.ordinal, turn.turn_cp_start, turn.turn_cp_end)
            ]
            assert not whole.touches_label and not whole.mixed_roles


def test_a_span_inside_an_assistant_turn_is_marked_generated() -> None:
    plan, rows, pin = _make()
    mixed = materialize_brain_handoff(plan, 2, rows, pin=pin).chunks[0]
    user, assistant = mixed.turns
    inside = resolve_submitted_span(mixed, assistant.submitted_cp_start + 1, assistant.submitted_cp_end)
    assert inside.generated and [t.role for t in inside.turns] == ["assistant"]
    assert (inside.turns[0].turn_cp_start, inside.turns[0].turn_cp_end) == (1, assistant.turn_cp_end)
    mine = resolve_submitted_span(mixed, user.submitted_cp_start, user.submitted_cp_end)
    assert not mine.generated and [t.role for t in mine.turns] == ["user"]
    across = resolve_submitted_span(mixed, user.submitted_cp_start, assistant.submitted_cp_end)
    assert across.generated and across.mixed_roles and across.touches_label
    label_only = resolve_submitted_span(mixed, assistant.label_cp_start, assistant.submitted_cp_start)
    assert label_only.turns == () and label_only.touches_label
    with pytest.raises(HandoffInputError):
        resolve_submitted_span(mixed, 0, len(mixed.submitted_text) + 1)


def test_plan_only_layout_equals_the_materialized_map() -> None:
    """S4 and the P3 read map spans from the pinned plan alone; that map is exactly the materializer's."""
    plan, rows, pin = _make()
    result = materialize_brain_handoff(plan, 2, rows, pin=pin)
    layout = submitted_layout(plan, 2, pin)
    assert [c.chunk_id for c in layout] == [c.chunk_id for c in result.chunks]
    for made, mapped in zip(result.chunks, layout, strict=True):
        assert mapped.turns == made.turns
        assert mapped.record_locator == made.record_locator
        assert mapped.submitted_chars == len(made.submitted_text)
        assert mapped.route_label == made.route_label
    with pytest.raises(HandoffInputError, match="revision"):
        submitted_layout(plan, 1, pin)
