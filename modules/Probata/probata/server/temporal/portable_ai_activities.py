"""Expose independent portable AI enrichment stages with reference-only receipts.

Inputs: U09 portable-ai-context/v1 coordinates and explicit operating policy.
Outputs: bounded references, counts and excerpt coverage. Effects: each named
stage alone; choose for retained AI masters without normalized-message ingestion.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from temporalio import activity
from temporalio.exceptions import ApplicationError, CancelledError

from server.temporal.ai_content_activities import _heartbeats


@dataclass
class PortableMasterRef:
    """Carry a materialized master pin; inputs/outputs: URI, ID, generation; no I/O."""

    uri: str
    master_id: str
    generation: int


@dataclass
class PortableAIParams:
    """Carry one stage request; references only, with no database or source-body fields."""

    contract_version: str
    request_id: str
    master_ref: PortableMasterRef
    operating_mode: str
    scan_tag_ref: str = ""
    split_ref: str = ""


def _run(stage: str, params: PortableAIParams) -> dict[str, Any]:
    """Invoke exactly one pinned U09 stage and constrain errors and returned history.

    Inputs: owned stage and reference request. Output: validated compact receipt.
    Effects: bounded reads/tagging or local chunking plus one retained stage file.
    Choose at each Activity boundary; DEV awaits isolated output storage.
    """
    from server.analysis import ai_context

    if params.operating_mode != "LIVE":
        raise ApplicationError(
            "isolated DEV output storage is unavailable; explicit LIVE required",
            type="PortableAIModeUnsupported",
            non_retryable=True,
        )
    try:
        with _heartbeats():
            result = getattr(ai_context, "portable_" + stage)(asdict(params))
        expected = {"contract_version", "request_id", "master_ref", "stage", "bundle_ref", "status", "counts"}
        if stage == "scan_tag":
            expected.add("coverage")
        if set(result) != expected or result["stage"] != stage:
            raise ValueError("invalid receipt shape")
        if (
            result["contract_version"] != params.contract_version
            or result["request_id"] != params.request_id
            or result["master_ref"] != asdict(params.master_ref)
        ):
            raise ValueError("receipt identity differs")
        keys = {
            "scan_tag": {"records", "topic_segments", "untagged_segments", "segment_model_calls", "segment_windows"},
            "split": {"segments"},
            "chunk": {"chunks", "segments"},
        }[stage]
        counts = result["counts"]
        if (
            not isinstance(counts, dict)
            or set(counts) != keys
            or any(type(v) is not int or not 0 <= v <= 1000000 for v in counts.values())
        ):
            raise ValueError("invalid receipt counters")
        if (
            result["status"] not in {"complete", "partial"}
            or result["bundle_ref"] != ai_context._portable_path(asdict(params), stage).as_uri()
        ):
            raise ValueError("invalid receipt status or path")
        if stage == "scan_tag" and result["coverage"] != {
            "user_excerpt_chars": 600,
            "assistant_excerpt_chars": 400,
            "window_exchanges": 40,
            "full_body_scan": False,
        }:
            raise ValueError("unsupported excerpt coverage")
        return result
    except CancelledError:
        raise
    except (ai_context.ContextInvalid, ValueError, KeyError, TypeError):
        raise ApplicationError(
            "portable stage input or receipt is invalid", type="PortableAIInvalid", non_retryable=True
        ) from None
    except Exception:  # noqa: BLE001 - prevent third-party source text entering Temporal failures
        # Third-party exceptions can contain source text or credentials.
        raise ApplicationError(
            "portable stage failed; retry uses the same retained operation", type="PortableAIStageFailed"
        ) from None


@activity.defn(name="portable_ai_scan_tag_activity")
def portable_ai_scan_tag_activity(params: PortableAIParams) -> dict[str, Any]:
    """Scan bounded excerpts and retain tags for one exact master generation.

    Inputs: master reference and operation. Output: tag receipt and literal coverage.
    Effects: configured bounded tagger and retained file; choose before split.
    Unavailable tags remain partial and never prevent independent context access.
    """
    return _run("scan_tag", params)


@activity.defn(name="portable_ai_split_activity")
def portable_ai_split_activity(params: PortableAIParams) -> dict[str, Any]:
    """Split full retained text at the previously recorded exchange boundaries.

    Inputs: exact scan_tag_ref. Output: split receipt. Effects: retained file I/O;
    choose after scan/tag, with no model call or chunker execution.
    """
    return _run("split", params)


@activity.defn(name="portable_ai_chunk_activity")
def portable_ai_chunk_activity(params: PortableAIParams) -> dict[str, Any]:
    """Chunk retained splits with U09's pinned Chonkie sentence implementation.

    Inputs: split_ref and master pin. Output: chunk-plan receipt. Effects: bounded
    local Chonkie and retained files; choose before separate embedding/publication.
    """
    return _run("chunk", params)


PORTABLE_AI_ACTIVITIES = [portable_ai_scan_tag_activity, portable_ai_split_activity, portable_ai_chunk_activity]
