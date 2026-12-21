"""Run one Python step for the Go engine's step runner, as a short-lived child process.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (task pymove; Matt 09:32: "I WANT ONE ENGINE ... Go is supposed to work in
concert and wrap the Python processes to keep it memory safe").

The Go Proffer worker is the one engine. For a Python step it starts ``python -m server.pystep <activity name>`` under
``prlimit`` (modules/engine/steprunner), writes the Activity's JSON input on stdin and reads this module's answer from the
file named by ``STEP_RESULT_FILE``. The process exits after the one call, so its memory always returns.

STEPS maps each Activity name to the existing Activity function, which is called unchanged: the step's code is the
same code the retired Python workers ran, only the process around it changed. The table is the only thing this module
will run; an unknown name is refused.

Answer file: ``{"ok": true, "result": ...}`` or ``{"ok": false, "error": {"message", "type", "non_retryable"}}``.
Classification mirrors what the Python Temporal worker reported: an ``ApplicationError`` keeps its type and retry flag;
an ``HTTPException`` is non-retryable below 500; a ``MemoryError`` or an allocation failure is
``StepOutOfMemory`` (non-retryable); anything else is retryable under its exception class name.
Exit codes: 0 answered ok, 2 answered with an error, 3 out of memory, 64 usage error.

``python -m server.pystep --check`` imports every step and the modules they import lazily (LAZY_IMPORTS), and confirms
each function carries its Activity name (the image build runs it).
"""

from __future__ import annotations

import asyncio
import dataclasses
import datetime
import errno
import importlib
import inspect
import json
import os
import sys
import types
import typing
from typing import Any

