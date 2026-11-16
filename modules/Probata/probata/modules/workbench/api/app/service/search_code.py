"""The code side of search: what exists in the platform's code, from Unity's `platform_bldr.code.*` Delta tables.

Owner 2026-11-16 09:41-09:44 (Matt): the catalog `platform_bldr` indexes functions, modules, plugins and the like,
and every agent pulls it "before working on any function or schema or code or feature". The tables are written by
``modules/Consignatio/casebible/tools/platform_bldr_index_20261116.py`` (one writer, run on ovh-files). This module
only reads. ``code_rows_sync`` serves ``/v1/search?scope=code`` (app.service.search_core) and the CLI
``platform_bldr_query.py``; ``call_rows_sync`` answers who calls what; ``latest_run_sync`` says which commit is
indexed. All three are synchronous (run them in a thread from async code) and use deltalake 0.22.3 + pyarrow.

Byline: Claude Code · Opus 5.5 · 2026-11-16
"""

from __future__ import annotations

import json
import re
from typing import Any

ENTRY_FIELDS = ["kind", "name", "qualified_name", "repo", "path", "line", "end_line", "language", "module",
                "summary", "signature", "task_queue", "queue_source", "http_method", "route_path", "extra_json",
                "path_label", "commit", "indexed_at"]
KIND_RANK = {"temporal_workflow": 0, "temporal_activity": 0, "route": 1, "mcp_tool": 1, "module": 2, "plugin": 2,
             "skill": 2, "deploy_app": 2, "compose_service": 3, "db_table": 3, "registry": 3, "cli": 3, "class": 4,
             "function": 4, "method": 5, "file": 6}


def _dataset(location: str, storage_options: dict[str, str]):
    """Open the Delta table at *location* as a pyarrow dataset (no data read yet)."""
    from deltalake import DeltaTable

    return DeltaTable(location, storage_options=storage_options).to_pyarrow_dataset()


def code_rows_sync(words: str, limit: int, location: str, storage_options: dict[str, str],
                   kind: str | None = None) -> list[dict[str, Any]]:
    """Return indexed code entries whose search text contains every word of *words* (case-insensitive), best first.

    Inputs: *words* (e.g. "container proposal", "PackageProcessWorkflow"); *limit* (rows returned); *location* (the
      storage_location of platform_bldr.code.entries from Unity); *storage_options* (B2 S3 options); optional *kind*
      (e.g. "temporal_workflow", "route"; comma-separated for several).
    Output: up to *limit* dicts with ENTRY_FIELDS plus ``match_count`` (all matches before the limit, so callers can
      show that rows were cut) and ``score``. Ranking: exact name, all words in the name, kind (workflows, routes and
      tools before functions and files), then path. Rows from forks, archives and tests are kept and labelled
      (``path_label``), never dropped.
    Side effects: reads two columns of the whole table, then the full rows of the matches only.
    """
    import pyarrow.compute as pc
    import pyarrow.dataset as ds

    terms = [w.lower() for w in re.split(r"\s+", words.strip()) if w]
    if not terms:
        return []
    data = _dataset(location, storage_options)
    expr = None
    for term in terms:
        e = pc.match_substring(ds.field("search_text"), term)
        expr = e if expr is None else expr & e
    if kind:
        expr = expr & ds.field("kind").isin([k.strip() for k in kind.split(",") if k.strip()])
    table = data.to_table(columns=ENTRY_FIELDS, filter=expr)
    rows = table.to_pylist()
    query = words.strip().lower()

    def score(r: dict) -> tuple:
        name = (r["name"] or "").lower()
        in_name = all(t in name for t in terms)
        return (0 if name == query else 1, 0 if in_name else 1, KIND_RANK.get(r["kind"], 7),
                1 if r["path_label"] else 0, r["repo"] or "", r["path"] or "", r["line"] or 0)

    rows.sort(key=score)
    for r in rows:
        r["match_count"] = len(rows)
        r["score"] = list(score(r)[:3])
    return rows[:max(1, limit)]


def call_rows_sync(name: str, limit: int, location: str, storage_options: dict[str, str],
                   direction: str = "callers") -> list[dict[str, Any]]:
    """Return call edges for *name* from platform_bldr.code.calls.

    Inputs: *name* (exact callee or caller name; for Temporal targets the registered name), *limit*, *location* (the
      storage_location of platform_bldr.code.calls), *storage_options*, *direction* ("callers": who calls *name*;
      "callees": what *name* calls).
    Output: up to *limit* dicts (repo, caller_path, caller_name, caller_line, callee_name, call_line, resolution,
      callee_matches, commit) plus ``match_count``; Temporal-resolved edges first. ``resolution`` = name_match means a
      lexical name match (``callee_matches`` symbols share that name), never a type-resolved reference.
    Side effects: one filtered read of the calls table.
    """
    import pyarrow.dataset as ds

    column = "callee_name" if direction == "callers" else "caller_name"
    rows = _dataset(location, storage_options).to_table(filter=ds.field(column) == name).to_pylist()
    rows.sort(key=lambda r: (r["resolution"] != "temporal_name", r["repo"], r["caller_path"], r["call_line"]))
    for r in rows:
        r["match_count"] = len(rows)
    return rows[:max(1, limit)]


def latest_run_sync(location: str, storage_options: dict[str, str]) -> dict[str, Any]:
    """Return the newest row of platform_bldr.code.runs (commits indexed, row counts, completeness counts).

    Inputs: *location* (storage_location of platform_bldr.code.runs), *storage_options*.
    Output: the run dict with ``counts`` parsed from counts_json, or {} when the table is empty.
    Side effects: one small read.
    """
    rows = _dataset(location, storage_options).to_table().to_pylist()
    if not rows:
        return {}
    run = max(rows, key=lambda r: r["indexed_at"])
    run["counts"] = json.loads(run.pop("counts_json") or "{}")
    return run
