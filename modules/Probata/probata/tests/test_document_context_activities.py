"""Verify document Temporal Activity contracts without service connections.

Inputs: typed reference requests and synthetic stage outcomes. Outputs: registered
names and retry classifications. Effects: none outside monkeypatched calls.
"""

from contextlib import contextmanager

import pytest
from temporalio import activity
from temporalio.exceptions import ApplicationError

from server.analysis import document_context
from server.temporal import document_context_activities as activities


def test_six_atomic_activity_names_and_reference_request():
    """Keep the Go schedule names exact; input registry, output assertions, no effects."""
    assert [activity._Definition.must_from_callable(item).name for item in activities.DOCUMENT_CONTEXT_ACTIVITIES] == [
        f"document_context_{stage}_activity" for stage in ("retain", "decode", "chunk", "embed", "publish", "verify")
    ]
    request = activities.DocumentContextParams()
    assert request.contract_version == "document-context-v1"
    assert not hasattr(request, "text") and not hasattr(request, "body")


def test_only_invalid_input_is_nonretryable(monkeypatch):
    """Keep provider and store failures retryable; input staged failures, output exception assertions, no effects."""

    @contextmanager
    def heartbeats():
        yield lambda _: None

    monkeypatch.setattr(activities, "_heartbeats", heartbeats)

    def invalid(_):
        raise document_context.ContextInvalid("malformed source")

    monkeypatch.setattr(document_context, "retain", invalid)
    with pytest.raises(ApplicationError) as caught:
        activities.document_context_retain_activity(activities.DocumentContextParams())
    assert caught.value.non_retryable

    def unavailable(_):
        raise RuntimeError("provider temporarily unavailable")

    monkeypatch.setattr(document_context, "embed", unavailable)
    with pytest.raises(RuntimeError, match="temporarily unavailable"):
        activities.document_context_embed_activity(activities.DocumentContextParams())


def test_dataclass_converter_accepts_go_shared_bounds():
    """Accept Go shared request bounds explicitly; input JSON-compatible fields, output typed request, no effects."""
    from temporalio.converter import value_to_type

    result = value_to_type(
        activities.DocumentContextParams,
        {"contract_version": "document-context-v1", "max_records": 1024, "max_model_calls": 512},
    )
    assert result.max_records == 1024 and result.max_model_calls == 512
