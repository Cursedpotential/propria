"""Write a Cell's home metadata, ``.CELL/``, beside its future managed volume in B2.

> _Byline: Claude Code · Opus 5.5 · 2026-11-09_

Owner ruling (2026-11-09 17:54-18:12, superseding the 11:03-11:45 casevault location): each container's home is
``s3://salem-data/vault/propria-containers/<ctr_id>/`` (``listing.HOME_ROOT``); the case vault is the source repository
containers are built from, not their home. Earlier wording, kept for history: ``s3://salem-data/consignatio/casevault/
containers/<ctr_id>/`` with ``.propria/`` inside from creation: ``container.yaml``, ``manifest.json``,
``inventory.parquet`` and ``packages/<package_id>/package.yaml`` + ``manifest.json``. It is written at
creation and again after every committed membership revision, never inside a source extraction tree.

Unity registration is done by ``unity.UnityVolumes`` (called from the create route); ``container.yaml`` records
the volume it returns, or ``unity.state: not_registered`` when the host has no registry. ``verification.json`` and
``transfer-receipt.json`` belong to consolidation (WP 4.4) and are not written here.

The kit stays storage-agnostic: the host passes a ``HomeWriter`` (the Platform API passes its existing B2
client). Without one, the result says ``not_configured``; nothing pretends to have been written.
"""
from __future__ import annotations

import io
import json
from typing import Any, Protocol

import yaml

from .listing import CONTRACT, ContainerListing, home_for, home_of
from .metadata_paths import CELL_METADATA, PACKAGE_METADATA, is_metadata_path, package_metadata_prefix
from .workspace import digest_id, utcnow

SCHEMA = "propria.container-home/v1"
INVENTORY_COLUMNS = ("association_id", "package_id", "role", "required", "relative_path", "record_pointer",
                     "uri", "bucket", "key", "version_id", "size", "sha1", "md5", "sha256", "version_state",
                     "source_occurrence_id")


class HomeWriter(Protocol):
    """Put and delete one object in the home bucket. Raises on any failure; returns the stored version."""

    def put(self, bucket: str, key: str, body: bytes, content_type: str) -> str | None: ...

    def delete(self, bucket: str, key: str) -> None: ...


def _yaml(value: Any) -> bytes:
    return yaml.safe_dump(value, allow_unicode=True, sort_keys=False).encode("utf-8")


def _json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=False).encode("utf-8")


def inventory_parquet(files: list[dict]) -> bytes:
    """One Parquet row per included member file. Needs pyarrow; without it this raises (no JSONL stand-in)."""
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise RuntimeError("inventory.parquet needs pyarrow in this image (container-studio-buildkit[analytics])") from exc
    rows = []
    for item in files:
        b2 = item.get("b2") or {}
        rows.append({"association_id": item["association_id"], "package_id": item["package_id"],
                     "role": item["role"], "required": item["required"], "relative_path": item["relative_path"],
                     "record_pointer": item["record_pointer"], "uri": item["uri"], "bucket": b2.get("bucket"),
                     "key": b2.get("key"), "version_id": b2.get("version_id"), "size": b2.get("size"),
                     "sha1": b2.get("sha1"), "md5": b2.get("md5"), "sha256": b2.get("sha256"),
                     "version_state": item["version_state"], "source_occurrence_id": item["source_occurrence_id"]})
    schema = pa.schema([(name, pa.int64() if name == "size" else pa.bool_() if name == "required" else pa.string())
                        for name in INVENTORY_COLUMNS])
    table = pa.Table.from_pylist(rows, schema=schema)
    sink = io.BytesIO()
    pq.write_table(table, sink, compression="zstd")
    return sink.getvalue()


def _package_folder(package: dict) -> str | None:
    """A listed package's folder in the home (``placement.package_folder_of``), or None when its label is refused."""
    from .membership import MembershipError
    from .placement import package_folder_of

    try:
        folder = package_folder_of({"folder": package.get("folder"), "group_key": package.get("label"),
                                    "kind": package.get("kind"), "identity": package.get("identity") or {}})
        return None if is_metadata_path(folder) else folder
    except MembershipError:
        return None


def package_metadata(container_id: str, revision: dict, package: dict,
                     files: list[dict]) -> dict[str, tuple[bytes, str]]:
    """Serialize one explicit revision's Package metadata for any configured storage writer."""
    pid = package["package_id"]
    prefix = package_metadata_prefix(pid, _package_folder(package))
    definition = {"schema": SCHEMA, "container_id": container_id, **revision, **package}
    return {
        prefix + "package.yaml": (_yaml(definition), "application/yaml"),
        prefix + "manifest.json": (_json(definition | {"files": files}), "application/json"),
    }



