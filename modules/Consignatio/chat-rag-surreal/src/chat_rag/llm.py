"""Remote OpenAI-compatible chat model from env (LLM_ENDPOINT / LLM_MODEL / LLM_API_KEY). No default model is baked in.

Byline: Claude Code · Sonnet 5.5 · 2026-11-04
"""
from __future__ import annotations

import json
import os
import re

from langchain_openai import ChatOpenAI

from .config import Config


def make_llm(cfg: Config, *, json_mode: bool = False, retry: bool = False) -> ChatOpenAI:
    """LLM_EXTRA_BODY (JSON, e.g. thinking off) applies to the first attempt; retry=True drops it (thinking on)."""
    if not (cfg.llm_endpoint and cfg.llm_model and cfg.llm_api_key):
        raise RuntimeError("LLM_ENDPOINT, LLM_MODEL and LLM_API_KEY (or NVIDIA_API_KEY) must be set for this step")
    kwargs = {"response_format": {"type": "json_object"}} if json_mode else {}
    return ChatOpenAI(
        base_url=cfg.llm_endpoint, api_key=cfg.llm_api_key, model=cfg.llm_model,
        temperature=0, max_tokens=int(os.environ.get("LLM_MAX_TOKENS", "8000")), timeout=120, max_retries=2, model_kwargs=kwargs,
        extra_body=None if retry or not os.environ.get("LLM_EXTRA_BODY") else json.loads(os.environ["LLM_EXTRA_BODY"]),
    )


def parse_json_object(text: str) -> dict:
    """Reasoning models sometimes wrap or pad the JSON; take the outermost object. Raises ValueError when absent."""
    match = re.search(r"\{.*\}", text or "", re.S)
    if not match:
        raise ValueError(f"no JSON object in model output: {(text or '')[:120]!r}")
    value = json.loads(match.group(0))
    if not isinstance(value, dict):
        raise ValueError("model output is not a JSON object")
    return value