# Activity name -> (module, function). The Go tables (packageprocess.PythonSteps and
# superindex.ContainerPlacementPythonSteps) list the same names; the Go test TestPythonStepTablesMatch checks it.
STEPS: dict[str, tuple[str, str]] = {
    "superindex_prepare_unit_workspace_activity": ("server.workspace_step", "prepare_unit_workspace_step"),
    "package_resolve_members_activity": ("casebible_index.investigation.package_process", "resolve_members"),
    "package_register_member_source_activity": (
        "casebible_index.investigation.package_process",
        "register_member_source",
    ),
    "context_enrich_unit_metadata_activity": ("casebible_index.investigation.unit_catalog", "enrich_unit"),
    "sbv_verify_context_activity": ("casebible_index.investigation.sbv_context", "verify_sbv_context"),
    "package_materialize_archive_activity": (
        "casebible_index.investigation.archive_materialization",
        "materialize_archive",
    ),
    "package_recover_context_products_activity": (
        "casebible_index.investigation.context_products",
        "recover_context_products",
    ),
    "duckdb_extract_context_activity": ("casebible_index.investigation.duckdb_context", "extract_context"),
    "duckdb_verify_context_activity": ("casebible_index.investigation.duckdb_context", "verify_context"),
    "package_photo_metadata_activity": ("casebible_index.investigation.photo_context", "extract_photo_context"),
    "package_verify_photo_metadata_activity": ("casebible_index.investigation.photo_context", "verify_photo_context"),
    "package_chunk_plan_activity": (
        "server.temporal.package_chunk_plan_activities",
        "package_chunk_plan_activity",
    ),
    # S3c and S4 of the package run: the approved AI-chat plan to the Brain, held, and the held batch for P3
    # (packageprocess.BrainDocumentsActivityName / HeldCandidatesActivityName; task brainwire, Claude Code · Opus 5.5 ·
    # 2026-11-22). S5 publishes from the applied P3 decision.
    "package_brain_documents_activity": (
        "server.temporal.package_brain_activities",
        "package_brain_documents_activity",
    ),
    "package_extract_held_activity": (
        "server.temporal.package_brain_activities",
        "package_extract_held_activity",
    ),
    "package_commit_candidates_activity": (
        "server.temporal.package_analysis_publish",
        "package_commit_candidates_activity",
    ),
    # The platform store's schema setup, run once per schema version by the Go runner before the store steps above
    # (packageprocess.SchemaSetupStep; task steps, Claude Code · Opus 5.5 · 2026-11-16).
    "platform_schema_setup_activity": ("server.temporal.platform_schema", "platform_schema_setup_activity"),
    # The Python Temporal worker's Activities that Go workflows used to schedule on the evidence-pipeline queue, now
    # steps of the Go worker (profferworker/platform_steps.go; task simplify item 2, Claude Code · Sonnet 5.5 ·
    # 2026-11-29). Each keeps its Activity name; the two ``_step`` names are called by a Go Activity of the same
    # worker that sends the real Temporal identity in the request's ``temporal`` object.
    **{
        name: ("server.temporal.ai_content_activities", name)
        for name in (
            "ai_prepare_content_activity",
            "ai_extract_work_products_activity",
            "ai_extract_candidates_activity",
            "ai_embed_content_activity",
            "ai_context_decode_activity",
            "ai_context_prepare_activity",
            "ai_context_extract_work_products_activity",
            "ai_context_extract_candidates_activity",
            "ai_context_embed_activity",
        )
    },
    **{
        name: ("server.temporal.document_context_activities", name)
        for name in (
            "document_context_retain_activity",
            "document_context_decode_activity",
            "document_context_scan_tag_activity",
            "document_context_split_activity",
            "document_context_chunk_activity",
            "document_context_embed_activity",
        )
    },
    **{
        name: ("server.temporal.portable_ai_activities", name)
        for name in ("portable_ai_scan_tag_activity", "portable_ai_split_activity", "portable_ai_chunk_activity")
    },
    "extract_entities_events_semantica_activity": (
        "server.temporal.entity_event_activities",
        "extract_entities_events_semantica_activity",
    ),
    "extract_entities_events_langextract_activity": (
        "server.temporal.entity_event_activities",
        "extract_entities_events_langextract_activity",
    ),
    "extract_retained_semantica_activity": (
        "server.temporal.entity_event_activities",
        "extract_retained_semantica_activity",
    ),
    "initial_message_sentiment": ("server.analysis.message_sentiment", "initial_message_sentiment"),
    "plan_message_discourse": ("server.analysis.message_discourse", "plan_message_discourse"),
    "segment_message_discourse": ("server.analysis.message_discourse", "segment_message_discourse"),
    "classify_message_discourse": ("server.analysis.message_discourse", "classify_message_discourse"),
    "resolve_claim_review": ("server.analysis.claim_assessment", "resolve_claim_review"),
    "verify_claim_source": ("server.analysis.claim_assessment", "verify_claim_source"),
    "save_claim_assessment": ("server.analysis.claim_assessment", "save_claim_assessment"),
    "read_chat_units": ("server.analysis.chat_claim_runs", "read_chat_units"),
    "drop_chat_extraction_snapshot": ("server.analysis.chat_claim_snapshot", "drop_chat_extraction_snapshot"),
    "find_chat_omissions": ("server.analysis.chat_claim_runs", "find_chat_omissions"),
    "extract_approved_chat_claims": (
        "server.analysis.chat_claim_runs",
        "extract_approved_chat_claims",
    ),
    "build_timeline_generation_activity": (
        "server.temporal.timeline_activities",
        "build_timeline_generation_activity",
    ),
    "score_discovery_batch_activity": ("server.temporal.discovery_activities", "score_discovery_batch_activity"),
    "chunk_context_human_source_step": ("server.temporal.native_human_chunks", "chunk_context_human_source_step"),
    "ai_prepare_context_graph_step": (
        "server.temporal.ai_context_graph_activities",
        "ai_prepare_context_graph_step",
    ),
    # Container Studio approvals (S4 option B): the Go Activities execute_container_studio_proposal and
    # remind_container_studio_proposal run these through the runner (studioproposal.Steps; task steps, 2026-11-16).
    "container_studio_proposal_execute_step": ("server.studio.steps", "container_studio_proposal_execute_step"),
    "split_chat_export_step": ("server.studio.chat_documents", "split_chat_export_step"),
    "recover_chat_works_step": ("server.studio.chat_created_works", "recover_chat_works_step"),
    "container_studio_proposal_remind_step": ("server.studio.steps", "container_studio_proposal_remind_step"),
    # SMS Backup & Restore detection for one folder of backups, run by the Go Activity propose_container_studio_sms
    # (studioproposal.SmsProposeStep): names and root elements only, candidates only (Claude Code · Opus · 2026-11-17).
    "container_studio_sms_propose_step": ("server.studio.steps", "container_studio_sms_propose_step"),
    # One backup's SBV summary saved on its candidate package, run by the Go Activity save_container_studio_sms_summary
    # (studioproposal.SmsSummarySaveStep); reads no record (Claude Code · Opus 5.5 · 2026-11-23, task sbvsummary).
    "container_studio_sms_summary_save_step": ("server.studio.steps", "container_studio_sms_summary_save_step"),
    # The stored-candidate rescan, run by the Go Activity rescan_container_studio_candidates (studioproposal.RescanStep);
    # replaces the CLI command `candidates rescan` (Claude Code · Opus 5.5 · 2026-11-20, task smsflow).
    "container_studio_candidates_rescan_step": ("server.studio.steps", "container_studio_candidates_rescan_step"),
    # The engine's read of Matt's containers, adopted packages and processing queue, run by the Go Activity
    # read_container_studio_membership (studioproposal.MembershipReadStep); read-only (Claude Code · Opus 5.5 ·
    # 2026-11-20, task queuebuild).
    "container_studio_membership_read_step": ("server.studio.steps", "container_studio_membership_read_step"),
    # A queued package's closed run recorded on its mark, a completed one clearing it (Go
    # record_container_studio_queue_run; Matt 2026-11-20 23:40 "Yes, automatically"; task queuebuild).
    "container_studio_processing_queue_run_step": ("server.studio.steps", "container_studio_processing_queue_run_step"),
    # A package run's drafts cleared, written to cs_audit (Go record_container_studio_run_cleared; task runclear,
    # Claude Code · Opus 5.5 · 2026-11-21).
    "container_studio_run_cleared_step": ("server.studio.steps", "container_studio_run_cleared_step"),
    # Matt's upload button: ContainerStudioUploadPlaceWorkflow reads the batch's files, records the hashes its Go
    # Activity streamed from B2, places the batch as one package, or marks it failed (studioupload.Steps; task upload,
    # Claude Code · Opus 5.5 · 2026-11-23).
    **{
        name: ("server.studio.upload_steps", name)
        for name in (
            "container_studio_upload_files_step",
            "container_studio_upload_hashes_step",
            "container_studio_upload_place_step",
            "container_studio_upload_failed_step",
            # Unity's casevault.index.files for the batch's landing prefix only (the table's one writer,
            # modules/Consignatio/casebible/tools/unity_files_refresh_b2.py, in the image at /opt/casebible-tools).
            "unity_files_refresh_upload_step",
        )
    },
    # Count or delete a package run's drafts, or every run's (clean slate): Go package_run_clear_workflow and
    # package_clean_slate_workflow (Matt 2026-11-21 01:21; task runclear).
    "package_run_clear_step": ("server.temporal.package_run_clear", "package_run_clear_step"),
    # The repair tools, one step per tool id (engine/repairsteps; task steps, 2026-11-16). The step function is the
    # tool id without "repair." and with "-" as "_" (server/tools/repair/steps.step_attribute).
    **{
        tool_id: ("server.tools.repair.steps", tool_id.removeprefix("repair.").replace("-", "_"))
        for tool_id in (
            "repair.capabilities",
            "repair.detect",
            "repair.preview",
            "repair.write-derived",
            "repair.pdf-inspect",
            "repair.pdf-derived",
            "repair.flag-damaged",
            "repair.quarantine-plan",
            "repair.quarantine-copy",
            "repair.audit-verify",
            "repair.json-repair",
        )
    },
    # ContainerPlacementWorkflow (superindex.ContainerPlacementPythonSteps).
    **{
        name: ("casebible_index.investigation.container_placement_activities", name)
        for name in (
            "prepare_container_placement",
            "move_container_placement_member",
            "record_container_placement",
        )
    },
}

