"""Verify dataset persistence, stale-write rejection and scope using a filesystem double.

These are bounded repository contract tests, not hosted SurrealFS acceptance. No
database is created and no source bytes, credentials or external services are used.
"""

import asyncio
import copy
from contextlib import asynccontextmanager

import pytest

from casebible_index.context.models import SourceVersion
from casebible_index.datasets.models import (
    ArtifactCreate,
    ChunkCreate,
    ChunkUpdate,
    DatasetCreate,
    DatasetUpdate,
    DocumentCreate,
    DocumentUpdate,
    MetadataField,
    MetadataUpdate,
    RetrievalTest,
)
from casebible_index.datasets.processing import parse_document
from casebible_index.datasets.store import DatasetError, DatasetStore


class MemoryFs:
    """Retain exact written text with the donor filesystem's minimal async contract."""

    def __init__(self):
        self.files = {}
        self.directories = set()

    async def exists(self, path):
        return path in self.files or path in self.directories

    async def mkdir(self, path):
        self.directories.add(path)

    async def write_text(self, path, content):
        self.files[path] = content

    async def read_text(self, path):
        return self.files[path]


def make_store(fs=None, *, actor="owner", matter="matter-a"):
    fs = fs or MemoryFs()
    writer_lock = asyncio.Lock()

    @asynccontextmanager
    async def locked():
        async with writer_lock:
            yield

    return DatasetStore(fs, actor, locked, matter)


def source(occurrence="original-a", matter="matter-a"):
    return SourceVersion(
        matter_id=matter,
        unit_id="unit-a",
        occurrence_id=occurrence,
        version_id="original-version-a",
        provider_version_id="provider-version-a",
        source_ref="b2://original-vault/unaltered/source.txt",
        source_kind="document",
        attribution="first_party",
        metadata={"native": {"future": None}},
    )


async def dataset_with_chunk(store, name="set-a", content="distinctive silver orchard"):
    dataset = await store.create(DatasetCreate(name=name))
    document = await store.add_document(
        dataset["id"], DocumentCreate(expected_revision=1, name="source.txt", source=source())
    )
    chunk = await store.add_chunk(
        dataset["id"],
        ChunkCreate(
            expected_revision=2,
            document_id=document["document"]["id"],
            content=content,
            generation_id="parse-generation-a",
            locator={"native_pointer": "/paragraphs/0", "char_start": 0, "char_end": len(content)},
        ),
    )
    return dataset, document["document"], chunk["chunk"]


@pytest.mark.asyncio
async def test_fresh_empty_scope_and_cold_payload_reopen():
    store = make_store()
    assert (await store.list_datasets())["items"] == []
    dataset, document, chunk = await dataset_with_chunk(store)
    cold = make_store(store.fs)
    assert (await cold.get(dataset["id"]))["counts"] == {
        "documents": 1,
        "chunks": 1,
        "artifacts": 0,
    }
    restored = (await cold.page(dataset["id"], "chunks"))["items"][0]
    assert restored == chunk
    assert restored["source"] == document["source"]
    assert restored["source"]["metadata"]["native"]["future"] is None
    assert (await make_store(store.fs, actor="other").list_datasets())["items"] == []
    assert (await make_store(store.fs, matter="other").list_datasets())["items"] == []


@pytest.mark.asyncio
async def test_concurrent_writers_cannot_both_commit_one_revision():
    store = make_store()
    dataset = await store.create(DatasetCreate(name="initial"))
    results = await asyncio.gather(
        *(
            store.update(dataset["id"], DatasetUpdate(expected_revision=1, name=label))
            for label in ("left", "right")
        ),
        return_exceptions=True,
    )
    assert sum(isinstance(result, DatasetError) for result in results) == 1
    assert (await store.get(dataset["id"]))["revision"] == 2
    assert len([path for path in store.fs.files if "/revisions/" in path]) == 2


@pytest.mark.asyncio
async def test_payload_tampering_is_error_not_empty_result():
    store = make_store()
    dataset = await store.create(DatasetCreate(name="authentic"))
    payload = next(path for path in store.fs.files if "/revisions/" in path)
    store.fs.files[payload] = store.fs.files[payload].replace("authentic", "tampered")
    with pytest.raises(DatasetError, match="readback differs"):
        await store.get(dataset["id"])


@pytest.mark.asyncio
async def test_generation_edit_guard_and_original_immutability():
    store = make_store()
    dataset, document, chunk = await dataset_with_chunk(store)
    before = copy.deepcopy(document["source"])
    with pytest.raises(DatasetError, match="generation changed"):
        await store.update_chunk(
            dataset["id"],
            chunk["id"],
            ChunkUpdate(expected_revision=3, generation_id="wrong-generation", content="edited"),
        )
    saved = await store.update_chunk(
        dataset["id"],
        chunk["id"],
        ChunkUpdate(
            expected_revision=3,
            generation_id=chunk["generation_id"],
            content="reviewed derived text",
        ),
    )
    assert saved["chunk"]["revision"] == 2
    assert saved["chunk"]["source"] == before
    old_revision_files = [text for path, text in store.fs.files.items() if "/3-" in path]
    assert any("distinctive silver orchard" in text for text in old_revision_files)


