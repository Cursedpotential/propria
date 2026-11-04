"""Actual pinned CocoIndex target writes with synthetic vectors; no model/network calls."""

import asyncio
import os
import sys
import json
from pathlib import Path

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(Path(__file__).parents[1] / "scripts/docstore"))
from scope import ROOTS  # noqa: E402 - imported after the probe's sys.path and env setup

projects = []
for name, (path, prefix) in ROOTS.items():
    directory = root / path
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "test.md").write_text(
        "# " + name + "\n\nThis is a synthetic retained document for " + name + ".\n" * 20
    )
    projects.append(
        {
            "project_id": name,
            "source_root": path,
            "canonical_prefix": prefix,
            "domains": ["docs"],
            "registration_status": "active",
            "ingestion_status": "current-full-source" if name == "probata" else "pending-multi-root-cdc",
            "included_patterns": ["**/*.md"],
            # A root that contains the other roots excludes them, as the real registry does, so no
            # file is declared twice (CocoIndex >= 1.0.25 raises the duplicate content_hash that
            # 1.0.21 swallowed). Byline: Claude Code · Opus 5.5 · 2026-11-04.
            "excluded_patterns": ["private/**", "**/to_be_deleted/**"] + [
                other[0][len(path) + 1:] + "/**" for other_name, other in ROOTS.items()
                if other_name != name and other[0].startswith(path + "/")
            ],
        }
    )
registry = root / "registry.json"
registry.write_text(
    json.dumps({"schema": "propria-docstore-source-registry-v1", "monorepo_root": str(root), "projects": projects})
)
os.environ.update(
    DOCSTORE_PROJECT_REGISTRY=str(registry),
    DOCSTORE_MULTI_ROOT_ENABLED="1",
    DOCSTORE_COCOINDEX_DB=str(root / "state/coco.db"),
    DOCSTORE_MAX_RSS_MB="0",
    SURREAL_DOCS_URL="http://127.0.0.1:1",
    SURREAL_DOCS_USER="synthetic",
    SURREAL_DOCS_PASS="synthetic",
    NVIDIA_API_KEY="synthetic",
)
import flow_docs as flow  # noqa: E402 - imported after the probe's sys.path and env setup
from surrealdb import AsyncSurreal  # noqa: E402 - imported after the probe's sys.path and env setup
import numpy as np  # noqa: E402 - imported after the probe's sys.path and env setup
from retention import RetainingConnection  # noqa: E402 - imported after the probe's sys.path and env setup
from upgrade import SCHEMA, rows  # noqa: E402 - imported after the probe's sys.path and env setup


async def main():
    db = AsyncSurreal("mem://")
    await db.connect()
    await db.use("test", "docs")
    for name in (
        "000_analyzers.surql",
        "010_documents.surql",
        "020_chunks.surql",
        "030_records.surql",
        "040_graph.surql",
        "050_events.surql",
    ):
        await db.query((SCHEMA / name).read_text())

    # The app's own factory (a ConnectionFactory subclass, as cocoindex 1.1.0 requires), so the
    # probe exercises the same acquire() -> RetainingConnection path as the server; only the
    # socket is swapped for the in-memory store. Byline: Claude Code · Opus 5.5 · 2026-11-04.
    class Factory(flow.DocstoreConnectionFactory):
        async def _connect(self):
            return db

    assert isinstance(await Factory("ws://probe", namespace="test", database="docs").acquire(),
                      RetainingConnection)

    class Embedding:
        def __coco_memo_key__(self):
            return "synthetic-vector-v1"

        async def __coco_vector_schema__(self):
            from cocoindex.resources.schema import VectorSchema

            return VectorSchema(dtype=np.dtype("float32"), size=2048)

        async def embed(self, text):
            return np.ones(2048, dtype=np.float32)

    provider = flow.DOCSTORE_ENV.context_provider
    provider.provide(flow.SURREAL_DB, Factory("ws://probe", namespace="test", database="docs"))
    provider.provide(flow.EMBEDDER, Embedding())
    await flow._run_checked()
    documents = rows(await db.query("SELECT id,status,body FROM document;"))
    assert len(documents) == len(ROOTS), len(documents)
    original = root / ROOTS["probata"][0] / "test.md"
    quarantine = root / "to_be_deleted"
    quarantine.mkdir(exist_ok=True)
    before = rows(await db.query("SELECT status, source_path FROM document:docs_test_md;"))[0]
    chunks_before = rows(await db.query("SELECT count() AS n FROM chunk WHERE source_path = $p GROUP ALL;",
                                        {"p": before["source_path"]}))[0]["n"]
    edges_before = rows(await db.query("SELECT count() AS n FROM chunk_of WHERE out = document:docs_test_md GROUP ALL;"))[0]["n"]
    original.replace(quarantine / "test.md")

    # Unnamed removal: the run must FAIL (RetractionHeld) and nothing about the document may change.
    # Byline: Claude Code · Opus 5.5 · 2026-11-04 (policy: dot's retention_policy.py).
    try:
        await flow._run_checked()
    except RuntimeError:
        pass
    else:
        raise AssertionError("an unnamed missing source was not held")
    held = rows(await db.query("SELECT status, body FROM document:docs_test_md;"))[0]
    chunks_held = rows(await db.query("SELECT count() AS n FROM chunk WHERE source_path = $p GROUP ALL;",
                                      {"p": before["source_path"]}))[0]["n"]
    edges_held = rows(await db.query("SELECT count() AS n FROM chunk_of WHERE out = document:docs_test_md GROUP ALL;"))[0]["n"]
    assert held["status"] == before["status"] != "retracted" and held["body"], held
    assert (chunks_held, edges_held) == (chunks_before, edges_before) and chunks_before > 0, (chunks_held, edges_held)

    # Named removal: retracted, body kept.
    os.environ["DOCSTORE_RETRACT_PATHS"] = before["source_path"]
    try:
        await flow._run_checked()
    finally:
        os.environ.pop("DOCSTORE_RETRACT_PATHS", None)
    retained = rows(await db.query("SELECT * FROM document:docs_test_md;"))
    assert retained[0]["status"] == "retracted" and retained[0]["body"]
    print(
        f"COCOINDEX_RETENTION_VERIFIED: {len(ROOTS)} documents, real connector; unnamed removal held "
        f"({chunks_held} chunks, {edges_held} chunk_of kept, run failed); named removal retracted with body; "
        "zero model calls"
    )
    await db.close()


asyncio.run(main())
