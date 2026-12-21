"""4-layer behavioral analysis runner plus the Layer 4.5 span-grounding verifier.

Pure, composable layers over exact source stretches. No persistence, no
SurrealDB writes, no model weights at import time. Model calls go through
injected/adapted transports (:class:`SmallModelRunner`, :class:`DecisionRouter`)
so every layer runs offline in unit tests.

Layer outputs are typed intermediate candidate records (``behavior_observation``,
``pattern_hypothesis``) emitted with ``evidence_promoted=False`` and
``factual_status="not_assessed"`` on the result envelope -- never promoted to
evidence here -- together with separate per-model receipts.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from typing import Protocol

import httpx
from pydantic import BaseModel, ConfigDict, Field

from server.contracts.intermediate import parse_intermediate_record
from server.contracts.intermediate_graph import RevisionRef

from .decision_router import (
    TIEBREAK_OR,
    BULK_FREE,
    DecisionResult,
    DecisionRouter,
    VERIFY_CHEAP,
    slot_templates,
)
from .ontology_gates import (
    CONCURRENT_WARMTH_DECEPTION,
    ContradictionAnchor,
    GateDecision,
    ReactiveTurn,
    WarmthStretch,
    concurrent_warmth_deception,
    gate_negative_claim,
    preceding_trigger_refs,
)

SPECIALIST_MODELS_ENV = "BEHAVIORAL_SPECIALIST_MODELS_JSON"
NLI_BASELINE_ENV = "BEHAVIORAL_NLI_BASELINE_MODEL"
LEXICON_ENV = "BEHAVIORAL_LEXICON_JSON"

NLI_BENIGN_LABELS = frozenset({"neutral", "entailment", "benign"})
DEFAULT_DISAGREEMENT_THRESHOLD = 0.5

UNPROMOTED = False
NOT_ASSESSED = "not_assessed"


def _fingerprint(value: object) -> str:
    """Stable fingerprint of derived metadata; never hashes original source bytes."""
    return hashlib.sha256(
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            default=lambda o: o.model_dump(mode="json") if hasattr(o, "model_dump") else str(o),
        ).encode()
    ).hexdigest()


# ---------------------------------------------------------------------------
# Layer 2: pluggable small-model runner interface.
# ---------------------------------------------------------------------------


class ModelScores(BaseModel):
    """Per-label scores from one small model; every model keeps its own scores."""

    model_config = ConfigDict(extra="forbid", strict=True)

    model: str = Field(min_length=1)
    scores: dict[str, float] = Field(default_factory=dict)
    raw: dict | None = None


class SmallModelRunner(Protocol):
    """Pluggable small-model classifier: text + candidate labels -> per-label scores."""

    def run(self, text: str, candidate_labels: list[str]) -> ModelScores:
        """Classify ``text`` against ``candidate_labels``; return per-label scores."""
        ...  # pragma: no cover - interface contract


class HFAdapter:
    """Local HuggingFace zero-shot classifier adapter.

    ``transformers`` is lazy-imported inside :meth:`run` so importing this module
    never requires the neural stack (it lives in the optional ``neural`` extra).
    """

    def __init__(self, model_id: str, device: str = "cpu"):
        self.model_id = model_id
        self.device = device
        self._pipe = None

    def run(self, text: str, candidate_labels: list[str]) -> ModelScores:
        if self._pipe is None:
            from transformers import pipeline  # type: ignore[import-not-found]

            self._pipe = pipeline("zero-shot-classification", model=self.model_id, device=self.device)
        out = self._pipe(text, candidate_labels)
        scores = {str(label): float(score) for label, score in zip(out["labels"], out["scores"])}
        return ModelScores(model=self.model_id, scores=scores, raw=dict(out))


class HTTPAdapter:
    """Adapter for a locally served inference endpoint (model lives outside this repo)."""

    def __init__(
        self,
        base_url: str,
        model: str,
        client: httpx.Client | None = None,
        path: str = "/classify",
        timeout: float = 30.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.path = path
        self._client = client
        self.timeout = timeout

    @property
    def url(self) -> str:
        return self.base_url + self.path

    @property
    def client(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(timeout=self.timeout)
        return self._client

    def close(self) -> None:
        if self._client is not None:
            self._client.close()

    def __enter__(self) -> "HTTPAdapter":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def run(self, text: str, candidate_labels: list[str]) -> ModelScores:
        payload = {"model": self.model, "text": text, "candidate_labels": list(candidate_labels)}
        response = self.client.post(self.url, json=payload)
        response.raise_for_status()
        data = response.json()
        scores: dict[str, float] = {}
        if isinstance(data.get("scores"), dict):
            scores = {str(k): float(v) for k, v in data["scores"].items()}
        elif isinstance(data.get("scores"), list) and isinstance(data.get("labels"), list):
            scores = {str(k): float(v) for k, v in zip(data["labels"], data["scores"])}
        elif isinstance(data.get("label"), str) and "score" in data:
            scores = {data["label"]: float(data["score"])}
        return ModelScores(model=self.model, scores=scores, raw=data if isinstance(data, dict) else None)


def load_small_model_config(env: dict[str, str] | None = None) -> dict[str, object]:
    """Resolve Layer 2 configuration exclusively from environment variables.

    Returns ``{"specialists": {name: model_id}, "nli_baseline_model": str | None}``.
    """
    source = os.environ if env is None else env
    raw = (source.get(SPECIALIST_MODELS_ENV) or "").strip()
    specialists: dict[str, str] = {}
    if raw:
        try:
            specialists = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{SPECIALIST_MODELS_ENV} must be a JSON object") from exc
        if not isinstance(specialists, dict):
            raise ValueError(f"{SPECIALIST_MODELS_ENV} must be a JSON object")
    nli = (source.get(NLI_BASELINE_ENV) or "").strip() or None
    return {"specialists": specialists, "nli_baseline_model": nli}


# ---------------------------------------------------------------------------
# Layer 1: lexical hints (configurable lexicon; never standalone annotations).
# ---------------------------------------------------------------------------


def load_lexicon(env: dict[str, str] | None = None) -> list[str]:
    """Load the configurable lexicon from ``BEHAVIORAL_LEXICON_JSON`` (default empty)."""
    source = os.environ if env is None else env
    raw = (source.get(LEXICON_ENV) or "").strip()
    if not raw:
        return []
    try:
        terms = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{LEXICON_ENV} must be a JSON array of strings") from exc
    if not isinstance(terms, list):
        raise ValueError(f"{LEXICON_ENV} must be a JSON array of strings")
    return [str(t).strip() for t in terms if str(t).strip()]


def run_lexical_layer(text: str, lexicon: list[str]) -> list[str]:
    """Emit hint strings for lexicon matches in ``text``.

    Hints are screening signals only -- they are never emitted as standalone
    behavioral annotations.
    """
    lowered = text.casefold()
    hints: list[str] = []
    seen: set[str] = set()
    for term in lexicon:
        key = term.casefold()
        if key and key in lowered and key not in seen:
            seen.add(key)
            hints.append(term)
    return hints


# ---------------------------------------------------------------------------
# Layer 2: small models (specialist scores and NLI baseline kept separate).
# ---------------------------------------------------------------------------


def compute_disagreement(
    specialist_scores: dict[str, ModelScores],
    nli_scores: ModelScores | None,
    *,
    threshold: float = DEFAULT_DISAGREEMENT_THRESHOLD,
) -> bool:
    """Explicit disagreement flag.

    A specialist fires above threshold while the NLI baseline says neutral /
    benign (or vice versa). Every model's raw scores stay separate -- nothing is
    averaged or overwritten into a single synthetic confidence.
    """
    specialist_fires = any(
        score > threshold
        for scores in specialist_scores.values()
        for score in scores.scores.values()
    )
    if nli_scores is None or not nli_scores.scores:
        return specialist_fires
    top_label, top_score = max(nli_scores.scores.items(), key=lambda kv: kv[1], default=(None, 0.0))
    if specialist_fires and top_score > threshold and top_label in NLI_BENIGN_LABELS:
        return True
    if (not specialist_fires) and top_score > threshold and top_label not in NLI_BENIGN_LABELS:
        return True
    return False


def run_small_model_layer(
    text: str,
    *,
    runners: dict[str, SmallModelRunner],
    specialist_labels: dict[str, list[str]],
    nli_runner: SmallModelRunner | None = None,
    nli_labels: list[str] | None = None,
    disagreement_threshold: float = DEFAULT_DISAGREEMENT_THRESHOLD,
) -> tuple[dict[str, ModelScores], ModelScores | None, bool]:
    """Run every configured specialist classifier plus the NLI baseline.

    Returns ``(specialist_scores, nli_baseline_scores, disagreement_flag)`` with
    each model's scores preserved separately.
    """
    specialist_scores: dict[str, ModelScores] = {}
    for name, runner in runners.items():
        labels = specialist_labels.get(name, ["negative", "benign"])
        specialist_scores[name] = runner.run(text, list(labels))

    nli_scores: ModelScores | None = None
    if nli_runner is not None:
        nli_scores = nli_runner.run(text, nli_labels or ["entailment", "contradiction", "neutral"])

    disagreement = compute_disagreement(specialist_scores, nli_scores, threshold=disagreement_threshold)
    return specialist_scores, nli_scores, disagreement


# ---------------------------------------------------------------------------
# Layer 2.5: decision-model cross-check.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DecisionCrossCheck:
    """Outcome of running Slot 1-3 fixed-choice questions through the router."""

    ran: bool
    slot_results: dict[str, DecisionResult]
    disagreement: bool
    tiebreak_used: bool = False


@dataclass(frozen=True)
class GateEvaluation:
    """Outcome of the Layer 3 gates plus reactive-trigger lookback refs."""

    decisions: list[GateDecision]
    trigger_refs: list[RevisionRef] = field(default_factory=list)


def run_decision_layer(
    router: DecisionRouter,
    *,
    stretch_text: str,
    decision_questions: dict[str, object] | None = None,
    disagreement: bool = False,
    allow_tiebreak: bool = False,
) -> DecisionCrossCheck:
    """Run fixed-choice Slot 1-3 questions through the 3-tier router.

    ``decision_questions`` maps a question key to a :class:`SlotQuestion`.
    When none are supplied, the built-in :func:`slot_templates` are used.
    ``allow_tiebreak`` gates the paid ``tiebreak_or`` tier -- it is never an
    automatic fallback.
    """
    questions = decision_questions or _flatten_templates(slot_templates())
    slot_results: dict[str, DecisionResult] = {}
    tiebreak_used = False
    for key, question in questions.items():
        result = router.decide(
            question.slot,
            question.question,
            list(question.choices),
            state=stretch_text,
            allow_tiebreak=allow_tiebreak and disagreement,
        )
        if result.tier == TIEBREAK_OR:
            tiebreak_used = True
        slot_results[key] = result
    return DecisionCrossCheck(
        ran=bool(questions),
        slot_results=slot_results,
        disagreement=disagreement,
        tiebreak_used=tiebreak_used,
    )


def _flatten_templates(templates: dict[int, dict[str, object]]) -> dict[str, object]:
    flat: dict[str, object] = {}
    for _slot, questions in templates.items():
        for key, question in questions.items():
            flat[f"slot{question.slot}.{key}"] = question
    return flat


# ---------------------------------------------------------------------------
# Layer 3: ontology anti-noise gates (imported from ontology_gates).
# ---------------------------------------------------------------------------


def run_ontology_gates(
    *,
    candidate_type: str | None = None,
    anchor_scope: str | None = None,
    contradiction_anchor_refs: list[RevisionRef] | None = None,
    warmth: WarmthStretch | None = None,
    anchors: list[ContradictionAnchor] | None = None,
    warmth_window_hours: tuple[int, int] | None = None,
    reactive: ReactiveTurn | None = None,
    prior_turns: list[ReactiveTurn] | None = None,
    lookback_turns: tuple[int, int] | None = None,
    lookback_hours: int | None = None,
) -> GateEvaluation:
    """Evaluate all applicable Layer 3 gates over explicit inputs.

    Negative claims (Gaslighting / Deception) are hard-gated; warmth/deception
    co-occurrence and reactive-trigger lookback run whenever their inputs are
    provided. Returns the gate decisions plus any reactive-trigger lookback
    refs.
    """

    decisions: list[GateDecision] = []
    trigger_refs: list[RevisionRef] = []

    if candidate_type is not None:
        decisions.append(
            gate_negative_claim(
                candidate_type,
                anchor_scope=anchor_scope if anchor_scope is not None else "1",
                contradiction_anchor_refs=contradiction_anchor_refs or [],
            )
        )

    if warmth is not None:
        decisions.append(
            concurrent_warmth_deception(
                warmth,
                anchors=anchors or [],
                window_hours=warmth_window_hours or (24, 48),
            )
        )

    if reactive is not None:
        trigger_refs = preceding_trigger_refs(
            reactive,
            prior_turns=prior_turns or [],
            lookback_turns=lookback_turns or (4, 10),
            lookback_hours=lookback_hours if lookback_hours is not None else 24,
        )

    return GateEvaluation(decisions=decisions, trigger_refs=trigger_refs)


# ---------------------------------------------------------------------------
# Layer 4: typed intermediate candidate records.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BehavioralContext:
    """Server-resolved scope and pins for one behavioral analysis operation."""

    matter_ref: str
    container_ref: str
    package_ref: str
    generation_ref: RevisionRef
    snapshot_ref: RevisionRef
    run_ref: RevisionRef
    author_ref: RevisionRef
    conversation_ref: RevisionRef
    statement_time_ref: RevisionRef | None = None


@dataclass(frozen=True)
class ModelReceipt:
    """Separate receipt for every model call (never merged into a confidence score)."""

    tier: str | None
    model: str
    slot: int | None = None
    question: str | None = None
    choice: str | None = None
    latency_ms: float | None = None


@dataclass(frozen=True)
class PipelineResult:
    """Complete output of one pipeline run; candidates are never promoted here."""

    stretch_id: str
    text: str
    lexical_hints: list[str]
    specialist_scores: dict[str, ModelScores]
    nli_baseline_scores: ModelScores | None
    disagreement_flag: bool
    decision_cross_check: DecisionCrossCheck | None
    gate_decisions: list[GateDecision]
    span_verdict: str | None
    records: list = field(default_factory=list)
    evidence_promoted: bool = UNPROMOTED
    factual_status: str = NOT_ASSESSED
    model_receipts: list[ModelReceipt] = field(default_factory=list)
    trigger_refs: list[RevisionRef] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def _envelope(
    context: BehavioralContext,
    span_ref: RevisionRef,
    item_id: str,
    payload: dict,
    statement_time_ref: RevisionRef | None = None,
    additional_input_refs: list[RevisionRef] | None = None,
) -> dict:
    """Build the intermediate envelope around a typed payload."""
    statement_time_ref = statement_time_ref or context.statement_time_ref
    return {
        "item_id": item_id,
        "revision_id": item_id + "@" + _fingerprint(
            {"item_id": item_id, "payload": payload, "snapshot": context.snapshot_ref.item_id}
        ),
        "matter_ref": context.matter_ref,
        "container_ref": context.container_ref,
        "temporal": {
            "knowledge_snapshot_ref": context.snapshot_ref,
            "statement_time_refs": [statement_time_ref] if statement_time_ref else [],
        },
        "provenance": {
            "origin": "ai_proposal",
            "author_ref": context.author_ref,
            "source_span_refs": [span_ref],
            "input_revision_refs": list(additional_input_refs or []),
            "run_ref": context.run_ref,
        },
        "review_state": "candidate",
        "sensitivity": "case_sensitive",
        **payload,
    }


def _span_ref(context: BehavioralContext, turn_id: str, start: int, end: int) -> RevisionRef:
    return RevisionRef(
        item_id=f"source_span:{context.snapshot_ref.item_id}:{turn_id}:{start}:{end}",
        revision_id=f"source_span@{_fingerprint({'turn': turn_id, 'start': start, 'end': end})}",
    )


def build_observation_record(
    context: BehavioralContext,
    *,
    turn_ref: RevisionRef,
    actor_ref: RevisionRef,
    described_conduct: str,
    knowledge_basis: str = "recorded_communication",
    start: int = 0,
    end: int | None = None,
) -> object:
    """Build one ``behavior_observation`` intermediate record (a description, not a diagnosis)."""

    if end is None:
        end = start + 1
    span_ref = _span_ref(context, turn_ref.item_id, start, end)
    payload = {
        "type": "behavior_observation",
        "account_statement_refs": [turn_ref],
        "actor_refs": [actor_ref],
        "described_conduct": described_conduct,
        "knowledge_basis": knowledge_basis,
        "context_span_refs": [span_ref],
    }
    data = _envelope(context, span_ref, f"obs:{turn_ref.item_id}:{start}", payload, turn_ref)
    return parse_intermediate_record(data)


def build_hypothesis_record(
    context: BehavioralContext,
    *,
    definition_ref: RevisionRef,
    proposition: str,
    episode_refs: list[RevisionRef] | None = None,
    coverage_receipt_ref: RevisionRef,
    comparison_population: str,
    selection_method: str,
    alternative_explanations: list[str],
    disconfirmation_tests: list[str],
    evaluation: str = "untested",
) -> object:
    """Build one ``pattern_hypothesis`` intermediate record."""

    span_ref = RevisionRef(
        item_id=f"hyp_span:{context.snapshot_ref.item_id}",
        revision_id=f"hyp_span@{_fingerprint({'proposition': proposition})}",
    )
    payload = {
        "type": "pattern_hypothesis",
        "definition_ref": definition_ref,
        "proposition": proposition,
        "episode_refs": episode_refs or [],
        "evidence_relation_refs": [],
        "counterexample_refs": [],
        "coverage_receipt_ref": coverage_receipt_ref,
        "comparison_population": comparison_population,
        "selection_method": selection_method,
        "alternative_explanations": alternative_explanations,
        "disconfirmation_tests": disconfirmation_tests,
        "evaluation": evaluation,
        "context_span_refs": [span_ref],
    }
    data = _envelope(context, span_ref, f"hyp:{definition_ref.item_id}", payload)
    return parse_intermediate_record(data)


# ---------------------------------------------------------------------------
# Layer 4.5: post-LLM span-grounding verifier (Slot 3).
# ---------------------------------------------------------------------------


def run_span_verifier(
    router: DecisionRouter,
    *,
    claim_span: str,
    source_text: str,
    allow_tiebreak: bool = False,
) -> str | None:
    """Run Slot 3 span grounding: literally_supported / overstated / unsupported.

    Returns the verified choice, or None when the router produced no valid answer.
    """

    template = slot_templates()[3]["span_support"]
    import json
    question = template.question
    result = router.decide(
        template.slot,
        question,
        list(template.choices),
        state=json.dumps({"claim": claim_span, "source": source_text}),
        allow_tiebreak=allow_tiebreak,
    )
    if DecisionRouter.is_valid_choice(result.choice, list(template.choices)):
        return result.choice
    return None


# ---------------------------------------------------------------------------
# Orchestrator: the 4-layer (+ 4.5) pipeline.
# ---------------------------------------------------------------------------


class BehavioralPipeline:
    """Runs the 4-layer behavioral analysis over one exact source stretch."""

    def __init__(
        self,
        *,
        router: DecisionRouter,
        runners: dict[str, SmallModelRunner],
        specialist_labels: dict[str, list[str]] | None = None,
        nli_runner: SmallModelRunner | None = None,
        nli_labels: list[str] | None = None,
        lexicon: list[str] | None = None,
        context: BehavioralContext | None = None,
        allow_tiebreak: bool = False,
        disagreement_threshold: float = DEFAULT_DISAGREEMENT_THRESHOLD,
    ):
        self.router = router
        self.runners = dict(runners)
        self.specialist_labels = dict(specialist_labels or {})
        self.nli_runner = nli_runner
        self.nli_labels = nli_labels or ["entailment", "contradiction", "neutral"]
        self.lexicon = list(lexicon or [])
        self.context = context
        self.allow_tiebreak = allow_tiebreak
        self.disagreement_threshold = disagreement_threshold

    def run(
        self,
        *,
        stretch_id: str,
        text: str,
        turn_ref: RevisionRef,
        actor_ref: RevisionRef,
        ordinal: int = 0,
        occurred_at: str | None = None,
        statement_time_ref: RevisionRef | None = None,
        context: BehavioralContext | None = None,
        anchors: list[ContradictionAnchor] | None = None,
        prior_turns: list[ReactiveTurn] | None = None,
        warmth: WarmthStretch | None = None,
        claim_span: str | None = None,
        source_text: str | None = None,
        allow_tiebreak: bool | None = None,
        candidate_type: str | None = None,
        anchor_scope: str | None = None,
    ) -> PipelineResult:
        """Run all layers over one stretch and return the typed result."""

        context = context or self.context
        lexical_hints = run_lexical_layer(text, self.lexicon)

        specialist_scores, nli_scores, disagreement = run_small_model_layer(
            text,
            runners=self.runners,
            specialist_labels=self.specialist_labels,
            nli_runner=self.nli_runner,
            nli_labels=self.nli_labels,
            disagreement_threshold=self.disagreement_threshold,
        )

        cross_check = run_decision_layer(
            self.router,
            stretch_text=text,
            disagreement=disagreement,
            allow_tiebreak=self.allow_tiebreak if allow_tiebreak is None else allow_tiebreak,
        )

        gate_eval = run_ontology_gates(
            candidate_type=candidate_type,
            anchor_scope=anchor_scope,
            contradiction_anchor_refs=anchors and [a.ref for a in anchors] or [],
            warmth=warmth,
            anchors=anchors,
            reactive=ReactiveTurn(
                ref=turn_ref, turn_ref=turn_ref, occurred_at=occurred_at or "", ordinal=ordinal
            )
            if occurred_at and prior_turns is not None
            else None,
            prior_turns=prior_turns or [],
        )
        gate_decisions = gate_eval.decisions
        trigger_refs = gate_eval.trigger_refs

        records: list = []
        receipts: list[ModelReceipt] = []
        for key, result in cross_check.slot_results.items():
            receipts.append(
                ModelReceipt(
                    tier=result.tier,
                    model=result.model,
                    slot=result.slot,
                    question=result.question,
                    choice=result.choice,
                    latency_ms=result.latency_ms,
                )
            )

        span_verdict: str | None = None
        if claim_span is not None and source_text is not None:
            span_verdict = run_span_verifier(
                self.router,
                claim_span=claim_span,
                source_text=source_text,
                allow_tiebreak=self.allow_tiebreak if allow_tiebreak is None else allow_tiebreak,
            )
            if span_verdict is not None:
                receipts.append(
                    ModelReceipt(
                        tier="span_verifier",
                        model=self.router.config.bulk_free_model,
                        slot=3,
                        question="span_support",
                        choice=span_verdict,
                    )
                )

        if context is not None and span_verdict == "literally_supported" and claim_span and source_text and claim_span in source_text:
            start = source_text.index(claim_span)
            records.append(
                build_observation_record(
                    context,
                    turn_ref=turn_ref,
                    actor_ref=actor_ref,
                    described_conduct=claim_span,
                    start=start,
                    end=start + len(claim_span),
                )
            )

        return PipelineResult(
            stretch_id=stretch_id,
            text=text,
            lexical_hints=lexical_hints,
            specialist_scores=specialist_scores,
            nli_baseline_scores=nli_scores,
            disagreement_flag=disagreement,
            decision_cross_check=cross_check,
            gate_decisions=gate_decisions,
            span_verdict=span_verdict,
            records=records,
            evidence_promoted=UNPROMOTED,
            factual_status=NOT_ASSESSED,
            model_receipts=receipts,
            trigger_refs=trigger_refs,
        )
