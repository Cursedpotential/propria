"""Container Studio approval steps: the kit's own proposal runner, run as child steps of the Go worker.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (task steps, S4 option B). Matt, 2026-11-16 10:27-10:32: no HTTP hop;
"registered as an Activity and a workflow in Temporal and it all stays neat together". The Go Activities
``execute_container_studio_proposal`` and ``remind_container_studio_proposal`` (modules/engine/studioproposal) keep
their names, reference validation and error classes, and run these two functions through the step runner
(``python -m server.pystep <step>``, a memory-capped child process) instead of POSTing to the Platform API's private
``/v1/studio/proposals/...`` routes. Both paths call the same kit code: ``ProposalRunner.execute`` and ``.remind``
built by ``membership_router`` (modules/Consignatio/ContainerStudio), and the same reference trimming
(``server.studio.approvals.outcome_refs``).

Settings (the Go step table passes exactly these; deploy/proffer-worker.yaml sets them from deploy/exec.yaml's
values): CS_DB_MODE (hosted), CS_DB_URL, CS_DB_NAMESPACE, CS_DB_DATABASE, CS_DB_USERNAME, CS_DB_PASSWORD_FILE,
CS_DB_AUTH_LEVEL, CS_DB_ENGINE_SERIES, CS_DB_INSECURE_REMOTE_OK, CS_SCAN_ROOTS_JSON, CS_MOUNT_ALIASES_JSON,
CS_SUPERINDEX_PREFIXES_JSON, CS_RETIRED_KEY_PREFIXES_JSON, CS_OWNER_SUBJECTS, OBJECT_STORES_JSON (the ``.propria/``
B2 writer) and PROPRIA_PLACEMENT_UNITY_URL (the containers volume check).

Errors, as the Go Activities classified the routes' answers: ``ProposalActivityFailed`` final for the kit's
400/403/404/409/422 refusals (unknown decision, not Matt's, not an approval, already decided) and retried otherwise
(working database unavailable); ``ProposalConfiguration`` final for a missing or invalid setting.
"""

from __future__ import annotations

import os
import re
from contextlib import contextmanager
from typing import Any

EXECUTE_STEP = "container_studio_proposal_execute_step"
REMIND_STEP = "container_studio_proposal_remind_step"
ERROR_FAILED = "ProposalActivityFailed"
ERROR_CONFIGURATION = "ProposalConfiguration"
ERROR_INVALID = "ProposalInvalid"
FINAL_STATUSES = frozenset({400, 403, 404, 409, 422})
_PROPOSAL = re.compile(r"prop_[0-9a-f]{32}")
_DECISION = re.compile(r"dec_[0-9a-f]{32}")


def _error(message: str, kind: str, final: bool) -> Exception:
    """A Temporal ApplicationError the step runner passes to Go with its type and retry flag."""
    from temporalio.exceptions import ApplicationError

    return ApplicationError(message, type=kind, non_retryable=final)


def _reference(request: dict[str, Any], decision: bool) -> tuple[str, str]:
    """Check the reference again on this side (Go already did): exact IDs and nothing else. Pure."""
    allowed = {"proposal_id", "decision_id"} if decision else {"proposal_id"}
    proposal, chosen = request.get("proposal_id"), request.get("decision_id")
    if (
        set(request) != allowed
        or not isinstance(proposal, str)
        or not _PROPOSAL.fullmatch(proposal)
        or (decision and not (isinstance(chosen, str) and _DECISION.fullmatch(chosen)))
    ):
        raise _error(
            "proposal steps accept only an exact proposal ID and, to carry one out, a decision ID", ERROR_INVALID, True
        )
    return proposal, chosen if decision else ""