OUT_OF_MEMORY = "StepOutOfMemory"

# Modules the steps import only inside their functions; --check imports them too, so a missing package fails the
# image build rather than a run.
LAZY_IMPORTS = (
    "casebible_index.investigation.native_elt",
    "casebible_index.investigation.attachments",
    "casebible_index.investigation.container_catalog",
    "casebible_index.projections.surrealfs_runtime",
    "casebible_index.context.sources",
    "propria_containerkit.paths",
    "surrealfs",
    "surrealdb",
    "server.context_chunks.chunker",
    # The Brain steps' HTTP client and the chunk plan reader they reuse (task brainwire).
    "httpx",
    "server.temporal.package_chunk_plan_activities",
    # The platform steps' stage modules (task simplify item 2).
    "server.analysis.ai_content",
    "server.analysis.ai_context",
    "server.analysis.document_context",
    "server.analysis.ai_context_graph",
    "server.analysis.retained_extraction",
    "server.context_chunks.native_human",
    "server.timeline.generation",
    "server.tools.extractors.entity_events.semantica_extractor",
    "server.tools.extractors.entity_events.langextract_extractor",
    # The Container Studio approval steps (task steps, 2026-11-16).
    "propria_containerkit.api",
    "propria_containerkit.membership_api",
    "propria_containerkit.unity",
    "propria_containerkit.workspace",
    "server.studio.home",
    "server.studio.live",
    "server.studio.approvals",
    "server.studio.source_location",
    # The upload steps (task upload, 2026-11-23).
    "server.studio.upload_steps",
    "propria_containerkit.uploads",
    # The SMS folder detection and the candidate rescan (task smsflow, Claude Code · Opus 5.5 · 2026-11-20).
    "propria_containerkit.locations",
    "propria_containerkit.processing_queue",
    "propria_containerkit.sms_sets",
    "propria_containerkit.mount_listing",
    "propria_containerkit.preview",
    "propria_containerkit.catalog",
    "deltalake",
    # The repair steps' tool registry and the engines their tools import inside the call (pinned in requirements.txt:
    # lxml 6.1.1, ijson 3.5.1, json-repair 0.62.0, clevercsv 0.8.5, pikepdf 10.11.0; task steps, 2026-11-16).
    "server.tools.repair.tools",
    "server.tools.repair.json_repair_text",
    "lxml.etree",
    "ijson",
    "json_repair",
    "clevercsv",
    "pikepdf",
)