@pytest.mark.asyncio
async def test_chunk_cursor_rejects_filter_and_revision_changes():
    store = make_store()
    dataset, document, chunk = await dataset_with_chunk(store)
    await store.add_chunk(
        dataset["id"],
        ChunkCreate(
            expected_revision=3,
            document_id=document["id"],
            content="second",
            generation_id="generation-b",
            locator={"line": 2},
        ),
    )
    first = await store.page(dataset["id"], "chunks", limit=1)
    assert first["next_cursor"]
    with pytest.raises(DatasetError, match="Cursor selection changed"):
        await store.page(
            dataset["id"],
            "chunks",
            cursor=first["next_cursor"],
            limit=1,
            document_id=document["id"],
        )
    await store.update_chunk(
        dataset["id"],
        chunk["id"],
        ChunkUpdate(expected_revision=4, generation_id=chunk["generation_id"], enabled=False),
    )
    with pytest.raises(DatasetError, match="Cursor selection changed"):
        await store.page(dataset["id"], "chunks", cursor=first["next_cursor"], limit=1)


@pytest.mark.asyncio
async def test_dataset_retrieval_never_reads_other_datasets_or_disabled_chunks():
    store = make_store()
    first, document, chunk = await dataset_with_chunk(store, content="silver orchard")
    second, _, _ = await dataset_with_chunk(store, name="other", content="orchard private-other")
    result = await store.retrieve(first["id"], RetrievalTest(query="orchard"))
    assert [hit["chunk_id"] for hit in result["hits"]] == [chunk["id"]]
    assert result["candidate_count"] == 1
    assert (await store.retrieve(first["id"], RetrievalTest(query="private-other")))["hits"] == []
    await store.update_document(
        first["id"], document["id"], DocumentUpdate(expected_revision=3, enabled=False)
    )
    assert (await store.retrieve(first["id"], RetrievalTest(query="orchard")))["hits"] == []
    assert (await store.retrieve(second["id"], RetrievalTest(query="orchard")))["total"] == 1


@pytest.mark.asyncio
async def test_metadata_schema_types_and_scope_match():
    store = make_store()
    dataset = await store.create(DatasetCreate(name="typed"))
    await store.update_metadata(
        dataset["id"],
        MetadataUpdate(
            expected_revision=1, fields=[MetadataField(name="year", type="number", required=True)]
        ),
    )
    with pytest.raises(DatasetError, match="Metadata type differs"):
        await store.add_document(
            dataset["id"],
            DocumentCreate(
                expected_revision=2, name="bad", source=source(), metadata={"year": True}
            ),
        )
    document = await store.add_document(
        dataset["id"],
        DocumentCreate(expected_revision=2, name="good", source=source(), metadata={"year": 2026}),
    )
    await store.add_chunk(
        dataset["id"],
        ChunkCreate(
            expected_revision=3,
            document_id=document["document"]["id"],
            content="orchard",
            generation_id="generation",
            locator={"line": 0},
        ),
    )
    assert (
        await store.retrieve(
            dataset["id"], RetrievalTest(query="orchard", metadata_filter={"year": 2026})
        )
    )["total"] == 1
    assert (
        await store.retrieve(
            dataset["id"], RetrievalTest(query="orchard", metadata_filter={"year": 2025})
        )
    )["total"] == 0
    with pytest.raises(DatasetError, match="undefined dataset field"):
        await store.retrieve(
            dataset["id"], RetrievalTest(query="orchard", metadata_filter={"unknown": 1})
        )


@pytest.mark.asyncio
async def test_artifact_pins_and_membership_removal_preserve_original_and_history():
    store = make_store()
    dataset, document, _ = await dataset_with_chunk(store)
    with pytest.raises(DatasetError, match="outside dataset membership"):
        await store.add_artifact(
            dataset["id"],
            ArtifactCreate(
                expected_revision=3,
                name="bad",
                kind="created_work",
                content={"text": "derived"},
                source_pins=[source("other")],
            ),
        )
    saved = await store.add_artifact(
        dataset["id"],
        ArtifactCreate(
            expected_revision=3,
            document_id=document["id"],
            name="work",
            kind="created_work",
            content={"future": [None, False]},
            source_pins=[SourceVersion.model_validate(document["source"])],
        ),
    )
    assert (await store.artifact(dataset["id"], saved["artifact"]["id"]))["content"] == {
        "future": [None, False]
    }
    before_files = set(store.fs.files)
    await store.delete_document(dataset["id"], document["id"], 4)
    assert (await store.page(dataset["id"], "chunks"))["items"] == []
    assert (await store.page(dataset["id"], "artifacts"))["items"] == []
    assert before_files <= set(store.fs.files)
    assert source().source_ref == document["source"]["source_ref"]


@pytest.mark.asyncio
async def test_server_matter_cannot_be_overridden_by_member_body():
    store = make_store()
    dataset = await store.create(DatasetCreate(name="case"))
    with pytest.raises(DatasetError, match="server-approved case scope"):
        await store.add_document(
            dataset["id"],
            DocumentCreate(
                expected_revision=1, name="foreign", source=source(matter="different-matter")
            ),
        )