@contextmanager
def _runner(environ: dict[str, str] | None = None, *, retain_source: bool = False):
    """Connect the kit's hosted working database and yield its ``ProposalRunner``, built as the Platform API builds it.

    Inputs: the environment (default ``os.environ``). Effects: reads the password file, one database connection
    (closed on exit). Refuses (final ``ProposalConfiguration``) a configuration that is not hosted or is invalid;
    an unreachable database is a retried ``ProposalActivityFailed``.
    """
    from server.studio.live import with_password_file

    env = with_password_file(dict(os.environ) if environ is None else environ)
    if isinstance(env, str):
        raise _error("Container Studio configuration is invalid: " + env, ERROR_CONFIGURATION, True)
    if (env.get("CS_DB_MODE") or "").strip().lower() != "hosted":
        raise _error(
            "set CS_DB_MODE=hosted, CS_DB_URL, CS_DB_USERNAME and CS_DB_PASSWORD_FILE on the proffer worker "
            "so approvals reach Container Studio's working database",
            ERROR_CONFIGURATION,
            True,
        )
    try:
        from propria_containerkit.api import configured_roots
        from propria_containerkit.membership_api import membership_router
        from propria_containerkit.unity import volume_from_environment
        from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig, WorkspaceUnavailable

        from server.studio.home import home_writer
        from server.studio.source_index import unity_source_resolver

        config = WorkspaceConfig.load(env)
        roots = configured_roots(env)
    except ImportError as exc:
        raise _error(
            f"Container Studio (propria_containerkit) is not installed in this image: {exc}", ERROR_CONFIGURATION, True
        ) from None
    except (ValueError, OSError) as exc:
        raise _error(f"Container Studio configuration is invalid: {exc}", ERROR_CONFIGURATION, True) from None
    workspace = SurrealWorkspace(config)
    try:
        workspace.connect()
    except WorkspaceUnavailable as exc:
        raise _error(f"Container Studio working database is unavailable: {exc}", ERROR_FAILED, False) from None
    try:
        # The same arguments the Platform API mount gives create_app, including the Unity source resolver that pins
        # adopted members to their B2 key and version (server/studio/mount.py, task studioproc).
        router = membership_router(
            lambda: workspace,
            config,
            roots,
            home_writer(),
            volume_from_environment(env),
            source_resolver=unity_source_resolver(env),
            retain_files=retain_source,
        )
        # Approval starts the move (Matt 2026-11-23 17:03): after the approved command commits, the kit plans the move
        # and reserves its destinations here; the Go approval workflow then starts ContainerPlacementWorkflow as its
        # child (this child process has no Temporal settings). Claude Code · Opus 5.5 · 2026-11-23.
        from server.studio.placement import PlacementService

        router.hooks["move"] = PlacementService(workspace, env).move_hook(start=False, retain_source=retain_source)
        yield router.proposal_runner
    finally:
        workspace.close()


def _refusal(exc: Exception) -> Exception:
    """Map a kit refusal (MembershipError, or an HTTPException from its routes' helpers) to the Go error classes."""
    status = getattr(exc, "status", None) or getattr(exc, "status_code", None) or 500
    error = getattr(exc, "error", None)
    message = (error or {}).get("message") if isinstance(error, dict) else None
    message = message or str(getattr(exc, "detail", "") or "") or f"Container Studio answered {status}"
    return _error(message, ERROR_FAILED, int(status) in FINAL_STATUSES)


def _is_refusal(exc: Exception) -> bool:
    """Whether an exception is one of the kit's typed refusals (by class name: the kit is imported lazily)."""
    return type(exc).__name__ in {"MembershipError", "HTTPException"}


def container_studio_proposal_execute_step(request: dict[str, Any]) -> dict[str, Any]:
    """Carry out Matt's stored decision once and return its outcome as references (Go execute_container_studio_proposal).

    Inputs: ``{"proposal_id", "decision_id"}``. Output: ``{"status", "body"}``: the kit's status and only the outcome
    references (``outcome_refs``), the same answer the private execute route gave; a failed command is an outcome
    (its status in the body), not an error. Effects: the approved command (create, adopt, edit, move or blocks), its
    ``.propria/`` home in B2, the SurrealFS view and the ``cs_proposal`` row, all done by the kit; a repeat of the
    same decision returns the recorded outcome. The actor is the stored decision's ``decided_by``, never the caller.
    Pick it only from ContainerStudioProposalWorkflow, after Matt's decision is stored.
    """
    from server.studio.approvals import outcome_refs

    retain_source = request.get("retain_source") is True
    reference = {key: value for key, value in request.items() if key != "retain_source"} if retain_source else request
    proposal, decision = _reference(reference, True)
    runner_context = _runner(retain_source=True) if retain_source else _runner()
    with runner_context as runner:
        try:
            status, body = runner.execute(proposal, decision)
        except Exception as exc:
            if _is_refusal(exc):
                raise _refusal(exc) from None
            raise
    return outcome_refs(status, body, proposal, decision)


