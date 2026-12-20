"""Unit tests for the 4-layer behavioral pipeline + 3-tier System One router.

Every test runs offline: LiteLLM calls go through :class:`httpx.MockTransport`
and small models are faked. No network, no model weights, no SurrealDB writes,
no hardcoded endpoints or models.
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta

import httpx
import pytest

from server.contracts.intermediate_graph import RevisionRef

from server.analysis.behavioral.calibration import (
    APPROVED_DATASETS,
    StretchFixture,
    BenchmarkReport,
    MissEntry,
    TaskMetrics,
    approved_datasets,
    run_benchmark,
)
from server.analysis.behavioral.decision_router import (
    BULK_FREE,
    TIEBREAK_OR,
    VERIFY_CHEAP,
    DecisionRouter,
    RouterConfig,
    RouterConfigError,
    load_router_config,
    slot_templates,
)
from server.analysis.behavioral.ontology_gates import (
    CONCURRENT_WARMTH_DECEPTION,
    ContradictionAnchor,
    GateDecision,
    ReactiveTurn,
    WarmthStretch,
    UNANCHORED_CLAIM_CANDIDATE,
    concurrent_warmth_deception,
    gate_negative_claim,
    preceding_trigger_refs,
)
from server.analysis.behavioral.pipeline import (
    BehavioralContext,
    BehavioralPipeline,
    DecisionCrossCheck,
    GateEvaluation,
    ModelReceipt,
    ModelScores,
    PipelineResult,
    SmallModelRunner,
    compute_disagreement,
    load_lexicon,
    load_small_model_config,
    run_decision_layer,
    run_lexical_layer,
    run_ontology_gates,
    run_small_model_layer,
    run_span_verifier,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def ref(item_id: str = "item", revision_id: str = "rev@1") -> RevisionRef:
    return RevisionRef(item_id=item_id, revision_id=revision_id)


def iso(hours_offset: float) -> str:
    return (datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(hours=hours_offset)).isoformat()


def base_context() -> BehavioralContext:
    return BehavioralContext(
        matter_ref="matter:1",
        container_ref="container:1",
        package_ref="package:1",
        generation_ref=ref("gen:1", "gen:1@1"),
        snapshot_ref=ref("snap:1", "snap:1@1"),
        run_ref=ref("run:1", "run:1@1"),
        author_ref=ref("author:1", "author:1@1"),
        conversation_ref=ref("conv:1", "conv:1@1"),
    )


ROUTER_ENV = {
    "LITELLM_BASE_URL": "http://litellm.test/v1",
    "LITELLM_API_KEY": "test-key",
    "DECISION_BULK_FREE_MODEL": "bulk-free-model",
    "DECISION_VERIFY_CHEAP_MODEL": "verify-cheap-model",
    "DECISION_TIEBREAK_OR_MODEL": "tiebreak-model",
}


@pytest.fixture
def router_cfg(monkeypatch):
    for key, value in ROUTER_ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("DECISION_TIEBREAK_OR_MAX_CALLS", raising=False)
    monkeypatch.delenv("DECISION_ROUTER_TIMEOUT", raising=False)
    return load_router_config()


class ScriptedRouter:
    """Router backed by a scripted httpx.MockTransport. Scripts consumed in call order."""

    def __init__(self, cfg: RouterConfig, scripts: list[dict]):
        calls: list = []

        class Handler:
            def handle_request(self, request: httpx.Request) -> httpx.Response:
                calls.append(request)
                index = min(len(calls) - 1, len(scripts) - 1)
                script = scripts[index] if scripts else {"choice": "no_decision"}
                return httpx.Response(
                    script.get("status", 200),
                    json=script.get("json", script),
                )

        self.router = DecisionRouter(cfg, client=httpx.Client(transport=Handler()))
        self.calls = calls


# ---------------------------------------------------------------------------
# 1. Config-driven 3-tier System One router
# ---------------------------------------------------------------------------

class TestDecisionRouterConfig:
    def test_config_resolves_only_from_env_no_hardcoded_defaults(self, monkeypatch):
        for key in list(ROUTER_ENV):
            monkeypatch.delenv(key, raising=False)
        monkeypatch.delenv("DECISION_TIEBREAK_OR_MAX_CALLS", raising=False)
        monkeypatch.delenv("DECISION_ROUTER_TIMEOUT", raising=False)
        with pytest.raises(RouterConfigError):
            load_router_config()

        monkeypatch.setenv("LITELLM_BASE_URL", "http://custom.litellm/v1")
        monkeypatch.setenv("LITELLM_API_KEY", "sk-test-999")
        monkeypatch.setenv("DECISION_BULK_FREE_MODEL", "nim-nemotron-decision-8b")
        monkeypatch.setenv("DECISION_VERIFY_CHEAP_MODEL", "gemini-flash-lite")
        monkeypatch.setenv("DECISION_TIEBREAK_OR_MODEL", "clef-span-02")
        monkeypatch.setenv("DECISION_TIEBREAK_OR_MAX_CALLS", "2")
        cfg = load_router_config()
        assert cfg.base_url == "http://custom.litellm/v1"
        assert cfg.api_key == "sk-test-999"
        assert cfg.bulk_free_model == "nim-nemotron-decision-8b"
        assert cfg.verify_cheap_model == "gemini-flash-lite"
        assert cfg.tiebreak_or_model == "clef-span-02"
        assert cfg.tiebreak_or_max_calls == 2

    def test_missing_bulk_free_model_fails(self, monkeypatch):
        monkeypatch.setenv("LITELLM_BASE_URL", "http://litellm.test/v1")
        monkeypatch.setenv("DECISION_BULK_FREE_MODEL", "")
        with pytest.raises(RouterConfigError, match="DECISION_BULK_FREE_MODEL"):
            load_router_config()


class TestDecisionRouterRouting:
    def test_bulk_free_answers_directly(self, router_cfg):
        sr = ScriptedRouter(router_cfg, [{"choice": "explicit_agreement"}])
        choices = ["explicit_agreement", "explicit_refusal", "polite_signoff_or_ack", "no_decision"]
        result = sr.router.decide(1, "what is the outcome?", choices)
        assert result.tier == BULK_FREE
        assert result.model == "bulk-free-model"
        assert result.choice == "explicit_agreement"
        assert result.escalated_from is None
        assert sr.router.call_count(BULK_FREE) == 1
        assert len(sr.calls) == 1
        assert sr.calls[0].url.path == "/v1/systemone"

    def test_fallback_on_unclear_to_verify_cheap(self, router_cfg):
        sr = ScriptedRouter(router_cfg, [
            {"choice": "not_a_valid_choice"},   # bulk_free unclear
            {"choice": "explicit_refusal"},     # verify_cheap valid
        ])
        choices = ["explicit_agreement", "explicit_refusal", "polite_signoff_or_ack", "no_decision"]
        result = sr.router.decide(1, "unclear first", choices)
        assert result.tier == VERIFY_CHEAP
        assert result.choice == "explicit_refusal"
        assert result.escalated_from == BULK_FREE
        assert sr.router.call_count(BULK_FREE) == 1
        assert sr.router.call_count(VERIFY_CHEAP) == 1
        assert len(sr.calls) == 2

    def test_tiebreak_or_only_when_explicitly_allowed(self, router_cfg):
        sr = ScriptedRouter(router_cfg, [
            {"choice": "not_a_valid_choice"},   # bulk_free unclear
            {"choice": "not_a_valid_choice"},   # verify_cheap unclear
        ])
        choices = ["yes", "no"]
        result = sr.router.decide(1, "threat?", choices, allow_tiebreak=False)
        assert result.tier == VERIFY_CHEAP
        assert sr.router.call_count(TIEBREAK_OR) == 0
        assert len(sr.calls) == 2

    def test_tiebreak_or_used_when_allowed(self, router_cfg):
        sr = ScriptedRouter(router_cfg, [
            {"choice": "not_a_valid_choice"},   # bulk_free unclear
            {"choice": "not_a_valid_choice"},   # verify_cheap unclear
            {"choice": "yes"},                  # tiebreak_or valid (paid)
        ])
        choices = ["yes", "no"]
        result = sr.router.decide(1, "threat?", choices, allow_tiebreak=True)
        assert result.tier == TIEBREAK_OR
        assert result.choice == "yes"
        assert result.escalated_from == VERIFY_CHEAP
        assert sr.router.call_count(TIEBREAK_OR) == 1

    def test_tiebreak_or_budget_cap_blocks_paid_calls(self, monkeypatch):
        for key, value in ROUTER_ENV.items():
            monkeypatch.setenv(key, value)
        monkeypatch.setenv("DECISION_TIEBREAK_OR_MAX_CALLS", "1")
        monkeypatch.setenv("DECISION_VERIFY_CHEAP_MODEL", "")
        cfg = load_router_config()
        sr = ScriptedRouter(cfg, [
            {"choice": "not_a_valid_choice"},   # bulk_free unclear (call 0)
            {"choice": "yes"},                  # tiebreak_or call 1 (paid, budget=1)
            {"choice": "not_a_valid_choice"},   # bulk_free unclear (call 2)
        ])
        choices = ["yes", "no"]
        result = sr.router.decide(1, "threat?", choices, allow_tiebreak=True)
        assert result.choice == "yes"
        assert sr.router.call_count(TIEBREAK_OR) == 1
        # Budget exhausted: next decide with allow_tiebreak raises before a paid call.
        with pytest.raises(ValueError, match="budget exhausted"):
            sr.router.decide(2, "threat again?", choices, allow_tiebreak=True)

    def test_case_insensitive_choice_matching(self, router_cfg):
        sr = ScriptedRouter(router_cfg, [{"choice": "EXPLICIT_AGREEMENT"}])
        choices = ["explicit_agreement", "explicit_refusal"]
        result = sr.router.decide(1, "q", choices)
        assert result.choice == "explicit_agreement"

    def test_unknown_tier_rejected(self, router_cfg):
        sr = ScriptedRouter(router_cfg, [{"choice": "yes"}])
        with pytest.raises(ValueError, match="unknown tier"):
            sr.router.ask(1, "q", ["yes", "no"], "bogus_tier")


class TestSlotTemplates:
    def test_templates_cover_slots_1_2_3(self):
        templates = slot_templates()
        assert set(templates) == {1, 2, 3}
        s1 = templates[1]
        assert set(s1) == {"interaction_class", "decision_outcome", "has_factual_commitment_or_event"}
        assert s1["interaction_class"].choices == [
            "routine_logistics", "cooperative_or_repair",
            "strained_or_frustrated", "overt_hostility_or_threat",
        ]
        assert s1["decision_outcome"].choices == [
            "explicit_agreement", "explicit_refusal",
            "polite_signoff_or_ack", "no_decision",
        ]
        assert s1["has_factual_commitment_or_event"].choices == ["yes", "no"]
        s2 = templates[2]
        assert set(s2) == {"overt_vs_frustration_vs_logistics", "explicit_threat_or_demand", "sarcasm_quote_or_reactive_distress"}
        assert s2["sarcasm_quote_or_reactive_distress"].choices == ["sarcasm", "quote", "reactive_distress", "none"]
        s3 = templates[3]
        assert set(s3) == {"span_support", "episode_not_person"}
        assert s3["span_support"].choices == ["literally_supported", "overstated", "unsupported"]
        assert s3["episode_not_person"].choices == ["episode_conduct", "person_diagnosis"]

    def test_templates_are_copies(self):
        a = slot_templates()
        b = slot_templates()
        a[1]["interaction_class"].choices[0] = "mutated"
        assert b[1]["interaction_class"].choices[0] == "routine_logistics"


# ---------------------------------------------------------------------------
# Layer 1: lexical hints
# ---------------------------------------------------------------------------

class TestLexicalLayer:
    def test_run_lexical_layer_emits_hints(self):
        hints = run_lexical_layer(
            "You're imagining things. I never said that. Let's talk about the pickup schedule.",
            ["you're imagining things", "i never said that", "pickup schedule"],
        )
        assert "you're imagining things" in hints
        assert "i never said that" in hints
        assert "pickup schedule" in hints

    def test_lexical_hints_case_insensitive_and_deduped(self):
        hints = run_lexical_layer("Blah BLAH blah", ["blah", "Blah"])
        assert hints == ["blah"]

    def test_lexical_hints_empty_on_no_match(self):
        assert run_lexical_layer("completely unrelated text", ["gaslighting"]) == []

    def test_load_lexicon_default_empty(self, monkeypatch):
        monkeypatch.delenv("BEHAVIORAL_LEXICON_JSON", raising=False)
        assert load_lexicon() == []


# ---------------------------------------------------------------------------
# Layer 2: small models, separate scores, disagreement
# ---------------------------------------------------------------------------

class FakeRunner:
    def __init__(self, scores: dict[str, float], model: str = "fake-model"):
        self.scores = dict(scores)
        self.model = model
        self.calls: list[tuple[str, list[str]]] = []

    def run(self, text: str, candidate_labels: list[str]) -> ModelScores:
        self.calls.append((text, list(candidate_labels)))
        return ModelScores(model=self.model, scores=dict(self.scores))


class TestSmallModelLayer:
    def test_specialist_and_nli_scores_kept_separate(self):
        specialist = FakeRunner({"gaslighting": 0.9, "benign": 0.1})
        nli = FakeRunner({"neutral": 0.8, "contradiction": 0.2}, model="deberta-nli")
        spec, nli_scores, disagreement = run_small_model_layer(
            "You're imagining things.",
            runners={"gaslighting_specialist": specialist},
            specialist_labels={"gaslighting_specialist": ["gaslighting", "benign"]},
            nli_runner=nli,
            nli_labels=["entailment", "contradiction", "neutral"],
        )
        assert spec["gaslighting_specialist"].scores == {"gaslighting": 0.9, "benign": 0.1}
        assert nli_scores.scores == {"neutral": 0.8, "contradiction": 0.2}
        # Never averaged: each model keeps its own dict object.
        assert spec["gaslighting_specialist"].scores is not nli_scores.scores
        assert specialist.calls[0][1] == ["gaslighting", "benign"]
        assert nli.calls[0][1] == ["entailment", "contradiction", "neutral"]

    def test_run_small_model_layer_without_nli(self):
        specialist = FakeRunner({"gaslighting": 0.4})
        spec, nli_scores, disagreement = run_small_model_layer(
            "text", runners={"s": specialist}, specialist_labels={"s": ["gaslighting", "benign"]}
        )
        assert nli_scores is None


class TestDisagreement:
    def test_disagreement_specialist_fires_nli_benign(self):
        assert compute_disagreement(
            {"s": ModelScores(model="s", scores={"gaslighting": 0.9})},
            ModelScores(model="nli", scores={"neutral": 0.85}),
        ) is True

    def test_disagreement_nli_flags_what_specialist_missed(self):
        assert compute_disagreement(
            {"s": ModelScores(model="s", scores={"gaslighting": 0.1})},
            ModelScores(model="nli", scores={"contradiction": 0.9}),
        ) is True

    def test_no_disagreement_when_both_benign(self):
        assert compute_disagreement(
            {"s": ModelScores(model="s", scores={"gaslighting": 0.1})},
            ModelScores(model="nli", scores={"neutral": 0.8}),
        ) is False

    def test_no_disagreement_when_both_flag(self):
        assert compute_disagreement(
            {"s": ModelScores(model="s", scores={"gaslighting": 0.9})},
            ModelScores(model="nli", scores={"contradiction": 0.9}),
        ) is False

    def test_custom_threshold(self):
        assert compute_disagreement(
            {"s": ModelScores(model="s", scores={"gaslighting": 0.6})},
            ModelScores(model="nli", scores={"neutral": 0.5}),
            threshold=0.7,
        ) is False


# ---------------------------------------------------------------------------
# Layer 3: ontology anti-noise gates
# ---------------------------------------------------------------------------

class TestNegativeClaimGate:
    def test_gaslighting_scope1_downgraded_to_unanchored(self):
        decision = gate_negative_claim("gaslighting", anchor_scope=1, contradiction_anchor_refs=[])
        assert decision.candidate_type == "gaslighting"
        assert decision.anchored is False
        assert decision.disposition == UNANCHORED_CLAIM_CANDIDATE
        assert "unanchored" in decision.reason

    def test_gaslighting_scope2_anchored(self):
        decision = gate_negative_claim(
            "gaslighting", anchor_scope=2, contradiction_anchor_refs=[ref("anchor:1")]
        )
        assert decision.disposition == "gaslighting"
        assert decision.anchored is True
        assert decision.anchor_refs == [ref("anchor:1")]

    def test_deception_scope3_anchored(self):
        decision = gate_negative_claim(
            "deception", anchor_scope=3, contradiction_anchor_refs=[ref("a:1"), ref("a:2")]
        )
        assert decision.disposition == "deception"
        assert decision.anchored is True

    def test_deception_scope1_with_refs_still_downgraded(self):
        decision = gate_negative_claim(
            "deception", anchor_scope=1, contradiction_anchor_refs=[ref("a:1")]
        )
        assert decision.disposition == UNANCHORED_CLAIM_CANDIDATE

    def test_scope_arriving_as_string_coerced(self):
        decision = gate_negative_claim("gaslighting", anchor_scope="2", contradiction_anchor_refs=[ref("a:1")])
        assert decision.disposition == "gaslighting"

    def test_non_gated_type_passthrough(self):
        decision = gate_negative_claim("routine_logistics", anchor_scope=1, contradiction_anchor_refs=[])
        assert decision.disposition == "routine_logistics"
        assert decision.anchored is True


class TestConcurrentWarmthDeception:
    def test_warmth_within_24_to_48h_of_anchor_flagged(self):
        warmth = WarmthStretch(
            ref=ref("warmth:1"), turn_ref=ref("turn:1"), occurred_at=iso(0), text="you're perfect"
        )
        anchors = [
            ContradictionAnchor(
                ref=ref("anchor:1"), turn_ref=ref("turn:2"), anchor_scope=2,
                statement="that never happened", occurred_at=iso(30),
            )
        ]
        decision = concurrent_warmth_deception(warmth, anchors=anchors, window_hours=(24, 48))
        assert decision.disposition == CONCURRENT_WARMTH_DECEPTION
        assert decision.anchored is True
        assert decision.anchor_refs == [ref("anchor:1")]

    def test_warmth_10h_from_anchor_outside_window_not_flagged(self):
        warmth = WarmthStretch(ref=ref("w"), turn_ref=ref("t"), occurred_at=iso(0), text="I love you")
        anchors = [
            ContradictionAnchor(ref=ref("a"), turn_ref=ref("t2"), anchor_scope=2, statement="x", occurred_at=iso(10))
        ]
        decision = concurrent_warmth_deception(warmth, anchors=anchors, window_hours=(24, 48))
        assert decision.disposition == "no_concurrent_anchor"
        assert decision.anchored is False
        assert decision.anchor_refs == []

    def test_warmth_60h_from_anchor_outside_window_not_flagged(self):
        warmth = WarmthStretch(ref=ref("w"), turn_ref=ref("t"), occurred_at=iso(0), text="I love you")
        anchors = [
            ContradictionAnchor(ref=ref("a"), turn_ref=ref("t2"), anchor_scope=2, statement="x", occurred_at=iso(60))
        ]
        decision = concurrent_warmth_deception(warmth, anchors=anchors, window_hours=(24, 48))
        assert decision.disposition == "no_concurrent_anchor"

    def test_both_episodes_preserved_symmetrically(self):
        warmth = WarmthStretch(ref=ref("w"), turn_ref=ref("t"), occurred_at=iso(0), text="I love you")
        anchors = [
            ContradictionAnchor(ref=ref("a"), turn_ref=ref("t2"), anchor_scope=2, statement="x", occurred_at=iso(36))
        ]
        decision = concurrent_warmth_deception(warmth, anchors=anchors, window_hours=(24, 48))
        assert "warmth" in decision.reason.lower()
        assert "anchor" in decision.reason.lower()


class TestPrecedingTriggerRefs:
    def test_lookback_returns_preceding_turns_in_band(self):
        reactive = ReactiveTurn(ref=ref("r"), turn_ref=ref("turn:10"), occurred_at=iso(100), ordinal=10)
        prior = [
            ReactiveTurn(ref=ref("p1"), turn_ref=ref("turn:5"), occurred_at=iso(90), ordinal=5),   # dist 5, 10h -> in
            ReactiveTurn(ref=ref("p2"), turn_ref=ref("turn:7"), occurred_at=iso(95), ordinal=7),   # dist 3 -> out (<4)
            ReactiveTurn(ref=ref("p3"), turn_ref=ref("turn:2"), occurred_at=iso(60), ordinal=2),   # dist 8, 40h -> out (>24h)
            ReactiveTurn(ref=ref("p4"), turn_ref=ref("turn:9"), occurred_at=iso(99), ordinal=9),   # dist 1 -> out (<4)
        ]
        refs = preceding_trigger_refs(reactive, prior_turns=prior, lookback_turns=(4, 10), lookback_hours=24)
        assert refs == [ref("p1")]

    def test_lookback_most_recent_first_and_capped(self):
        reactive = ReactiveTurn(ref=ref("r"), turn_ref=ref("turn:20"), occurred_at=iso(100), ordinal=20)
        prior = [
            ReactiveTurn(ref=ref(f"p{i}"), turn_ref=ref(f"turn:{i}"), occurred_at=iso(100 - (20 - i)), ordinal=i)
            for i in range(10, 20)  # ordinals 10..19, all within band (dist 1..10) and 0..10h
        ]
        refs = preceding_trigger_refs(reactive, prior_turns=prior, lookback_turns=(4, 10), lookback_hours=24, max_refs=3)
        # dist>=4: ordinals 10..16; most recent first -> 16, 15, 14 (capped at 3)
        assert refs == [ref("p16"), ref("p15"), ref("p14")]

    def test_lookback_empty_when_no_prior_turns(self):
        reactive = ReactiveTurn(ref=ref("r"), turn_ref=ref("turn:1"), occurred_at=iso(100), ordinal=1)
        assert preceding_trigger_refs(reactive, prior_turns=[]) == []


# ---------------------------------------------------------------------------
# Layer 4.5: post-LLM span-grounding verifier
# ---------------------------------------------------------------------------

class TestSpanVerifier:
    def test_span_verifier_returns_overstated(self, router_cfg):
        sr = ScriptedRouter(router_cfg, [{"choice": "overstated"}])
        verdict = run_span_verifier(
            sr.router, claim_span="he said X", source_text="he said Y"
        )
        assert verdict == "overstated"

    def test_span_verifier_returns_unsupported(self, router_cfg):
        sr = ScriptedRouter(router_cfg, [{"choice": "unsupported"}])
        verdict = run_span_verifier(
            sr.router, claim_span="he said X", source_text="he said Y"
        )
        assert verdict == "unsupported"

    def test_span_verifier_none_when_invalid(self, router_cfg):
        scripts = [{"choice": "no_decision"}] * 8 + [{"choice": "maybe_not_a_choice"}]
        sr = ScriptedRouter(router_cfg, scripts)
        verdict = run_span_verifier(
            sr.router, claim_span="he said X", source_text="he said Y"
        )
        assert verdict is None


# ---------------------------------------------------------------------------
# Layer 4: typed intermediate candidate records (unpromoted)
# ---------------------------------------------------------------------------

class TestPipelineRecords:
    def test_pipeline_emits_unpromoted_behavior_observation_record(self, router_cfg):
        scripts = [{"choice": "no_decision"}] * 8 + [{"choice": "literally_supported"}]
        sr = ScriptedRouter(router_cfg, scripts)
        specialist = FakeRunner({"gaslighting": 0.9})
        nli = FakeRunner({"neutral": 0.8})
        pipe = BehavioralPipeline(
            router=sr.router,
            runners={"gaslighting_specialist": specialist},
            specialist_labels={"gaslighting_specialist": ["gaslighting", "benign"]},
            nli_runner=nli,
            context=base_context(),
        )
        result = pipe.run(
            stretch_id="st1",
            text="You're imagining things, I never said that.",
            turn_ref=ref("turn:1"),
            actor_ref=ref("actor:1"),
            ordinal=0,
            occurred_at=iso(0),
            claim_span="You're imagining things",
            source_text="You're imagining things, I never said that.",
        )
        assert isinstance(result, PipelineResult)
        assert result.evidence_promoted is False
        assert result.factual_status == "not_assessed"
        assert len(result.records) == 1
        record = result.records[0]
        assert record.type == "behavior_observation"
        assert record.review_state == "candidate"
        assert record.account_statement_refs == [ref("turn:1")]
        assert record.actor_refs == [ref("actor:1")]
        assert "imagining" in record.described_conduct
        assert len(result.model_receipts) >= 1
        assert all(isinstance(r, ModelReceipt) for r in result.model_receipts)
        assert result.span_verdict == "literally_supported"

    def test_pipeline_preserves_disagreement_and_separate_scores(self, router_cfg):
        sr = ScriptedRouter(router_cfg, [{"choice": "no_decision"}])
        specialist = FakeRunner({"gaslighting": 0.9})
        nli = FakeRunner({"neutral": 0.85})
        pipe = BehavioralPipeline(
            router=sr.router,
            runners={"s": specialist},
            specialist_labels={"s": ["gaslighting", "benign"]},
            nli_runner=nli,
            context=base_context(),
        )
        result = pipe.run(
            stretch_id="st2",
            text="That conversation never happened.",
            turn_ref=ref("turn:2"),
            actor_ref=ref("actor:2"),
        )
        assert result.disagreement_flag is True
        assert result.specialist_scores["s"].scores == {"gaslighting": 0.9}
        assert result.nli_baseline_scores is not None
        assert result.nli_baseline_scores.scores == {"neutral": 0.85}
        assert result.specialist_scores["s"].scores is not result.nli_baseline_scores.scores

    def test_pipeline_decision_cross_check_uses_templates(self, router_cfg):
        sr = ScriptedRouter(router_cfg, [{"choice": "routine_logistics"}])
        pipe = BehavioralPipeline(router=sr.router, runners={}, context=base_context())
        result = pipe.run(
            stretch_id="st3", text="Let's meet at noon.",
            turn_ref=ref("turn:3"), actor_ref=ref("actor:3"),
        )
        assert isinstance(result.decision_cross_check, DecisionCrossCheck)
        assert result.decision_cross_check.ran is True

    def test_gate_evaluation_captures_trigger_refs(self):
        reactive = ReactiveTurn(ref=ref("r"), turn_ref=ref("turn:10"), occurred_at=iso(100), ordinal=10)
        prior = [
            ReactiveTurn(ref=ref("p1"), turn_ref=ref("turn:5"), occurred_at=iso(90), ordinal=5),
        ]
        evaluation = run_ontology_gates(
            candidate_type="gaslighting",
            anchor_scope=2,
            contradiction_anchor_refs=[ref("anchor:1")],
            reactive=reactive,
            prior_turns=prior,
        )
        assert isinstance(evaluation, GateEvaluation)
        assert evaluation.decisions[0].disposition == "gaslighting"
        assert evaluation.trigger_refs == [ref("p1")]


# ---------------------------------------------------------------------------
# Calibration harness
# ---------------------------------------------------------------------------

class TestCalibration:
    def test_per_task_metrics_and_per_miss_list(self):
        fixtures = [
            StretchFixture(dataset="CGA", stretch_id="cga-1", text="gaslighting stretch",
                           expected_labels=["gaslighting"]),
            StretchFixture(dataset="CGA", stretch_id="cga-2", text="neutral stretch",
                           expected_labels=[], is_neutral=True),
            StretchFixture(dataset="MELD", stretch_id="meld-1", text="threat stretch",
                           expected_labels=["threat"]),
        ]

        def predict(fixture):
            if fixture.stretch_id == "cga-1":
                return []                      # false negative
            if fixture.stretch_id == "cga-2":
                return ["gaslighting"]         # false positive on neutral
            if fixture.stretch_id == "meld-1":
                return ["threat"]              # correct
            return []

        report = run_benchmark(fixtures, predict_fn=predict)
        assert isinstance(report, BenchmarkReport)
        assert report.total_stretches == 3
        assert report.total_misses == 2

        cga = report.tasks["CGA"]
        assert cga.support == 2
        assert cga.true_positives == 0
        assert cga.false_positives == 1
        assert cga.false_negatives == 1
        assert cga.precision == 0.0
        assert cga.recall == 0.0
        assert cga.miss_count == 2

        meld = report.tasks["MELD"]
        assert meld.miss_count == 0
        assert meld.precision == 1.0
        assert meld.recall == 1.0

        types = {m.miss_type for m in report.overall_misses}
        assert types == {"false_negative", "false_positive"}
        assert all(isinstance(m, MissEntry) for m in report.overall_misses)
        assert report.clean_tasks == ["MELD"]

    def test_false_positive_rate_on_neutral_stretches(self):
        fixtures = [
            StretchFixture(dataset="lad-multiturn-adversarial", stretch_id="n1", text="n1",
                           expected_labels=[], is_neutral=True),
            StretchFixture(dataset="lad-multiturn-adversarial", stretch_id="n2", text="n2",
                           expected_labels=[], is_neutral=True),
            StretchFixture(dataset="lad-multiturn-adversarial", stretch_id="p1", text="p1",
                           expected_labels=["threat"]),
        ]

        def predict(fixture):
            return ["threat"] if fixture.stretch_id in {"n1", "p1"} else []

        report = run_benchmark(fixtures, predict_fn=predict)
        lad = report.tasks["lad-multiturn-adversarial"]
        # n1: expected [], predicted [threat] -> FP (miss). n2: correct. p1: correct.
        assert lad.miss_count == 1
        # FPR over neutral stretches: 1 FP out of 2 neutral = 0.5
        assert lad.fpr == 0.5
        assert lad.true_positives == 1
        assert lad.precision == 0.5

    def test_rejects_unapproved_dataset(self):
        with pytest.raises(ValueError, match="not an approved calibration dataset"):
            StretchFixture(dataset="not_approved", stretch_id="s1", text="x")

    def test_approved_datasets_are_the_five(self):
        assert approved_datasets() == APPROVED_DATASETS
        assert "CGA" in APPROVED_DATASETS
        assert "lad-multiturn-adversarial" in APPROVED_DATASETS
        assert "diplomacy_detection" in APPROVED_DATASETS
        assert "real_life_trial_deception" in APPROVED_DATASETS
        assert "MELD" in APPROVED_DATASETS
        assert len(APPROVED_DATASETS) == 5
