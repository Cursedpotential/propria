#!/usr/bin/env python3
"""CocoIndex pipeline: .memsearch/memory/*.md → SurrealDB memory/episode tables.

Replaces Milvus indexing. Reads Engram-captured Markdown files, chunks them,
embeds via your VPS LiteLLM deployment, and upserts into SurrealDB.
Includes entity resolution to deduplicate entity names across conversations.

SurrealDB HNSW vector index provides semantic search;
SurrealDB relation tables provide graph capability;
entity resolution collapses duplicate names (e.g. "GPT-4", "GPT4", "OpenAI's GPT-4").

Run:  python cocoindex_surreal_memory.py
Live: python cocoindex_surreal_memory.py --live
"""

from __future__ import annotations

import argparse
import asyncio
import os
import pathlib
import re
import sys
from dataclasses import dataclass
from typing import Annotated, AsyncIterator, Any
from numpy.typing import NDArray

import cocoindex as coco
from cocoindex.connectors import localfs, surrealdb
from cocoindex.ops.text import RecursiveSplitter
import httpx

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "server" / "core"))
from embedding_model import embedding_settings  # noqa: E402

# Your VPS LiteLLM deployment
LITELLM_BASE_URL = os.getenv("LITELLM_BASE_URL", "http://100.91.190.107:4000")
LITELLM_API_KEY = os.getenv("LITELLM_API_KEY", "")
LITELLM_EMBED_MODEL = embedding_settings().litellm_model
LITELLM_RERANK_MODEL = os.getenv("LITELLM_RERANK_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b")
EMBED_DIM = embedding_settings().dimensions

SURREAL_DB: coco.ContextKey[surrealdb.ConnectionFactory] = coco.ContextKey("surreal_db")

_SPLITTER = RecursiveSplitter()

ENTITY_TYPES = ["person", "tech", "org", "decision"]


@dataclass
class EpisodeRow:
    id: str
    scope: str
    agent: str
    session_id: str
    text: str
    reflected: bool
    embedding: Annotated[NDArray, "array<float, 2048>"]


async def litellm_embed(text: str) -> list[float]:
    """Embed text via your VPS LiteLLM deployment."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            f"{LITELLM_BASE_URL}/embeddings",
            headers={
                "Authorization": f"Bearer {LITELLM_API_KEY}",
                "Content-Type": "application/json",
            },
            json={"model": LITELLM_EMBED_MODEL, "input": text},
        )
        resp.raise_for_status()
        data = resp.json()
        return data["data"][0]["embedding"]


async def litellm_resolve_pair(entity_a: str, entity_b: str) -> bool:
    """LLM-based pair resolver for entity resolution via LiteLLM.
    Returns True if entity_a and entity_b refer to the same real-world entity."""
    prompt = f"""Do these two names refer to the same real-world entity? Answer only "yes" or "no".