def container_studio_proposal_remind_step(request: dict[str, Any]) -> dict[str, Any]:
    """Count one 24-hour reminder on a waiting proposal (Go remind_container_studio_proposal).

    Inputs: ``{"proposal_id"}``. Output: the kit's answer (``waiting`` False tells the workflow the proposal was
    decided elsewhere). Effects: the proposal row's reminder count. Pick it only from the workflow's reminder timer.
    """
    proposal, _ = _reference(request, False)
    with _runner() as runner:
        try:
            return dict(runner.remind(proposal))
        except Exception as exc:
            if _is_refusal(exc):
                raise _refusal(exc) from None
            raise


SMS_PROPOSE_STEP = "container_studio_sms_propose_step"
_ROOT_ID = re.compile(r"[A-Za-z0-9_.-]{1,200}")


def container_studio_sms_propose_step(request: dict[str, Any]) -> dict[str, Any]:
    """Suggest one folder of SMS Backup & Restore backups as one candidate container (Go propose_container_studio_sms).

    Detector rule (docs/OWNER-RULES.md, 2026-11-17): match the file name, type and root element, suggest a candidate,
    stop. This step reads no record and hashes, indexes, moves, copies or renames nothing.

    Inputs: ``{"root_id", "folder"}``: a configured scan root (``CS_SCAN_ROOTS_JSON`` with its B2 key prefix in
    ``CS_SUPERINDEX_PREFIXES_JSON``) and the folder of backups under it ("" for the root itself). Output: references
    only: ``{candidate_container_id, packages, files, attachments, saved, backups}``; ``backups`` is one
    ``{package_id, path, source_ref, format, size}`` per backup XML, which the workflow hands to the Go SBV summary
    (``summarize_sms_backup_activity``) and then to ``container_studio_sms_summary_save_step`` (task sbvsummary,
    Claude Code · Opus 5.5 · 2026-11-23). Effects: one directory walk of the
    read-only vault mount for SMS backup names, the first 64 KB of each backup in that folder, and one ``save_report``
    into the candidate tables (``cs_*``) of Container Studio's hosted working database. Never writes a container or a
    package Matt owns. Errors: ``ProposalInvalid`` for a bad request, ``ProposalConfiguration`` for a missing setting,
    ``ProposalActivityFailed`` (final) when the folder holds no backup, retried when the database is unavailable.
    The same detection as POST /api/sms/sets/propose, without HTTP. Run by ContainerStudioSmsProposeWorkflow.

    A file of a provisional Takeout is never read (Matt 2026-11-18 08:50-08:52, "you don't run detectors inside of
    a takeout"): before the census, every file a stored Takeout candidate holds is dropped from the listing
    (``locations.takeout_locked_files``, ``sms_sets.outside_takeouts``; Claude Code · Opus 5.5 · 2026-11-20).
    """
    root_id, folder = request.get("root_id"), request.get("folder", "")
    if (set(request) - {"root_id", "folder"} or not isinstance(root_id, str) or not _ROOT_ID.fullmatch(root_id)
            or not isinstance(folder, str) or len(folder) > 2000 or ".." in folder.split("/")):
        raise _error("the SMS propose step accepts only a scan root ID and a folder under it", ERROR_INVALID, True)
    from server.studio.live import with_password_file

    env = with_password_file(dict(os.environ))
    if isinstance(env, str):
        raise _error("Container Studio configuration is invalid: " + env, ERROR_CONFIGURATION, True)
    try:
        from propria_containerkit.api import configured_roots, location_identity, superindex_prefix, superindex_prefixes
        from propria_containerkit.locations import SourceLocations, takeout_locked_files
        from propria_containerkit.mount_listing import VaultListing
        from propria_containerkit.preview import prefix_base
        from propria_containerkit.sms_sets import census, outside_takeouts, propose_group
        from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig, WorkspaceUnavailable

        roots = configured_roots(env)
        prefix = superindex_prefix(root_id, roots, superindex_prefixes(env))
        base = prefix_base(roots, root_id)
        config = WorkspaceConfig.load(env)
        locations = SourceLocations.from_environment(env)
    except ImportError as exc:
        raise _error(f"Container Studio is not installed in this image: {exc}", ERROR_CONFIGURATION, True) from None
    except (ValueError, OSError) as exc:
        raise _error(f"Container Studio configuration is invalid: {exc}", ERROR_CONFIGURATION, True) from None
    if prefix is None or base is None:
        raise _error(f"root {root_id} has no B2 key prefix or no vault mount folder", ERROR_CONFIGURATION, True)
    base = base.resolve()

    def opener(rel: str):
        """Open a path under the root's mount folder, refusing any path that leaves it."""
        path = base.joinpath(*rel.split("/")).resolve()
        if path != base and not path.is_relative_to(base):
            raise PermissionError("path leaves the vault mount: " + rel)
        return open(path, "rb")

    listing = VaultListing(base, key_prefix=prefix)
    workspace = SurrealWorkspace(config)
    try:
        workspace.connect()
    except WorkspaceUnavailable as exc:
        raise _error(f"Container Studio working database is unavailable: {exc}", ERROR_FAILED, False) from None
    try:
        rows = outside_takeouts(listing.sms_backups(), key_prefix=prefix, base=base,
                                locked=takeout_locked_files(workspace, locations))
        result = census(rows, key_prefix=prefix, opener=opener)
        try:
            report, stats = propose_group(rows, result, group=folder, key_prefix=prefix, bucket=listing.bucket,
                                          opener=opener, identity=location_identity(root_id, "") + "#sms-sets")
        except KeyError:
            raise _error(f"no SMS Backup & Restore files in folder {folder!r} of root {root_id} (outside any "
                         "provisional Takeout)", ERROR_FAILED, True) from None
        outcome = workspace.save_report(report, source_label=f"scan:{root_id} SMS Backup & Restore {folder or '(root)'}")
    finally:
        workspace.close()
    return {"candidate_container_id": report.containers[0].id, "packages": [p.id for p in report.packages],
            "files": stats["files"], "attachments": stats["attachments"], "saved": outcome["saved"],
            "backups": sms_backup_refs(report, result)}


