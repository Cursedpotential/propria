"""Read configured Intake and CaseBible context without indexing, case writes or evidence-store access.

Inputs are bounded requests and server-only endpoint/collection/vector configuration; outputs retain supplied citations.
Only bounded HTTP reads and remote query embeddings occur. Pick these ports for direct or Temporal-owned composition.
Every CONTEXT_RETRIEVAL_* URL/name is an explicit server allowlist, never a request field. Missing configuration
fails its leg. Query embeddings must match the published named vectors; no provider or default-vector fallback exists.
Byline: Codex · GPT-6.1-Sol · 2026-10-06.
Byline: Claude Code · Opus 5.5 · 2026-11-25 (the Proffer-chunk and AI-chat legs, which read the dead vector
store, removed; owner 2026-11-24, vectors live in SurrealDB).
"""

from __future__ import annotations

import json
import math
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx

from server.core.retrieval_adapters import intake_hits
from server.core.retrieval_casebible import (
    CASEBIBLE_MODES,
    CASEBIBLE_SCOPES,
    CASEBIBLE_VECTOR_NAME,
    casebible_body,
    casebible_hits,
)
from server.core.retrieval_composition import RetrievalLeg
from server.core.retrieval_contracts import ReadHit, RetrievalRequest

MAX_UPSTREAM_BYTES = 2 << 20
MODES = frozenset({"keyword", "hybrid", "vector"})
HYBRID_ALPHA = 0.7  # Existing Intake filesystem-search contract.


def configured_origin(value: str) -> str:
    """Validate a server-configured HTTP origin; return it without credentials/paths, with no network effects."""
    parsed = urlsplit(value)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path not in {"", "/"}
    ):
        raise RuntimeError("context upstream origin is not configured")
    return value.rstrip("/")


def configured_name(value: str, *, collection: bool = False) -> str:
    """Validate a server-selected GraphQL name; return it without I/O or caller-selected storage access."""
    pattern = r"[A-Z][A-Za-z0-9_]*" if collection else r"[A-Za-z_][A-Za-z0-9_]*"
    if re.fullmatch(pattern, value) is None:
        raise RuntimeError("context collection/vector is not configured")
    return value


def casebible_collection_name(value: str) -> str:
    """Validate the server-allowlisted Postgres chunk table (schema.table, e.g. si.si_chunk_text_20261015); no I/O."""
    if re.fullmatch(r"[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]*", value) is None:
        raise RuntimeError("CaseBible collection is not configured")
    return value


def bearer_headers(path: str, *, fallback: str = "") -> dict[str, str]:
    """Read a configured mounted credential for one request; return auth headers without logging or caching secrets."""
    token = fallback
    if path:
        with Path(path).open("rb") as stream:
            raw = stream.read(4097)
        if not raw or len(raw) > 4096:
            raise RuntimeError("context credential unavailable")
        token = raw.decode("utf-8").strip()
    if token and re.fullmatch(r"[A-Za-z0-9\-._~+/]+=*", token) is None:
        raise RuntimeError("context credential unavailable")
    return {"Authorization": f"Bearer {token}"} if token else {}


@dataclass(frozen=True)
class ReaderConfig:
    """Hold server-only allowlists; inputs are environment values, outputs are reader settings, with no I/O."""

    intake_url: str = ""
    intake_collection: str = ""
    intake_vector: str = ""
    casebible_collection: str = ""
    embed_url: str = ""
    embed_model: str = ""
    embed_dimensions: str = ""
    embed_key_file: str = ""
    intake_key_file: str = ""

    @classmethod
    def from_environment(cls) -> ReaderConfig:
        """Read explicit server allowlists without provider calls; return settings, never accept callback URLs in requests."""
        values = {name: os.getenv(f"CONTEXT_RETRIEVAL_{name.upper()}", "") for name in cls.__dataclass_fields__}
        return cls(**values)

    def embedding_settings(self) -> tuple[str, str, int]:
        """Validate explicit remote embedding configuration; return endpoint/model/dimension without provider discovery."""
        parsed = urlsplit(self.embed_url)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or parsed.path.rstrip("/") != "/v1"
        ):
            raise RuntimeError("query embedding endpoint is not configured")
        try:
            dimensions = int(self.embed_dimensions)
        except ValueError as exc:
            raise RuntimeError("query embedding dimensions are not configured") from exc
        if not self.embed_model.strip() or not 1 <= dimensions <= 65536:
            raise RuntimeError("query embedding model/dimensions are not configured")
        return self.embed_url.rstrip("/") + "/embeddings", self.embed_model, dimensions


