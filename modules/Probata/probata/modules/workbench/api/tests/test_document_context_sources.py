"""Verify narrative source submission remains an actor-bound Go workflow handoff."""
import asyncio

import pytest
from pydantic import ValidationError
from fastapi import HTTPException
from starlette.requests import Request

from app.runtime import context_sources


def test_document_source_requires_no_original_hash_or_date(monkeypatch):
    """Forward a narrative reference with optional metadata, never process its body in the BFF."""
    captured = {}

    async def submit(method, path, *, json, headers):
        captured.update(method=method, path=path, body=json, headers=headers)
        return object()

    monkeypatch.setattr(context_sources.proffer, "_request", submit)
    monkeypatch.setattr(context_sources.proffer, "_json_payload", lambda *_: {"workflow_id": "context-source:story", "run_id": "actual-run"})
    request = Request({"type": "http", "method": "POST", "path": "/api/context/sources"})
    request.state.subject_uid, request.state.principal = "owner", "owner"
    body = context_sources.DocumentContextSource(source_ref="b2://casevault/story.md", source_kind="narrative", declared_format="markdown", attribution="owner_account")
    result = asyncio.run(context_sources.submit_ai_context_source(body, request, "story-once"))
    assert captured["path"] == "/reference-import/context/sources"
    assert captured["body"]["contract_version"] == "context-v1"
    assert captured["body"]["source_kind"] == "narrative"
    assert captured["body"]["attribution"] == "owner_account"
    assert captured["headers"]["Idempotency-Key"] == "story-once"
    assert result["run_id"] == "actual-run"
    assert not any(key in captured["body"] for key in ("source_sha256", "original", "evidence", "date", "body", "text"))


@pytest.mark.parametrize("changes", [{"source_kind": "ai_chat"}, {"declared_format": "chatgpt"}, {"max_chunks": 257}, {"attribution": "verified_fact"}])
def test_document_source_rejects_disguised_or_unbounded_input(changes):
    """Reject provider disguises and truth claims instead of silently changing source semantics."""
    fields = {"source_ref": "b2://casevault/story.md", "source_kind": "narrative", "declared_format": "markdown", **changes}
    with pytest.raises(ValidationError):
        context_sources.DocumentContextSource(**fields)


def test_document_reader_preserves_actor_and_exact_text(monkeypatch):
    """Relay the authenticated owner and exact retained Unicode body from Go."""
    captured = {}
    expected = {"workflow_id": "context-source:story", "text": "I remember café.\n\n雪 🌳\n", "source_version_ref": "version", "search_status": "verification_pending"}

    async def read(method, path, *, headers):
        captured.update(method=method, path=path, headers=headers)
        return object()

    monkeypatch.setattr(context_sources.proffer, "_request", read)
    monkeypatch.setattr(context_sources.proffer, "_json_payload", lambda *_: expected)
    request = Request({"type": "http", "method": "GET", "path": "/api/context/sources/workflows/context-source:story/document"})
    request.state.subject_uid, request.state.principal = "owner", "owner"
    assert asyncio.run(context_sources.context_document_text("context-source:story", request)) == expected
    assert captured["headers"] == context_sources._actor_headers(request)
    assert captured["path"] == "/reference-import/context/workflows/context-source:story/document"


def test_document_reader_rejects_wrong_workflow_response(monkeypatch):
    """Do not expose a body whose returned workflow differs from the requested workflow."""
    async def read(*args, **kwargs):
        return object()

    monkeypatch.setattr(context_sources.proffer, "_request", read)
    monkeypatch.setattr(context_sources.proffer, "_json_payload", lambda *_: {"workflow_id": "context-source:other", "text": "wrong"})
    request = Request({"type": "http", "method": "GET", "path": "/"})
    request.state.subject_uid, request.state.principal = "owner", "owner"
    with pytest.raises(HTTPException) as error:
        asyncio.run(context_sources.context_document_text("context-source:story", request))
    assert error.value.status_code == 502