SMS_FORMATS = {"smses": "smsbackuprestore_sms_xml", "calls": "smsbackuprestore_calls_xml"}


def sms_backup_refs(report: Any, census_result: dict[str, Any]) -> list[dict[str, Any]]:
    """One reference per backup XML of the proposed candidate, for the Go SBV summary.

    Inputs: the proposal report and the census result (each backup's path, kind, root element and size). Output:
    ``[{package_id, path, source_ref, format, size}]``: the candidate package holding the XML, its member path, its
    object locator (``b2://bucket/key``), the registry format ID from the root element the detector read
    (``<calls>`` = ``smsbackuprestore_calls_xml``, otherwise ``smsbackuprestore_sms_xml``; the file name's
    ``calls-`` prefix when no root was read) and its size. Pure; reads no file. Claude Code · Opus 5.5 · 2026-11-23.
    """
    files = {f["path"]: f for f in census_result.get("files", [])}
    refs, seen = [], set()
    for package in report.packages:
        for member in package.members:
            backup = files.get(member.path)
            if backup is None or member.path in seen or not str(member.uri).startswith(("b2://", "r2://")):
                continue
            seen.add(member.path)
            tag = (backup.get("root") or {}).get("tag") or ("calls" if backup.get("kind") == "calls" else "smses")
            refs.append({"package_id": package.id, "path": member.path, "source_ref": member.uri,
                         "format": SMS_FORMATS.get(tag, SMS_FORMATS["smses"]), "size": backup.get("size")})
    return refs


SMS_SUMMARY_SAVE_STEP = "container_studio_sms_summary_save_step"
_PACKAGE_ID = re.compile(r"[A-Za-z0-9_.:-]{1,200}")
_SUMMARY_KEYS = {"package_id", "path", "source", "summary"}


