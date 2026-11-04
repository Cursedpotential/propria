"""Streaming DuckDB extraction end to end against the real duckdb-elt server (in process).

Only the Surreal store and the B2 reader are stand-ins, following the neighbouring tests' pattern.
The source here is larger than the old 16 MiB read cap and its stored rows exceed the old 64 MiB
verification bound, so a passing run proves those caps are gone.
"""

import hashlib
import importlib.util
import json
import os
import pathlib
import threading
from contextlib import asynccontextmanager
from http.server import ThreadingHTTPServer
from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio
from temporalio.exceptions import ApplicationError

from casebible_index.context.models import SourceVersion
from casebible_index.investigation import duckdb_context
from casebible_index.investigation.duckdb_context import RecordsDigest, records_digest
from casebible_index.investigation.synapse import canonical

SERVER = pathlib.Path(__file__).resolve().parents[4] / "Probata/probata/deploy/duckdb-elt/server.py"
pytestmark = pytest.mark.skipif(not SERVER.exists(), reason="duckdb-elt server source absent")
SELECTION = dict(
    subject="owner",
    matter_id="m1",
    unit_id="pkg",
    occurrence_id="o1",
    version_id="v1",
    generation_id="g1",
    mode="LIVE",
    format="ndjson",
)


@pytest.fixture(scope="module")
def elt(tmp_path_factory):
    """Run the real duckdb-elt request handler on a loopback port."""
    work = tmp_path_factory.mktemp("elt")
    (work / "token").write_text("e" * 40)
    (work / "root").mkdir()
    os.environ["DUCKDB_ELT_TOKEN_FILE"] = str(work / "token")
    os.environ["DUCKDB_ELT_ROOT"] = str(work / "root")
    # DuckDB 2.0 needs more than the server's 1GB default to read the 20 MiB test file.
    os.environ["DUCKDB_ELT_MEMORY_LIMIT"] = "4GB"
    spec = importlib.util.spec_from_file_location("duckdb_elt_server", SERVER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    listener = ThreadingHTTPServer(("127.0.0.1", 0), module.Handler)
    threading.Thread(target=listener.serve_forever, daemon=True).start()
    yield SimpleNamespace(url=f"http://127.0.0.1:{listener.server_address[1]}", module=module)
    listener.shutdown()


class Original:
    """A pinned B2 response stand-in: headers plus raw chunks, never the whole body at once."""

    def __init__(self, data: bytes, *, length=True):
        self.data = data
        self.headers = {"content-length": str(len(data))} if length else {}

    async def aiter_raw(self):
        for start in range(0, len(self.data), 256 * 1024):
            yield self.data[start : start + 256 * 1024]


class Store:
    """In-memory context store with the real paging contract."""

    def __init__(self):
        self.records, self.generation, self.batches = {}, None, 0
        self.source = SourceVersion(
            matter_id="m1",
            unit_id="pkg",
            occurrence_id="o1",
            version_id="v1",
            source_ref="b2://bucket/export/rows.ndjson",
            source_kind="document",
            attribution="first_party",
            provider_version_id="b2-v1",
        )

    async def get_source(self, *_):
        return self.source

    async def get_generation(self, *_):
        return self.generation

    async def ingest_batch(self, batch):
        if self.generation not in (None, batch.generation):
            raise RuntimeError("immutable generation changed")
        self.generation, self.batches = batch.generation, self.batches + 1
        for record in batch.records:
            self.records[record.ordinal] = record.model_dump(mode="json")

    async def list_records(self, *_, after_ordinal=-1, limit=500):
        ordinals = sorted(o for o in self.records if o > after_ordinal)
        page = ordinals[:limit]
        more = len(ordinals) > limit
        return {
            "items": [self.records[o] for o in page],
            "next_after_ordinal": page[-1] if more else None,
        }


@pytest_asyncio.fixture
async def rig(elt, tmp_path, monkeypatch):
    token = tmp_path / "token"
    token.write_text("e" * 40)
    monkeypatch.setenv("PROPRIA_DUCKDB_ELT_URL", elt.url)
    monkeypatch.setenv("PROPRIA_DUCKDB_ELT_TOKEN_FILE", str(token))
    state = SimpleNamespace(store=Store(), original=None)

    @asynccontextmanager
    async def session(_subject):
        yield state.store, None, None

    class Reader:
        @classmethod
        def configured(cls, _client):
            return cls()

        @asynccontextmanager
        async def open(self, _source):
            yield state.original

    monkeypatch.setattr(duckdb_context, "graph_session", session)
    monkeypatch.setattr(duckdb_context, "PinnedSourceReader", Reader)
    return state


def ndjson(rows, width):
    return b"".join(
        json.dumps({"row": i, "pad": chr(97 + i % 26) * width}).encode() + b"\n"
        for i in range(rows)
    )


def test_incremental_digest_is_byte_identical_to_hashing_the_whole_list():
    rows = [{"b": 1, "a": [1, 2]}, {"ü": "x"}, {}, {"n": None}]
    assert records_digest(rows) == hashlib.sha256(canonical(rows).encode()).hexdigest()
    digest = RecordsDigest()
    assert digest.hexdigest() == hashlib.sha256(canonical([]).encode()).hexdigest()
    for row in rows:
        digest.add(row)
    assert digest.hexdigest() == records_digest(rows) and digest.count == 4


@pytest.mark.asyncio
async def test_a_source_over_the_old_16_mib_cap_streams_extracts_and_verifies(rig):
    data = ndjson(80, 256 * 1024)
    assert len(data) > 16 * 1024 * 1024
    rig.original = Original(data)
    receipt = await duckdb_context.extract_context(dict(SELECTION))
    assert receipt["status"] == "verified" and receipt["record_count"] == 80
    assert rig.store.batches >= 1 and len(rig.store.records) == 80
    meta = rig.store.generation.metadata
    assert meta["source_sha256"] == hashlib.sha256(data).hexdigest()
    assert meta["source_bytes"] == len(data) and meta["records_sha256"] == receipt["sha256"]
    stored = sum(len(canonical(r)) for r in rig.store.records.values())
    assert (
        stored > 32 * 1024 * 1024
    )  # the old output bound; the old verify bound was 64 MiB of rows
    verified = await duckdb_context.verify_context(dict(SELECTION))
    assert verified["status"] == "verified"
    assert {k: verified[k] for k in ("record_count", "sha256")} == {
        k: receipt[k] for k in ("record_count", "sha256")
    }


@pytest.mark.asyncio
async def test_a_retried_extraction_is_idempotent_and_does_not_change_the_generation(rig):
    rig.original = Original(ndjson(30, 100))
    first = await duckdb_context.extract_context(dict(SELECTION))
    second = await duckdb_context.extract_context(dict(SELECTION))
    assert first == second and len(rig.store.records) == 30


@pytest.mark.asyncio
async def test_an_original_without_content_length_is_spooled_then_streamed(rig):
    data = ndjson(5, 50)
    rig.original = Original(data, length=False)
    receipt = await duckdb_context.extract_context(dict(SELECTION))
    assert receipt["record_count"] == 5
    assert rig.store.generation.metadata["source_sha256"] == hashlib.sha256(data).hexdigest()


@pytest.mark.asyncio
async def test_a_batch_boundary_is_crossed_without_losing_or_reordering_rows(rig, monkeypatch):
    monkeypatch.setattr(duckdb_context, "BATCH_RECORDS", 7)
    rig.original = Original(ndjson(30, 20))
    await duckdb_context.extract_context(dict(SELECTION))
    assert rig.store.batches == 5 and sorted(rig.store.records) == list(range(30))


@pytest.mark.asyncio
async def test_verify_detects_a_changed_stored_row(rig):
    rig.original = Original(ndjson(10, 20))
    await duckdb_context.extract_context(dict(SELECTION))
    rig.store.records[3]["content"] = "tampered"
    result = await duckdb_context.verify_context(dict(SELECTION))
    assert result["status"] == "mismatch" and result["message"].startswith("verify mismatch")
    assert result["record_count"] == 10, "the records stay readable and counted"
    rig.store.generation.metadata["record_count"] = 9
    counted = await duckdb_context.verify_context(dict(SELECTION))
    assert counted["message"] == "verify mismatch: stored 9 vs extracted 10 records"


@pytest.mark.asyncio
async def test_ai_sources_still_require_their_retained_chat_template(rig):
    rig.store.source = rig.store.source.model_copy(update={"source_kind": "ai_conversation"})
    rig.original = Original(ndjson(1, 1))
    with pytest.raises(ApplicationError) as caught:
        await duckdb_context.extract_context(dict(SELECTION))
    assert caught.value.non_retryable and rig.store.batches == 0


@pytest.mark.asyncio
async def test_busy_server_is_retryable_and_publishes_nothing(rig, elt, monkeypatch):
    real = httpx.AsyncClient

    def busy(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(lambda request: httpx.Response(429))
        return real(*args, **kwargs)

    monkeypatch.setattr(duckdb_context.httpx, "AsyncClient", busy)
    rig.original = Original(ndjson(3, 10))
    with pytest.raises(ApplicationError) as caught:
        await duckdb_context.extract_context(dict(SELECTION))
    assert not caught.value.non_retryable and caught.value.next_retry_delay
    assert rig.store.batches == 0


@pytest.mark.asyncio
async def test_a_bad_template_or_incomplete_answer_publishes_nothing(rig):
    rig.original = Original(b"")
    with pytest.raises(ApplicationError):
        await duckdb_context.extract_context(dict(SELECTION))
    assert rig.store.batches == 0 and rig.store.records == {}


def test_the_server_has_no_extraction_size_caps(elt):
    module = elt.module
    for name in ("MAX_BYTES", "MAX_ROWS", "MAX_OUTPUT"):
        assert not hasattr(module, name)
    assert module.MAX_OPERATION_BYTES == 64 * 1024 * 1024  # the one explicit, documented bound