def test_plain_text_parser_preserves_unicode_and_native_source_coordinates():
    text = "  CafÃ©\r\nÎ» <source>\n"
    parsed = parse_document(
        source().model_dump(mode="json"), "plain_text", text.encode(), "generation"
    )
    assert parsed["records"][0]["content"] == text
    assert parsed["records"][0]["locator"]["char_end"] == len(text)
    assert parsed["source"] == source().model_dump(mode="json")


@pytest.mark.asyncio
async def test_vector_and_hybrid_use_exact_model_revision_and_scope(monkeypatch):
    from casebible_index.datasets import providers

    store = make_store()
    dataset, _, chunk = await dataset_with_chunk(store)

    def retain(value):
        import hashlib

        value["chunks"][chunk["id"]]["embedding"] = {
            "model_id": "configured-model",
            "vector": [1.0, 0.0],
            "dimensions": 2,
            "content_sha256": hashlib.sha256(chunk["content"].encode()).hexdigest(),
        }

    await store.mutate(dataset["id"], 3, "fixture.embedding", chunk["id"], retain)
    calls = []

    async def embed(texts, model_id=None, *, query=False):
        calls.append((texts, model_id, query))
        return [[1.0, 0.0]], "configured-model"

    monkeypatch.setattr(providers, "embed_texts", embed)
    vector = await store.retrieve(dataset["id"], RetrievalTest(query="orchard", mode="vector"))
    assert vector["hits"][0]["score"] == 1
    assert vector["hits"][0]["embedding_model_id"] == "configured-model"
    assert calls == [(["orchard"], "configured-model", True)]
    hybrid = await store.retrieve(dataset["id"], RetrievalTest(query="orchard", mode="hybrid"))
    assert hybrid["hits"][0]["keyword_score"] > 0
    assert hybrid["hits"][0]["vector_score"] == 1
    await store.update_chunk(
        dataset["id"],
        chunk["id"],
        ChunkUpdate(
            expected_revision=4,
            generation_id=chunk["generation_id"],
            content="changed source-derived interpretation",
        ),
    )
    with pytest.raises(DatasetError, match="same actual embedding model"):
        await store.retrieve(dataset["id"], RetrievalTest(query="orchard", mode="vector"))


@pytest.mark.asyncio
async def test_staged_chunks_are_inspectable_but_excluded_from_retrieval():
    store = make_store()
    dataset, _, chunk = await dataset_with_chunk(store)
    await store.mutate(
        dataset["id"],
        3,
        "fixture.stage",
        chunk["id"],
        lambda value: value["chunks"][chunk["id"]].update(status="staged"),
    )
    assert (await store.page(dataset["id"], "chunks"))["items"][0]["status"] == "staged"
    assert (await store.retrieve(dataset["id"], RetrievalTest(query="orchard")))["hits"] == []


@pytest.mark.asyncio
async def test_compilation_preserves_citations_and_never_infers_event_dates():
    from casebible_index.datasets.compilation import compile_content

    store = make_store()
    dataset, document, chunk = await dataset_with_chunk(
        store, content="Owner mentioned 2026-10-30 and invalid 2026-99-99. Unknown occurrence time."
    )
    value = await store._load(dataset["id"])
    bodies, pins, count, documents = compile_content(value, {"request_id": "compile-run"})
    assert set(bodies) == {"wiki", "tree", "graph", "mindmap", "timeline"}
    assert pins == [document["source"]]
    assert count == documents == 1
    for body in bodies.values():
        assert body["inference"] == "none"
        assert body["citations"][0]["chunk_id"] == chunk["id"]
        assert body["citations"][0]["source"] == document["source"]
    timeline = bodies["timeline"]
    assert timeline["entries"][0]["date_text"] == "2026-10-30"
    assert timeline["entries"][0]["occurred_at"] is None
    assert timeline["unvalidated_date_mentions"][0]["date_text"] == "2026-99-99"
    assert all(edge["predicate"] == "contains" for edge in bodies["graph"]["edges"])


@pytest.mark.asyncio
async def test_provider_requests_no_truncation_and_checks_result_index_identity():
    from casebible_index.datasets.providers import embed_exact

    class Client:
        embed_model = "configured-model"
        dimensions = 2

        async def _post(self, path, payload):
            assert path == "/embeddings"
            assert payload["truncate"] == "NONE"
            assert payload["input_type"] == "passage"
            return {"data": [{"index": 1, "embedding": [0, 1]}, {"index": 0, "embedding": [1, 0]}]}

    assert await embed_exact(Client(), ["first", "second"], "passage") == [[1, 0], [0, 1]]

    class Duplicate(Client):
        async def _post(self, path, payload):
            return {"data": [{"index": 0, "embedding": [1, 0]}, {"index": 0, "embedding": [1, 0]}]}

    with pytest.raises(DatasetError, match="indices differ"):
        await embed_exact(Duplicate(), ["first", "second"], "passage")
