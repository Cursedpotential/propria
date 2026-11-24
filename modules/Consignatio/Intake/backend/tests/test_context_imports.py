"""Exercise native parser -> actual context DB -> HTTP records/original readback.

The object server is a controlled local HTTP fixture, not a claim about live B2.
SurrealDB and the retained parsers are real; neither persistence nor decoding is mocked.
"""

from __future__ import annotations

import copy
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI
from surrealdb import AsyncSurreal

from casebible_index.context import ContextStore
from casebible_index.context.api import router
from casebible_index.context.imports import NativeImport, decode_import
from casebible_index.context.sources import PinnedSourceReader, SourceReadError
from casebible_index.object_store import StoreCredentials

SOURCE = {
    "matter_id": "matter-a",
    "unit_id": "unit-a",
    "occurrence_id": "occurrence-a",
    "version_id": "source-v1",
    "source_ref": "b2://fixture/source.json",
    "provider_version_id": "provider/v+1",
    "source_kind": "ai_conversation",
    "attribution": "owner_ai",
}
SCOPE = {k: SOURCE[k] for k in ("matter_id", "occurrence_id", "version_id")}
SCOPE["generation_id"] = "parse-1"
REQUEST = {"source": SOURCE, "generation_id": "parse-1", "profile": "chatgpt-official-json"}
EXPORT = [
    {
        "id": "conversation-a",
        "title": "Original \u03bb",
        "current_node": "chosen",
        "mapping": {
            "root": {"parent": None, "message": None, "unknown": [1, None]},
            "chosen": {
                "parent": "root",
                "message": {
                    "author": {"role": "assistant"},
                    "create_time": 1735689600,
                    "content": {"parts": ["Selected answer"]},
                },
            },
            "other/~branch": {
                "parent": "root",
                "message": {
                    "author": {"role": "tool"},
                    "content": {"parts": ["Other branch", {"asset_pointer": "original.png"}]},
                    "metadata": {
                        "tool_calls": [{"name": "read"}],
                        "created_work": {"text": "draft"},
                    },
                },
            },
        },
    }
]
RAW = json.dumps(EXPORT, ensure_ascii=False).encode()


@pytest.fixture
def object_server():
    """Serve exact fixture bytes and record the real signed, pinned HTTP requests."""
    state = {"body": RAW, "version": "provider/v+1", "etag": '"etag-one"', "requests": []}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            state["requests"].append(
                {
                    "path": self.path,
                    "auth": self.headers.get("Authorization"),
                    "match": self.headers.get("If-Match"),
                }
            )
            if self.headers.get("If-Match") and self.headers["If-Match"].strip('"') != state[
                "etag"
            ].strip('"'):
                self.send_response(412)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Length", str(len(state["body"])))
            self.send_header("x-amz-version-id", state["version"])
            self.send_header("ETag", state["etag"])
            if state.get("encoding"):
                self.send_header("Content-Encoding", state["encoding"])
            self.end_headers()
            self.wfile.write(state["body"])

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield state, f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()
    thread.join(timeout=5)


@pytest_asyncio.fixture
async def journey(object_server, tmp_path, monkeypatch):
    """Bind normal routes to actual DB and the actual source reader against fixture HTTP."""
    state, origin = object_server
    async with AsyncSurreal("mem://") as db, httpx.AsyncClient(timeout=5) as source_client:
        store = ContextStore(db)
        await store.initialize_schema()
        credentials = StoreCredentials("fixture-key", "fixture-secret", origin, "fixture-region")
        reader = PinnedSourceReader(
            source_client, roots=(("b2:fixture", ""),), credentials=lambda _: credentials
        )
        app = FastAPI()
        app.include_router(router)
        app.state.context_store = store
        app.state.context_source_reader = reader
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            yield client, state, reader


