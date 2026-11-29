"""Publish a pinned Git docs archive through the existing governed Docstore API.

The scheduler supplies a git-archive stream and its exact commit. Only registered
Markdown is admitted. Existing mirror-only files are retained by hash; this job
never retracts a source, changes its approval status, or rebuilds tracking state.
Run inside the existing Docstore container; its API credential stays there.
"""
from __future__ import annotations

import argparse
from dataclasses import replace
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys
import tarfile
import time
import urllib.error
import urllib.request
import uuid

from cdc_verify import _fold_non_bmp, _matches, decode_markdown
from scope import REPOSITORY_ROOTS, ROOTS, validate_registry
from source_registry import load_sources
from source_sync import state as mirror_state
from source_sync import MAX_SOURCE_BYTES, MAX_UPLOAD_BYTES, MAX_SOURCE_FILES
from upgrade import digest


MAX_ARCHIVE_BYTES = 512 * 1024 * 1024
BUSY = {"queued", "running", "execution_started"}
TERMINAL = {"execution_finished", "execution_failed", "failed", "cancelled", "degraded", "interrupted"}


def request(path: str, body: dict | None = None, *, timeout: int = 90) -> dict:
    """Use the normal authenticated API without exporting its credential."""
    token = os.environ.get("DOCSTORE_API_TOKEN")
    if not token:
        raise RuntimeError("DOCSTORE_API_TOKEN is required")
    base = os.environ.get("DOCSTORE_PUBLISH_API_URL", "http://127.0.0.1:8000")
    req = urllib.request.Request(
        base.rstrip("/") + path,
        data=None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
        method="GET" if body is None else "POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        # API error bodies may contain source text. Keep operational logs bounded.
        raise RuntimeError(f"Docstore {path} returned HTTP {exc.code}") from None


def publication_exclusions(payload: dict) -> tuple[str, ...]:
    """Global blocks govern committed publication, not authorized private history."""
    if payload.get("blocked_patterns_scope", "repository-publication") != "repository-publication":
        raise ValueError("Unknown source publication restriction scope")
    patterns = payload.get("blocked_patterns", [])
    if (not isinstance(patterns, list) or len(patterns) > 64
            or any(not isinstance(pattern, str) or not pattern.strip() for pattern in patterns)):
        raise ValueError("Publication restrictions must be a bounded string list")
    return tuple(pattern.strip() for pattern in patterns)


def effective_rules(payload: dict) -> dict:
    """Compare source policy, independent of repository/mirror path layout."""
    from scope import HISTORICAL_EXCLUSIONS

    validate_registry(payload)
    return {
        row["project_id"]: {
            "canonical_prefix": row["canonical_prefix"],
            "included": sorted(row["included_patterns"]),
            "excluded": sorted(set(row["excluded_patterns"]) | set(HISTORICAL_EXCLUSIONS)),
            "publication_excluded": sorted(set(publication_exclusions(payload)) | set(HISTORICAL_EXCLUSIONS)),
            "domains": sorted(row["domains"]),
            "ingestion_status": row["ingestion_status"],
        }
        for row in payload["projects"] if row.get("registration_status") == "active"
    }


def read_archive(stream, commit: str, registry_path: Path) -> tuple[dict, dict]:
    """Select exact committed Markdown without extracting links or other assets."""
    live_registry = json.loads(registry_path.read_bytes())
    sources, _ = load_sources(registry_path, Path("/app/docs"), multi_root_enabled=True)
    blocked = publication_exclusions(live_registry)
    by_project = {source.project_id: replace(source, excluded_patterns=tuple(dict.fromkeys(
        (*source.excluded_patterns, *blocked)))) for source in sources}
    roots = sorted(REPOSITORY_ROOTS.items(), key=lambda item: len(item[1]), reverse=True)
    found_roots: set[str] = set()
    committed: dict[str, dict] = {}
    original_hashes: dict[str, str] = {}
    skipped_empty: list[str] = []
    registry = None
    total = 0
    with tarfile.open(fileobj=stream, mode="r|") as archive:
        for member in archive:
            total += max(member.size, 0)
            if total > MAX_ARCHIVE_BYTES:
                raise ValueError("Git archive exceeds the bounded docs transfer")
            name = member.name.rstrip("/")
            path = PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts or "\\" in name:
                raise ValueError("Git archive contains an unsafe path")
            if name == "docs/docstore-source-registry.json":
                if not member.isfile() or member.size > 256 * 1024:
                    raise ValueError("Invalid committed source registry")
                registry = json.load(archive.extractfile(member))
                continue
            selected = next(((project, root) for project, root in roots
                             if name == root or name.startswith(root + "/")), None)
            if selected is None:
                continue
            project, root = selected
            found_roots.add(project)
            if member.isdir() or not name.endswith(".md"):
                continue
            relative = name[len(root) + 1:]
            if not _matches(relative, by_project[project]):
                continue
            if not member.isfile() or member.size > MAX_UPLOAD_BYTES:
                raise ValueError("Registered Markdown must be a bounded regular file: " + name)
            raw = archive.extractfile(member).read()
            body = decode_markdown(raw)
            if not _fold_non_bmp(body).strip():
                skipped_empty.append(name)
                continue
            content = body.encode("utf-8")
            if len(content) > MAX_UPLOAD_BYTES:
                raise ValueError("Decoded Markdown exceeds the bounded source input: " + name)
            identity = project + "/" + relative
            if identity in committed:
                raise ValueError("Duplicate archive source: " + identity)
            committed[identity] = {"project": project, "path": relative,
                                   "sha256": hashlib.sha256(content).hexdigest(), "content": body}
            original_hashes[name] = hashlib.sha256(raw).hexdigest()
        if archive.pax_headers.get("comment", "").strip() != commit:
            raise ValueError("Archive commit does not match the requested Git commit")
    if found_roots != set(ROOTS) or registry is None or not committed:
        raise ValueError("Archive must contain all seven roots and the committed registry")
    if registry.get("layout") != "repository":
        raise ValueError("Archive must use the repository source registry")
    if effective_rules(registry) != effective_rules(live_registry):
        raise ValueError("Committed and staged source rules differ; reconcile the registry before publishing")
    return committed, {"git_file_hashes": original_hashes, "skipped_empty": skipped_empty,
                       "git_selected_count": len(committed), "archive_commit": commit}


def complete_payload(committed: dict, existing: dict) -> tuple[dict, list[str]]:
    """Retain every existing mirror source outside the committed update set."""
    files = []
    retained_only = []
    upload_bytes = 0
    for identity in sorted(set(existing) | set(committed)):
        item = committed.get(identity)
        if item is None or existing.get(identity) == item["sha256"]:
            project, path = identity.split("/", 1)
            files.append({"project": project, "path": path, "sha256": existing[identity],
                          "retain_existing": True})
            if item is None:
                retained_only.append(identity)
        else:
            if len(item["content"].encode("utf-8")) > MAX_SOURCE_BYTES:
                raise ValueError("Changed source exceeds the API's per-file limit: " + identity)
            upload_bytes += len(item["content"].encode("utf-8"))
            files.append(item)
    if upload_bytes > MAX_UPLOAD_BYTES or len(files) > MAX_SOURCE_FILES:
        raise ValueError("Complete source publication exceeds the existing upload bounds")
    return {"roots": sorted(ROOTS), "files": files, "receipt_mode": "compact"}, retained_only


def attribution_ok(value: dict) -> bool:
    check = value.get("cdc_attribution") or {}
    return value.get("cdc_verified") is True and check.get("status") == "verified" and all(
        check.get(key) == 0 for key in ("missing_count", "unexpected_count", "hash_mismatch_count"))


def save_receipt(directory: Path, value: dict) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / (value["publication_id"] + ".json")
    data = json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")
    for path in (target, directory / "latest.json"):
        temporary = path.with_suffix(".pending")
        temporary.write_bytes(data)
        temporary.replace(path)


def index_input_fingerprint() -> str:
    """Bind skip decisions to deployed transforms, metadata and public settings."""
    here = Path(__file__).resolve().parent
    paths = {path for path in here.rglob("*") if path.is_file() and path.suffix in {".py", ".csv", ".surql"}}
    paths.update({Path(os.environ["DOCSTORE_PROJECT_REGISTRY"]),
                  Path(os.environ.get("DOCSTORE_MAPPING_CSV", str(here / "mapping/docs-ingest-mapping.csv"))),
                  Path(os.environ.get("EMBEDDING_REGISTRY_FILE", str(here.parents[1] / "registry/embedding.yaml"))),
                  here.parents[1] / "server/core/embedding_model.py"})
    files = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
             for path in sorted(paths)}
    versions = {}
    for name in ("cocoindex", "surrealdb"):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    # Fingerprint the public Docstore/CocoIndex configuration namespace rather
    # than duplicating an incomplete list of chunking/provider options. Values
    # are hashed only; credentials are explicitly excluded and never recorded.
    secret_markers = ("TOKEN", "SECRET", "PASSWORD", "PASS", "AUTH", "API_KEY", "PRIVATE_KEY")
    settings = {name: value for name, value in os.environ.items()
                if name.startswith(("DOCSTORE_", "COCOINDEX_"))
                and not any(marker in name for marker in secret_markers)}
    return digest({"files": files, "versions": versions, "settings": settings})


