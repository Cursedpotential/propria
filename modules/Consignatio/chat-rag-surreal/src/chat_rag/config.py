"""Environment contract for the chat RAG pipeline. Values come from the process environment or a local .env.

Byline: Claude Code · Sonnet 5.5 · 2026-11-04
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


def _req(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} is not set (see .env.example)")
    return value


@dataclass(frozen=True)
class Config:
    surreal_url: str
    surreal_ns: str
    surreal_db: str
    surreal_user: str
    surreal_pass: str
    surreal_auth_level: str  # "root" | "namespace" | "database"
    embedding_endpoint: str
    embedding_model: str
    embedding_dimensions: int
    embedding_api_key: str
    embedding_doc_input_type: str
    embedding_query_input_type: str
    embedding_max_chars: int
    llm_endpoint: str
    llm_model: str
    llm_api_key: str
    run_tag: str
    si_dsn: str
    probata_root: str

    @staticmethod
    def load() -> "Config":
        load_dotenv()
        e = os.environ
        return Config(
            surreal_url=_req("SURREAL_URL"),
            surreal_ns=_req("SURREAL_NS"),
            surreal_db=_req("SURREAL_DB"),
            surreal_user=_req("SURREAL_USER"),
            surreal_pass=_req("SURREAL_PASS"),
            surreal_auth_level=e.get("SURREAL_AUTH_LEVEL", "namespace"),
            embedding_endpoint=_req("EMBEDDING_ENDPOINT"),
            embedding_model=_req("EMBEDDING_MODEL"),
            embedding_dimensions=int(_req("EMBEDDING_DIMENSIONS")),
            embedding_api_key=e.get("EMBEDDING_API_KEY") or _req("NVIDIA_API_KEY"),
            embedding_doc_input_type=e.get("EMBEDDING_DOC_INPUT_TYPE", "passage"),
            embedding_query_input_type=e.get("EMBEDDING_QUERY_INPUT_TYPE", "query"),
            embedding_max_chars=int(e.get("EMBEDDING_MAX_CHARS", "8000")),
            llm_endpoint=e.get("LLM_ENDPOINT", ""),
            llm_model=e.get("LLM_MODEL", ""),
            llm_api_key=e.get("LLM_API_KEY") or e.get("NVIDIA_API_KEY", ""),
            run_tag=e.get("CHAT_RAG_RUN_TAG", "prod"),
            si_dsn=e.get("SI_DSN", ""),
            probata_root=e.get("PROBATA_ROOT", ""),
        )