class ContextReaders:
    """Bind allowlisted HTTP reads to composition ports; inputs are server settings, outputs preserve original identities."""

    def __init__(self, config: ReaderConfig, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        """Retain server config and optional test transport; perform no discovery, network calls or writes."""
        self.config = config
        self.transport = transport

    async def post(self, url: str, body: dict[str, Any], headers: dict[str, str], timeout: float) -> dict[str, Any]:
        """POST a bounded read request; return bounded JSON without redirects, retries, provider-body errors or writes."""
        async with (
            httpx.AsyncClient(transport=self.transport, follow_redirects=False, timeout=timeout) as client,
            client.stream("POST", url, json=body, headers=headers) as response,
        ):
            response.raise_for_status()
            data = bytearray()
            async for chunk in response.aiter_bytes():
                data.extend(chunk)
                if len(data) > MAX_UPSTREAM_BYTES:
                    raise ValueError("context upstream response exceeds bound")
        result = json.loads(data)
        if not isinstance(result, dict):
            raise TypeError("invalid context upstream envelope")
        return result

    async def embedding(self, request: RetrievalRequest) -> list[float]:
        """Embed one query remotely using explicit matching settings; return a finite vector without fallback or indexing."""
        url, model, dimensions = self.config.embedding_settings()
        headers = bearer_headers(self.config.embed_key_file, fallback=os.getenv("NVIDIA_API_KEY", ""))
        if not headers:
            raise RuntimeError("query embedding credential unavailable")
        result = await self.post(
            url,
            {
                "model": model,
                "input": [request.query],
                "input_type": "query",
                "encoding_format": "float",
                "truncate": "NONE",
            },
            headers,
            request.leg_timeout_seconds,
        )
        rows = result["data"]
        if not isinstance(rows, list) or len(rows) != 1:
            raise ValueError("invalid query embedding result")
        vector = rows[0]["embedding"]
        if (
            not isinstance(vector, list)
            or len(vector) != dimensions
            or any(type(v) not in {int, float} or not math.isfinite(v) for v in vector)
            or not any(vector)
        ):
            raise ValueError("query embedding dimension/value mismatch")
        return vector

    async def intake(self, request: RetrievalRequest) -> list[ReadHit]:
        """Read the allowlisted filesystem index; return exact Intake locators without unsupported source-scope broadening."""
        if request.scope.requested_fields():
            raise ValueError("Intake source scope is unsupported")
        collection = configured_name(self.config.intake_collection, collection=True)
        origin = configured_origin(self.config.intake_url)
        body: dict[str, Any] = {"query": request.query, "mode": request.mode, "limit": request.per_leg_limit}
        if request.mode == "vector":
            body["vector"] = await self.embedding(request)
        result = await self.post(
            origin + "/filesystem/search",
            body,
            bearer_headers(self.config.intake_key_file),
            request.leg_timeout_seconds,
        )
        if result.get("collection") != collection:
            raise ValueError("Intake collection differs from server allowlist")
        if request.mode != "keyword" and result.get("target_vector") != configured_name(self.config.intake_vector):
            raise ValueError("Intake vector differs from server allowlist")
        return intake_hits(result, mode=request.mode)

    async def casebible(self, request: RetrievalRequest) -> list[ReadHit]:
        """Search CaseBible chunks through the Superindex's POST /chunks/search (Postgres full-text and pgvector).

        Inputs: a bounded query, mode keyword or hybrid, optional path_prefix. Output: cited CaseBible context with
        the chunk's own source/document/version identity. Effects: one HTTP read of the Superindex (it embeds the
        query itself for hybrid). The collection is server-allowlisted (CONTEXT_RETRIEVAL_CASEBIBLE_COLLECTION) and
        checked against the response; an unavailable search fails the leg instead of returning empty.
        """
        collection = casebible_collection_name(self.config.casebible_collection)
        if request.mode == "vector":
            raise ValueError("CaseBible search supports keyword and hybrid only")
        mode = request.mode
        if request.scope.requested_fields() - CASEBIBLE_SCOPES:
            raise ValueError("CaseBible scope supports path_prefix only")
        result = await self.post(
            configured_origin(self.config.intake_url) + "/chunks/search",
            casebible_body(request.query, mode, request.per_leg_limit, request.scope),
            bearer_headers(self.config.intake_key_file),
            request.leg_timeout_seconds,
        )
        return casebible_hits(collection, result, mode=mode, limit=request.per_leg_limit)

    def legs(self) -> Mapping[str, RetrievalLeg]:
        """Return the Intake/CaseBible allowlist without I/O; evidence and unbound graph readers stay excluded."""
        return {
            "intake": RetrievalLeg(self.intake, MODES),
            "casebible": RetrievalLeg(self.casebible, CASEBIBLE_MODES, CASEBIBLE_SCOPES),
        }

    def capabilities(self) -> dict[str, Any]:
        """Describe configured support without network health claims or credential/endpoint disclosure; never infer coverage."""
        result = {}
        for name in ("intake",):
            modes = []
            for mode in sorted(MODES):
                try:
                    configured_name(getattr(self.config, name + "_collection"), collection=True)
                    configured_origin(self.config.intake_url)
                    if mode != "keyword":
                        configured_name(getattr(self.config, name + "_vector"))
                        if mode == "vector":
                            self.config.embedding_settings()
                    modes.append(mode)
                except (ValueError, RuntimeError):
                    continue
            result[name] = {
                "configured_modes": modes,
                "supported_scopes": sorted(self.legs()[name].supported_scopes),
                "scope_policy": "global_index",
                "coverage": "unknown",
                "live_verified": False,
            }
        result["casebible"] = self.casebible_capability()
        return {
            "legs": result,
            "graph": {"available": False, "reason": "reader_not_bound"},
            "evidence": {"available": False, "reason": "approved_capability_adapter_required"},
        }

    def casebible_capability(self) -> dict[str, Any]:
        """Describe the CaseBible leg's configuration without probing the Superindex or claiming coverage.

        Inputs: server settings (the collection allowlist and the Superindex origin). Output: unconfigured, invalid
        or configured, with modes keyword and hybrid (the Superindex embeds hybrid queries itself). No I/O. A search
        that fails at query time is a leg failure; zero hits is a successful empty result.
        """
        base = {
            "configured_modes": [],
            "supported_scopes": sorted(CASEBIBLE_SCOPES),
            "scope_policy": "server_allowlisted_collection",
            "coverage": "unknown",
            "live_verified": False,
            "collection_configured": bool(self.config.casebible_collection.strip()),
        }
        if not self.config.casebible_collection.strip():
            return {"state": "unconfigured", **base}
        try:
            casebible_collection_name(self.config.casebible_collection)
            configured_origin(self.config.intake_url)
        except RuntimeError:
            return {"state": "invalid_configuration", **base}
        return {
            "state": "configured",
            **base,
            "configured_modes": sorted(CASEBIBLE_MODES),
            "vector_name": CASEBIBLE_VECTOR_NAME,
        }
