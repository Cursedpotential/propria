"""Clear what a package run left as DRAFT, or every run's drafts before go-live (the clean slate).

Byline: Claude Code · Opus 5.5 · 2026-11-21 (task runclear). Matt, 2026-11-21 01:21: "Clear failed runs on each fail
until we fucking figure this out. Once we go live, then it needs to be a clean slate."

The Go workflows ``package_run_clear_workflow`` and ``package_clean_slate_workflow`` (modules/engine/packageprocess/
clear.go) run this as the child step ``package_run_clear_step`` (``python -m server.pystep``) after they have stopped
the run(s). This module only counts and deletes rows; it never talks to Temporal.

What a run writes is not keyed by the run: a generation ID is a hash of (package, occurrence, version, parser) and a
chunk plan's key a hash of its inputs, so two runs of one package write the SAME generation. What one run "wrote" is
therefore computed from the generations its progress names, minus

- every generation a ``context_unit_catalog`` version publishes (``metadata_state`` ``enriched_from_retained_
  generation`` with that ``selection.generation_id``): published data is never touched;
- every generation another open run names (``protected_generation_ids``, which the Go workflow collects).

For what is left it deletes, in one SurrealDB transaction in the run's platform store (``propria/platform``):
``context_record`` rows of the generation, the ``context_generation`` row, the ``package_chunk_plan`` rows of
(package, generation) and the SBV ``context_stream_receipt`` of the generation. In PostgreSQL it deletes the run's
``intake.package_process_receipt`` row unless the receipt names a published generation (the role needs the
DELETE grant in ``sql/bootstrap/package_run_clear_20261121.sql``; until a DBA applies it the receipt is kept and the
answer says so). It never touches the original (B2), ``context_source``, the registration's catalog version, the
catalog lookups, Container Studio membership or Matt's stored review decisions (``intake.package_review_decision``:
counted and kept, an audit trail). Not cleared here, and named in the answer's ``not_covered``: files an archive run
wrote to its container's B2 ``extracted`` area, and the SBV route's raw/attachment artifacts (SurrealFS, B2 beside the
source); a re-run rewrites them identically, so they never block one. Held Brain candidates have no store yet (``package_extract_held_activity`` is not built).
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

STEP = "package_run_clear_step"
ERROR_INVALID = "PackageRunClearInvalid"
ERROR_CONFIGURATION = "PackageRunClearUnconfigured"
ENRICHED = "enriched_from_retained_generation"
MODES = frozenset({"run", "clean_slate"})
_HEX64 = re.compile(r"[0-9a-f]{64}")
_RUN = re.compile(r"package-process-[0-9a-f]{64}")
_ID = re.compile(r"[^\s/]{1,512}")
_STORE = re.compile(r"[A-Za-z0-9_]+/[A-Za-z0-9_]+")

RECEIPT_ONE_SQL = "SELECT workflow_id, members FROM intake.package_process_receipt WHERE workflow_id = %s"
RECEIPT_ALL_SQL = "SELECT workflow_id, members FROM intake.package_process_receipt"
RECEIPT_DELETE_SQL = "DELETE FROM intake.package_process_receipt WHERE workflow_id = ANY(%s)"
DECISION_COUNT_SQL = "SELECT count(*) FROM intake.package_review_decision WHERE workflow_id = ANY(%s)"
DECISION_ALL_SQL = "SELECT count(*) FROM intake.package_review_decision"

DELETE_SQL = """BEGIN TRANSACTION;
DELETE context_record WHERE generation_key IN $gkeys;
DELETE context_generation WHERE id IN $gids;
DELETE package_chunk_plan WHERE generation_id IN $gens AND ($package = NONE OR package_id = $package);
DELETE context_stream_receipt WHERE id IN $rids;
COMMIT TRANSACTION;"""


def _error(message: str, kind: str, final: bool = True) -> Exception:
    """A Temporal ApplicationError the step runner passes to Go with its type and retry flag."""
    from temporalio.exceptions import ApplicationError

    return ApplicationError(message, type=kind, non_retryable=final)


def _secret(env: Mapping[str, str], name: str) -> str:
    """A setting's value, or the content of the file its ``_FILE`` twin names. Never logged."""
    value = (env.get(name) or "").strip()
    if value:
        return value
    path = (env.get(name + "_FILE") or "").strip()
    if path:
        try:
            return Path(path).read_text(encoding="utf-8").strip()
        except OSError:
            raise _error(f"{name}_FILE is unreadable", ERROR_CONFIGURATION) from None
    return ""