def container_studio_sms_summary_save_step(request: dict[str, Any]) -> dict[str, Any]:
    """Store one backup's SBV summary on its candidate package (Go save_container_studio_sms_summary).

    Owner 2026-11-23 08:36: "Python only saves that result". This step reads no source file and no record; the Go
    Activity summarize_sms_backup_activity streamed the XML.

    Inputs: ``{"package_id", "path", "source", "summary"}``: the candidate package, the backup's member path, the pins
    the Go Activity read (``source_ref``, ``provider_version_id``, ``etag``, ``byte_length``) and its summary (counts
    by kind, people with contact names, first and last dates, declared count versus records seen). Output:
    ``{package_id, path, saved}``. Effects: one update of that candidate package's ``sms_summaries`` and
    ``message_count`` in Container Studio's working database (``SurrealWorkspace.save_sms_summary``). Errors:
    ``ProposalInvalid`` for a bad request; ``ProposalActivityFailed`` final when the package is gone, adopted, or does
    not hold the path, retried when the database is unavailable; ``ProposalConfiguration`` for a missing setting.
    Claude Code · Opus 5.5 · 2026-11-23 (task sbvsummary).
    """
    package_id, path = request.get("package_id"), request.get("path")
    source, summary = request.get("source"), request.get("summary")
    if (set(request) != _SUMMARY_KEYS or not isinstance(package_id, str) or not _PACKAGE_ID.fullmatch(package_id)
            or not isinstance(path, str) or not path or len(path) > 2000 or path.startswith("/")
            or ".." in path.split("/") or not isinstance(source, dict) or not isinstance(summary, dict)):
        raise _error("the SMS summary step accepts only package_id, path, source and summary", ERROR_INVALID, True)
    from server.studio.live import with_password_file

    env = with_password_file(dict(os.environ))
    if isinstance(env, str):
        raise _error("Container Studio configuration is invalid: " + env, ERROR_CONFIGURATION, True)
    try:
        from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig, WorkspaceUnavailable

        config = WorkspaceConfig.load(env)
    except ImportError as exc:
        raise _error(f"Container Studio is not installed in this image: {exc}", ERROR_CONFIGURATION, True) from None
    except (ValueError, OSError) as exc:
        raise _error(f"Container Studio configuration is invalid: {exc}", ERROR_CONFIGURATION, True) from None
    workspace = SurrealWorkspace(config)
    try:
        workspace.connect()
    except WorkspaceUnavailable as exc:
        raise _error(f"Container Studio working database is unavailable: {exc}", ERROR_FAILED, False) from None
    try:
        workspace.save_sms_summary(package_id, path, {"source": source, "summary": summary})
    except (KeyError, ValueError) as exc:
        raise _error(f"the SMS summary was not saved: {exc}", ERROR_FAILED, True) from None
    finally:
        workspace.close()
    return {"package_id": package_id, "path": path, "saved": True}


RESCAN_STEP = "container_studio_candidates_rescan_step"
_CONTAINER_ID = re.compile(r"[A-Za-z0-9_.:-]{1,200}")
# What one rescanned container reports through Temporal history: counts and status, never the example lists.
_RESCAN_ROW_KEYS = ("container_id", "provider", "status", "packages_before", "packages_after", "sources",
                    "stale_sources", "refound_in_unity", "unresolved_sources", "takeout_locked_sources",
                    "route_findings_carried", "excluded_bad_copies", "replaced_by_intact_twin", "saved")


def container_studio_candidates_rescan_step(request: dict[str, Any]) -> dict[str, Any]:
    """Re-run today's detectors on stored candidate containers over their current locations (Go rescan Activity).

    The library is Container Studio's ``locations.rescan_candidates``; this step replaces the CLI command
    ``container-studio candidates rescan``, which was hand-run on 2026-11-17 (handoff 2026-11-17). Detector rule
    (docs/OWNER-RULES.md): candidates only. A provisional Takeout is re-detected only by the Takeout detector, and a
    candidate with a file inside a provisional Takeout is left as it is (``skipped_takeout_locked``; Matt 2026-11-18
    08:52). An adopted candidate and a created container are never touched; no source file is written.

    Inputs: ``{"apply": bool, "container_ids": [str], "unity": bool}``. ``apply`` is required: False is a dry run that
    writes nothing, True replaces each rescanned candidate's rows. ``container_ids`` (optional, default every
    candidate) narrows the run. ``unity`` (optional, default True, as the CLI's default was) looks up a source that
    does not resolve under the roots in Unity by hash and size (``WORKBENCH_API_BASE``'s ``/v1/search/copies``).
    Output: ``{applied, totals, containers: [{container_id, provider, status, counts…, saved}],
    source_files_modified}``, counts only (no example paths) to keep Temporal history small. Effects: database reads;
    with ``apply``, ``save_report`` per rescanned candidate in Container Studio's hosted working database. Errors:
    ``ProposalInvalid`` for a bad request, ``ProposalConfiguration`` for a missing setting, ``ProposalActivityFailed``
    retried when the database is unavailable. Run by ContainerStudioCandidatesRescanWorkflow.
    Claude Code · Opus 5.5 · 2026-11-20 (task smsflow).
    """
    apply, ids, unity = request.get("apply"), request.get("container_ids", []), request.get("unity", True)
    if (set(request) - {"apply", "container_ids", "unity"} or not isinstance(apply, bool)
            or not isinstance(unity, bool) or not isinstance(ids, list) or len(ids) > 1000
            or not all(isinstance(i, str) and _CONTAINER_ID.fullmatch(i) for i in ids)):
        raise _error("the rescan step accepts apply (true or false, required), container_ids and unity",
                     ERROR_INVALID, True)
    from server.studio.live import with_password_file

    env = with_password_file(dict(os.environ))
    if isinstance(env, str):
        raise _error("Container Studio configuration is invalid: " + env, ERROR_CONFIGURATION, True)
    try:
        from propria_containerkit.catalog import WorkbenchSearchClient
        from propria_containerkit.locations import SourceLocations, rescan_candidates, unity_copies_finder
        from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig, WorkspaceUnavailable

        locations = SourceLocations.from_environment(env)
        config = WorkspaceConfig.load(env)
    except ImportError as exc:
        raise _error(f"Container Studio is not installed in this image: {exc}", ERROR_CONFIGURATION, True) from None
    except (ValueError, OSError) as exc:
        raise _error(f"Container Studio configuration is invalid: {exc}", ERROR_CONFIGURATION, True) from None
    workspace = SurrealWorkspace(config)
    try:
        workspace.connect()
    except WorkspaceUnavailable as exc:
        raise _error(f"Container Studio working database is unavailable: {exc}", ERROR_FAILED, False) from None
    try:
        result = rescan_candidates(workspace, locations, apply=apply, container_ids=ids or None, examples=0,
                                   finder=unity_copies_finder() if unity else None,
                                   quality=WorkbenchSearchClient().quality if unity else None)
    finally:
        workspace.close()
    rows = [{k: row[k] for k in _RESCAN_ROW_KEYS if k in row} for row in result["containers"]]
    return {"applied": result["applied"], "totals": result["totals"], "containers": rows,
            "source_files_modified": result["source_files_modified"]}


