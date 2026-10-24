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


def test_eight_atomic_activity_names_preserve_legacy_and_reference_request():
    """Keep the Go schedule names exact; input registry, output assertions, no effects."""
    assert [activity._Definition.must_from_callable(item).name for item in activities.DOCUMENT_CONTEXT_ACTIVITIES] == [
        f"document_context_{stage}_activity" for stage in ("retain", "decode", "scan_tag", "split", "chunk", "embed", "publish", "verify")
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


@pytest.mark.parametrize("stage", ("retain", "decode", "scan_tag", "split", "chunk", "embed", "publish", "verify"))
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
        assert ("beat" in kwargs) == (stage in {"scan_tag", "publish", "verify"})
        called.append(request)
        return {"stage": stage, "source_workflow_id": request["source_workflow_id"],
                "generation_ref": request["generation_ref"]}

    monkeypatch.setattr(activities, "_heartbeats", heartbeats)
    monkeypatch.setattr(document_context, stage, producer, raising=False)
    result = getattr(activities, f"document_context_{stage}_activity")(params)
    assert called == [asdict(params)]
    assert result["source_workflow_id"] == payload["source_workflow_id"]
    assert result["generation_ref"] == payload["generation_ref"]
    assert all(called[0][key] == value for key, value in payload.items())
    assert not {"text", "body", "vectors", "chunks", "records"}.intersection(called[0])


def test_worker_registers_document_tuple_without_replacing_other_families():
    """Check the managed worker's actual registry composition; input source AST, output membership, no polling."""
    import ast
    from pathlib import Path

    source = Path(__file__).parents[1] / "server" / "temporal" / "worker.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
             and isinstance(node.func, ast.Name) and node.func.id == "Worker"]
    assert len(calls) == 1
    registered = next(keyword.value for keyword in calls[0].keywords if keyword.arg == "activities")
    names = [node.value.id for node in registered.elts
             if isinstance(node, ast.Starred) and isinstance(node.value, ast.Name)]
    assert names.count("DOCUMENT_CONTEXT_ACTIVITIES") == 1
    # This release is based on live97040, whose registered families are preserved.
    assert {"AI_CONTENT_ACTIVITIES", "AI_CONTEXT_GRAPH_ACTIVITIES", "HTML_TOOL_ACTIVITIES"}.issubset(names)
    assert "AI_CONTEXT_ACTIVITIES" not in names and "PORTABLE_AI_ACTIVITIES" not in names
