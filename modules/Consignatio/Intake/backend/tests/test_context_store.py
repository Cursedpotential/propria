"""Exercise the fresh context store against real embedded SurrealDB, not mocks."""

from __future__ import annotations

import pytest
import pytest_asyncio
from pydantic import ValidationError
from surrealdb import AsyncSurreal

from casebible_index.context import (
    ContextBatch,
    ContextConflict,
    ContextRecord,
    ContextStore,
    Generation,
    SourceVersion,
)

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def store():
    """Allocate an in-memory database; never connect to a shared/production server."""
    async with AsyncSurreal("mem://") as db:
        repository = ContextStore(db)
        await repository.initialize_schema()
        yield repository


def batch(
    *,
    occurrence="acquisition-a",
    unit="unit-a",
    matter="matter-a",
    version="source-v1",
    generation="parse-v1",
    start=0,
    count=3,
):
    """Build explicit test context retaining branch, tool, attachment and created-work metadata."""
    return ContextBatch(
        source=SourceVersion(
            matter_id=matter,
            unit_id=unit,
            occurrence_id=occurrence,
            version_id=version,
            source_ref="b2://fixture/account-export.json",
            provider_version_id="provider-v1",
            source_kind="ai_conversation",
            attribution="owner_ai",
            metadata={"same_bytes": True, "acquisition": occurrence},
        ),
        generation=Generation(generation_id=generation, parser_id="native-ai", parser_version="1"),
        records=[
            ContextRecord(
                native_id=f"node-{i}",
                ordinal=i,
                locator={"json_pointer": f"/mapping/node-{i}"},
                kind="conversation_node",
                role="tool" if i == 1 else "user",
                content="Exact quote: café — \n  do not trim!",
                parent_native_ids=["root"],
                branch_id="alternate",
                raw_time="summer, year uncertain",
                native={
                    "children": ["other"],
                    "tool_call": {"name": "search", "arguments": "{}"},
                    "attachments": [{"asset_id": "photo", "original_name": "IMG.PNG"}],
                    "created_works": [{"id": "draft", "locator": "asset://draft"}],
                    "future_field": {"values": [1, False, None, "λ"]},
                },
            )
            for i in range(start, start + count)
        ],
    )


async def page(store, data, **kwargs):
    """Read only the exact scope described by the submitted batch."""
    s = data.source
    return await store.list_records(
        s.matter_id, s.occurrence_id, s.version_id, data.generation.generation_id, **kwargs
    )


async def test_schema_is_repeatable_and_roundtrip_is_lossless(store):
    await store.initialize_schema()
    data = batch()
    ack = await store.ingest_batch(data)
    assert ack["submitted_count"] == 3
    result = await page(store, data)
    assert result["items"] == [r.model_dump(mode="json") for r in data.records]
    assert result["next_after_ordinal"] is None
    assert await store.get_source("matter-a", "acquisition-a", "source-v1") == data.source
    assert (
        await store.get_generation("matter-a", "acquisition-a", "source-v1", "parse-v1")
        == data.generation
    )


async def test_replay_does_not_duplicate_and_batches_append(store):
    data = batch()
    assert await store.ingest_batch(data) == await store.ingest_batch(data)
    await store.ingest_batch(batch(start=3, count=2))
    assert len((await page(store, data))["items"]) == 5


async def test_nested_null_properties_survive_lossless_storage_and_replay(store):
    """Keep explicit unknown keys distinct from absent keys in every stored envelope."""
    data = batch(count=1)
    data.source.metadata["explicit_unknown"] = {"value": None}
    data.generation.metadata["future"] = {"nullable": None}
    data.records[0].native["nullable"] = {"explicit": None, "nested": [None, {"key": None}]}
    await store.ingest_batch(data)
    await store.ingest_batch(data)
    assert (await page(store, data))["items"] == [data.records[0].model_dump(mode="json")]
    assert await store.get_source("matter-a", "acquisition-a", "source-v1") == data.source
    assert (
        await store.get_generation("matter-a", "acquisition-a", "source-v1", "parse-v1")
        == data.generation
    )


async def test_conflicting_batch_rolls_back_before_new_record(store):
    data = batch()
    await store.ingest_batch(data)
    changed = data.records[0].model_copy(update={"content": "changed"})
    new_record = data.records[1].model_copy(update={"native_id": "new", "ordinal": 40})
    conflict = ContextBatch(
        source=data.source, generation=data.generation, records=[new_record, changed]
    )
    with pytest.raises(ContextConflict):
        await store.ingest_batch(conflict)
    assert (await page(store, data))["items"] == [r.model_dump(mode="json") for r in data.records]


async def test_equal_source_bytes_do_not_collapse_occurrences(store):
    first, second = batch(), batch(occurrence="acquisition-b", unit="unit-b")
    one = await store.ingest_batch(first)
    two = await store.ingest_batch(second)
    assert one["source_key"] != two["source_key"]
    assert len((await page(store, first))["items"]) == 3
    assert len((await page(store, second))["items"]) == 3


async def test_matter_version_and_generation_are_isolated(store):
    data = batch()
    await store.ingest_batch(data)
    for other in (batch(matter="other"), batch(version="other"), batch(generation="other")):
        assert (await page(store, other))["items"] == []
    assert await store.get_source("other", "acquisition-a", "source-v1") is None