MEMBERSHIP_READ_STEP = "container_studio_membership_read_step"
_READS = ("queue", "containers", "container")


def container_studio_membership_read_step(request: dict[str, Any]) -> dict[str, Any]:
    """Read Matt's containers, the packages he adopted into them, or his processing queue (Go engine read; read-only).

    The engine had no Go read of membership (task queuebuild, Claude Code · Opus 5.5 · 2026-11-20). This step is that
    read, run by the Go Activity ``read_container_studio_membership`` (modules/engine/studioproposal/membership.go)
    for the engine agent and its processing-queue loop. It reads the adopted-package documents only, never a candidate.

    Inputs: ``{"read": "queue"}`` (Matt's processing queue, in queue order), ``{"read": "containers", "after"?,
    "limit"?}`` (a page of the containers he created, with package counts) or ``{"read": "container",
    "container_id"}`` (one container with its adopted packages). Nothing else. Outputs: ``queue`` →
    ``{defined, packages: [{package_id, container_id, group_key, kind, processing_queued_by, processing_queue_order,
    processing_queued_at}], truncated}``; ``containers`` → ``{containers: [...], next_cursor}``; ``container`` →
    ``{container, packages: [package summary], packages_truncated}`` or ``{container: null}``. Effects: database reads
    on Container Studio's hosted working database (its connect defines the cs_* and document tables, as for every
    step here); no write. Errors: ``ProposalInvalid`` for a bad request, ``ProposalConfiguration`` for a missing
    setting, ``ProposalActivityFailed`` retried when the database is unavailable.
    """
    read, container_id = request.get("read"), request.get("container_id")
    after, limit = request.get("after", ""), request.get("limit", 100)
    allowed = {"read"} | ({"container_id"} if read == "container" else {"after", "limit"} if read == "containers"
                          else set())
    if (read not in _READS or set(request) - allowed
            or (read == "container" and not (isinstance(container_id, str) and _CONTAINER_ID.fullmatch(container_id)))
            or not isinstance(after, str) or len(after) > 200
            or not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 1000):
        raise _error("the membership read step accepts read (queue, containers or container) and that read's own "
                     "fields only", ERROR_INVALID, True)
    from server.studio.live import with_password_file

    env = with_password_file(dict(os.environ))
    if isinstance(env, str):
        raise _error("Container Studio configuration is invalid: " + env, ERROR_CONFIGURATION, True)
    if (env.get("CS_DB_MODE") or "").strip().lower() != "hosted":
        raise _error("set CS_DB_MODE=hosted on the proffer worker so the engine reads Container Studio's working "
                     "database", ERROR_CONFIGURATION, True)
    try:
        from propria_containerkit.processing_queue import queued_packages
        from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig, WorkspaceUnavailable

        config = WorkspaceConfig.load(env)
    except ImportError as exc:
        raise _error(f"Container Studio is not installed in this image: {exc}", ERROR_CONFIGURATION, True) from None
    except (ValueError, OSError) as exc:
        raise _error(f"Container Studio configuration is invalid: {exc}", ERROR_CONFIGURATION, True) from None
    workspace = SurrealWorkspace(config)
    try:
        workspace.connect()
        if read == "queue":
            result = queued_packages(workspace)
        elif read == "containers":
            result = workspace.container_summaries(after=after, limit=limit)
        else:
            result = workspace.container_document(container_id) or {"container": None, "packages": [],
                                                                     "packages_truncated": False}
    except WorkspaceUnavailable as exc:
        raise _error(f"Container Studio working database is unavailable: {exc}", ERROR_FAILED, False) from None
    finally:
        workspace.close()
    from propria_containerkit.workspace import json_safe

    return json_safe(result)


