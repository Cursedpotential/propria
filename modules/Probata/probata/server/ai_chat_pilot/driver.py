"""Pilot driver: sequence the five units over one container's packages, or print a package's read-back.

Byline: Claude Code · Opus 5.5 · 2026-11-11

The stand-in for the Go Temporal workflow (owner 14:22: pilot runner today, Temporal wrap next): select -> for each
package read -> chunk -> extract every chunk -> stamp, in order, stopping at the first failure so nothing is stamped
that did not fully reach the Brain. Progress is one JSON object per line on stdout (a run log, not batch state).

Usage (on ovh-files, from a folder holding ``server/__init__.py`` and ``server/ai_chat_pilot/``)::

    sudo python3 -m server.ai_chat_pilot.driver --config pilot.json --container ctr_x --package pkg_y --dry-run
    sudo python3 -m server.ai_chat_pilot.driver --config pilot.json --container ctr_x --package pkg_y
    python3 -m server.ai_chat_pilot.driver --config pilot.json --report pkg_y

``pilot.json`` holds the endpoints (no secrets, only secret-file paths)::

    {"studio": {"base_url": "..."}, "facade": {"base_url": "..."},
     "brain": {"base_url": "...", "key_file": "...", "extra_headers": {...}},
     "surreal": {"url": "...", "username": "propria_admin", "password_file": "/root/.secrets/..."},
     "tool_id": "chunking.chonkie-recursive", "segment_chars": 10000, "pack_chars": 10000}
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

from server.ai_chat_pilot.brain_extract import brain_extract, build_document_request
from server.ai_chat_pilot.chunk_conversation import (
    DEFAULT_PACK_CHARS,
    DEFAULT_SEGMENT_CHARS,
    DEFAULT_TOOL,
    chunk_conversation,
)
from server.ai_chat_pilot.models import (
    BrainEndpoint,
    FacadeEndpoint,
    StudioEndpoint,
    SurrealEndpoint,
    to_dict,
)
from server.ai_chat_pilot.read_conversation import read_conversation
from server.ai_chat_pilot.report import format_report, package_report
from server.ai_chat_pilot.select_unprocessed import package_ref, select_unprocessed
from server.ai_chat_pilot.stamp_processed import stamp_processed
from server.ai_chat_pilot.transport import join_url, request_json


def emit(event: str, **fields: Any) -> None:
    """One progress line on stdout, flushed (the run is detached; the log is read while it runs)."""
    print(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "event": event, **fields}, default=str), flush=True)


def load_config(path: str) -> dict[str, Any]:
    """The driver config file (JSON); endpoint sections become the units' endpoint objects."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    config: dict[str, Any] = {
        "studio": StudioEndpoint(**raw["studio"]),
        "facade": FacadeEndpoint(**raw.get("facade", {})),
        "brain": BrainEndpoint(**raw["brain"]) if raw.get("brain") else None,
        "surreal": SurrealEndpoint(**raw["surreal"]) if raw.get("surreal") else None,
        "tool_id": raw.get("tool_id", DEFAULT_TOOL),
        "segment_chars": int(raw.get("segment_chars", DEFAULT_SEGMENT_CHARS)),
        "pack_chars": int(raw.get("pack_chars", DEFAULT_PACK_CHARS)),
    }
    return config