def worker_complete(value: dict) -> bool:
    """Document attribution alone cannot certify later graph/enrichment work."""
    if value.get("sync") != "execution_finished" or not attribution_ok(value):
        return False
    pending = Path(os.environ.get("DOCSTORE_SYNC_LOCK", "/data/state/sync.lock")).parent / "pending-enrichment.json"
    try:
        if pending.is_file() and json.loads(pending.read_bytes()):
            return False
    except (OSError, ValueError):
        return False
    enrichment = value.get("enrichment") or {}
    return not any(enrichment.get(key) for key in ("failed_count", "failed_documents", "pending_documents"))


def can_skip(commit: str, directory: Path) -> bool:
    """A failed publication or changed mirror never inherits an old success."""
    try:
        previous = json.loads((directory / "latest.json").read_bytes())
    except (OSError, ValueError):
        return False
    if (previous.get("state") != "verified" or previous.get("source_commit") != commit
            or previous.get("index_input_fingerprint") != index_input_fingerprint()
            or not worker_complete(request("/runs/current"))):
        return False
    _, existing = mirror_state()
    if previous.get("mirror_digest") != digest(existing) or not attribution_ok(request("/attribution")):
        return False
    _, after = mirror_state()
    return (after == existing and previous.get("index_input_fingerprint") == index_input_fingerprint()
            and worker_complete(request("/runs/current")))


