"""Bounded behavior of the ported INITE Brain retrieval operations.

Imports the actual ported module, not a reimplementation or copy of old tests.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from casebible_index.investigation.brain import (
    competing_assertions,
    select_fact_centric,
    visible_at,
)


def _fact(
    *,
    entity_id="e1",
    predicate="p",
    score=0.5,
    recorded=None,
    retracted=None,
    valid_from=None,
    valid_to=None,
    status=None,
    qualifiers=None,
    source_ref="src",
    text="fact text",
):
    fact = {
        "entityId": entity_id,
        "predicate": predicate,
        "score": score,
        "source_ref": source_ref,
        "text": text,
    }
    if recorded is not None:
        fact["recordedAt"] = recorded
    if retracted is not None:
        fact["retractedAt"] = retracted
    if valid_from is not None:
        fact["validFrom"] = valid_from
    if valid_to is not None:
        fact["validTo"] = valid_to
    if status is not None:
        fact["status"] = status
    if qualifiers is not None:
        fact["qualifiers"] = qualifiers
    return fact


def _buckets():
    return [
        {
            "entityId": "e1",
            "facts": [
                _fact(entity_id="e1", score=0.9, source_ref="a"),
                _fact(entity_id="e1", score=0.2, source_ref="b"),
            ],
        },
        {
            "entityId": "e2",
            "facts": [_fact(entity_id="e2", score=0.7, source_ref="c")],
        },
    ]


def test_select_fact_centric_ranks_globally_and_preserves_fact_payloads():
    buckets = _buckets()
    out = select_fact_centric(buckets, limit=10)
    assert [b["entityId"] for b in out] == ["e1", "e2"]
    # Facts stay inside their bucket, original payload/provenance keys intact.
    assert [f["score"] for b in out for f in b["facts"]] == [0.9, 0.2, 0.7]
    assert out[0]["facts"][0]["source_ref"] == "a"
    # Returned facts are copies; mutating one cannot touch the input.
    out[0]["facts"][0]["score"] = 999
    assert buckets[0]["facts"][0]["score"] == 0.9


def test_select_fact_centric_respects_entity_priority_then_score():
    out = select_fact_centric(_buckets(), priority=["e2", "e1"], limit=10)
    assert [b["entityId"] for b in out] == ["e2", "e1"]


def test_select_fact_centric_budget_truncates_before_grouping():
    out = select_fact_centric(_buckets(), budget=1, limit=10)
    assert [b["entityId"] for b in out] == ["e1"]


def test_select_fact_centric_limit_caps_output():
    out = select_fact_centric(_buckets(), limit=1)
    assert len(out) == 1 and out[0]["entityId"] == "e1"


def test_select_fact_centric_rejects_out_of_range_sizes():
    with pytest.raises(ValueError):
        select_fact_centric(_buckets(), budget=0)
    with pytest.raises(ValueError):
        select_fact_centric(_buckets(), budget=201)
    with pytest.raises(ValueError):
        select_fact_centric(_buckets(), limit=0)
    with pytest.raises(ValueError):
        select_fact_centric(_buckets(), limit=101)


def test_visible_at_known_at_bounds_recorded_and_retracted_times():
    now = datetime(2026, 1, 10, tzinfo=UTC)
    recorded_past = datetime(2026, 1, 9, tzinfo=UTC)
    recorded_future = datetime(2026, 1, 11, tzinfo=UTC)
    assert visible_at(_fact(recorded=recorded_past), known_at=now) is True
    assert visible_at(_fact(recorded=recorded_future), known_at=now) is False
    assert visible_at(_fact(recorded=None), known_at=now) is False
    assert (
        visible_at(
            _fact(recorded=recorded_past, retracted=datetime(2026, 1, 10, tzinfo=UTC)),
            known_at=now,
        )
        is False
    )
    assert (
        visible_at(
            _fact(recorded=recorded_past, retracted=datetime(2026, 1, 12, tzinfo=UTC)),
            known_at=now,
        )
        is True
    )


def test_visible_at_without_known_at_treats_unknown_bounds_as_unknown():
    assert visible_at(_fact(retracted=datetime(2026, 1, 9, tzinfo=UTC))) is False
    assert (
        visible_at(
            _fact(retracted=datetime(2026, 1, 9, tzinfo=UTC)),
            include_retracted=True,
        )
        is True
    )
    assert visible_at(_fact()) is True


def test_visible_at_valid_interval_excludes_outside_and_ignores_missing_bounds():
    at = datetime(2026, 1, 10, tzinfo=UTC)
    assert (
        visible_at(
            _fact(valid_from=datetime(2026, 1, 9, tzinfo=UTC)),
            valid_at=at,
        )
        is True
    )
    assert (
        visible_at(
            _fact(valid_from=datetime(2026, 1, 11, tzinfo=UTC)),
            valid_at=at,
        )
        is False
    )
    assert (
        visible_at(
            _fact(valid_to=datetime(2026, 1, 10, tzinfo=UTC)),
            valid_at=at,
        )
        is False
    )
    assert visible_at(_fact(), valid_at=at) is True


def test_visible_at_requires_timezone_on_every_instant():
    naive = datetime(2026, 1, 9)
    with pytest.raises(ValueError):
        visible_at(_fact(recorded=naive), known_at=datetime(2026, 1, 10, tzinfo=UTC))
    with pytest.raises(ValueError):
        visible_at(_fact(), known_at=naive)
    with pytest.raises(ValueError):
        visible_at(_fact(valid_from=naive), valid_at=datetime(2026, 1, 10, tzinfo=UTC))


def test_competing_assertions_groups_by_entity_predicate_qualifiers():
    facts = [
        _fact(entity_id="e1", predicate="loves", status="competing", text="A"),
        _fact(entity_id="e1", predicate="loves", text="B"),
        _fact(
            entity_id="e1",
            predicate="loves",
            status="competing",
            qualifiers={"as": "agent"},
            text="C",
        ),
        _fact(entity_id="e2", predicate="loves", status="competing", text="D"),
    ]
    groups = competing_assertions(facts)
    assert len(groups) == 3
    for group in groups:
        assert group["status"] == "competing"
        assert group["resolved"] is False
        assert all(isinstance(r, dict) and "source_ref" in r for r in group["assertions"])
    mixed = [g for g in groups if len(g["assertions"]) == 2][0]
    assert {r["text"] for r in mixed["assertions"]} == {"A", "B"}


def test_competing_assertions_excludes_non_contested_groups():
    facts = [
        _fact(entity_id="e1", predicate="p", text="different words only"),
        _fact(entity_id="e1", predicate="q", status="reviewed", text="x"),
    ]
    assert competing_assertions(facts) == []


def test_competing_assertions_preserves_locators_and_empty_input():
    facts = [_fact(entity_id="e1", predicate="p", status="competing", source_ref="s1", text="x")]
    groups = competing_assertions(facts)
    assert groups[0]["assertions"][0]["source_ref"] == "s1"
    assert competing_assertions([]) == []