def resolve(name: str):
    """Import and return the function behind one step name.

    Inputs: an Activity name. Output: the callable. Effects: imports its module. Raises KeyError for an unknown name
    and ValueError when the function's own Activity name differs from the key.
    """
    module, function = STEPS[name]
    fn = getattr(importlib.import_module(module), function)
    definition = getattr(fn, "__temporal_activity_definition", None)
    if definition is not None and getattr(definition, "name", name) != name:
        raise ValueError(f"step {name} maps to Activity {definition.name}")
    return fn


def build(hint: Any, value: Any) -> Any:
    """Build ``value`` (decoded JSON) as the type ``hint`` names: dataclasses recursively, lists and optionals through
    their members, everything else as it came. Output: the built value. Effects: none.

    The Temporal Python converter built nested dataclasses from the type hints; a child step reads plain JSON, so the
    same construction happens here. Unknown keys of a dataclass are ignored, as the converter did.
    """
    if isinstance(hint, type) and dataclasses.is_dataclass(hint):
        if not isinstance(value, dict):
            return value
        try:
            hints = typing.get_type_hints(hint)
        except Exception:  # an unresolvable annotation means "keep the value as decoded"
            hints = {}
        return hint(**{f.name: build(hints.get(f.name), value[f.name]) for f in dataclasses.fields(hint) if f.name in value})
    origin = typing.get_origin(hint)
    args = typing.get_args(hint)
    if origin in (list, set, frozenset) and args and isinstance(value, list):
        return [build(args[0], item) for item in value]
    if origin in (typing.Union, types.UnionType) and value is not None:
        members = [a for a in args if a is not type(None)]
        if len(members) == 1:
            return build(members[0], value)
    return value


