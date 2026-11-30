#!/usr/bin/env python3
"""memory-mcp: SurrealDB Agent Memory MCP server.

Wraps fn::remember / fn::recall / fn::reflect / fn::supersede_memory / fn::forget
for ContextForge federation. Uses your VPS LiteLLM deployment for embeddings
and reranking.

Cloud models and local harnesses connect via ContextForge at
mcp.mitechconsult.com:4444.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
from typing import Any

from mcp.server import Server
from mcp.types import Tool, TextContent
from surrealdb import Surreal
import httpx

SERVER_NAME = "memory-mcp"

SURREAL_URL = os.getenv("SURREAL_URL", "ws://100.91.190.107:8471")
SURREAL_NS = os.getenv("SURREAL_NS", "probata")
SURREAL_DB = os.getenv("SURREAL_DB", "docs")
SURREAL_USER = os.getenv("SURREAL_USER", "root")
SURREAL_PASS = os.getenv("SURREAL_PASS", "root")

# Your VPS LiteLLM deployment
LITELLM_BASE_URL = os.getenv("LITELLM_BASE_URL", "http://100.91.190.107:4000")
LITELLM_API_KEY = os.getenv("LITELLM_API_KEY", "")
# The embedding alias has no default: the deploy sets it to `litellm_model` from registry/embedding.yaml.
LITELLM_EMBED_MODEL = os.environ["LITELLM_EMBED_MODEL"]
LITELLM_RERANK_MODEL = os.getenv("LITELLM_RERANK_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b")

server = Server(SERVER_NAME)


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


async def litellm_rerank(query: str, candidates: list[str], model: str) -> list[float]:
    """Re-rank candidates by relevance to query using an LLM judge via LiteLLM.
    Returns relevance scores (0.0-1.0) per candidate, same order as input."""
    candidate_list = "\n".join(f"{i}. {c}" for i, c in enumerate(candidates))
    prompt = f"""Rate the relevance of each candidate to the query on a scale of 0.0 to 1.0.

Query: {query}

Candidates:
{candidate_list}