Name A: {entity_a}
Name B: {entity_b}"""

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{LITELLM_BASE_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {LITELLM_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": LITELLM_RERANK_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.0,
                "max_tokens": 10,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"].strip().lower()
        return content.startswith("yes")


@coco.lifespan
async def coco_lifespan(builder: coco.EnvironmentBuilder) -> AsyncIterator[None]:
    factory = surrealdb.ConnectionFactory(
        url=os.getenv("SURREAL_URL", "ws://100.91.190.107:8471/rpc"),
        namespace=os.getenv("SURREAL_NS", "probata"),
        database=os.getenv("SURREAL_DB", "docs"),
        credentials={
            "username": os.getenv("SURREAL_USER", "root"),
            "password": os.getenv("SURREAL_PASS", "root"),
        },
    )
    builder.provide(SURREAL_DB, factory)
    yield
    await factory.close()


@coco.fn(memo=True)
async def index_memory_file(file, table) -> None:
    """Read one .md memory file, chunk, embed via LiteLLM, write to SurrealDB episode table."""
    text = await file.read_text()
    if not text.strip():
        return

    chunks = _SPLITTER.split(text, chunk_size=1500, overlap_lines=2)

    for chunk in chunks:
        embedding = await litellm_embed(chunk.text)

        table.declare_record(
            row=EpisodeRow(
                id=f"episode:{file.file_path.stem}:{abs(hash(chunk.text))}",
                scope="probata/docstore/librarian",
                agent="memsearch-capture",
                session_id=file.file_path.stem,
                text=chunk.text,
                reflected=False,
                embedding=embedding,
            )
        )


@coco.fn(memo=True)
async def resolve_entities(
    all_raw_entities: dict[str, set[str]],
) -> dict[str, dict[str, str | None]]:
    """Deduplicate entity names across conversations using embedding similarity
    + LLM confirmation via LiteLLM.

    Returns: {entity_type: {raw_name: canonical_name or None}}
    """
    result: dict[str, dict[str, str | None]] = {}
    for entity_type, names in all_raw_entities.items():
        dedup = await cocoindex_entity_resolution(
            entities=names,
            embed_fn=litellm_embed,
            resolve_pair=litellm_resolve_pair,
        )
        result[entity_type] = dedup
    return result


async def cocoindex_entity_resolution(
    entities: set[str],
    embed_fn,
    resolve_pair,
) -> dict[str, str | None]:
    """Collapse duplicate entity names.

    1. Embed each entity name.
    2. Find near-matches by cosine similarity (threshold 0.85).
    3. For close pairs, ask the LLM to confirm they're the same entity.
    4. Return {raw_name: canonical_name or None} where None means this name
       IS canonical (no upstream).
    """
    if not entities:
        return {}

    # Embed all names
    embeddings: dict[str, list[float]] = {}
    for name in entities:
        embeddings[name] = await embed_fn(name)

    # Find candidate close pairs by cosine similarity
    names = list(entities)
    candidate_pairs: set[tuple[str, str]] = set()
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            va, vb = embeddings[a], embeddings[b]
            # Cosine similarity
            dot = sum(x * y for x, y in zip(va, vb))
            na = sum(x * x for x in va) ** 0.5
            nb = sum(y * y for y in vb) ** 0.5
            sim = dot / (na * nb) if na and nb else 0.0
            if sim >= 0.85:
                candidate_pairs.add((a, b))

    # LLM-confirm close pairs
    confirmed: set[tuple[str, str]] = set()
    for a, b in candidate_pairs:
        if await resolve_pair(a, b):
            confirmed.add((a, b))

    # Union-find to build canonical groups
    parent: dict[str, str] = {n: n for n in names}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            # Canonical = shorter name (prefer cleaner entity names)
            parent[rb] = ra if len(ra) <= len(rb) else rb

    for a, b in confirmed:
        union(a, b)

    # Build result: {raw_name: canonical_name or None}
    result: dict[str, str | None] = {}
    for name in names:
        root = find(name)
        result[name] = None if root == name else root

    return result


@coco.fn
async def app_main(sourcedir: pathlib.Path) -> None:
    # Phase 1: Index all .md files into SurrealDB episode table
    table = await surrealdb.mount_table_target(
        SURREAL_DB,
        "episode",
        await surrealdb.TableSchema.from_class(EpisodeRow),
    )
    table.declare_vector_index(
        field="embedding",
        metric="cosine",
        method="hnsw",
        dimension=EMBED_DIM,
        vector_type="f32",
    )

    files = localfs.walk_dir(sourcedir, included_patterns=["**/*.md"])
    await coco.mount_each(index_memory_file, files.items(), table)

    # Phase 2: Collect raw entity names from indexed episodes and resolve duplicates
    # Extract entity-like patterns (capitalized phrases, acronyms) from episode text
    # This is a lightweight heuristic — the LLM resolution step does the real dedup
    all_raw_entities: dict[str, set[str]] = {et: set() for et in ENTITY_TYPES}

    # Re-walk files to collect entities (in a production pipeline this would be
    # a separate processing component reading from the indexed episodes)
    for file_path in sourcedir.rglob("*.md"):
        try:
            text = file_path.read_text(encoding="utf-8")
        except Exception:
            continue
        # Simple heuristic: find capitalized phrases and acronyms
        for match in re.finditer(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b|\b[A-Z]{2,}\b", text):
            name = match.group(0)
            if len(name) < 2:
                continue
            # Classify crudely by context keywords
            lower = name.lower()
            if any(kw in lower for kw in ["model", "llm", "gpt", "claude", "nemotron", "ai"]):
                all_raw_entities["tech"].add(name)
            elif any(kw in lower for kw in ["owner", "matt", "claude", "codex", "agent"]):
                all_raw_entities["person"].add(name)
            elif any(kw in lower for kw in ["probata", "consignatio", "advocatio", "vestigia"]):
                all_raw_entities["org"].add(name)
            else:
                all_raw_entities["decision"].add(name)

    # Resolve duplicates
    dedup = await resolve_entities(all_raw_entities)

    # Phase 3: Write canonical entities and resolved relations to SurrealDB
    # Canonical entities become nodes; relations use resolved names
    entity_table = await surrealdb.mount_table_target(
        SURREAL_DB,
        "canonical_entity",
        await surrealdb.TableSchema.from_class(
            type(
                "CanonicalEntity",
                (),
                {
                    "id": str,
                    "name": str,
                    "entity_type": str,
                    "embedding": Annotated[NDArray, "array<float, 2048>"],
                },
            )
        ),
    )
    entity_table.declare_vector_index(
        field="embedding",
        metric="cosine",
        method="hnsw",
        dimension=EMBED_DIM,
        vector_type="f32",
    )

    mention_rel = await surrealdb.mount_relation_target(
        SURREAL_DB,
        "episode_mentions_entity",
        table,  # from: episode
        entity_table,  # to: canonical_entity (polymorphic)
    )

    for entity_type, name_map in dedup.items():
        for raw_name, canonical in name_map.items():
            if canonical is None:
                # This name IS canonical — write it as a node
                embedding = await litellm_embed(raw_name)
                entity_table.declare_record(
                    row={
                        "id": f"entity:{entity_type}:{raw_name.lower().replace(' ', '_')}",
                        "name": raw_name,
                        "entity_type": entity_type,
                        "embedding": embedding,
                    }
                )

    # Link episodes to canonical entities via mentions
    for file_path in sourcedir.rglob("*.md"):
        try:
            text = file_path.read_text(encoding="utf-8")
        except Exception:
            continue
        episode_id = f"episode:{file_path.stem}:0"  # simplified; use actual from phase 1
        for entity_type, name_map in dedup.items():
            for raw_name, canonical in name_map.items():
                target_name = canonical if canonical else raw_name
                if re.search(r"\b" + re.escape(target_name) + r"\b", text):
                    mention_rel.declare_relation(
                        from_id=episode_id,
                        to_id=f"entity:{entity_type}:{target_name.lower().replace(' ', '_')}",
                    )


app = coco.App(
    "propria-memory-ingest",
    app_main,
    sourcedir=pathlib.Path("./.memsearch/memory"),
)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Watch for changes continuously")
    args = parser.parse_args()

    if args.live:
        app.update_blocking(live=True)
    else:
        app.update_blocking()