@pytest.mark.asyncio
async def test_native_import_replay_all_branches_and_original(journey):
    client, state, _ = journey
    first = await client.post("/context/imports", json=REQUEST)
    assert first.status_code == 200, first.text
    assert first.json()["submitted_count"] == 4
    assert (await client.post("/context/imports", json=REQUEST)).json() == first.json()
    page = await client.get("/context/records", params=SCOPE)
    records = page.json()["items"]
    assert len(records) == 4
    by_id = {r["native_id"]: r for r in records}
    other = by_id["/0/mapping/other~1~0branch"]
    assert other["native"]["value"] == EXPORT[0]["mapping"]["other/~branch"]
    assert other["parent_native_ids"] == ["/0/mapping/root"]
    assert other["known_at"] is None and other["occurred_at"] is None
    assert by_id["/0/mapping/chosen"]["occurred_at"].startswith("2025-01-01")
    original = await client.get("/context/original", params=SCOPE)
    assert original.status_code == 200 and original.content == RAW
    assert original.headers["etag"] == '"etag-one"'
    assert (
        await client.get("/context/original", params={**SCOPE, "matter_id": "other"})
    ).status_code == 404
    for request in state["requests"]:
        assert parse_qs(urlsplit(request["path"]).query) == {
            "versionId": [SOURCE["provider_version_id"]]
        }
        assert request["auth"].startswith("AWS4-HMAC-SHA256 ")


@pytest.mark.asyncio
async def test_malformed_and_changed_sources_do_not_write(journey):
    client, state, _ = journey
    state["body"] = b'{"mapping":'
    assert (await client.post("/context/imports", json=REQUEST)).status_code == 422
    assert (await client.get("/context/generation", params=SCOPE)).status_code == 404
    assert (await client.get("/context/source", params=SCOPE)).status_code == 200
    original = await client.get("/context/original", params=SCOPE)
    assert original.status_code == 200 and original.content == state["body"]
    state["body"] = RAW
    state["version"] = "different-version"
    assert (await client.post("/context/imports", json=REQUEST)).status_code == 409
    assert (await client.get("/context/generation", params=SCOPE)).status_code == 404


@pytest.mark.asyncio
async def test_mutated_payload_cannot_overwrite_generation(journey):
    client, state, _ = journey
    assert (await client.post("/context/imports", json=REQUEST)).status_code == 200
    changed = copy.deepcopy(EXPORT)
    changed[0]["mapping"]["chosen"]["message"]["content"]["parts"] = ["Changed"]
    state["body"] = json.dumps(changed).encode()
    assert (await client.post("/context/imports", json=REQUEST)).status_code == 409
    records = (await client.get("/context/records", params=SCOPE)).json()["items"]
    assert (
        next(r for r in records if r["native_id"].endswith("/chosen"))["content"]
        == "Selected answer"
    )


@pytest.mark.asyncio
async def test_etag_pin_and_scope(journey):
    client, state, _ = journey
    etag_request = {
        **REQUEST,
        "source": {**SOURCE, "provider_version_id": None, "metadata": {"etag": '"etag-one"'}},
    }
    assert (await client.post("/context/imports", json=etag_request)).status_code == 200
    assert state["requests"][-1]["match"] == '"etag-one"'
    state["etag"] = '"changed"'
    assert (await client.post("/context/imports", json=etag_request)).status_code == 409
    before = len(state["requests"])
    wrong_kind = {**REQUEST, "source": {**SOURCE, "source_kind": "document"}}
    assert (await client.post("/context/imports", json=wrong_kind)).status_code == 422
    outside = {
        **REQUEST,
        "source": {**SOURCE, "source_ref": "b2://outside/source.json", "occurrence_id": "outside"},
    }
    assert (await client.post("/context/imports", json=outside)).status_code == 403
    assert (
        await client.get("/context/source", params={**SCOPE, "occurrence_id": "outside"})
    ).status_code == 404
    assert len(state["requests"]) == before


@pytest.mark.asyncio
async def test_oversize_is_explicit_not_truncated(journey):
    _, _, reader = journey
    with pytest.raises(SourceReadError) as error:
        await reader.read(NativeImport.model_validate(REQUEST).source, maximum_bytes=1)
    assert error.value.status == 413
    # With no bound given there is no size cap: the whole original is read.
    assert await reader.read(NativeImport.model_validate(REQUEST).source) == RAW


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "profile,kind,body,expected",
    [
        (
            "claude-ai-json",
            "ai_conversation",
            {
                "uuid": "c",
                "chat_messages": [
                    {
                        "uuid": "m",
                        "sender": "assistant",
                        "text": "Claude",
                        "attachments": [{"name": "original"}],
                    }
                ],
            },
            2,
        ),
        (
            "gemini-json",
            "ai_conversation",
            {
                "id": "c",
                "messages": [
                    {"id": "m", "author": "model", "content": "Gemini", "tools": {"native": True}}
                ],
            },
            2,
        ),
        (
            "claude-code-jsonl",
            "ai_conversation",
            '{"sessionId":"c","message":{"role":"tool","content":"value","extra":true}}\n',
            1,
        ),
        ("utf8-text", "document", "Original \u03bb text\nwith spacing  ", 1),
    ],
)
async def test_supported_sources_use_real_parsers_and_store(journey, profile, kind, body, expected):
    client, state, _ = journey
    state["body"] = (json.dumps(body) if isinstance(body, dict) else body).encode()
    request = {
        **REQUEST,
        "profile": profile,
        "source": {
            **SOURCE,
            "source_kind": kind,
            "attribution": "owner_ai" if kind == "ai_conversation" else "first_party",
        },
    }
    result = await client.post("/context/imports", json=request)
    assert result.status_code == 200, result.text
    assert result.json()["submitted_count"] == expected
    records = (await client.get("/context/records", params=SCOPE)).json()["items"]
    assert len(records) == expected
    assert (await client.get("/context/original", params=SCOPE)).content == state["body"]


