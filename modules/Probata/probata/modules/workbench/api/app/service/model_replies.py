"""Read a model's JSON reply for Workbench classification and sentiment.

One job: ask the model, take its reply apart, and never invent an answer. A reply that is
empty, junk (one character repeated, e.g. 32 × '!' from kimi-k3 on NIM) or invalid JSON
fails that attempt; after the last attempt the call raises ModelReplyError, which the
routes answer with HTTP 502 naming the model and each attempt's failure. This replaces
the old silent ``categories[0]`` / 0.5 classification fallback.

Byline: Claude Code · Opus 5.5 · 2026-09-25 (owner decision relayed by the parent session:
one retry, then fail clearly; delete the silent fallback; detect empty and junk replies;
one INFO line per attempt — model, mode, prompt size, outcome, latency; never prompt text)
Byline: Claude Code · Opus 5.5 · 2026-10-31 (asks through the LiteLLM client, not Agno)
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable, Sequence
from typing import Any, TypeVar

from app.service import litellm_client

logger = logging.getLogger(__name__)
_T = TypeVar("_T")


class ModelReplyError(Exception):
    """The model answered, but gave nothing usable in any attempt. Routes map this to HTTP 502."""


def reply_problem(raw: str) -> str | None:
    """Name what is wrong with a reply that carries nothing; None when there is text to parse."""
    if not raw:
        return "empty reply"
    if len(raw) > 1 and len(set(raw)) == 1:
        return f"junk reply ({len(raw)} x {raw[0]!r})"
    return None


def _log_attempt(model: str, mode: str, prompt_chars: int, outcome: str, started: float) -> None:
    """One INFO line per model attempt: no prompt text, no reply text, no credentials."""
    logger.info(
        "model attempt model=%s mode=%s prompt_chars=%d outcome=%s latency_ms=%d",
        model,
        mode,
        prompt_chars,
        outcome,
        round((time.perf_counter() - started) * 1000),
    )


def json_object(raw: str) -> dict[str, Any]:
    """Return the JSON object in *raw* (code fences tolerated); ValueError when there is none."""
    start, end = raw.find("{"), raw.rfind("}") + 1
    if start < 0 or end <= start:
        raise ValueError("no JSON object in the reply")
    parsed = json.loads(raw[start:end])
    if not isinstance(parsed, dict):
        raise ValueError("the reply's JSON is not an object")
    return parsed


async def ask_json(
    model: str,
    attempts: Sequence[tuple[str, dict[str, Any] | None]],
    messages: list[dict[str, str]],
    read: Callable[[dict[str, Any]], _T],
    *,
    temperature: float | None = None,
    max_tokens: int | None = None,
    response_format: dict[str, Any] | None = None,
) -> tuple[_T, str]:
    """Ask the LiteLLM *model* once per ``(label, extra_body)`` attempt until one reply reads cleanly.

    *read* raises KeyError/TypeError/ValueError for an object it cannot use. Returns
    ``(read(object), raw_text)``; raises ModelReplyError when every attempt fails, and lets an
    LlmError (proxy missing, unreachable or rejecting) through unchanged after logging it.
    """
    problems: list[str] = []
    prompt_chars = sum(len(str(message.get("content") or "")) for message in messages)
    for label, extra_body in attempts:
        started = time.perf_counter()
        try:
            text = await litellm_client.complete(
                model,
                messages,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format=response_format,
                extra_body=extra_body,
            )
        except litellm_client.LlmError as error:
            _log_attempt(model, label, prompt_chars, f"error ({type(error).__name__})", started)
            raise
        raw = text.strip()
        problem = reply_problem(raw)
        if problem is None:
            try:
                result = read(json_object(raw))
            except (KeyError, TypeError, ValueError) as error:
                problem = f"invalid JSON reply ({error})"
            else:
                _log_attempt(model, label, prompt_chars, "ok", started)
                return result, raw
        _log_attempt(model, label, prompt_chars, problem.split(" reply", 1)[0], started)
        problems.append(f"{label}: {problem}")
    raise ModelReplyError(f"Model '{model}' gave no usable reply in {len(attempts)} attempts ({'; '.join(problems)}).")