def publish(commit: str, stream, directory: Path, *, dry_run: bool, timeout: int) -> dict:
    if request("/runs/current").get("sync") in BUSY:
        raise RuntimeError("Existing Docstore run is active; retry without interrupting it")
    registry_path = Path(os.environ["DOCSTORE_PROJECT_REGISTRY"])
    inputs = index_input_fingerprint()
    try:
        previous = json.loads((directory / "latest.json").read_bytes())
    except (OSError, ValueError):
        previous = {}
    committed, source = read_archive(stream, commit, registry_path)
    _, existing = mirror_state()
    payload, retained_only = complete_payload(committed, existing)
    plan = request("/sources/plan", payload)
    if plan.get("retracted_sources"):
        raise RuntimeError("Retaining publication unexpectedly requested source retraction")
    receipt = {"publication_id": uuid.uuid4().hex, "state": "planned", "source_commit": commit,
               "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **source,
               "retained_only": retained_only, "retained_only_count": len(retained_only),
               "plan": plan, "approval_status_changes_requested": [], "retract_paths": [],
               "index_input_fingerprint": inputs}
    if dry_run:
        return receipt
    save_receipt(directory, receipt)
    try:
        applied = request("/sources/apply", {**payload, "plan_id": plan["plan_id"], "retract": []})
        if applied.get("verified") is not True or applied.get("applied") is not True:
            raise RuntimeError("Source apply did not return a verified receipt")
        receipt.update(state="sources_verified", source_apply=applied)
        save_receipt(directory, receipt)
        # No source change plus fresh attribution needs no embedding or graph run.
        # A previous failure still reaches this path and must re-prove the index.
        before = request("/attribution")
        current = request("/runs/current")
        if (not plan.get("changed") and attribution_ok(before) and worker_complete(current)
                and previous.get("state") == "verified" and previous.get("index_input_fingerprint") == inputs):
            receipt.update(index_run="unchanged_verified", attribution=before)
        else:
            started = request("/runs", {"scope": "full", "index_kind": "docs", "paths": [],
                                         "full_reprocess": False, "tracking_rebuild": False,
                                         "retract_paths": []})
            run_id = started.get("run_id")
            if not isinstance(run_id, str) or not re.fullmatch(r"[0-9a-f]{32}", run_id):
                raise RuntimeError("Worker did not return an exact run identity")
            receipt.update(state="indexing", index_run_id=run_id)
            save_receipt(directory, receipt)
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                run = request("/runs/" + run_id)
                if run.get("sync") in TERMINAL:
                    break
                time.sleep(5)
            else:
                raise RuntimeError("Publication wait timed out; existing worker continues without cancellation")
            receipt["index_run"] = run
            if not worker_complete(run):
                raise RuntimeError("Exact worker run did not verify the complete source")
            receipt["attribution"] = request("/attribution")
        if not attribution_ok(receipt["attribution"]):
            raise RuntimeError("Fresh source-to-index attribution did not verify")
        _, actual = mirror_state()
        expected = {item["project"] + "/" + item["path"]: item["sha256"] for item in payload["files"]}
        if actual != expected:
            raise RuntimeError("Source mirror changed during publication")
        if index_input_fingerprint() != inputs:
            raise RuntimeError("Deployed index inputs changed during publication")
        receipt.update(state="verified", mirror_digest=digest(actual), mirror_count=len(actual),
                       finished_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        save_receipt(directory, receipt)
        return receipt
    except Exception as exc:
        receipt.update(state="failed", error_type=type(exc).__name__, error=str(exc))
        save_receipt(directory, receipt)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--check", action="store_true", help="Exit 10 only for a freshly verified unchanged commit")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--timeout", type=int, default=7200)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.commit):
        parser.error("--commit must be an exact Git commit SHA")
    directory = Path(os.environ.get("DOCSTORE_RUN_STATUS", "/data/state/latest-run.json")).parent / "publications"
    try:
        if request("/runs/current").get("sync") in BUSY:
            print(json.dumps({"state": "busy", "source_commit": args.commit}))
            return 75
        if args.check:
            skipped = can_skip(args.commit, directory)
            print(json.dumps({"state": "unchanged_verified" if skipped else "needed", "source_commit": args.commit}))
            return 10 if skipped else 0
        result = publish(args.commit, sys.stdin.buffer, directory, dry_run=args.dry_run, timeout=args.timeout)
        print(json.dumps({key: result.get(key) for key in ("state", "publication_id", "source_commit",
                                                         "git_selected_count", "retained_only_count", "index_run_id")}))
        return 0
    except Exception as exc:
        print(json.dumps({"state": "failed", "source_commit": args.commit,
                          "error_type": type(exc).__name__, "error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
