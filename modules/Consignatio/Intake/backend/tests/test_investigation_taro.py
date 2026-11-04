"""Bounded behavior of the ported Taro investigation reader against a fake Surreal store.

Imports the actual ported module; no legacy Neo4j graph path is exercised.
"""

from __future__ import annotations

import asyncio

import pytest

from casebible_index.context import ContextRecord, Generation, SourceVersion
from casebible_index.investigation.taro import (
    InvestigationInvalid,
    explicit_assertions,
    inspect_generation,
)


def _run(coro):
    return asyncio.run(coro)


def _source(matter="matter", occurrence="occurrence", version="version"):
    return SourceVersion(
        matter_id=matter,
        unit_id="unit",
        occurrence_id=occurrence,
        version_id=version,
        source_ref="b2://fixture/account-export.json",
        provider_version_id="provider-v1",
        source_kind="human_messaging",
        attribution="first_party",
        metadata={"acquisition": occurrence},
    )


def _generation(generation_id="gen"):
    return Generation(generation_id=generation_id, parser_id="native-ai", parser_version="1")


def _record(native_id, ordinal, kind, content, role=None, native=None):
    return ContextRecord(
        native_id=native_id,
        ordinal=ordinal,
        locator={"pointer": f"/rec/{native_id}"},
        kind=kind,
        content=content,
        role=role,
        native=native or {},
    ).model_dump(mode="json")


class _FakeStore:
    """In-memory stand-in mirroring ContextStore's read surface; no network."""

    def __init__(self, source=None, generation=None, records=()):
        self.source = source
        self.generation = generation
        self.records = [dict(r) for r in records]
        self.calls = []

    async def get_source(self, matter_id, occurrence_id, version_id):
        self.calls.append(("get_source", matter_id, occurrence_id, version_id))
        return self.source

    async def get_generation(self, matter_id, occurrence_id, version_id, generation_id):
        self.calls.append(("get_generation", generation_id))
        return self.generation

    async def list_records(
        self, matter_id, occurrence_id, version_id, generation_id, *, after_ordinal=-1, limit=100
    ):
        self.calls.append(("list_records", after_ordinal, limit))
        after = [r for r in self.records if r["ordinal"] > after_ordinal]
        window = after[:limit]
        return {
            "items": window,
            "next_after_ordinal": window[-1]["ordinal"] if len(after) > limit else None,
        }


def test_inspect_generation_reports_source_missing():
    store = _FakeStore(source=None)
    result = _run(inspect_generation(store, "matter", "occurrence", "version", "gen"))
    assert result == {
        "status": "source_missing",
        "items": [],
        "searched_count": 0,
        "next_after_ordinal": None,
    }


def test_inspect_generation_reports_generation_missing():
    store = _FakeStore(source=_source(), generation=None)
    result = _run(inspect_generation(store, "matter", "occurrence", "version", "gen"))
    assert result["status"] == "generation_missing"
    assert result["pin"]["source"]["matter_id"] == "matter"
    assert result["items"] == []
    assert result["searched_count"] == 0


def test_inspect_generation_source_ls_returns_pin_and_counts():
    store = _FakeStore(
        source=_source(),
        generation=_generation(),
        records=[
            _record("n1", 0, "conversation_node", "first message", role="user"),
            _record("n2", 1, "conversation_node", "second message", role="tool"),
        ],
    )
    result = _run(inspect_generation(store, "matter", "occurrence", "version", "gen"))
    assert result["status"] == "ok"
    assert result["operation"] == "source_ls"
    assert result["bounded_scan"] is True
    assert result["searched_count"] == 2
    assert result["returned_count"] == 2
    assert result["matched_in_scan"] == 2
    assert result["next_after_ordinal"] is None
    assert result["complete_generation"] is True
    assert result["graph_status"].startswith("No graph edges inferred")
    pin = result["pin"]
    assert pin["source"]["matter_id"] == "matter"
    assert pin["source"]["source_kind"] == "human_messaging"
    assert pin["generation"]["generation_id"] == "gen"
    assert pin["generation"]["parser_id"] == "native-ai"
    assert store.calls[0][0] == "get_source"
    assert store.calls[1][0] == "get_generation"
    assert store.calls[2][0] == "list_records"


