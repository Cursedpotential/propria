"""Model choice and prompts for classification and sentiment analysis.

The provider name picks a default LiteLLM model; the LiteLLM proxy owns routing and credentials
(see app.service.litellm_client). A request that names a ``model_id`` uses it as the LiteLLM model name.

Byline: Codex · GPT-5 · 2026-08-16
Byline: Claude Code · Opus 5.5 · 2026-09-25 (glm-5.1 removed — owner blanket ban; NVIDIA NIM kimi-k3 default; no Ollama default)
Byline: Claude Code · Opus 5.5 · 2026-11-05 (NVIDIA pin is LiteLLM's `default` route; NIM retired kimi-k3)
Byline: Claude Code · Opus 5.5 · 2026-09-25 (kimi-k3 on NIM: JSON mode, thinking mode per prompt size with
one retry in the other mode (app.service.nim_kimi); replies are read by app.service.model_replies, so the
silent categories[0]/0.5 and neutral/0.0 fallbacks are gone)
Byline: Claude Code · Opus 5.5 · 2026-10-31 (Agno retired: one LiteLLM client, no provider objects)
"""

from __future__ import annotations

import os
from typing import Any

from app.service import nim_kimi
from app.service.litellm_client import configured
from app.service.model_replies import ask_json
from app.types.classification import ProviderName, SentimentLabel

_SENTIMENT_LABELS = frozenset(label.value for label in SentimentLabel)
LITELLM_DEFAULT_ROUTE = "default"  # LiteLLM model name of the owner's primary route


# Pinned default models per provider (can be overridden via env).
# A provider missing from this dict has no default: callers must name a model.
_PINNED_MODELS: dict[ProviderName, str] = {
    # OLLAMA: no default. glm-5.1 removed 2026-09-25, owner blanket ban; Ollama Cloud is a non-default option.
    # NVIDIA is the default provider; its pin is LiteLLM's `default` route, which serves the owner's primary
    # (nvidia/nemotron-3-ultra-550b-a55b on NIM, owner 2026-11-05). NIM retired moonshotai/kimi-k3 on 2026-10-15;
    # app.service.nim_kimi still shapes a request that names kimi-k3 explicitly. nemotron-3-super was
    # intermittent (200 / 404 / 503) on 2026-09-25 and stays out of every default.
    ProviderName.NVIDIA: LITELLM_DEFAULT_ROUTE,
    ProviderName.OPENROUTER: "deepseek/deepseek-chat",
    ProviderName.ANTHROPIC: "claude-sonnet-4-6",
    ProviderName.OPENAI: "gpt-4o",
    ProviderName.GOOGLE: "gemini-2.0-flash",
    ProviderName.GROQ: "llama-3.3-70b-versatile",
    ProviderName.PORTKEY: "gpt-4o",
}


def _model_id(provider: ProviderName, model_id: str | None = None) -> str:
    """Resolve the LiteLLM model name for a provider; empty string when nothing names one and there is no pin."""
    if model_id:
        return model_id
    env_key = f"{provider.value.upper()}_MODEL_ID"
    per = os.getenv(env_key)
    if per:
        return per
    return os.getenv("DEFAULT_MODEL_ID") or _PINNED_MODELS.get(provider, "")


def require_model(provider: ProviderName, model_id: str | None = None) -> str:
    """Return the LiteLLM model name to call, or raise ValueError naming what to set.

    Inputs: provider label and an optional explicit model name. Output: the model name. Side effects: none.
    The proxy URL is checked at call time, so a missing LITELLM_BASE_URL surfaces as its own 503 with the setting name.
    """
    model = _model_id(provider, model_id)
    if not model:
        raise ValueError(
            f"Provider '{provider.value}' has no default model; choose a model_id "
            f"(or set {provider.value.upper()}_MODEL_ID / DEFAULT_MODEL_ID)."
        )
    return model


def list_available_providers() -> dict[ProviderName, bool]:
    """Every provider is served by the one LiteLLM proxy, so availability is whether LITELLM_BASE_URL is set."""
    return dict.fromkeys(ProviderName, configured())


