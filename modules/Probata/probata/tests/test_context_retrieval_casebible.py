"""The CaseBible context leg over the Superindex's POST /chunks/search (Postgres full-text + pgvector).

Byline: Claude Code · Opus 5.5 · 2026-11-05 (rewritten for the Postgres search; the vector-store collection was empty).
The HTTP transport stands in for the Superindex so the request and response contracts are checked exactly; the live
check runs against the deployed Superindex.
"""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from server.api.context_retrieval_routes import ContextQuery
from server.core.retrieval_casebible import casebible_body, casebible_hits
from server.core.retrieval_composition import collect_legs
from server.core.retrieval_contracts import RetrievalRequest, RetrievalScope
from server.core.retrieval_readers import ContextReaders, ReaderConfig

COLLECTION = "si.si_chunk_text_20261015"
ORIGIN = "http://superindex.invalid"


def _hit(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "object_id": "chunk-77",
        "score": 0.031,
        "text": "synthetic chunk text",
        "source_id": "consignatio-vault-v1",
        "version_id": "version-9",
        "document_id": "document-5",
        "content_hash": "a" * 64,
        "sha1": "b" * 40,
        "chunk_index": 2,
        "char_start": 128,
        "char_end": 148,
        "record_kind": "document_chunk",
        "vault_key": "consignatio/vault/v1/source/document.pdf",
        "catalog_path": "source/document.pdf",
        "filename": "document.pdf",
        "resolution": "resolved",
    }
    row.update(overrides)
    return row


def _result(*hits: dict[str, object], collection: str = COLLECTION) -> dict[str, object]:
    return {"collection": collection, "hits": list(hits)}


def _request(mode: str, *, scope: RetrievalScope | None = None) -> RetrievalRequest:
    return RetrievalRequest(
        request_id="casebible-test",
        query="synthetic query",
        mode=mode,
        scope=scope or RetrievalScope(),
        legs=("casebible",),
        per_leg_limit=5,
    )


def _readers(handler) -> ContextReaders:
    return ContextReaders(
        ReaderConfig(intake_url=ORIGIN, casebible_collection=COLLECTION),
        transport=httpx.MockTransport(handler),
    )


def test_adapter_preserves_source_document_version_hash_and_offsets() -> None:
    hit = casebible_hits(COLLECTION, _result(_hit()), mode="keyword", limit=5)[0]
    citation = hit.citation
    assert (citation.collection, citation.object_id, citation.source_id, citation.document_id) == (
        COLLECTION,
        "chunk-77",
        "consignatio-vault-v1",
        "document-5",
    )
    assert citation.chunk_index == 2 and citation.content_hash == "a" * 64 and citation.vector_name is None
    assert citation.locator["version_id"] == "version-9"
    assert citation.locator["sha1"] == "b" * 40
    assert (citation.locator["char_start"], citation.locator["char_end"]) == ("128", "148")
    assert casebible_hits(COLLECTION, _result(_hit()), mode="hybrid", limit=5)[0].citation.vector_name == "text_nim"


@pytest.mark.parametrize("field", ["source_id", "document_id", "version_id", "content_hash", "object_id", "text"])
def test_adapter_rejects_missing_identity(field: str) -> None:
    with pytest.raises(ValueError, match=field):
        casebible_hits(COLLECTION, _result(_hit(**{field: ""})), mode="keyword", limit=5)


def test_adapter_rejects_other_collections_and_oversized_lists() -> None:
    with pytest.raises(ValueError, match="collection differs"):
        casebible_hits(COLLECTION, _result(_hit(), collection="si.other"), mode="keyword", limit=5)
    with pytest.raises(ValueError, match="invalid CaseBible result list"):
        casebible_hits(COLLECTION, _result(*[_hit()] * 6), mode="keyword", limit=5)


def test_request_body_carries_mode_limit_and_only_path_prefix() -> None:
    body = casebible_body("q", "hybrid", 5, RetrievalScope(path_prefix="consignatio/vault/v1/si_datasets/"))
    assert body == {"query": "q", "mode": "hybrid", "limit": 5, "path_prefix": "consignatio/vault/v1/si_datasets/"}
    with pytest.raises(ValueError, match="wildcards"):
        casebible_body("q", "keyword", 5, RetrievalScope(path_prefix="consignatio/*"))


def test_reader_posts_to_chunks_search_for_each_supported_mode() -> None:
    calls: list[tuple[str, dict[str, object]]] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append((str(request.url), json.loads(request.content)))
        return httpx.Response(200, json=_result(_hit()))

    readers = _readers(handle)

    async def run() -> None:
        for mode in ("keyword", "hybrid"):
            assert len(await readers.casebible(_request(mode))) == 1

    asyncio.run(run())
    assert [url for url, _ in calls] == [ORIGIN + "/chunks/search"] * 2
    assert [body["mode"] for _, body in calls] == ["keyword", "hybrid"]


def test_vector_mode_and_unsupported_scopes_fail_the_leg() -> None:
    readers = _readers(lambda _: httpx.Response(200, json=_result()))

    async def run() -> None:
        with pytest.raises(ValueError, match="keyword and hybrid"):
            await readers.casebible(_request("vector"))
        with pytest.raises(ValueError, match="path_prefix only"):
            await readers.casebible(_request("keyword", scope=RetrievalScope(source_id="consignatio-vault-v1")))

    asyncio.run(run())


def test_unavailable_search_fails_leg_while_empty_result_succeeds() -> None:
    failing = _readers(lambda _: httpx.Response(503, json={"detail": "down"}))
    empty = _readers(lambda _: httpx.Response(200, json=_result()))

    async def run() -> None:
        failed = await collect_legs(_request("keyword"), failing.legs())
        empty_result = await collect_legs(_request("keyword"), empty.legs())
        assert failed["outcomes"][0].status == "failed"
        assert empty_result["outcomes"][0].status == "success"
        assert empty_result["outcomes"][0].count == 0

    asyncio.run(run())


def test_capability_reports_configuration_without_probing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CONTEXT_RETRIEVAL_CASEBIBLE_COLLECTION", raising=False)
    assert ReaderConfig.from_environment().casebible_collection == ""
    assert ContextReaders(ReaderConfig()).capabilities()["legs"]["casebible"]["state"] == "unconfigured"
    bad = ContextReaders(ReaderConfig(intake_url=ORIGIN, casebible_collection="CaseBibleChunks20261002"))
    assert bad.casebible_capability()["state"] == "invalid_configuration"
    good = ContextReaders(ReaderConfig(intake_url=ORIGIN, casebible_collection=COLLECTION)).casebible_capability()
    assert good["state"] == "configured"
    assert good["configured_modes"] == ["hybrid", "keyword"]
    assert good["supported_scopes"] == ["path_prefix"]
    query = ContextQuery(query="synthetic query", legs=("casebible",))
    assert query.internal().legs == ("casebible",)