def test_inspect_generation_literal_query_filters_content_casefold():
    store = _FakeStore(
        source=_source(),
        generation=_generation(),
        records=[
            _record("n1", 0, "ctx_statement", "Alpha message here"),
            _record("n2", 1, "ctx_statement", "beta term appears"),
            _record("n3", 2, "ctx_statement", "unrelated"),
        ],
    )
    result = _run(inspect_generation(store, "matter", "occurrence", "version", "gen", query="BETA"))
    assert result["operation"] == "literal_find"
    assert result["matched_in_scan"] == 1
    assert result["returned_count"] == 1
    assert result["items"][0]["native_id"] == "n2"


def test_inspect_generation_truncates_long_content_at_excerpt_chars():
    long_content = "x" * 1000
    store = _FakeStore(
        source=_source(),
        generation=_generation(),
        records=[_record("n1", 0, "ctx_statement", long_content)],
    )
    result = _run(inspect_generation(store, "matter", "occurrence", "version", "gen"))
    item = result["items"][0]
    assert len(item["content"]) == 650
    assert item["content_truncated"] is True


def test_inspect_generation_scan_limit_bounds_the_window_and_cursor_advances():
    store = _FakeStore(
        source=_source(),
        generation=_generation(),
        records=[_record(f"n{i}", i, "ctx_statement", f"msg {i}") for i in range(6)],
    )
    result = _run(
        inspect_generation(store, "matter", "occurrence", "version", "gen", scan_limit=4, limit=4)
    )
    assert result["searched_count"] == 4
    assert result["matched_in_scan"] == 4
    assert result["returned_count"] == 4
    # Every match in the scanned window was returned; nothing more in this window.
    assert result["more_in_scanned_window"] is False
    # Cursor consumes the whole scanned window.
    assert result["next_after_ordinal"] == 3
    assert result["complete_generation"] is False

    # More matches than the return limit exist within this scanned window.
    wide = _run(
        inspect_generation(store, "matter", "occurrence", "version", "gen", scan_limit=6, limit=4)
    )
    assert wide["matched_in_scan"] == 6
    assert wide["returned_count"] == 4
    assert wide["more_in_scanned_window"] is True
    # Cursor comes from the last returned ordinal so the next scan cannot drop matches.
    assert wide["next_after_ordinal"] == 3

    second = _run(
        inspect_generation(
            store, "matter", "occurrence", "version", "gen", after_ordinal=3, scan_limit=4, limit=4
        )
    )
    assert [r["native_id"] for r in second["items"]] == ["n4", "n5"]
    assert second["complete_generation"] is True


def test_inspect_generation_validates_inputs():
    store = _FakeStore(source=_source(), generation=_generation())

    with pytest.raises(InvestigationInvalid):
        _run(inspect_generation(store, "", "o", "v", "g"))
    with pytest.raises(InvestigationInvalid):
        _run(inspect_generation(store, "m", "o", "v", None))
    with pytest.raises(InvestigationInvalid):
        _run(inspect_generation(store, "m", "o", "v", "x" * 513))
    with pytest.raises(InvestigationInvalid):
        _run(inspect_generation(store, "m", "o", "v", "g", after_ordinal=-2))
    with pytest.raises(InvestigationInvalid):
        _run(inspect_generation(store, "m", "o", "v", "g", after_ordinal=True))
    with pytest.raises(InvestigationInvalid):
        _run(inspect_generation(store, "m", "o", "v", "g", scan_limit=0))
    with pytest.raises(InvestigationInvalid):
        _run(inspect_generation(store, "m", "o", "v", "g", scan_limit=501))
    with pytest.raises(InvestigationInvalid):
        _run(inspect_generation(store, "m", "o", "v", "g", limit=0))
    with pytest.raises(InvestigationInvalid):
        _run(inspect_generation(store, "m", "o", "v", "g", limit=51))
    with pytest.raises(InvestigationInvalid):
        _run(inspect_generation(store, "m", "o", "v", "g", query=""))
    with pytest.raises(InvestigationInvalid):
        _run(inspect_generation(store, "m", "o", "v", "g", query="   "))
    with pytest.raises(InvestigationInvalid):
        _run(inspect_generation(store, "m", "o", "v", "g", query="q" * 501))