def build_home(head: dict, files: list[dict], unity: dict | None = None) -> dict[str, tuple[bytes, str]]:
    """Build every Cell and Package metadata object for one committed revision, keyed by path under the container home.

    Inputs: the listing head (``ContainerListing.all_files``), every included file, and the container's Unity
    volume (``UnityVolumes.register`` output; None when no registry is configured). Output: ``{relative
    key: (bytes, content type)}`` with ``.CELL/manifest.json`` last, so a reader that finds the manifest
    finds the rest. No I/O.
    """
    cid = head["container_id"]
    revision = {"membership_revision": head["membership_revision"],
                "membership_revision_id": head["membership_revision_id"],
                "membership_digest": head["membership_digest"]}
    container = {"schema": SCHEMA, "container_id": cid, "label": head["label"], "created_at": head["created_at"],
                 **revision, "home": {k: v for k, v in head["home"].items() if k != "written"},
                 "counts": head["counts"],
                 "packages": [p["package_id"] for p in head["packages"]],
                 "unity": ({"state": "in_external_volume", "volume": unity["full_name"],
                            "volume_id": unity["volume_id"], "volume_type": unity["volume_type"],
                            "storage_location": unity["storage_location"]}
                           if unity else {"state": "not_checked",
                                          "note": "No Unity address is configured in this host."}),
                 "written_at": utcnow()}
    objects: dict[str, tuple[bytes, str]] = {
        f"{CELL_METADATA}/container.yaml": (_yaml(container), "application/yaml"),
        f"{CELL_METADATA}/inventory.parquet": (inventory_parquet(files), "application/vnd.apache.parquet"),
    }
    by_package: dict[str | None, list[dict]] = {}
    for item in files:
        by_package.setdefault(item["package_id"], []).append(item)
    for package in head["packages"]:
        pid = package["package_id"]
        members = by_package.get(pid, [])
        objects.update(package_metadata(cid, revision, package, members))
    manifest = {"schema": SCHEMA, "contract": CONTRACT, **container, "packages": head["packages"], "files": files}
    objects[f"{CELL_METADATA}/manifest.json"] = (_json(manifest), "application/json")
    return objects


def list_home(writer, container_id: str, folder: str | None = None) -> dict:
    """List Cell metadata and legacy ``.propria/`` objects in B2 without changing either.

    Output: ``{state: listed|not_configured|error, prefix, objects, error}``. Never raises; a writer without a
    ``list`` method reports ``not_configured``.
    """
    home = home_of(container_id, folder)
    out = {"state": "not_configured", "prefix": home["metadata_prefix"], "objects": [], "error": None}
    if writer is None or not hasattr(writer, "list"):
        out["error"] = "No B2 reader configured in this host"
        return out
    try:
        current = writer.list(home["bucket"], home["metadata_prefix"])
        legacy = writer.list(home["bucket"], home["propria_prefix"])
        if not any(item["key"] == home["manifest_key"] for item in current) and legacy:
            out["prefix"] = home["propria_prefix"]
            out["objects"] = legacy
        else:
            out["objects"] = current + legacy
        out["state"] = "listed"
    except Exception as exc:  # shown in the read route instead of failing it
        out.update(state="error", error=f"{type(exc).__name__}: {exc}")
    return out


def write_home(workspace, container_id: str, writer: HomeWriter | None, unity: dict | None = None,
               *, package_ids: list[str] | None = None) -> dict:
    """Write new metadata for the Cell's head revision and record the outcome in cs_meta.

    Inputs: connected workspace, container ID, the host's writer (None when no store is configured), and the
    container's Unity volume record (written into ``container.yaml``). When package IDs are supplied, refresh
    the complete Cell index and only those Packages' sidecars.
    Output: ``{state: written|write_failed|not_configured, membership_revision, keys, error}``. Side effects:
    B2 puts under the container home; hides superseded new-format package sidecars; one
    cs_meta record. Never raises for a storage failure: the caller returns the state so it is visible and
    can be retried with POST /api/containers/{id}/home.
    """
    listing = ContainerListing(workspace)
    head, files = listing.all_files(container_id)
    home = home_for(workspace, container_id)
    record_id = digest_id("home-write", container_id)
    result = {"state": "not_configured", "membership_revision": head["membership_revision"],
              "membership_revision_id": head["membership_revision_id"], "bucket": home["bucket"],
              "prefix": home["prefix"], "keys": [], "written_keys": [], "at": utcnow(), "error": None}
    if writer is None:
        result["error"] = "No B2 writer configured in this host; .CELL/ was not written"
    else:
        previous = (workspace._read("cs_meta", record_id) or {}).get("result") or {}
        try:
            objects = build_home(head, files, unity)
            if package_ids is not None:
                prefixes = (f"{CELL_METADATA}/", *(
                    package_metadata_prefix(package["package_id"], _package_folder(package))
                    for package in head["packages"] if package["package_id"] in package_ids
                ))
                objects = {key: value for key, value in objects.items() if key.startswith(prefixes)}
            for relative, (body, content_type) in objects.items():
                writer.put(home["bucket"], home["prefix"] + relative, body, content_type)
                result["keys"].append(home["prefix"] + relative)
                result["written_keys"].append(home["prefix"] + relative)
            # Clean up superseded new-format package sidecars. Legacy keys and receipts remain readable.
            stale = []
            if package_ids is None:
                stale = [key for key in previous.get("keys", []) if key not in result["keys"]
                         and key.startswith(home["prefix"])
                         and key.endswith((f"/{PACKAGE_METADATA}/package.yaml", f"/{PACKAGE_METADATA}/manifest.json"))]
            else:
                result["keys"] = sorted(set(previous.get("keys", [])) | set(result["keys"]))
            for key in stale:
                writer.delete(home["bucket"], key)
            result["removed"] = stale
            result["state"] = "written"
        except Exception as exc:  # reported in the response and in cs_meta; retried by the owner
            result["state"] = "write_failed"
            result["error"] = f"{type(exc).__name__}: {exc}"
            # Keep every key that may now exist, so the next successful write can clear stale package files.
            result["keys"] = sorted(set(previous.get("keys", [])) | set(result["keys"]))
    workspace._write("cs_meta", record_id, {"unit_id": record_id, "kind": "home_write",
                                            "container_id": container_id, "result": result})
    return result