def validate(request: Mapping[str, Any]) -> dict[str, Any]:
    """Check the Go request and return it normalized. Pure; raises a final PackageRunClearInvalid.

    Inputs: ``{mode, dry_run, platform_store, matter_id, workflow_id, package_id, files: [{file_key, occurrence_id,
    version_id, generation_id}], protected_generation_ids}``; ``workflow_id``, ``package_id`` and ``files`` are for
    mode ``run`` only. Output: the normalized request.
    """
    allowed = {"mode", "dry_run", "platform_store", "matter_id", "workflow_id", "package_id", "files",
               "protected_generation_ids"}
    if set(request) - allowed:
        raise _error(f"unknown fields {sorted(set(request) - allowed)}", ERROR_INVALID)
    mode = request.get("mode")
    if mode not in MODES or not isinstance(request.get("dry_run"), bool):
        raise _error("mode (run or clean_slate) and dry_run (bool) are required", ERROR_INVALID)
    store, matter = request.get("platform_store"), request.get("matter_id")
    if not (isinstance(store, str) and _STORE.fullmatch(store)) or not (isinstance(matter, str) and _ID.fullmatch(matter)):
        raise _error("platform_store (namespace/database) and matter_id are required", ERROR_INVALID)
    protected = request.get("protected_generation_ids") or []
    if not isinstance(protected, list) or not all(isinstance(g, str) and _HEX64.fullmatch(g) for g in protected):
        raise _error("protected_generation_ids must be generation IDs", ERROR_INVALID)
    out: dict[str, Any] = {"mode": mode, "dry_run": request["dry_run"], "platform_store": store, "matter_id": matter,
                           "protected": sorted(set(protected)), "workflow_id": "", "package_id": "", "files": []}
    if mode == "run":
        run, package, files = request.get("workflow_id"), request.get("package_id"), request.get("files") or []
        if not (isinstance(run, str) and _RUN.fullmatch(run)) or not (isinstance(package, str) and _ID.fullmatch(package)):
            raise _error("mode run needs the run's workflow_id and package_id", ERROR_INVALID)
        if not isinstance(files, list) or len(files) > 10_000:
            raise _error("files must be a list", ERROR_INVALID)
        for f in files:
            keys = ("file_key", "occurrence_id", "version_id", "generation_id")
            if not isinstance(f, dict) or set(f) - set(keys) or not all(isinstance(f.get(k, ""), str) for k in keys):
                raise _error("each file is {file_key, occurrence_id, version_id, generation_id}", ERROR_INVALID)
        out.update(workflow_id=run, package_id=package,
                   files=[f for f in files if _HEX64.fullmatch(f.get("generation_id", "")) and f.get("occurrence_id")
                          and f.get("version_id")])
    return out


def published_generations(catalog_rows: list[dict[str, Any]]) -> set[str]:
    """The generation IDs some ``context_unit_catalog`` version publishes. Pure.

    Inputs: catalog rows with ``payload_json``. Output: every ``selection.generation_id`` of a version whose
    ``metadata_state`` is ``enriched_from_retained_generation`` (what Matt's commit, or a pre-gate run, made current).
    """
    found: set[str] = set()
    for row in catalog_rows:
        try:
            payload = json.loads(row.get("payload_json") or "{}")
        except (TypeError, ValueError):
            continue
        for version in (payload.get("versions") or {}).values():
            if isinstance(version, dict) and version.get("metadata_state") == ENRICHED:
                generation = (version.get("selection") or {}).get("generation_id")
                if generation:
                    found.add(str(generation))
    return found


def _generation_key(matter: str, occurrence: str, version: str, generation: str) -> str:
    """Intake's context_generation key (casebible_index.context.store.generation_key)."""
    from casebible_index.context.store import generation_key

    return generation_key(matter, occurrence, version, generation)


def _rows(client: Any, sql: str, variables: dict[str, Any]) -> list[Any]:
    """Run one read; a table that was never defined reads as no rows (SurrealDB 3 raises 'does not exist')."""
    try:
        value = client.query(sql, variables).first()
    except Exception as exc:  # noqa: BLE001 - only the missing-table case is turned into no rows
        if "does not exist" in str(exc):
            return []
        raise
    return value if isinstance(value, list) else ([] if value is None else [value])


def _count(client: Any, sql: str, variables: dict[str, Any]) -> int:
    """Run one ``SELECT count() ... GROUP ALL`` and return the count (0 for no rows or a missing table)."""
    rows = _rows(client, sql, variables)
    return int(rows[0].get("count", 0)) if rows and isinstance(rows[0], dict) else 0


