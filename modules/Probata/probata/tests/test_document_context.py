"""Verify document context stages with synthetic sources and injected adapters.

Inputs: temporary UTF-8 files and deterministic doubles. Outputs: assertions.
Effects: temporary stage writes only; choose for retry/locator/vector contracts.
"""

import json
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from server.analysis import document_context as context


class Neural:
    """Return deterministic test boundaries without loading neural weights."""

    def chunk(self, text):
        return [
            SimpleNamespace(start_index=0),
            SimpleNamespace(start_index=len(text) // 2),
        ]


class Embedder:
    """Provide deterministic 2048-dimensional vectors with exact input readback."""

    model = "synthetic-nim"
    calls = 1

    def embed(self, texts):
        self.texts = texts
        return [[(index + 1) / 10] * 2048 for index, _ in enumerate(texts)]


class Store:
    """Model additive search publication, independent reads and transient failures."""

    collection = "DocEvents20261001"
    vector_name = "text_nim"
    base = "https://synthetic.invalid"

    def __init__(self):
        self.objects = {}
        self.fail_after = None

    def get(self, key):
        return deepcopy(self.objects.get(key))

    def add(self, obj):
        if self.fail_after is not None and len(self.objects) >= self.fail_after:
            raise RuntimeError("transient write failure")
        self.objects[obj["id"]] = deepcopy(obj)


@pytest.fixture
def request_params(tmp_path, monkeypatch):
    """Bind synthetic source and derived roots; output params, effects isolated temporary files."""
    source = tmp_path / "source"
    source.mkdir()
    path = source / "document.md"
    path.write_bytes(
        (
            "# First 😀\r\n"
            + "Narrative café 漢字.\r\n" * 900
            + "\r\n# Later\r\nA closing question?\r\n"
        ).encode("utf-8")
    )
    monkeypatch.setenv("AI_CONTEXT_SOURCE_ROOT", str(source))
    monkeypatch.setenv("DOCUMENT_CONTEXT_ROOT", str(tmp_path / "derived"))
    monkeypatch.setenv("CONTEXT_SEARCH_WEAVIATE_URL", Store.base)
    monkeypatch.setenv("CONTEXT_SEARCH_DOCUMENT_COLLECTION", Store.collection)
    return {
        "contract_version": context.VERSION,
        "pipeline_recipe": context.PIPELINE_RECIPE,
        "source_workflow_id": "context-source:synthetic-original",
        "workflow_id": "context-source:synthetic-original",
        "source_ref": path.as_uri(),
        "source_version_id": "3d267a43-2427-451d-9514-00d3543cab36",
        "source_kind": "narrative",
        "source_format": "markdown",
        "request_id": "synthetic-request",
        "temporal_run_id": "synthetic-run",
        "title": "Synthetic account",
        "attribution": "mixed",
    }


def advance(params, name, **kwargs):
    """Call one stage and attach its returned reference; output receipt, effects named synthetic stage."""
    result = getattr(context, name)(params, **kwargs)
    key = {
        "retain": "retained_ref",
        "decode": "decoded_ref",
        "scan_tag": "scan_tag_ref",
        "split": "split_ref",
        "chunk": "prepared_ref",
        "embed": "embeddings_ref",
        "publish": "publication_ref",
    }.get(name)
    if key:
        params[key] = result["bundle_ref"]
    if name == "retain" and params.get("pipeline_recipe") == context.PIPELINE_RECIPE:
        params["generation_ref"] = result["generation_ref"]
        params["chunker_id"] = result["chunker_id"]
    return result


def prepared(params):
    """Run synthetic preparation; inputs params, output prepared receipt, effects temporary stage writes."""
    advance(params, "retain")
    advance(params, "decode")
    advance(params, "scan_tag", segmenter=False)
    advance(params, "split")
    return advance(params, "chunk")


def test_complete_unicode_coverage_and_document_projection(request_params):
    params = request_params
    retained = advance(params, "retain")
    raw = Path(context._path(params, "body.raw")).read_bytes()
    advance(params, "decode")
    advance(params, "scan_tag", segmenter=False)
    advance(params, "split")
    result = advance(params, "chunk")
    bundle = context._read(params, "prepared", result["bundle_ref"])
    assert "document-scan-split-chonkie/v2" in result["chunker_id"]
    assert "neural" not in result["chunker_id"]
    assert "".join(chunk["text"] for chunk in bundle["chunks"]).encode("utf-8") == raw
    for item in bundle["chunks"]:
        assert raw.decode("utf-8")[item["start"] : item["end"]] == item["text"]
        assert item["offset_unit"] == "unicode_codepoint"
    assert bundle["chunks"][0]["heading"] == "# First 😀\r"
    embedder = Embedder()
    embedded = advance(params, "embed", embedder=embedder)
    assert embedded["vectors"] == result["chunks"] and embedded["dimensions"] == 2048
    assert embedder.texts == [chunk["text"] for chunk in bundle["chunks"]]
    store = Store()
    advance(params, "publish", store=store)
    verified = advance(params, "verify", store=store)
    assert verified["objects_verified"] == result["chunks"]
    assert verified["body_ref"] == retained["body_ref"]
    assert all(
        obj["properties"]["record_kind"] == "document" for obj in store.objects.values()
    )
    assert all("pg_table" not in obj["properties"] for obj in store.objects.values())
    assert all(
        json.loads(obj["properties"]["provenance"][0])["attribution"] == "mixed"
        for obj in store.objects.values()
    )
    assert "text" not in verified and "vectors" not in verified


def test_retained_retry_uses_saved_bytes_without_source(request_params, monkeypatch):
    params = request_params
    first = advance(params, "retain")
    monkeypatch.setattr(
        context,
        "_source_bytes",
        lambda _: (_ for _ in ()).throw(RuntimeError("source unavailable")),
    )
    assert advance(params, "retain") == first
    decoded = advance(params, "decode")
    assert decoded["records"] == 1


@pytest.mark.parametrize("failure", ["transport", "count", "nan", "dimension", "zero"])
def test_embedding_failure_is_retained_and_never_repeated_automatically(
    request_params, failure
):
    params = request_params
    prepared(params)

    class Failed(Embedder):
        def embed(self, texts):
            if failure == "transport":
                raise RuntimeError("HTTP 503")
            vectors = super().embed(texts)
            if failure == "count":
                return vectors[:-1]
            if failure == "nan":
                vectors[0][0] = float("nan")
            elif failure == "zero":
                vectors[0] = [0.0] * 2048
            else:
                vectors[0] = [0.0]
            return vectors

    with pytest.raises(RuntimeError):
        advance(params, "embed", embedder=Failed())
    assert not context._path(params, "embedded.json").exists()
    replacement = Embedder()
    with pytest.raises(context.ContextInvalid, match="failed or unknown"):
        advance(params, "embed", embedder=replacement)
    assert not hasattr(replacement, "texts")


def test_publication_partial_retry_and_missing_vectors(request_params):
    params = request_params
    prepared(params)
    advance(params, "embed", embedder=Embedder())
    store = Store()
    store.fail_after = 1
    with pytest.raises(RuntimeError, match="transient"):
        advance(params, "publish", store=store)
    assert len(store.objects) == 1
    assert not context._path(params, "published.json").exists()
    store.fail_after = None
    publication = advance(params, "publish", store=store)
    assert publication["objects_written"] == len(store.objects)
    assert advance(params, "publish", store=store) == publication
    first = next(iter(store.objects.values()))
    vectors = first.pop("vectors")
    with pytest.raises(RuntimeError, match="readback"):
        advance(params, "verify", store=store)
    assert not context._path(params, "verified.json").exists()
    first["vectors"] = vectors
    assert advance(params, "verify", store=store)["objects_verified"] == len(
        store.objects
    )


def test_decode_is_strict_and_preserves_retention(request_params, monkeypatch):
    monkeypatch.setattr(context, "_source_bytes", lambda _: b"invalid\xffUTF8")
    params = request_params
    retained = advance(params, "retain")
    with pytest.raises(context.ContextInvalid, match="UTF-8"):
        advance(params, "decode")
    assert (
        context._read(params, "retained", retained["bundle_ref"])["status"]
        == "complete"
    )
    assert not context._path(params, "decoded.json").exists()


def test_chunk_bound_does_not_cache_partial_coverage(request_params):
    params = request_params
    params["max_chunks"] = 1
    advance(params, "retain")
    advance(params, "decode")
    advance(params, "scan_tag", segmenter=False)
    advance(params, "split")
    with pytest.raises(context.ContextInvalid, match="chunk bound"):
        advance(params, "chunk")
    assert not context._path(params, "prepared.json").exists()


def test_cross_source_references_are_rejected(request_params):
    params = request_params
    prepared(params)
    changed = {**params, "source_version_id": "7ab79a78-6385-43a7-99f6-324fb299c5c5"}
    with pytest.raises(
        context.ContextInvalid, match="generation/recipe/source pins changed"
    ):
        advance(changed, "embed", embedder=Embedder())


def test_explicit_document_collection_required(monkeypatch):
    monkeypatch.delenv("CONTEXT_SEARCH_DOCUMENT_COLLECTION", raising=False)
    monkeypatch.setenv("CONTEXT_SEARCH_WEAVIATE_URL", "http://synthetic.invalid")
    with pytest.raises(context.ContextInvalid):
        context._store()


def test_float32_vector_tolerance_and_missing_vector():
    expected = {
        "properties": {"record_kind": "document"},
        "vectors": {"text_nim": [0.1] * 2048},
    }
    actual = deepcopy(expected)
    actual["vectors"]["text_nim"] = [0.10000000149011612] * 2048
    assert context._matches(actual, expected)
    actual["vectors"]["text_nim"][0] = float("inf")
    assert not context._matches(actual, expected)


@pytest.mark.parametrize("indices", [[0, 0], [0], [0, 2], [False, 1], [1, 0]])
def test_strict_nim_preserves_inputs_and_validates_indices(monkeypatch, indices):
    """Exercise exact NIM payload and index validation; inputs synthetic HTTP, output assertions, no network effects."""
    from server.context_chunks import config, embed

    sent = []
    texts = [" 😀 data:image/png exact\r\n", "Second passage"]

    class Http:
        def post(self, url, *, json, headers):
            sent.append(json)
            return SimpleNamespace(
                status_code=200,
                json=lambda: {
                    "data": [
                        {"index": index, "embedding": [float(index + 1)] * 2048}
                        for index in indices
                    ]
                },
            )

    monkeypatch.setattr(
        config,
        "load_config",
        lambda: config.ChunkConfig(
            weaviate_url="http://synthetic.invalid", api_key="synthetic"
        ),
    )
    original = embed.NimEmbedder.__init__

    def init(self, settings):
        original(self, settings, http=Http())

    monkeypatch.setattr(embed.NimEmbedder, "__init__", init)
    adapter = context._embedder()
    if indices == [1, 0]:
        result = adapter.embed(texts)
        assert result[0][0] == 1 and result[1][0] == 2
    else:
        with pytest.raises(RuntimeError, match="indices"):
            adapter.embed(texts)
    assert sent[0]["input"] == texts
    assert sent[0]["truncate"] == "NONE"
    assert sent[0]["input_type"] == "passage"


def test_interrupted_atomic_retention_retries_without_poisoned_reference(
    request_params, monkeypatch
):
    """Simulate failure before publication link; output complete retry, effects retained staging files only."""
    params = request_params
    link = context.os.link
    attempts = []

    def fail_once(source, target):
        if target.name == "body.raw":
            attempts.append(source)
            if len(attempts) == 1:
                raise OSError("interrupted before publish")
        return link(source, target)

    monkeypatch.setattr(context.os, "link", fail_once)
    with pytest.raises(OSError, match="interrupted"):
        advance(params, "retain")
    assert not context._path(params, "body.raw").exists()
    result = advance(params, "retain")
    assert result["status"] == "complete"
    assert (
        context._path(params, "body.raw").read_bytes() == Path(attempts[0]).read_bytes()
    )


def test_new_temporal_run_reuses_stable_request_generation(request_params, monkeypatch):
    """Reuse every successful stage across runs; inputs one request, output identical refs/objects, no second provider call."""
    params = request_params
    store = Store()
    first = [
        advance(params, "retain"),
        advance(params, "decode"),
        advance(params, "scan_tag", segmenter=False),
        advance(params, "split"),
        advance(params, "chunk"),
        advance(params, "embed", embedder=Embedder()),
        advance(params, "publish", store=store),
        advance(params, "verify", store=store),
    ]
    original = deepcopy(store.objects)
    rerun = {
        **params,
        "temporal_run_id": "replacement-temporal-run",
        "workflow_id": "replacement-workflow",
        "temporal_activity_id": "replacement-activity",
    }

    def unavailable(*args):
        raise AssertionError(
            "successful generation must be reused without another source/model call"
        )

    monkeypatch.setattr(context, "_source_bytes", unavailable)
    second = [
        advance(rerun, "retain"),
        advance(rerun, "decode"),
        advance(rerun, "scan_tag", segmenter=unavailable),
        advance(rerun, "split"),
        advance(rerun, "chunk"),
        advance(rerun, "embed", embedder=SimpleNamespace(embed=unavailable)),
        advance(rerun, "publish", store=store),
        advance(rerun, "verify", store=store),
    ]
    assert [item["bundle_ref"] for item in first] == [
        item["bundle_ref"] for item in second
    ]
    assert [item["body_ref"] for item in first] == [item["body_ref"] for item in second]
    assert store.objects == original
    assert first[0]["attempt"]["temporal_run_id"] == "synthetic-run"
    assert second[0]["attempt"]["temporal_run_id"] == "replacement-temporal-run"
    assert second[0]["attempt"]["temporal_activity_id"] == "replacement-activity"
    for obj in store.objects.values():
        provenance = json.loads(obj["properties"]["provenance"][0])
        assert "temporal_run_id" not in provenance
        assert provenance["workflow_id"] == params["source_workflow_id"]
        assert provenance["source_workflow_id"] == params["source_workflow_id"]
        assert obj["properties"]["ingest_run_id"] == params["request_id"]


@pytest.mark.parametrize(
    "change",
    [
        {"request_id": "distinct-account-request"},
        {"source_version_id": "22e38553-31bf-48bf-a640-133419552562"},
        {"attribution": "ai_derived"},
        {"title": "Distinct account title"},
    ],
)
def test_distinct_generation_never_merges_accounts(request_params, change):
    """Keep changed identity in separate storage and objects; inputs changed coordinates, output disjoint IDs, effects test stores."""
    first_params = request_params
    second_params = {**first_params, **change}
    assert context._path(first_params, "body.raw") != context._path(
        second_params, "body.raw"
    )
    store = Store()
    for params in (first_params, second_params):
        prepared(params)
        advance(params, "embed", embedder=Embedder())
        advance(params, "publish", store=store)
    first_objects, _ = context._objects(first_params, store)
    second_objects, _ = context._objects(second_params, store)
    assert {item["id"] for item in first_objects}.isdisjoint(
        item["id"] for item in second_objects
    )
    assert len(store.objects) == len(first_objects) + len(second_objects)


def test_chunker_configuration_changes_generation(request_params, monkeypatch):
    """Keep different partition configurations isolated; input version change, output new storage scope, no model effects."""
    original = context._path(request_params, "body.raw")
    monkeypatch.setattr(
        context, "_chunker_id", lambda: "synthetic-updated-chunk-config"
    )
    assert context._path(request_params, "body.raw") != original


def test_zero_vector_readback_cannot_verify():
    """Reject zero readback even within numeric tolerance; input tiny nonzero expected vector, output false, no effects."""
    expected = {
        "properties": {"record_kind": "document"},
        "vectors": {"text_nim": [1e-10] * 2048},
    }
    actual = {
        "properties": expected["properties"],
        "vectors": {"text_nim": [0.0] * 2048},
    }
    assert not context._matches(actual, expected)


def test_optional_source_hash_matches_exact_bytes_and_survives_identity(request_params):
    """Check a supplied digest without requiring one; inputs source bytes, output retained identity/readback, effects temp files."""
    import hashlib

    params = request_params
    raw = context._source_bytes(params)
    unpinned_path = context._path(params, "body.raw")
    params["source_sha256"] = hashlib.sha256(raw).hexdigest().upper()
    assert context._path(params, "body.raw") != unpinned_path
    receipt = advance(params, "retain")
    retained = context._read(params, "retained", receipt["bundle_ref"])
    assert retained["source"]["source_sha256"] == params["source_sha256"].lower()
    assert context._body(params, retained) == raw
    assert advance(params, "decode")["records"] == 1
    assert advance(params, "retain")["bundle_ref"] == receipt["bundle_ref"]


def test_optional_source_hash_mismatch_fails_before_stage_writes(
    request_params, monkeypatch
):
    """Reject mismatched supplied digests before retention; inputs mismatched source pin, output failure, no stage effects."""
    params = {**request_params, "source_sha256": "0" * 64}
    monkeypatch.setattr(
        context, "_write_bytes", lambda *_: pytest.fail("hash mismatch must not write")
    )
    with pytest.raises(
        context.ContextInvalid, match="differs from supplied source_sha256"
    ):
        advance(params, "retain")
    assert not context._root().exists()


@pytest.mark.parametrize("digest", ["bad-digest", "a" * 63, 17])
def test_optional_source_hash_syntax_is_validated(request_params, digest):
    """Validate supplied digest syntax before I/O; input malformed pin, output permanent error, no effects."""
    with pytest.raises(context.ContextInvalid, match="source_sha256"):
        advance({**request_params, "source_sha256": digest}, "retain")
    assert not context._root().exists()


def test_absent_source_hash_remains_accepted_without_digest_identity(request_params):
    """Accept absent or empty pins identically; inputs unpinned request, output retained source, effects temp files."""
    params = request_params
    assert context.identity(params)["source_sha256"] == ""
    assert context.identity({**params, "source_sha256": ""}) == context.identity(params)
    assert advance(params, "retain")["status"] == "complete"
    assert advance(params, "decode")["records"] == 1
