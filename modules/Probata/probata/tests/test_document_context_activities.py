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


def test_six_atomic_activity_names_preserve_legacy_and_reference_request():
    """Keep the Go schedule names exact; input registry, output assertions, no effects."""
    assert [activity._Definition.must_from_callable(item).name for item in activities.DOCUMENT_CONTEXT_ACTIVITIES] == [
        f"document_context_{stage}_activity"
        for stage in ("retain", "decode", "scan_tag", "split", "chunk", "embed")
    ]
    request = activities.DocumentContextParams()
    assert request.contract_version == "document-context-v1"
    assert not hasattr(request, "text") and not hasattr(request, "body")
    assert request.pipeline_recipe == "" and request.generation_ref == ""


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


@pytest.mark.parametrize("stage", ("retain", "decode", "scan_tag", "split", "chunk", "embed"))
def test_v2_wrapper_forwards_original_generation_without_orchestration(monkeypatch, stage):
    """Forward Go JSON pins through one actual wrapper; output one producer call, no services or bodies."""
    from dataclasses import asdict
    from temporalio.converter import value_to_type

    payload = {
        "contract_version": "document-context-v1",
        "pipeline_recipe": "document-scan-split-chonkie/v2",
        "generation_ref": "file:///synthetic/generation",
        "chunker_id": "recorded-chonkie",
        "source_workflow_id": "context-source:original",
        "workflow_id": "context-source:resume-attempt",
        "temporal_run_id": "attempt-run",
        "temporal_activity_id": f"document_context_{stage}_activity",
        "request_id": "context-source:original",
        "source_ref": "b2://synthetic/story",
        "source_version_id": "original-source-version",
        "provider_version_id": "exact-native-version",
        "scan_tag_ref": "file:///synthetic/scan_tag.json",
        "split_ref": "file:///synthetic/split.json",
    }
    params = value_to_type(activities.DocumentContextParams, payload)
    called = []

    @contextmanager
    def heartbeats():
        yield lambda _: None

    def producer(request, **kwargs):
        assert ("beat" in kwargs) == (stage == "scan_tag")
        called.append(request)
        return {
            "stage": stage,
            "source_workflow_id": request["source_workflow_id"],
            "generation_ref": request["generation_ref"],
        }

    monkeypatch.setattr(activities, "_heartbeats", heartbeats)
    monkeypatch.setattr(document_context, stage, producer, raising=False)
    result = getattr(activities, f"document_context_{stage}_activity")(params)
    assert called == [asdict(params)]
    assert result["source_workflow_id"] == payload["source_workflow_id"]
    assert result["generation_ref"] == payload["generation_ref"]
    assert all(called[0][key] == value for key, value in payload.items())
    assert not {"text", "body", "vectors", "chunks", "records"}.intersection(called[0])


def test_the_go_worker_runs_every_document_stage_and_the_other_families_as_steps():
    """Check the step table's actual membership; input server.pystep.STEPS, output membership, no child started."""
    from temporalio import activity

    from server import pystep
    from server.temporal import ai_content_activities, portable_ai_activities

    for group in (
        activities.DOCUMENT_CONTEXT_ACTIVITIES,
        ai_content_activities.AI_CONTENT_ACTIVITIES,
        ai_content_activities.AI_CONTEXT_ACTIVITIES,
        portable_ai_activities.PORTABLE_AI_ACTIVITIES,
    ):
        for item in group:
            assert activity._Definition.must_from_callable(item).name in pystep.STEPS
