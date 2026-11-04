"""kimi-k3 on NVIDIA NIM: which reasoning mode to ask for, chosen per prompt.

Measured live 2026-09-25 against NIM ``moonshotai/kimi-k3``:

- thinking OFF: short prompts answered cleanly (17 of 17), but prompts of ~10k and
  ~43k tokens came back as 32 '!' tokens (3 of 3).
- thinking ON: about 1 short prompt in 8 came back empty (the same 32 junk tokens, in the
  reasoning field); a 43k-token prompt answered correctly once direct and was junk once
  through OpenCode.

So a short prompt asks with thinking OFF first and retries with thinking ON. A long prompt
asks with thinking ON and retries with thinking ON again: with thinking off, 10k-57k-token
prompts came back as junk every time (6 of 6), so switching modes never helps a long prompt
(owner decision 2026-09-26, option B). The mode travels as ``chat_template_kwargs`` in the
request body, which the LiteLLM proxy passes through to NIM.

Byline: Claude Code · Opus 5.5 · 2026-09-25 (owner decision relayed by the parent session)
Byline: Claude Code · Opus 5.5 · 2026-09-26 (long prompts retry thinking ON; owner option B)
Byline: Claude Code · Opus 5.5 · 2026-10-31 (model named through LiteLLM; no Agno model objects)
"""

from __future__ import annotations

from typing import Any

KIMI_K3_MODEL_ID = "moonshotai/kimi-k3"
SHORT_PROMPT_CHARS = 32_000  # about 8k tokens at ~4 characters per token


def is_kimi_k3(model: str) -> bool:
    """Whether the LiteLLM model name is moonshotai/kimi-k3, with or without a provider prefix."""
    return model == KIMI_K3_MODEL_ID or model.endswith("/" + KIMI_K3_MODEL_ID)


def json_mode(model: str) -> dict[str, Any] | None:
    """The ``response_format`` for a JSON answer: JSON mode for kimi-k3, else None."""
    return {"type": "json_object"} if is_kimi_k3(model) else None


def attempts(model: str, messages: list[dict[str, str]]) -> list[tuple[str, dict[str, Any] | None]]:
    """``(label, extra_body)`` for each attempt: short = thinking off, then on; long = thinking on, twice."""
    if not is_kimi_k3(model):
        return [("first try", None), ("retry", None)]
    long_prompt = sum(len(str(message.get("content") or "")) for message in messages) > SHORT_PROMPT_CHARS
    order = (True, True) if long_prompt else (False, True)
    return [
        (
            f"thinking {'on' if thinking else 'off'}{' again' if index and thinking == order[0] else ''}",
            {"chat_template_kwargs": {"thinking": thinking}},
        )
        for index, thinking in enumerate(order)
    ]