def stream_receipts(rows: list[dict[str, Any]], generations: set[str]) -> list[str]:
    """The ``context_stream_receipt`` keys (SBV completion receipts) of the given generations. Pure.

    Inputs: rows ``{key, payload_json}`` and generation IDs. Output: the keys whose ``selection.generation_id`` is one of
    them (the receipt's payload is ``{selection: {..., generation_id}, ...}``, sbv_context.py).
    """
    keys = []
    for row in rows:
        try:
            selection = json.loads(row.get("payload_json") or "{}").get("selection") or {}
        except (TypeError, ValueError, AttributeError):
            continue
        if str(selection.get("generation_id") or "") in generations:
            keys.append(str(row.get("key")))
    return sorted(keys)


def plan_targets(client: Any, request: dict[str, Any]) -> dict[str, Any]:
    """Work out, read-only, which generations this clear deletes and how many rows each table loses.

    Inputs: an open platform-store client and the validated request. Output: ``{targets: [{generation_id,
    generation_key}], stream_receipts: [key], kept: {published_generation_ids, protected_generation_ids}, tables:
    {context_record, context_generation, package_chunk_plan, context_stream_receipt[, package_chunk_plan_orphaned]},
    keep, published}``. Effects: SELECTs only. Mode ``run`` starts from the run's files; mode ``clean_slate`` from every
    ``context_generation`` row in the store.
    """
    from surrealdb import RecordID

    published = published_generations(_rows(client, "SELECT payload_json FROM context_unit_catalog;", {}))
    protected = set(request["protected"])
    if request["mode"] == "run":
        wanted = {(f["generation_id"], _generation_key(request["matter_id"], f["occurrence_id"], f["version_id"],
                                                       f["generation_id"])) for f in request["files"]}
    else:
        rows = _rows(client, "SELECT meta::id(id) AS key, payload.generation_id AS generation_id FROM context_generation;", {})
        wanted = {(str(r.get("generation_id") or ""), str(r.get("key"))) for r in rows if r.get("key")}
    kept_published = sorted({g for g, _ in wanted if g in published})
    kept_protected = sorted({g for g, _ in wanted if g in protected and g not in published})
    targets = sorted((g, k) for g, k in wanted if g not in published and g not in protected)
    gkeys = [k for _, k in targets]
    gens = sorted({g for g, _ in targets if g})
    package = request["package_id"] or None
    receipts = stream_receipts(_rows(client, "SELECT meta::id(id) AS key, payload_json FROM context_stream_receipt;", {}),
                               set(gens)) if gens else []
    tables = {
        "context_record": _count(client, "SELECT count() FROM context_record WHERE generation_key IN $gkeys GROUP ALL;",
                                 {"gkeys": gkeys}) if gkeys else 0,
        "context_generation": len(_rows(client, "SELECT VALUE id FROM context_generation WHERE id IN $gids;",
                                        {"gids": [RecordID("context_generation", k) for k in gkeys]})) if gkeys else 0,
        "package_chunk_plan": _count(client, "SELECT count() FROM package_chunk_plan WHERE generation_id IN $gens "
                                     "AND ($package = NONE OR package_id = $package) GROUP ALL;",
                                     {"gens": gens, "package": package}) if gens else 0,
        "context_stream_receipt": len(receipts),
    }
    keep = sorted(published | protected)
    if request["mode"] == "clean_slate":
        # Chunk plans of no generation this clear keeps or deletes above (their generation row may already be gone).
        tables["package_chunk_plan_orphaned"] = _count(
            client, "SELECT count() FROM package_chunk_plan WHERE generation_id NOT IN $keep GROUP ALL;",
            {"keep": sorted(set(keep) | set(gens))})
    return {"targets": [{"generation_id": g, "generation_key": k} for g, k in targets], "stream_receipts": receipts,
            "kept": {"published_generation_ids": kept_published, "protected_generation_ids": kept_protected},
            "tables": tables, "keep": keep, "published": sorted(published)}


def delete_targets(client: Any, request: dict[str, Any], plan: dict[str, Any]) -> None:
    """Delete the planned rows in one SurrealDB transaction (``DELETE_SQL``; for the clean slate also the orphaned
    chunk plans). Effects: nothing when nothing is planned."""
    from surrealdb import RecordID

    gkeys = [t["generation_key"] for t in plan["targets"]]
    gens = sorted({t["generation_id"] for t in plan["targets"] if t["generation_id"]})
    if gkeys:
        client.query(DELETE_SQL, {"gkeys": gkeys, "gids": [RecordID("context_generation", k) for k in gkeys],
                                  "gens": gens, "package": request["package_id"] or None,
                                  "rids": [RecordID("context_stream_receipt", k) for k in plan["stream_receipts"]]}).execute()
    if request["mode"] == "clean_slate" and plan["tables"].get("package_chunk_plan_orphaned"):
        client.query("DELETE package_chunk_plan WHERE generation_id NOT IN $keep;", {"keep": plan["keep"]}).execute()