Return only a JSON array of scores, one per candidate, in the same order.
Example: [0.9, 0.2, 0.7, 0.1]"""

    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            f"{LITELLM_BASE_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {LITELLM_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.0,
                "max_tokens": 200,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        match = re.search(r"\[[\d.,\s]*\]", content)
        if match:
            scores = json.loads(match.group(0))
            return [float(s) for s in scores]
        # Fallback: return equal scores
        return [0.5] * len(candidates)


async def surreal_query(statement: str, params: dict | None = None) -> Any:
    async with Surreal(SURREAL_URL) as db:
        await db.signin({"user": SURREAL_USER, "pass": SURREAL_PASS})
        await db.use({"namespace": SURREAL_NS, "database": SURREAL_DB})
        result = await db.query(statement, params or {})
        return result


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="memory_remember",
            description="Store a finding/fact in SurrealDB memory (fn::remember). Guarded against duplicates unless force:true or supersede:<id>.",
            inputSchema={
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "The memory content"},
                    "kind": {
                        "type": "string",
                        "default": "observation",
                        "enum": [
                            "correction",
                            "preference",
                            "observation",
                            "handoff",
                            "fact",
                            "constraint",
                            "decision",
                        ],
                    },
                    "scope": {
                        "type": "string",
                        "default": "probata/docstore/librarian",
                        "description": "Hierarchical scope path: probata/<domain>/<agent>",
                    },
                    "agent": {"type": "string", "default": "unknown"},
                    "evidence": {
                        "type": "string",
                        "description": "doc id + source path string (never a live record link)",
                    },
                    "detail": {"type": "string"},
                    "confidence": {
                        "type": "number",
                        "default": 0.6,
                        "minimum": 0.0,
                        "maximum": 1.0,
                    },
                    "supersede": {
                        "type": "string",
                        "description": "memory record id to supersede",
                    },
                    "force": {"type": "boolean", "default": False},
                },
                "required": ["text"],
            },
        ),
        Tool(
            name="memory_recall",
            description="Retrieve prior findings via fn::recall — RRF fusion of BM25 + KNN vector search over active memories in scope.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Natural language search query",
                    },
                    "scope": {
                        "type": "string",
                        "default": "probata/docstore/librarian",
                    },
                    "k": {
                        "type": "integer",
                        "default": 10,
                        "minimum": 1,
                        "maximum": 50,
                    },
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="memory_rerank",
            description="Re-rank recall results using an LLM judge via LiteLLM. Takes a query and a list of candidate texts, returns them re-ranked by relevance.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The original search query",
                    },
                    "candidates": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of candidate memory texts to re-rank",
                    },
                    "top_k": {
                        "type": "integer",
                        "default": 5,
                        "minimum": 1,
                        "maximum": 20,
                    },
                    "model": {
                        "type": "string",
                        "default": LITELLM_RERANK_MODEL,
                        "description": "LiteLLM model for reranking",
                    },
                },
                "required": ["query", "candidates"],
            },
        ),
        Tool(
            name="memory_reflect",
            description="Select unreflected episodes since a timestamp (fn::reflect). Caller condenses episodes into memory rows via memory_remember.",
            inputSchema={
                "type": "object",
                "properties": {
                    "scope": {
                        "type": "string",
                        "default": "probata/docstore/librarian",
                    },
                    "since": {
                        "type": "string",
                        "description": "ISO datetime; defaults to session start",
                    },
                },
                "required": [],
            },
        ),
        Tool(
            name="memory_supersede",
            description="Correct a memory without destroying it: new row, RELATE edge, old row flipped to superseded.",
            inputSchema={
                "type": "object",
                "properties": {
                    "old_id": {
                        "type": "string",
                        "description": "memory record id to supersede",
                    },
                    "text": {"type": "string"},
                    "kind": {
                        "type": "string",
                        "default": "observation",
                    },
                    "scope": {
                        "type": "string",
                        "default": "probata/docstore/librarian",
                    },
                    "agent": {"type": "string", "default": "unknown"},
                    "reason": {
                        "type": "string",
                        "default": "fn::supersede_memory: explicit supersede",
                    },
                },
                "required": ["old_id", "text"],
            },
        ),
        Tool(
            name="memory_forget",
            description="Retract a memory (status = retracted) with reason. Never DELETEs.",
            inputSchema={
                "type": "object",
                "properties": {
                    "id": {
                        "type": "string",
                        "description": "memory record id to retract",
                    },
                    "reason": {"type": "string"},
                },
                "required": ["id", "reason"],
            },
        ),
        Tool(
            name="memory_stats",
            description="Point-in-time memory statistics for a scope (active/superseded/retracted counts, by_kind, pending reflection).",
            inputSchema={
                "type": "object",
                "properties": {
                    "scope": {
                        "type": "string",
                        "default": "probata/docstore/librarian",
                    },
                },
                "required": [],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    try:
        if name == "memory_remember":
            # Embed the text via LiteLLM
            embedding = await litellm_embed(arguments["text"])
            payload = {
                "claim": arguments["text"],
                "kind": arguments.get("kind", "observation"),
                "scope": arguments.get("scope", "probata/docstore/librarian"),
                "agent": arguments.get("agent", "unknown"),
                "evidence": arguments.get("evidence"),
                "detail": arguments.get("detail"),
                "confidence": arguments.get("confidence", 0.6),
                "embedding": embedding,
                "force": arguments.get("force", False),
            }
            if arguments.get("supersede"):
                payload["supersede"] = arguments["supersede"]
            result = await surreal_query("RETURN fn::remember($p);", {"p": payload})
            return [TextContent(type="text", text=json.dumps(result, default=str))]

        if name == "memory_recall":
            # Embed the query via LiteLLM for vector recall
            query_embedding = await litellm_embed(arguments["query"])
            result = await surreal_query(
                "RETURN fn::recall($q, $v, $s, $k);",
                {
                    "q": arguments["query"],
                    "v": query_embedding,
                    "s": arguments.get("scope", "probata/docstore/librarian"),
                    "k": arguments.get("k", 10),
                },
            )
            return [TextContent(type="text", text=json.dumps(result, default=str))]

        if name == "memory_rerank":
            scores = await litellm_rerank(
                arguments["query"],
                arguments["candidates"],
                arguments.get("model", LITELLM_RERANK_MODEL),
            )
            # Pair candidates with scores and sort descending
            ranked = sorted(zip(arguments["candidates"], scores), key=lambda x: x[1], reverse=True)
            top_k = arguments.get("top_k", 5)
            result = [
                {
                    "text": text,
                    "score": score,
                    "rank": i + 1,
                }
                for i, (text, score) in enumerate(ranked[:top_k])
            ]
            return [TextContent(type="text", text=json.dumps(result, default=str))]

        if name == "memory_reflect":
            result = await surreal_query(
                "RETURN fn::reflect($s, $t);",
                {
                    "s": arguments.get("scope", "probata/docstore/librarian"),
                    "t": arguments.get("since", "2020-01-01T00:00:00Z"),
                },
            )
            return [TextContent(type="text", text=json.dumps(result, default=str))]

        if name == "memory_supersede":
            # Embed the new text via LiteLLM
            embedding = await litellm_embed(arguments["text"])
            result = await surreal_query(
                "RETURN fn::supersede_memory($old, $new, $reason);",
                {
                    "old": arguments["old_id"],
                    "new": {
                        "claim": arguments["text"],
                        "kind": arguments.get("kind", "observation"),
                        "scope": arguments.get("scope", "probata/docstore/librarian"),
                        "agent": arguments.get("agent", "unknown"),
                        "embedding": embedding,
                    },
                    "reason": arguments.get("reason", "fn::supersede_memory: explicit supersede"),
                },
            )
            return [TextContent(type="text", text=json.dumps(result, default=str))]

        if name == "memory_forget":
            result = await surreal_query(
                "RETURN fn::forget($id, $reason);",
                {"id": arguments["id"], "reason": arguments["reason"]},
            )
            return [TextContent(type="text", text=json.dumps(result, default=str))]

        if name == "memory_stats":
            result = await surreal_query(
                "RETURN fn::memory_stats($s);",
                {"s": arguments.get("scope", "probata/docstore/librarian")},
            )
            return [TextContent(type="text", text=json.dumps(result, default=str))]

        return [TextContent(type="text", text=f"Unknown tool: {name}")]

    except Exception as exc:
        return [TextContent(type="text", text=json.dumps({"error": str(exc)}))]


async def main() -> None:
    from mcp.server.stdio import stdio_server

    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
