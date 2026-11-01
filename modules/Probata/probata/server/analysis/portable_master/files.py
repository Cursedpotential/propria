"""Publish and load synthetic portable closures through an isolated file adapter.

Inputs: complete draft and explicitly configured isolated storage root. Outputs:
generation references or reader data. Effects: derivative file writes/reads only.
Use for controlled integration proof; production G19/B2 transport remains U01-owned.
"""

from __future__ import annotations

import copy
import os
import re
from pathlib import Path, PurePosixPath
from uuid import uuid4

from .compose import MasterDraft, encoded
from .reopen import MAX_CLOSURE_BYTES, MAX_FILE_BYTES, MAX_FILES, MasterInvalid, _Closure, _json, digest
from .validation import cross_checks, structural


def _retain(path: Path, raw: bytes) -> None:
    """Retain immutable bytes with exclusive atomic publication and no deletion.

    Inputs: configured derivative path/bytes. Outputs: none. Effects: directories,
    synced pending file and hardlink; retries verify existing bytes. Pending links
    remain owner-cleanable. Select instead of overwriting a generation in place.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.is_symlink() or path.read_bytes() != raw:
            raise MasterInvalid("immutable retained output differs")
        return
    pending = path.with_name(path.name + "." + uuid4().hex + ".pending")
    with pending.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.link(pending, path)
    except FileExistsError:
        if path.read_bytes() != raw:
            raise MasterInvalid("concurrent retained output differs") from None


def publish(draft: MasterDraft, storage_root: Path) -> dict:
    """Publish one immutable generation, reusing shared record and asset objects.

    Inputs: portable draft and isolated test-store root. Outputs: generation path,
    digest and object reuse counts. Effects: derivative writes, never source moves.
    No original-source digest/admission required. Choose for synthetic file-backed
    proof while the production G19 writer adapter remains explicitly unintegrated.
    """
    manifest = copy.deepcopy(draft.manifest)
    if not re.fullmatch(r"master:[a-f0-9]{32}", manifest["master_id"]):
        raise MasterInvalid("invalid derived master identity")
    root = Path(storage_root).resolve()
    package = root / "masters" / manifest["master_id"].split(":", 1)[1] / str(manifest["generation"])
    objects = {}
    manifest["record_sets"] = []
    for kind, rows in draft.records.items():
        for row in rows:
            raw = encoded(row) + b"\n"
            fingerprint = digest(raw)
            path = "records/" + fingerprint["value"] + ".jsonl"
            objects[path] = raw
            manifest["record_sets"].append(
                {"kind": kind, "path": path, "digest": fingerprint, "record_count": 1, "format": "jsonl"}
            )
    for asset in manifest["assets"]:
        if asset["status"] == "stored":
            raw = draft.assets[asset["id"]]
            if digest(raw) != asset["digest"]:
                raise MasterInvalid("draft attachment bytes differ from descriptor")
            objects[asset["path"]] = raw
    manifest["extensions"]["propria.locators"] = draft.mappings
    issues = structural(manifest) + cross_checks(manifest, {**draft.records, "relations": [], "annotations": []})
    if issues:
        raise MasterInvalid("invalid composed portable generation: " + "; ".join(issues[:3]))
    manifest_raw = encoded(manifest)
    for name in objects:
        relative = PurePosixPath(name)
        if (
            relative.is_absolute()
            or name != relative.as_posix()
            or ".." in relative.parts
            or re.search(r"[\\:\x00-\x1f]", name)
            or any(p.endswith((".", " ")) for p in relative.parts)
        ):
            raise MasterInvalid("unsafe generated member path")
    if (
        len(objects) + 1 > MAX_FILES
        or any(len(raw) > MAX_FILE_BYTES for raw in [manifest_raw, *objects.values()])
        or sum(map(len, objects.values())) + len(manifest_raw) > MAX_CLOSURE_BYTES
    ):
        raise MasterInvalid("generation exceeds bounded local publication budget")
    created = reused = 0
    for name, raw in objects.items():
        blob = root / "objects" / digest(raw)["value"]
        if blob.exists():
            reused += 1
        else:
            created += 1
        _retain(blob, raw)
        member = package / name
        member.parent.mkdir(parents=True, exist_ok=True)
        if not member.exists():
            try:
                os.link(blob, member)
            except FileExistsError:
                pass
        if member.is_symlink() or member.read_bytes() != raw:
            raise MasterInvalid("published closure member differs")
    # The manifest is the commit marker. Partial writes before it are never a generation.
    _retain(package / "manifest.json", manifest_raw)
    return {
        "master_id": manifest["master_id"],
        "generation": manifest["generation"],
        "package_path": str(package),
        "manifest_digest": digest(manifest_raw),
        "objects_created": created,
        "objects_reused": reused,
        "production_storage": False,
    }


def load_context(package: Path) -> dict:
    """Load available raw context without a source-hash or completeness gate.

    Inputs: trusted materialized package directory. Outputs: U04-compatible data
    and exact read issues. Effects: bounded local reads. Pick for normal review;
    strict pinned reopen remains a separate integrity/completeness operation.
    """
    closure = _Closure(Path(package))
    manifest = _json(closure.read("manifest.json"))
    issues = structural(manifest)
    if issues:
        raise MasterInvalid("unsupported portable manifest: " + "; ".join(issues[:3]))
    result = {"manifest": manifest, "units": [], "inventory": [], "coverage": [], "readIssues": []}
    for descriptor in manifest["record_sets"]:
        try:
            raw = closure.read(descriptor["path"], descriptor.get("digest"))
            rows = [_json(line) for line in raw.splitlines() if line.strip()]
            definition = {
                "units": "unit",
                "inventory": "inventory_item",
                "coverage": "coverage",
                "annotations": "annotation",
                "relations": "relation",
            }[descriptor["kind"]]
            if len(rows) != descriptor["record_count"] or any(structural(row, definition) for row in rows):
                raise MasterInvalid("invalid record shard")
            result.setdefault(descriptor["kind"], []).extend(rows)
        except (OSError, ValueError) as exc:
            result["readIssues"].append(descriptor["path"] + ": " + str(exc))
    for asset in manifest["assets"]:
        if asset["status"] == "unresolved":
            result["readIssues"].append("Attachment unavailable: " + asset["id"])
        else:
            try:
                closure.read(asset["path"], asset["digest"])
            except (OSError, ValueError, KeyError) as exc:
                result["readIssues"].append("Attachment read issue: " + asset["id"] + ": " + str(exc))
    result["readIssues"].extend(manifest.get("extensions", {}).get("propria.composition", {}).get("issues", []))
    return result


def restore_draft(package: Path) -> MasterDraft:
    """Restore saved composition state for an incremental reimport on a new worker.

    Inputs: complete local generation closure. Outputs: draft for pure compose.
    Effects: bounded reads. Pick for resumed composition; unavailable shards fail
    mutation preparation while normal load_context still returns available context.
    """
    context = load_context(package)
    manifest = context["manifest"]
    closure = _Closure(Path(package))
    records = {k: context[k] for k in ("units", "inventory", "coverage")}
    expected = {k: sum(d["record_count"] for d in manifest["record_sets"] if d["kind"] == k) for k in records}
    if any(len(records[k]) != expected[k] for k in records):
        raise MasterInvalid("partial context is readable but cannot replace composition state")
    assets = {a["id"]: closure.read(a["path"], a["digest"]) for a in manifest["assets"] if a["status"] == "stored"}
    mappings = manifest["extensions"].pop("propria.locators", [])
    manifest["record_sets"] = []
    return MasterDraft(manifest, records, assets, mappings, [], False)