def run_package(config: dict[str, Any], package_id: str, dry_run: bool, preview_chars: int) -> dict[str, Any]:
    """Read, chunk, extract and stamp one package; in a dry run, stop after printing the Brain requests."""
    started = time.monotonic()
    conv = read_conversation(config["studio"], package_id)
    roles: dict[str, int] = {}
    for turn in conv.turns:
        roles[turn.role] = roles.get(turn.role, 0) + 1
    emit(
        "read",
        package_id=package_id,
        container_id=conv.container_id,
        title=conv.title,
        turns=len(conv.turns),
        roles=roles,
        chars=sum(len(t.text) for t in conv.turns),
    )
    plan = chunk_conversation(conv, config["facade"], config["tool_id"], config["segment_chars"], config["pack_chars"])
    emit(
        "chunked",
        package_id=package_id,
        chunker=plan.chunker,
        chunker_version=plan.chunker_version,
        generation_id=plan.generation_id,
        chunks=len(plan.chunks),
        omitted_turns=len(plan.omitted_turns),
        sizes=[c.char_count for c in plan.chunks],
    )
    if not plan.chunks:
        emit("nothing_to_extract", package_id=package_id, note="no turns after omitting thinking; NOT stamped")
        return {"package_id": package_id, "status": "empty"}
    if dry_run:
        for chunk in plan.chunks:
            body = build_document_request(conv, plan, chunk)
            preview = dict(body, text=body["text"][:preview_chars] + ("…" if len(body["text"]) > preview_chars else ""))
            emit(
                "would_post",
                package_id=package_id,
                chunk_id=chunk.chunk_id,
                chars=chunk.char_count,
                turn_ids=chunk.turn_ids,
                request=preview,
            )
        return {"package_id": package_id, "status": "dry_run", "chunks": len(plan.chunks)}
    if config["brain"] is None or config["surreal"] is None:
        raise RuntimeError("a real run needs the brain and surreal sections in the config")
    document_ids: list[str] = []
    for chunk in plan.chunks:
        t0 = time.monotonic()
        result = brain_extract(config["brain"], conv, plan, chunk)
        document_ids.append(result.document_id)
        emit(
            "extracted",
            package_id=package_id,
            chunk_id=chunk.chunk_id,
            document_id=result.document_id,
            deduplicated=result.deduplicated,
            facts=len(result.fact_ids),
            entities=len(result.entity_ids),
            edges=len(result.edge_ids),
            counts=result.counts,
            seconds=round(time.monotonic() - t0, 1),
        )
    stamp = stamp_processed(config["surreal"], package_id, document_ids)
    emit("stamped", **to_dict(stamp))
    studio = config["studio"]
    check = package_ref(
        request_json(
            "GET",
            join_url(studio.base_url, studio.package_route.format(package_id=package_id), {"member_limit": 0}),
            timeout_s=studio.timeout_s,
        )
    )
    emit("stamp_read_back", package_id=package_id, brain_processed_at=check.brain_processed_at)
    if not check.brain_processed_at:
        raise RuntimeError(f"package {package_id}: Container Studio does not show the stamp")
    return {
        "package_id": package_id,
        "status": "done",
        "documents": document_ids,
        "seconds": round(time.monotonic() - started, 1),
    }


def main(argv: list[str] | None = None) -> int:
    """Command line: run a container's unprocessed packages (optionally only the given ones), or ``--report``."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", required=True, help="driver config JSON (endpoints, secret-file paths)")
    parser.add_argument("--container", help="container id to look in for packages")
    parser.add_argument("--package", action="append", default=[], help="owner-selected package id (repeatable)")
    parser.add_argument("--limit", type=int, default=0, help="at most this many packages (0 = all)")
    parser.add_argument("--dry-run", action="store_true", help="read and chunk only; no Brain write, no stamp")
    parser.add_argument("--preview-chars", type=int, default=600, help="dry run: chunk text shown per request")
    parser.add_argument("--report", metavar="PACKAGE_ID", help="print the provenance read-back of one package")
    parser.add_argument("--json", action="store_true", help="--report: print JSON instead of lines")
    args = parser.parse_args(argv)
    config = load_config(args.config)
    if args.report:
        if config["brain"] is None:
            parser.error("--report needs the brain section in the config")
        report = package_report(config["studio"], config["brain"], args.report)
        print(json.dumps(report, indent=2, default=str) if args.json else format_report(report))
        return 0
    if not args.container:
        parser.error("--container is required (or use --report)")
    selection = select_unprocessed(config["studio"], args.container, args.package or None, args.limit)
    emit(
        "selected",
        container_id=args.container,
        packages=[p.package_id for p in selection.packages],
        skipped=selection.skipped,
        dry_run=args.dry_run,
    )
    results = []
    for ref in selection.packages:
        try:
            results.append(run_package(config, ref.package_id, args.dry_run, args.preview_chars))
        except Exception as exc:  # stop at the first failure; nothing unfinished is stamped
            emit("failed", package_id=ref.package_id, error=f"{exc.__class__.__name__}: {exc}")
            emit("done", results=results, stopped_at=ref.package_id)
            return 1
    emit("done", results=results)
    return 0


if __name__ == "__main__":
    sys.exit(main())
