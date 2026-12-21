"""Config-driven 3-tier System One decision router over LiteLLM ``/v1/systemone``.

The router is a pure client: it builds fixed-choice requests, parses answers,
applies the tier fallback (bulk_free -> verify_cheap -> tiebreak_or) and the
paid-call budget guard that keeps ``tiebreak_or`` from draining credits during
bulk runs.

Every route, endpoint and credential resolves from runtime config / environment
variables. Nothing is hardcoded -- in particular there are no default model IDs,
base URLs, or API keys.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Literal

import httpx
from server.core.llm import decide as request_decision
from pydantic import BaseModel, ConfigDict, Field

BULK_FREE = "bulk_free"
VERIFY_CHEAP = "verify_cheap"
TIEBREAK_OR = "tiebreak_or"

ALL_TIERS = (BULK_FREE, VERIFY_CHEAP, TIEBREAK_OR)

TIER_ENV_VARS = {
    BULK_FREE: "DECISION_BULK_FREE_MODEL",
    VERIFY_CHEAP: "DECISION_VERIFY_CHEAP_MODEL",
    TIEBREAK_OR: "DECISION_TIEBREAK_OR_MODEL",
}

LITELLM_BASE_URL_ENV = "LITELLM_BASE_URL"
LITELLM_API_KEY_ENV = "LITELLM_API_KEY"
TIEBREAK_OR_MAX_CALLS_ENV = "DECISION_TIEBREAK_OR_MAX_CALLS"
ROUTER_TIMEOUT_ENV = "DECISION_ROUTER_TIMEOUT"

SYSTEMONE_PATH = "/v1/systemone"
DEFAULT_TIEBREAK_OR_MAX_CALLS = 3
DEFAULT_TIMEOUT = 30.0

# Paid tier is never an automatic fallback; it is used only when the caller
# explicitly opts in on a contested / high-disagreement stretch.


class RouterConfigError(RuntimeError):
    """Raised when required router configuration is missing from the environment."""


class SlotQuestion(BaseModel):
    """One fixed-choice question the System One router must answer.

    ``choices`` is the closed label set; a valid answer must be exactly one of
    them (case-insensitive, whitespace trimmed).
    """

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    slot: Literal[1, 2, 3]
    question: str = Field(min_length=1)
    choices: list[str] = Field(min_length=1)

    @classmethod
    def _clean_choices(cls, values: list[str]) -> list[str]:
        cleaned = []
        for value in values:
            if not value or not value.strip():
                raise ValueError("choices must not be blank")
            cleaned.append(value.strip())
        return cleaned


def _validated_choices(values: list[str]) -> list[str]:
    return SlotQuestion._clean_choices(list(values))


# ---------------------------------------------------------------------------
# Fixed-choice templates (Slot 1: stretch triage, Slot 2: behavioral cross-check,
# Slot 3: post-LLM span grounding verifier). Label sets are data, not code.
# ---------------------------------------------------------------------------

_SLOT_1_INTERACTION_CLASS = _validated_choices([
    "routine_logistics",
    "cooperative_or_repair",
    "strained_or_frustrated",
    "overt_hostility_or_threat",
])

_SLOT_1_DECISION_OUTCOME = _validated_choices([
    "explicit_agreement",
    "explicit_refusal",
    "polite_signoff_or_ack",
    "no_decision",
])

_SLOT_1_COMMITMENT = _validated_choices(["yes", "no"])

_SLOT_2_OVERT_FRUSTRATION_LOGISTICS = _validated_choices(["overt", "frustration", "logistics"])

_SLOT_2_THREAT_DEMAND = _validated_choices(["yes", "no"])

_SLOT_2_SARCASTIC_QUOTE_DISTRESS = _validated_choices(["sarcasm", "quote", "reactive_distress", "none"])

_SLOT_3_SPAN_SUPPORT = _validated_choices(["literally_supported", "overstated", "unsupported"])

_SLOT_3_EPISODE_NOT_PERSON = _validated_choices(["episode_conduct", "person_diagnosis"])

SLOT_TEMPLATES: dict[int, dict[str, SlotQuestion]] = {
    1: {
        # Stretch triage.
        "interaction_class": SlotQuestion(
            slot=1,
            question="What is the interaction class of this stretch?",
            choices=_SLOT_1_INTERACTION_CLASS,
        ),
        "decision_outcome": SlotQuestion(
            slot=1,
            question="What is the decision outcome recorded in this stretch?",
            choices=_SLOT_1_DECISION_OUTCOME,
        ),
        "has_factual_commitment_or_event": SlotQuestion(
            slot=1,
            question="Does this stretch contain a factual commitment or event?",
            choices=_SLOT_1_COMMITMENT,
        ),
    },
    2: {
        # Behavioral cross-check.
        "overt_vs_frustration_vs_logistics": SlotQuestion(
            slot=2,
            question="Is this stretch overt hostility, frustration, or routine logistics?",
            choices=_SLOT_2_OVERT_FRUSTRATION_LOGISTICS,
        ),
        "explicit_threat_or_demand": SlotQuestion(
            slot=2,
            question="Does this stretch contain an explicit threat or demand?",
            choices=_SLOT_2_THREAT_DEMAND,
        ),
        "sarcasm_quote_or_reactive_distress": SlotQuestion(
            slot=2,
            question="Does this stretch contain sarcasm, a quoted stretch, or reactive distress?",
            choices=_SLOT_2_SARCASTIC_QUOTE_DISTRESS,
        ),
    },
    3: {
        # Post-LLM span grounding verifier.
        "span_support": SlotQuestion(
            slot=3,
            question="Is the claimed span literally supported by the source text?",
            choices=_SLOT_3_SPAN_SUPPORT,
        ),
        "episode_not_person": SlotQuestion(
            slot=3,
            question="Does the label attach to episode conduct or to a person diagnosis?",
            choices=_SLOT_3_EPISODE_NOT_PERSON,
        ),
    },
}


def slot_templates() -> dict[int, dict[str, SlotQuestion]]:
    """Return the built-in fixed-choice question templates (copies, slot -> key -> question)."""
    import copy

    return copy.deepcopy(SLOT_TEMPLATES)


@dataclass(frozen=True)
class TierRoute:
    """Resolved route for one tier: model id plus the paid-call budget guard."""

    tier: str
    model: str
    max_calls: int  # 0 = unlimited (free tiers); >0 caps paid tiebreak_or calls


class DecisionResult(BaseModel):
    """One fixed-choice answer with its route and receipt fields."""

    model_config = ConfigDict(extra="forbid", strict=True)

    tier: str
    model: str
    slot: int
    question: str
    choice: str
    choices: list[str]
    raw: str | None = None
    latency_ms: float | None = None
    escalated_from: str | None = None  # lower tier whose answer was unclear/invalid


class RouterConfig(BaseModel):
    """Resolved router configuration; every value comes from env / config."""

    model_config = ConfigDict(extra="forbid", strict=True)

    base_url: str = ""
    api_key: str | None = None
    bulk_free_model: str = Field(min_length=1)
    verify_cheap_model: str | None = None
    tiebreak_or_model: str | None = None
    tiebreak_or_max_calls: int = Field(default=DEFAULT_TIEBREAK_OR_MAX_CALLS, ge=0)
    timeout: float = Field(default=DEFAULT_TIMEOUT, gt=0)
    systemone_path: str = SYSTEMONE_PATH

    @property
    def systemone_url(self) -> str:
        base = self.base_url.rstrip("/")
        path = self.systemone_path
        if base.endswith("/v1") and path.startswith("/v1/"):
            base = base[:-3]
        return base + path


class DecisionRouter:
    """3-tier fixed-choice router with fallback and paid-call budget guard.

    ``client`` is injectable so unit tests run offline against
    :class:`httpx.MockTransport` instead of the network.
    """

    def __init__(self, config: RouterConfig, client: httpx.Client | None = None):
        self.config = config
        self._client = client
        self._call_count: dict[str, int] = {tier: 0 for tier in ALL_TIERS}

    @property
    def client(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(timeout=self.config.timeout)
        return self._client

    def close(self) -> None:
        if self._client is not None:
            self._client.close()

    def __enter__(self) -> "DecisionRouter":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def tier_model(self, tier: str) -> str | None:
        """Resolve the configured model for a tier; None when not configured."""
        return {
            BULK_FREE: self.config.bulk_free_model,
            VERIFY_CHEAP: self.config.verify_cheap_model,
            TIEBREAK_OR: self.config.tiebreak_or_model,
        }[tier]

    def max_calls(self, tier: str) -> int:
        return {
            BULK_FREE: 0,
            VERIFY_CHEAP: 0,
            TIEBREAK_OR: self.config.tiebreak_or_max_calls,
        }[tier]

    def remaining(self, tier: str) -> int:
        cap = self.max_calls(tier)
        if cap <= 0:
            return 10**9  # unlimited
        return max(0, cap - self._call_count[tier])

    def call_count(self, tier: str) -> int:
        return self._call_count[tier]

    @staticmethod
    def _normalize_choice(value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip()

    @classmethod
    def is_valid_choice(cls, choice: str | None, choices: list[str]) -> bool:
        """True when the parsed answer is exactly one of the allowed choices."""
        if choice is None:
            return False
        normalized = choice.strip()
        if not normalized:
            return False
        return any(normalized.lower() == c.strip().lower() for c in choices)

    def _post_systemone(
        self,
        model: str,
        slot: int,
        question: str,
        choices: list[str],
        state: str,
    ) -> tuple[str, float]:
        """POST one fixed-choice question to LiteLLM ``/v1/systemone``.

        Returns ``(raw_text, latency_ms)``. Callers are responsible for parsing
        and validating the choice against ``choices``.
        """
        start = time.perf_counter()
        if self._client is None:
            if not state.strip():
                raise ValueError("A behavioral decision requires source context")
            result = request_decision(model, state, {"classification": {
                "type": "choice", "instructions": question,
                "criteria": {choice: choice.replace("_", " ") for choice in choices},
            }}, timeout=self.config.timeout)
            return result["answers"]["classification"]["choice"], (time.perf_counter() - start) * 1000
        payload = {
            "state": state,
            "model": model,
            "question": question,
            "choices": choices,
            "slot": slot,
        }
        headers = {"Content-Type": "application/json"}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        response = self.client.post(self.config.systemone_url, json=payload, headers=headers)
        response.raise_for_status()
        latency_ms = (time.perf_counter() - start) * 1000.0
        data = response.json()
        raw = (
            data.get("choice")
            or data.get("text")
            or (data.get("choices") or [{}])[0].get("message", {}).get("content")
            or (data.get("choices") or [{}])[0].get("content")
            or ""
        )
        return str(raw), latency_ms

    def _parse_choice(self, raw: str, choices: list[str]) -> str | None:
        """Extract the chosen label from raw model output; None when unclear."""
        candidate = self._normalize_choice(raw)
        if candidate is None:
            return None
        for choice in choices:
            if candidate.lower() == choice.strip().lower():
                return choice.strip()
        # Allow the model to echo the label with surrounding punctuation/quotes.
        stripped = candidate.strip("\"'“”‘’()[]<>")
        for choice in choices:
            if stripped.lower() == choice.strip().lower():
                return choice.strip()
        return None

    def ask(
        self,
        slot: int,
        question: str,
        choices: list[str],
        tier: str,
        *,
        state: str = "",
        escalated_from: str | None = None,
    ) -> DecisionResult:
        """Ask one fixed-choice question through a single tier.

        Raises ``RouterConfigError`` when the tier's model is not configured,
        and ``ValueError`` when the paid tier's call budget is exhausted.
        """
        if tier not in ALL_TIERS:
            raise ValueError(f"unknown tier {tier!r}")
        model = self.tier_model(tier)
        if not model:
            raise RouterConfigError(f"tier {tier} has no configured model (set {TIER_ENV_VARS[tier]})")
        if self.remaining(tier) <= 0:
            raise ValueError(f"paid call budget exhausted for tier {tier}")
        self._call_count[tier] += 1
        raw, latency_ms = self._post_systemone(model, slot, question, choices, state)
        choice = self._parse_choice(raw, choices)
        return DecisionResult(
            tier=tier,
            model=model,
            slot=slot,
            question=question,
            choice=choice if choice is not None else "",
            choices=list(choices),
            raw=raw if choice is None else None,
            latency_ms=latency_ms,
            escalated_from=escalated_from,
        )

    def decide(
        self,
        slot: int,
        question: str,
        choices: list[str],
        *,
        state: str = "",
        allow_tiebreak: bool = False,
    ) -> DecisionResult:
        """Resolve one question through the 3-tier fallback.

        Tier 1 ``bulk_free`` is always tried first. On an unclear or invalid
        answer it falls back to tier 2 ``verify_cheap`` (when configured).
        Tier 3 ``tiebreak_or`` is used only when ``allow_tiebreak`` is True and
        its paid-call budget remains -- it is never an automatic fallback, so
        bulk runs cannot drain paid credits.
        """
        choices = list(choices)
        result = self.ask(slot, question, choices, BULK_FREE, state=state)
        if self.is_valid_choice(result.choice, choices):
            return result
        # Unclear / invalid from the free tier -> verify_cheap if configured.
        if self.config.verify_cheap_model and self.remaining(VERIFY_CHEAP) > 0:
            result = self.ask(
                slot, question, choices, VERIFY_CHEAP, state=state, escalated_from=BULK_FREE
            )
            if self.is_valid_choice(result.choice, choices):
                return result
        # Still unclear -> tiebreak_or only when explicitly allowed and budgeted.
        if allow_tiebreak and self.config.tiebreak_or_model:
            previous = result.choice or ""
            tie_result = self.ask(
                slot, question, choices, TIEBREAK_OR, state=state, escalated_from=VERIFY_CHEAP or BULK_FREE
            )
            if not self.is_valid_choice(tie_result.choice, choices):
                # Return the last valid answer if any; otherwise the paid attempt.
                result.choice = previous
                result.raw = tie_result.raw
                return result
            return tie_result
        return result


def load_router_config(env: dict[str, str] | None = None) -> RouterConfig:
    """Load router configuration exclusively from environment variables.

    Raises :class:`RouterConfigError` when any required value is missing --
    there are no hardcoded fallback URLs, models, or keys.
    """
    source = os.environ if env is None else env

    base_url = (source.get(LITELLM_BASE_URL_ENV) or "").strip()
    if not base_url and source.get("DECISION_PROVIDER", "litellm").strip().lower() == "litellm":
        raise RouterConfigError(f"Set {LITELLM_BASE_URL_ENV} (LiteLLM proxy base URL)")

    api_key = (source.get(LITELLM_API_KEY_ENV) or "").strip() or None

    bulk_free = next((source[k].strip() for k in ("DECISION_MODEL", "SMS_DISCOURSE_DECISION_MODEL",
                                                   TIER_ENV_VARS[BULK_FREE]) if source.get(k, "").strip()), "")
    if not bulk_free:
        raise RouterConfigError(f"Set {TIER_ENV_VARS[BULK_FREE]}")

    verify_cheap = (source.get(TIER_ENV_VARS[VERIFY_CHEAP]) or "").strip() or None
    tiebreak_or = (source.get(TIER_ENV_VARS[TIEBREAK_OR]) or "").strip() or None

    max_calls_raw = (source.get(TIEBREAK_OR_MAX_CALLS_ENV) or "").strip()
    try:
        max_calls = int(max_calls_raw) if max_calls_raw else DEFAULT_TIEBREAK_OR_MAX_CALLS
    except ValueError as exc:
        raise RouterConfigError(f"{TIEBREAK_OR_MAX_CALLS_ENV} must be an integer") from exc
    if max_calls < 0:
        raise RouterConfigError(f"{TIEBREAK_OR_MAX_CALLS_ENV} must be >= 0")

    timeout_raw = (source.get(ROUTER_TIMEOUT_ENV) or "").strip()
    try:
        timeout = float(timeout_raw) if timeout_raw else DEFAULT_TIMEOUT
    except ValueError as exc:
        raise RouterConfigError(f"{ROUTER_TIMEOUT_ENV} must be a number") from exc
    if timeout <= 0:
        raise RouterConfigError(f"{ROUTER_TIMEOUT_ENV} must be > 0")

    return RouterConfig(
        base_url=base_url,
        api_key=api_key,
        bulk_free_model=bulk_free,
        verify_cheap_model=verify_cheap,
        tiebreak_or_model=tiebreak_or,
        tiebreak_or_max_calls=max_calls,
        timeout=timeout,
    )
