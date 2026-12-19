"""Project containers and their nested packages into SurrealFS: ``/containers/<ctr_id>/<package_id>/``.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11_

CHAT-INFRA plan Step 6b; CONTAINER-MODEL.md §5 option A (owner, 2026-11-11 11:24: "containers will be doc stores in
surreal with nested packages exposed both through the db and surrealfs"). SurrealFS is one ``file`` table with a
``parent`` link and a computed ``path``; it does not project other tables, so the projection writes ``file`` rows:

- ``/containers/<ctr_id>/container.json``: the container document (record ``container:<ctr_id>``), its tags and the
  IDs of its packages;
- ``/containers/<ctr_id>/<package_id>/package.json``: the package document (record ``package:<package_id>``,
  ``container``/``owner`` record IDs), identity, stats, tags, processing state and members (record ranges and URIs).

The ``container`` and ``package`` documents stay the truth; these files are a view of them, rewritten from them, and
a package folder whose package left the container is removed. Writes go through the ``surrealfs`` library
(``SurrealFs`` as ROOT), never hand-built ``file`` rows. Read-only for processing. File bytes stay in B2.
"""
from __future__ import annotations

import json
from typing import Any

ROOT_DIR = "/containers"


def projection_files(container: dict, packages: list[dict]) -> dict[str, str]:
    """The SurrealFS files for one container: path -> JSON text.

    Inputs: ``container_document(...)['container']`` and the ``package_document(...)`` of each nested package.
    Output: ``{"/containers/<ctr>/container.json": ..., "/containers/<ctr>/<pkg>/package.json": ...}``. Pure.
    """
    cid = container["container_id"]
    base = f"{ROOT_DIR}/{cid}"
    files = {f"{base}/container.json": json.dumps(
        {"record": f"container:{cid}", **container, "package_ids": [p["package_id"] for p in packages]},
        indent=2, sort_keys=True, default=str) + "\n"}
    for package in packages:
        pid = package["package_id"]
        body = {"record": f"package:{pid}", "container_record": f"container:{package.get('container_id')}",
                "owner_record": (f"container:{package['owner_container_id']}"
                                 if package.get("owner_container_id") else None), **package}
        files[f"{base}/{pid}/package.json"] = json.dumps(body, indent=2, sort_keys=True, default=str) + "\n"
    return files


async def write_projection(db: Any, container_id: str, files: dict[str, str]) -> dict:
    """Write one container's projection through SurrealFS and drop package folders no longer in it.

    Inputs: a connected ``AsyncSurreal`` (namespace/database selected, SurrealFS schema applied), the container ID
    and ``projection_files`` output. Output: ``{path, written, removed}``. Effects: creates/updates ``file`` rows
    under ``/containers/<ctr_id>/``; removes stale ``<package_id>/`` folders under it (recursive ``rm``).
    """
    from surrealfs import ROOT, SurrealFs

    fs = SurrealFs(db, user=ROOT)
    base = f"{ROOT_DIR}/{container_id}"
    for path, text in sorted(files.items()):
        await fs.write_text(path, text, content_type="application/json", create_parents=True)
    keep = {path[len(base) + 1:].split("/", 1)[0] for path in files if path.count("/") > base.count("/") + 1}
    removed = []
    for entry in await fs.ls(base):
        name = entry.path.rsplit("/", 1)[-1]
        if entry.is_folder and name not in keep:
            await fs.rm(entry.path, recursive=True)
            removed.append(name)
    return {"path": base + "/", "written": len(files), "removed": removed}


async def remove_projection(db: Any, container_id: str) -> int:
    """Remove ``/containers/<ctr_id>/`` from SurrealFS (the container itself is gone). Returns rows removed."""
    from surrealfs import ROOT, SurrealFs

    fs = SurrealFs(db, user=ROOT)
    path = f"{ROOT_DIR}/{container_id}"
    return await fs.rm(path, recursive=True) if await fs.exists(path) else 0


async def ensure_schema(db: Any, embedding_dim: int = 2048) -> None:
    """Apply the SurrealFS ``file`` schema and keep ``idx_hnsw_file_embedding`` aligned with Propria's embedder."""
    from surrealfs import apply_schema

    await apply_schema(db)
    await db.query(
        f"DEFINE INDEX OVERWRITE idx_hnsw_file_embedding ON file FIELDS embedding "
        f"HNSW DIMENSION {int(embedding_dim)} DIST COSINE TYPE F32 EFC 150 M 12 M0 24 LM 0.40242960438184466f;"
    )