def _receipt_generations(members: Any) -> set[str]:
    """The generation IDs a receipt's ``members`` JSON names. Pure."""
    if isinstance(members, str):
        try:
            members = json.loads(members)
        except ValueError:
            return set()
    return {str(m.get("generation_id")) for m in members or [] if isinstance(m, dict) and m.get("generation_id")}


def journal_plan(conn: Any, request: dict[str, Any], published: set[str]) -> dict[str, Any]:
    """Count the receipts this clear deletes and Matt's decisions it keeps. Read-only.

    Inputs: an open psycopg connection, the validated request and the published generation IDs. Output: ``{runs:
    [workflow_id to delete], package_process_receipt, package_process_receipt_kept, package_review_decision_kept}``.
    A receipt that names a published generation is kept (``server/catalog/purge.py`` reads it to know a unit was
    processed); mode ``run`` looks at the run's own receipt, ``clean_slate`` at every receipt.
    """
    rows = (conn.execute(RECEIPT_ONE_SQL, (request["workflow_id"],)) if request["mode"] == "run"
            else conn.execute(RECEIPT_ALL_SQL)).fetchall()
    runs = [r[0] for r in rows if not (_receipt_generations(r[1]) & published)]
    if request["mode"] == "run":
        decisions = conn.execute(DECISION_COUNT_SQL, ([request["workflow_id"]],)).fetchone()[0]
    else:
        decisions = conn.execute(DECISION_ALL_SQL).fetchone()[0]
    return {"runs": runs, "package_process_receipt": len(runs), "package_process_receipt_kept": len(rows) - len(runs),
            "package_review_decision_kept": int(decisions)}


def journal_delete(conn: Any, runs: list[str]) -> str | None:
    """Delete the planned receipts; return the error text instead of raising (the Surreal clear already stands)."""
    import psycopg

    if not runs:
        return None
    try:
        conn.execute(RECEIPT_DELETE_SQL, (runs,))
        conn.commit()
    except psycopg.Error as exc:
        conn.rollback()
        return f"{type(exc).__name__}: receipts kept (for a missing grant apply sql/bootstrap/package_run_clear_20261121.sql)"
    return None


def package_run_clear_step(request: dict[str, Any]) -> dict[str, Any]:
    """Count (dry run) or delete one run's drafts, or every run's drafts (clean slate). The step behind the Go clear.

    Inputs: see ``validate``. Output: ``{mode, dry_run, workflow_id, package_id, generations: [generation_id],
    tables: {context_record, context_generation, package_chunk_plan, context_stream_receipt, package_process_receipt,
    ...}, kept: {published_generation_ids, protected_generation_ids, package_process_receipt, package_review_decision},
    not_covered: [...], receipt_delete_error?}``. Effects: both stores are opened and counted first; with ``dry_run``
    nothing more. Otherwise one SurrealDB transaction of DELETEs, then one PostgreSQL DELETE. Idempotent: a second call
    finds nothing and deletes nothing. Errors: PackageRunClearInvalid (final) for a bad request,
    PackageRunClearUnconfigured (final) for a missing login; an unreachable store fails before anything is deleted and
    is retried by the Go Activity.
    """
    import psycopg

    from server.temporal.package_chunk_plan_activities import open_store

    checked = validate(request)
    env = os.environ
    url = _secret(env, "PLATFORM_DATABASE_URL")
    if not url:
        raise _error("set PLATFORM_DATABASE_URL_FILE on the step so the run's receipt is counted and cleared",
                     ERROR_CONFIGURATION)
    receipt_error = None
    with psycopg.connect(url) as conn, open_store(checked["platform_store"], env) as client:
        plan = plan_targets(client, checked)
        journal = journal_plan(conn, checked, set(plan["published"]))
        if not checked["dry_run"]:
            delete_targets(client, checked, plan)
            receipt_error = journal_delete(conn, journal["runs"])
    tables = dict(plan["tables"], package_process_receipt=journal["package_process_receipt"])
    kept = dict(plan["kept"], package_process_receipt=journal["package_process_receipt_kept"],
                package_review_decision=journal["package_review_decision_kept"])
    answer = {"mode": checked["mode"], "dry_run": checked["dry_run"], "workflow_id": checked["workflow_id"],
              "package_id": checked["package_id"], "generations": [t["generation_id"] for t in plan["targets"]],
              "tables": tables, "kept": kept,
              "not_covered": ["B2 'extracted' files of archive runs",
                              "SBV raw/attachment artifacts (SurrealFS, B2 beside the source)",
                              "held Brain candidates (no store yet)"]}
    if receipt_error:
        answer["receipt_delete_error"] = receipt_error
    return answer


__all__ = ["STEP", "delete_targets", "journal_plan", "package_run_clear_step", "plan_targets", "published_generations",
           "stream_receipts", "validate"]