@pytest.mark.asyncio
async def test_sms_backup_profile_is_refused_sbv_is_the_one_sms_parser(journey):
    """SMS Backup & Restore XML is parsed only by the Go SBV parser through package processing.

    The Python profile was removed 2026-11-23 (Matt: one SMS parser); the import route refuses it
    before any source read, and the dataset parser list no longer offers it.
    """
    client, state, _ = journey
    state["body"] = b'<smses count="1"><sms address="+1555" type="1" date="1" body="x"/></smses>'
    before = len(state["requests"])
    request = {
        **REQUEST,
        "profile": "smsbackuprestore-xml",
        "source": {**SOURCE, "source_kind": "human_messaging", "attribution": "first_party"},
    }
    assert (await client.post("/context/imports", json=request)).status_code == 422
    assert len(state["requests"]) == before
    from casebible_index.context.imports import PROFILES

    assert "smsbackuprestore-xml" not in PROFILES


def test_same_native_ids_in_separate_conversations_and_naive_time():
    export = copy.deepcopy(EXPORT * 2)
    export[1]["mapping"]["chosen"]["message"]["create_time"] = "2026-10-28T10:20:00"
    batch = decode_import(NativeImport.model_validate(REQUEST), json.dumps(export).encode())
    assert len(batch.records) == 8
    assert len({r.native_id for r in batch.records}) == 8
    second = next(r for r in batch.records if r.native_id == "/1/mapping/chosen")
    assert second.occurred_at is None and second.raw_time == "2026-10-28T10:20:00"


def test_version_query_is_in_the_actual_sigv4_signature():
    """Compare the existing signer to botocore for the exact VersionId query and ETag."""
    from botocore.auth import S3SigV4Auth
    from botocore.awsrequest import AWSRequest
    from botocore.credentials import Credentials

    from casebible_index.object_store import ObjectStore

    credentials = StoreCredentials(
        "fixture-key", "fixture-secret", "https://s3.example.test", "us-east-1"
    )
    with httpx.Client() as client:
        store = ObjectStore(credentials, "fixture", client)
        query = "versionId=provider%2Fv%2B1"
        headers = store._headers("GET", "source.json", {"if-match": '"etag"'}, query=query)
    request = AWSRequest(
        method="GET",
        url=store._url("source.json") + "?" + query,
        headers={k: v for k, v in headers.items() if k != "authorization"},
    )
    request.context["timestamp"] = headers["x-amz-date"]
    signer = S3SigV4Auth(Credentials("fixture-key", "fixture-secret"), "s3", "us-east-1")
    canonical = signer.canonical_request(request)
    expected = signer.signature(signer.string_to_sign(request, canonical), request)
    assert headers["authorization"].endswith("Signature=" + expected)


@pytest.mark.asyncio
async def test_encoded_original_is_not_silently_decompressed(journey):
    """Retain original object bytes rather than HTTP's decoded representation."""
    import gzip

    client, state, reader = journey
    encoded = gzip.compress(RAW, mtime=0)
    state["body"], state["encoding"] = encoded, "gzip"
    source = NativeImport.model_validate(REQUEST).source
    assert await reader.read(source, maximum_bytes=len(encoded) + 1) == encoded
    assert (await client.post("/context/imports", json=REQUEST)).status_code == 422
    original = await client.get("/context/original", params=SCOPE)
    assert original.status_code == 200
    assert original.content == encoded
    assert "content-encoding" not in original.headers
    assert (await client.get("/context/generation", params=SCOPE)).status_code == 404