QUEUE_RUN_STEP = "container_studio_processing_queue_run_step"
_PACKAGE_RUN = re.compile(r"package-process-[0-9a-f]{64}")
_RUN_STATUS = re.compile(r"[a-z_]{1,40}")


def container_studio_processing_queue_run_step(request: dict[str, Any]) -> dict[str, Any]:
    """Record a queued package's closed run on its mark; a completed run takes it off the queue (Go Activity
    record_container_studio_queue_run).

    Matt, 2026-11-20 23:40 ("Yes, automatically"): a package leaves the queue when its run completes. Any other closed
    run keeps the mark (with ``reset_mark``, sent while the engine's PROPRIA_CLEAR_FAILED_RUNS is on, it is taken off
    the queue too), and its recorded outcome stops the engine's queue loop starting that package again for the
    same queue time after Temporal's 30-day history is gone. The kit's ``MembershipStore.record_closed_run`` does the
    write. Task queuebuild, Claude Code · Opus 5.5 · 2026-11-20.

    Inputs: ``{"package_id", "workflow_id", "processing_queued_at", "status"}`` and optionally ``reset_mark`` (bool),
    nothing else. Output: ``{package_id,
    workflow_id, status, recorded, cleared}`` plus ``reason`` when nothing was written. Effects: one guarded update of
    the adopted package document (``processing_last_run_id``, ``processing_last_status``,
    ``processing_last_closed_at``; for ``completed`` also the mark cleared and ``processing_cleared_by_run`` /
    ``processing_cleared_at`` set) and one ``cs_audit`` row, actor ``system:<workflow_id>``. Errors:
    ``ProposalInvalid`` for a bad request, ``ProposalConfiguration`` for a missing setting, ``ProposalActivityFailed``
    final for the kit's 4xx refusals, retried when the database is down or the queue DDL is not applied (503).
    """
    package_id, workflow_id = request.get("package_id"), request.get("workflow_id")
    queued_at, status = request.get("processing_queued_at"), request.get("status")
    # reset_mark (optional, task runclear 2026-11-21): the engine's PROPRIA_CLEAR_FAILED_RUNS flag is on, so a run
    # that closed any other way than completed is also taken off the queue (MembershipStore.record_closed_run).
    reset_mark = request.get("reset_mark", False)
    base = {"package_id", "workflow_id", "processing_queued_at", "status"}
    if (set(request) not in (base, base | {"reset_mark"}) or not isinstance(reset_mark, bool)
            or not (isinstance(package_id, str) and _CONTAINER_ID.fullmatch(package_id))
            or not (isinstance(workflow_id, str) and _PACKAGE_RUN.fullmatch(workflow_id))
            or not (isinstance(queued_at, str) and 0 < len(queued_at) <= 64)
            or not (isinstance(status, str) and _RUN_STATUS.fullmatch(status))):
        raise _error("the queue run step accepts exactly package_id, a package run's workflow_id, "
                     "processing_queued_at and the run's closed status", ERROR_INVALID, True)
    from server.studio.live import with_password_file

    env = with_password_file(dict(os.environ))
    if isinstance(env, str):
        raise _error("Container Studio configuration is invalid: " + env, ERROR_CONFIGURATION, True)
    if (env.get("CS_DB_MODE") or "").strip().lower() != "hosted":
        raise _error("set CS_DB_MODE=hosted on the proffer worker so the engine reaches Container Studio's working "
                     "database", ERROR_CONFIGURATION, True)
    try:
        from propria_containerkit.membership import MembershipStore
        from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig, WorkspaceUnavailable

        config = WorkspaceConfig.load(env)
    except ImportError as exc:
        raise _error(f"Container Studio is not installed in this image: {exc}", ERROR_CONFIGURATION, True) from None
    except (ValueError, OSError) as exc:
        raise _error(f"Container Studio configuration is invalid: {exc}", ERROR_CONFIGURATION, True) from None
    workspace = SurrealWorkspace(config)
    try:
        workspace.connect()
        try:
            return MembershipStore(workspace).record_closed_run(package_id, workflow_id=workflow_id,
                                                                queued_at=queued_at, status=status,
                                                                reset_mark=reset_mark)
        except Exception as exc:
            if _is_refusal(exc):
                raise _refusal(exc) from None
            raise
    except WorkspaceUnavailable as exc:
        raise _error(f"Container Studio working database is unavailable: {exc}", ERROR_FAILED, False) from None
    finally:
        workspace.close()