async def test_unknown_times_are_not_filled_in(store):
    data = batch(count=1)
    await store.ingest_batch(data)
    record = (await page(store, data))["items"][0]
    assert record["occurred_at"] is None
    assert record["known_at"] is None
    assert record["raw_time"] == "summer, year uncertain"
    assert (await store.get_source("matter-a", "acquisition-a", "source-v1")).acquired_at is None


async def test_pagination_preserves_source_order_exactly_once(store):
    data = batch(count=7)
    await store.ingest_batch(data)
    seen, cursor = [], -1
    while True:
        result = await page(store, data, after_ordinal=cursor, limit=2)
        seen.extend(r["native_id"] for r in result["items"])
        cursor = result["next_after_ordinal"]
        if cursor is None:
            break
    assert seen == [r.native_id for r in data.records]


async def test_changed_source_or_parser_metadata_is_not_overwritten(store):
    data = batch()
    await store.ingest_batch(data)
    source = data.source.model_copy(update={"source_ref": "b2://fixture/other.json"})
    parser = data.generation.model_copy(update={"parser_version": "2"})
    for conflict in (
        data.model_copy(update={"source": source}),
        data.model_copy(update={"generation": parser}),
    ):
        with pytest.raises(ContextConflict):
            await store.ingest_batch(conflict)
    assert await store.get_source("matter-a", "acquisition-a", "source-v1") == data.source


async def test_ordinal_collision_rejects_entire_append(store):
    data = batch()
    await store.ingest_batch(data)
    append = data.model_copy(
        update={
            "records": [
                data.records[0].model_copy(update={"native_id": "another", "ordinal": 0}),
            ]
        }
    )
    with pytest.raises(ContextConflict):
        await store.ingest_batch(append)
    assert len((await page(store, data))["items"]) == 3


async def test_duplicate_batch_keys_and_naive_times_reject_before_write(store):
    data = batch(count=1)
    with pytest.raises(ValidationError):
        ContextBatch(source=data.source, generation=data.generation, records=data.records * 2)
    with pytest.raises(ValidationError):
        ContextRecord.model_validate(
            {**data.records[0].model_dump(), "occurred_at": "2026-10-28T12:00:00"}
        )
    with pytest.raises(ValueError):
        await page(store, data, limit=True)
    assert (await page(store, data))["items"] == []


async def count_records(store) -> int:
    """Count every stored context record row, whatever its generation."""
    rows = await store._query("SELECT count() AS n FROM context_record GROUP ALL;")
    return rows[0][0]["n"] if rows[0] else 0


async def test_record_ids_are_deterministic_from_position_and_retries_are_no_ops(store):
    """Same scoped generation and ordinal give the same ID: a retry adds nothing."""
    from casebible_index.context.store import generation_key, record_id

    data = batch()
    await store.ingest_batch(data)
    first = await count_records(store)
    assert first == len(data.records)
    await store.ingest_batch(data)
    assert await count_records(store) == first, "an identical rewrite is a no-op"
    rows = await store._query("SELECT id, unit_id, version_id, generation_id FROM context_record;")
    stored = {str(row["id"]) for row in rows[0]}
    gkey = generation_key(
        data.source.matter_id,
        data.source.occurrence_id,
        data.source.version_id,
        data.generation.generation_id,
    )
    expected = {str(record_id(gkey, record.ordinal)) for record in data.records}
    assert stored == expected
    assert all(
        (row["unit_id"], row["version_id"], row["generation_id"])
        == (data.source.unit_id, data.source.version_id, data.generation.generation_id)
        for row in rows[0]
    )
    changed = data.model_copy(
        update={
            "records": [
                data.records[0].model_copy(update={"content": "different"}),
                *data.records[1:],
            ]
        }
    )
    with pytest.raises(ContextConflict):
        await store.ingest_batch(changed)
    assert await count_records(store) == first


async def test_two_occurrences_sharing_a_version_and_generation_keep_their_own_records(store):
    """Codex P1 (PR 49): the record key carries the occurrence, so neither collides nor vanishes."""
    first = batch(occurrence="acquisition-a")
    second = batch(occurrence="acquisition-b")
    await store.ingest_batch(first)
    await store.ingest_batch(second)  # identical payloads: must not be silently absorbed
    assert await count_records(store) == 2 * len(first.records)
    for data in (first, second):
        page = await store.list_records(
            data.source.matter_id,
            data.source.occurrence_id,
            data.source.version_id,
            data.generation.generation_id,
        )
        assert [r["ordinal"] for r in page["items"]] == [r.ordinal for r in data.records]


async def test_rows_stored_under_the_old_key_are_found_by_position_not_duplicated(store):
    """A record written before the key change is the same record on re-ingest."""
    from surrealdb import RecordID

    from casebible_index.context.store import _digest

    data = batch()
    await store.ingest_batch(data)
    # Re-home the stored rows under the earlier (unit, version, generation, ordinal) key.
    rows = (await store._query("SELECT * FROM context_record;"))[0]
    await store._query("DELETE context_record;")
    for row in rows:
        old = RecordID(
            "context_record",
            _digest([row["unit_id"], row["version_id"], row["generation_id"], row["ordinal"]]),
        )
        body = {k: v for k, v in row.items() if k != "id"}
        await store._query("CREATE $id CONTENT $body;", {"id": old, "body": body})
    await store.ingest_batch(data)
    assert await count_records(store) == len(data.records)
    changed = data.model_copy(
        update={"records": [data.records[0].model_copy(update={"content": "x"}), *data.records[1:]]}
    )
    with pytest.raises(ContextConflict):
        await store.ingest_batch(changed)
