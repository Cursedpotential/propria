"""Expose eight atomic document stages while preserving the six legacy Activity names.

Inputs and outputs contain references only. Effects belong to the named stage;
choose these Activities for text documents, independently of AI chat decoding.
"""

from dataclasses import asdict, dataclass
from typing import Any

from temporalio import activity
from temporalio.exceptions import ApplicationError

from server.temporal.ai_content_activities import _heartbeats


@dataclass
class DocumentContextParams:
    """Carry bounded document source and stage references; input JSON, output typed request, no effects."""

    contract_version: str = "document-context-v1"
    pipeline_recipe: str = ""
    generation_ref: str = ""
    chunker_id: str = ""
    source_workflow_id: str = ""
    scan_tag_ref: str = ""
    split_ref: str = ""
    source_ref: str = ""
    source_sha256: str = ""
    provider_version_id: str | None = None
    source_kind: str = "document"
    source_format: str = "plain_text"
    source_version_id: str = ""
    request_id: str = ""
    workflow_id: str = ""
    temporal_run_id: str = ""
    temporal_activity_id: str = ""
    title: str = ""
    attribution: str = "unspecified"
    retained_ref: str = ""
    decoded_ref: str = ""
    prepared_ref: str = ""
    embeddings_ref: str = ""
    publication_ref: str = ""
    max_source_bytes: int = 33554432
    max_text_bytes: int = 2097152
    max_chunks: int = 256
    max_records: int = 1024
    max_model_calls: int = 512


def _run(stage: str, params: DocumentContextParams) -> dict[str, Any]:
    """Invoke one document stage; inputs request, output receipt, effects named stage I/O with heartbeat."""
    from server.analysis import document_context

    try:
        with _heartbeats() as beat:
            function = getattr(document_context, stage)
            if stage in {"scan_tag", "publish", "verify"}:
                return function(asdict(params), beat=beat)
            return function(asdict(params))
    except document_context.ContextInvalid as error:
        raise ApplicationError(str(error), type="DocumentContextInvalid", non_retryable=True) from None


@activity.defn(name="document_context_retain_activity")
def document_context_retain_activity(params: DocumentContextParams) -> dict[str, Any]:
    """Retain exact document bytes; input source ref, output retained ref, effects durable copy before decoding."""
    return _run("retain", params)


@activity.defn(name="document_context_decode_activity")
def document_context_decode_activity(params: DocumentContextParams) -> dict[str, Any]:
    """Decode retained UTF-8; input retained ref, output decoded ref, effects full text bundle write."""
    return _run("decode", params)


@activity.defn(name="document_context_chunk_activity")
def document_context_chunk_activity(params: DocumentContextParams) -> dict[str, Any]:
    """Chunk exact Unicode with Chonkie; input decoded ref, output prepared ref, effects inference and bundle write."""
    return _run("chunk", params)


@activity.defn(name="document_context_scan_tag_activity")
def document_context_scan_tag_activity(params: DocumentContextParams) -> dict[str, Any]:
    """Scan and tag one retained document; input decoded/generation refs, output scan_tag receipt.

    Effects: the producer's bounded document scan and retained tags only. Choose before
    the separate split Activity; this wrapper never chunks or publishes source text.
    """
    return _run("scan_tag", params)


@activity.defn(name="document_context_split_activity")
def document_context_split_activity(params: DocumentContextParams) -> dict[str, Any]:
    """Partition a scanned document; input decoded/scan_tag refs, output split receipt.

    Effects: retained source-span partition only. Choose after scan/tag and before the
    independent Chonkie Activity; no model embedding or search publication occurs here.
    """
    return _run("split", params)


@activity.defn(name="document_context_embed_activity")
def document_context_embed_activity(params: DocumentContextParams) -> dict[str, Any]:
    """Embed ordered complete passages; input prepared ref, output embedded ref, effects NIM call and bundle write."""
    return _run("embed", params)


@activity.defn(name="document_context_publish_activity")
def document_context_publish_activity(params: DocumentContextParams) -> dict[str, Any]:
    """Publish document objects and vectors; input stage refs, output publication ref, effects additive search writes."""
    return _run("publish", params)


@activity.defn(name="document_context_verify_activity")
def document_context_verify_activity(params: DocumentContextParams) -> dict[str, Any]:
    """Verify exact document search readback; input publication ref, output verified ref, effects GETs and receipt write."""
    return _run("verify", params)


DOCUMENT_CONTEXT_ACTIVITIES = (
    document_context_retain_activity,
    document_context_decode_activity,
    document_context_scan_tag_activity,
    document_context_split_activity,
    document_context_chunk_activity,
    document_context_embed_activity,
    document_context_publish_activity,
    document_context_verify_activity,
)