RUN_CLEARED_STEP = "container_studio_run_cleared_step"


@contextmanager
def _membership_store():
    """Connect Container Studio's hosted working database and yield its ``MembershipStore``; closes on exit.

    Effects: reads the password file, one connection. Errors: ``ProposalConfiguration`` (final) for a missing or
    invalid setting, ``ProposalActivityFailed`` (retried) when the database is unreachable.
    """
    from server.studio.live import with_password_file

    env = with_password_file(dict(os.environ))
    if isinstance(env, str):
        raise _error("Container Studio configuration is invalid: " + env, ERROR_CONFIGURATION, True)
    if (env.get("CS_DB_MODE") or "").strip().lower() != "hosted":
        raise _error("set CS_DB_MODE=hosted on the proffer worker so the engine reaches Container Studio's working "
                     "database", ERROR_CONFIGURATION, True)
    try:
        from propria_containerkit.membership import MembershipStore
        from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig, WorkspaceUnavailable

        config = WorkspaceConfig.load(env)
    except ImportError as exc:
        raise _error(f"Container Studio is not installed in this image: {exc}", ERROR_CONFIGURATION, True) from None
    except (ValueError, OSError) as exc:
        raise _error(f"Container Studio configuration is invalid: {exc}", ERROR_CONFIGURATION, True) from None
    workspace = SurrealWorkspace(config)
    try:
        try:
            workspace.connect()
        except WorkspaceUnavailable as exc:
            raise _error(f"Container Studio working database is unavailable: {exc}", ERROR_FAILED, False) from None
        yield MembershipStore(workspace)
    finally:
        workspace.close()


def container_studio_run_cleared_step(request: dict[str, Any]) -> dict[str, Any]:
    """Record a cleared package run in ``cs_audit`` (Go Activity record_container_studio_run_cleared).

    Matt, 2026-11-21 01:21: "Clear failed runs on each fail". The engine's clear workflow calls this after it deleted
    (or counted, on a dry run nothing is recorded) the run's drafts. Task runclear, Claude Code · Opus 5.5 · 2026-11-21.

    Inputs: ``{"package_id", "workflow_id", "actor", "result"}``, nothing else; ``result`` is the clear's answer
    (counts by table). Output: ``{package_id, workflow_id, recorded}``. Effects: one ``cs_audit`` CREATE through
    ``MembershipStore.record_run_cleared``. Errors as the queue run step.
    """
    package_id, workflow_id = request.get("package_id"), request.get("workflow_id")
    actor, result = request.get("actor"), request.get("result")
    if (set(request) != {"package_id", "workflow_id", "actor", "result"}
            or not (isinstance(package_id, str) and _CONTAINER_ID.fullmatch(package_id))
            or not (isinstance(workflow_id, str) and _PACKAGE_RUN.fullmatch(workflow_id))
            or not (isinstance(actor, str) and 0 < len(actor) <= 512) or not isinstance(result, dict)):
        raise _error("the run cleared step accepts exactly package_id, a package run's workflow_id, actor and result",
                     ERROR_INVALID, True)
    with _membership_store() as store:
        try:
            return store.record_run_cleared(package_id, workflow_id=workflow_id, actor=actor, result=result)
        except Exception as exc:
            if _is_refusal(exc):
                raise _refusal(exc) from None
            raise


__all__ = ["container_studio_candidates_rescan_step", "container_studio_membership_read_step",
           "container_studio_processing_queue_run_step", "container_studio_run_cleared_step",
           "container_studio_proposal_execute_step", "container_studio_proposal_remind_step",
           "container_studio_sms_propose_step", "container_studio_sms_summary_save_step", "sms_backup_refs"]