def test_explicit_assertions_keeps_only_typed_native_assertions():
    records = [
        _record(
            "a1",
            0,
            "ctx_statement",
            "says x",
            native={"assertion": {"source_spans": [{"start": 0}], "claim": "x"}},
        ),
        _record(
            "a2",
            1,
            "ctx_relationship_assertion",
            "rel",
            native={"assertion": {"source_spans": [{"start": 2}]}},
        ),
        _record("b1", 2, "ctx_statement", "no native"),
        _record("b2", 3, "ctx_statement", "assertion without spans", native={"assertion": {}}),
        _record(
            "b3",
            4,
            "conversation_node",
            "just a message",
            native={"assertion": {"source_spans": []}},
        ),
    ]
    out = explicit_assertions(records)
    assert [o["record"] for o in out] == ["a1", "a2"]
    for o in out:
        assert o["kind"] in {"ctx_statement", "ctx_relationship_assertion"}
        assert o["status"] == "unreviewed_candidate"
        assert "locator" in o and "pointer" in o["locator"]
    assert out[0]["claim"] == {"source_spans": [{"start": 0}], "claim": "x"}


def test_real_context_store_isolation_pins_and_limited_result_pagination():
    """Read actual embedded Surreal context; no legacy rows or substituted store."""
    from surrealdb import AsyncSurreal

    from casebible_index.context import ContextBatch, ContextStore

    async def verify():
        async with AsyncSurreal("mem://") as db:
            store = ContextStore(db)
            await store.initialize_schema()
            source = _source()
            generation = _generation()
            batch = ContextBatch(
                source=source,
                generation=generation,
                records=[
                    ContextRecord(
                        native_id=f"n{i}",
                        ordinal=i,
                        locator={"json_pointer": f"/mapping/n{i}"},
                        kind="conversation_node",
                        content=f"needle café {i}",
                        raw_time="unknown summer",
                    )
                    for i in range(3)
                ],
            )
            await store.ingest_batch(batch)
            collected = []
            cursor = -1
            while True:
                page = await inspect_generation(
                    store,
                    "matter",
                    "occurrence",
                    "version",
                    "gen",
                    query="NEEDLE",
                    after_ordinal=cursor,
                    scan_limit=3,
                    limit=1,
                )
                assert page["pin"]["source"]["provider_version_id"] == "provider-v1"
                assert page["pin"]["source"]["attribution"] == "first_party"
                assert page["pin"]["generation"]["generation_id"] == "gen"
                assert all(
                    r["occurred_at"] is None and r["raw_time"] == "unknown summer"
                    for r in page["items"]
                )
                collected.extend(r["native_id"] for r in page["items"])
                cursor = page["next_after_ordinal"]
                if cursor is None:
                    break
            assert collected == ["n0", "n1", "n2"]
            for matter, version, expected in [
                ("other-matter", "version", "source_missing"),
                ("matter", "other-version", "source_missing"),
            ]:
                missing = await inspect_generation(store, matter, "occurrence", version, "gen")
                assert missing["status"] == expected
            missing = await inspect_generation(
                store, "matter", "occurrence", "version", "other-gen"
            )
            assert missing["status"] == "generation_missing"
            stored = await store.list_records("matter", "occurrence", "version", "gen")
            assert stored["items"] == [r.model_dump(mode="json") for r in batch.records]

    _run(verify())