async def run_classification(
    model: str,
    text: str,
    categories: list[str],
    system_prompt: str | None = None,
    temperature: float = 0.0,
    max_tokens: int = 2048,  # 1024 → 2048 2026-09-25: the default model reasons before answering
) -> tuple[str, float, str, str]:
    """Run classification with a LiteLLM model.

    Returns: (category, confidence, reasoning, raw_response)
    """
    categories_str = ", ".join(f'"{c}"' for c in categories)

    default_system = f"""You are a precise text classifier. Classify the input text into EXACTLY ONE of these categories: {categories_str}.

Return ONLY a JSON object with this exact structure:
{{
  "category": "<one of the categories>",
  "confidence": <float 0-1>,
  "reasoning": "<brief explanation>"
}}"""

    messages = [
        {"role": "system", "content": system_prompt or default_system},
        {"role": "user", "content": text},
    ]

    def read(parsed: dict[str, Any]) -> tuple[str, float, str]:
        category = parsed["category"]
        if not isinstance(category, str) or not category.strip():
            raise ValueError("category is not a non-empty string")
        confidence = float(parsed["confidence"])
        if not 0.0 <= confidence <= 1.0:
            raise ValueError(f"confidence {confidence} is outside 0-1")
        return category, confidence, str(parsed.get("reasoning") or "No reasoning provided")

    (category, confidence, reasoning), raw = await ask_json(
        model,
        nim_kimi.attempts(model, messages),
        messages,
        read,
        temperature=temperature,
        max_tokens=max_tokens,
        response_format=nim_kimi.json_mode(model),
    )
    return category, confidence, reasoning, raw


async def run_sentiment(
    model: str,
    text: str,
    system_prompt: str | None = None,
    temperature: float = 0.0,
    max_tokens: int = 2048,  # 1024 → 2048 2026-09-25: the default model reasons before answering
    include_emotions: bool = True,
) -> tuple[str, float, dict[str, float], str, str]:
    """Run sentiment analysis with a LiteLLM model.

    Returns: (sentiment, score, emotions, reasoning, raw_response)
    """
    emotions_list = "anger, joy, fear, sadness, surprise, disgust, trust, anticipation"

    default_system = f"""You are a precise sentiment analyzer. Analyze the input text and return ONLY a JSON object with this exact structure:
{{
  "sentiment": "<positive|negative|neutral|mixed>",
  "score": <float -1.0 to 1.0>,
  "emotions": {{"{emotions_list.replace(", ", '": 0.0, "')}": 0.0}},
  "reasoning": "<brief explanation>"
}}

The emotions object should contain scores 0.0-1.0 for each emotion present."""

    messages = [
        {"role": "system", "content": system_prompt or default_system},
        {"role": "user", "content": text},
    ]

    def read(parsed: dict[str, Any]) -> tuple[str, float, dict[str, float], str]:
        sentiment = str(parsed["sentiment"]).strip().lower()
        if sentiment not in _SENTIMENT_LABELS:
            raise ValueError(f"sentiment {sentiment!r} is not one of {sorted(_SENTIMENT_LABELS)}")
        score = float(parsed["score"])
        if not -1.0 <= score <= 1.0:
            raise ValueError(f"score {score} is outside -1..1")
        emotions = parsed.get("emotions") or {}
        if not isinstance(emotions, dict):
            raise ValueError("emotions is not an object")
        emotion_scores = {str(name): float(value) for name, value in emotions.items()}
        return sentiment, score, emotion_scores, str(parsed.get("reasoning") or "No reasoning provided")

    (sentiment, score, emotions, reasoning), raw = await ask_json(
        model,
        nim_kimi.attempts(model, messages),
        messages,
        read,
        temperature=temperature,
        max_tokens=max_tokens,
        response_format=nim_kimi.json_mode(model),
    )
    return sentiment, score, emotions, reasoning, raw
