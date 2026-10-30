"""Verify graph provenance, bounds and retry behavior without live data mutation."""

import copy
from types import SimpleNamespace

import pytest

from casebible_index.context.models import Generation, SourceVersion
from casebible_index.context.store import ContextConflict
from casebible_index.investigation.synapse import (
    build_snapshot,
    operation_key,
    publish_snapshot,
    rank_vectors,
    read_snapshot,
)


def selection():
    return dict(
        subject="fixture-owner",
        matter_id="fixture-matter",
        unit_id="fixture-unit",
        occurrence_id="fixture-occurrence",
        version_id="fixture-version",
        generation_id="fixture-parser",
        mode="LIVE",
    )


class Store:
    async def get_source(self, *_):
        return SourceVersion(
            **{
                k: v
                for k, v in selection().items()
                if k in {"matter_id", "unit_id", "occurrence_id", "version_id"}
            },
            source_ref="b2://fixture/version",
            source_kind="human_messaging",
            attribution="first_party",
        )

    async def get_generation(self, *_):
        return Generation(generation_id="fixture-parser", parser_id="fixture", parser_version="1")

    async def list_records(self, *_, **__):
        return {
            "next_after_ordinal": None,
            "items": [
                {
                    "native_id": "a",
                    "ordinal": 0,
                    "locator": {"line": 1},
                    "content": "Alice said yes",
                    "kind": "ctx_statement",
                    "native": {
                        "assertion": {"support_quote": "said yes"},
                        "explicit_entity_refs": ["alice", "bob"],
                    },
                },
                {
                    "native_id": "b",
                    "ordinal": 1,
                    "locator": {"line": 2},
                    "content": "Bob said no",
                    "parent_native_ids": ["a"],
                    "kind": "ctx_statement",
                    "native": {"assertion": {"support_quote": "invented quote"}},
                },
            ],
        }


class Filesystem:
    def __init__(self):
        self.data = {}
        self.writes = 0

    async def exists(self, path):
        return path in self.data

    async def mkdir(self, path, **_):
        self.data[path] = None

    async def read_text(self, path):
        return self.data[path]

    async def write_text(self, path, text):
        self.writes += 1
        self.data[path] = text


@pytest.mark.asyncio
async def test_scope_grounding_retry_and_cold_read():
    req = selection()
    graph = await build_snapshot(Store(), req)
    assert graph["assertions"][0]["citation"]["locator"] == {"line": 1}
    assert len(graph["assertions"]) == len(graph["unsupported"]) == 1
    assert graph["co_occurrences"] == [{"a": "alice", "b": "bob", "source_record_count": 1}]
    assert graph["nodes"][0]["known_at"] is None
    fs, binding = Filesystem(), SimpleNamespace(actor="fixture_actor")
    first = await publish_snapshot(fs, binding, req, graph)
    assert await publish_snapshot(fs, binding, req, graph) == first
    assert fs.writes == 1
    assert (await read_snapshot(fs, binding, req))[1] == first
    changed = copy.deepcopy(graph)
    changed["nodes"].pop()
    with pytest.raises(ContextConflict):
        await publish_snapshot(fs, binding, req, changed)
    with pytest.raises(ValueError, match="not published"):
        await read_snapshot(fs, binding, req | {"generation_id": "other"})
    with pytest.raises(ValueError, match="unavailable"):
        await build_snapshot(Store(), req | {"unit_id": "other"})


def test_vector_ranking_validates_dimensions_and_scope_identity():
    assert (
        rank_vectors(
            [1.0, 0.0], [{"id": "a", "embedding": [1.0, 0.0]}, {"id": "b", "embedding": [0.0, 1.0]}]
        )[0]["id"]
        == "a"
    )
    with pytest.raises(ValueError):
        rank_vectors([1.0], [{"id": "a", "embedding": [1.0, 0.0]}])
    assert operation_key(selection()) != operation_key(selection() | {"subject": "other"})