def coerce(fn, request: dict) -> Any:
    """Shape the JSON request as the function's first parameter expects: a dataclass is built from its fields,
    nested dataclasses included (see ``build``).

    Inputs: the function and the decoded request object. Output: the argument. Effects: none. Unknown keys are
    ignored for a dataclass, as the Temporal Python converter did.
    """
    params = list(inspect.signature(fn).parameters.values())
    if not params:
        return request
    try:
        hint = typing.get_type_hints(fn).get(params[0].name)
    except Exception:  # an unresolvable annotation means "pass the dict", as for a plain ``dict`` hint
        hint = None
    return build(hint, request)


def to_jsonable(value: Any) -> Any:
    """JSON default hook: dataclasses, pydantic models, dates and sets as the Temporal converter would encode them."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return dataclasses.asdict(value)
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, datetime.datetime | datetime.date):
        return value.isoformat()
    if isinstance(value, set | frozenset | tuple):
        return list(value)
    raise TypeError(f"{type(value).__name__} is not JSON serializable")


def classify(exc: BaseException) -> tuple[str, str, bool]:
    """Map an exception to (message, type, non_retryable) as the Python Temporal worker reported it.

    Inputs: the exception. Output: the triple. Effects: none.
    """
    if isinstance(exc, MemoryError):
        return "Python step ran out of memory under its cap", OUT_OF_MEMORY, True
    text = str(exc)
    if (isinstance(exc, OSError) and exc.errno == errno.ENOMEM) or "can't allocate memory" in text.lower():
        return text or "allocation failed under the memory cap", OUT_OF_MEMORY, True
    try:
        from temporalio.exceptions import ApplicationError
    except ImportError:  # pragma: no cover - temporalio is installed beside every step
        ApplicationError = ()  # type: ignore[assignment]  # noqa: N806
    if ApplicationError and isinstance(exc, ApplicationError):
        return exc.message or text, exc.type or type(exc).__name__, bool(exc.non_retryable)
    status = getattr(exc, "status_code", None)
    if isinstance(status, int) and hasattr(exc, "detail"):
        return str(exc.detail), "HTTPException", status < 500
    return text or type(exc).__name__, type(exc).__name__, False


def write_answer(path: str, answer: dict) -> None:
    """Write the answer file in one piece. Inputs: path and answer. Effects: one file write."""
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(answer, handle, default=to_jsonable, ensure_ascii=False)


def run(name: str, result_path: str) -> int:
    """Run one step: read the request on stdin, call the step, write the answer. Output: the exit code."""
    try:
        request = json.load(sys.stdin)
        if not isinstance(request, dict):
            raise ValueError("a step takes one JSON object")
        fn = resolve(name)
        out = fn(coerce(fn, request))
        if inspect.isawaitable(out):
            out = asyncio.run(out)
        write_answer(result_path, {"ok": True, "result": out})
        return 0
    except BaseException as exc:  # every failure becomes an answer; the Go runner classifies a missing one
        if isinstance(exc, KeyboardInterrupt | SystemExit):
            raise
        message, kind, non_retryable = classify(exc)
        error = {"message": message[:4000], "type": kind, "non_retryable": non_retryable}
        try:
            write_answer(result_path, {"ok": False, "error": error})
        except MemoryError:
            return 3
        print(f"python step {name} failed: {kind}: {message[:500]}", file=sys.stderr)
        return 3 if kind == OUT_OF_MEMORY else 2


def check() -> int:
    """Import every step and confirm each Activity name; print the names. Output: exit code (0 when all import)."""
    for name in STEPS:
        resolve(name)
    for module in LAZY_IMPORTS:
        importlib.import_module(module)
    print(json.dumps(sorted(STEPS)))
    return 0


def main(argv: list[str]) -> int:
    """Entrypoint. Inputs: ``<activity name>`` or ``--check``. Output: the exit code."""
    if argv[1:] == ["--check"]:
        return check()
    result_path = os.environ.get("STEP_RESULT_FILE", "")
    if len(argv) != 2 or argv[1] not in STEPS or not result_path:
        print("usage: STEP_RESULT_FILE=<path> python -m server.pystep <activity name> | --check", file=sys.stderr)
        return 64
    return run(argv[1], result_path)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
