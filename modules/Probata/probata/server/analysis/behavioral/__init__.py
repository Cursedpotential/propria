"""4-layer behavioral analysis pipeline + 3-tier System One decision router.

All model routes, endpoints and credentials resolve from runtime config / env
vars. Nothing here is hardcoded. The package is a pure analysis client: no
SurrealDB writes, no persistence, no model weights. Model calls go through
injected/adapted transports so every layer runs offline in unit tests.

Layers:
  1. lexical hints (configurable lexicon, never standalone annotations)
  2. small models (pluggable SmallModelRunner; specialist + NLI baseline scores kept separate)
  2.5. decision-model cross-check (config-driven 3-tier LiteLLM /v1/systemone router)
  3. SurrealDB-flavored ontology anti-noise gates (pure over explicit inputs)
  4. typed intermediate candidate records (evidence_promoted=False, factual_status="not_assessed")
  4.5. post-LLM span-grounding verifier (Slot 3)
"""

from __future__ import annotations

__version__ = "task317-behavioral-decision-pipeline/v1"

from .calibration import BenchmarkReport, MissEntry, TaskMetrics, run_benchmark
from .decision_router import (
    BULK_FREE,
    TIEBREAK_OR,
    VERIFY_CHEAP,
    DecisionResult,
    DecisionRouter,
    RouterConfig,
    SlotQuestion,
    load_router_config,
    slot_templates,
)
from .ontology_gates import (
    ContradictionAnchor,
    GateDecision,
    ReactiveTurn,
    WarmthStretch,
    concurrent_warmth_deception,
    gate_negative_claim,
    preceding_trigger_refs,
)
from .pipeline import (
    BehavioralContext,
    BehavioralPipeline,
    HFAdapter,
    HTTPAdapter,
    ModelReceipt,
    ModelScores,
    PipelineResult,
    SmallModelRunner,
    load_small_model_config,
    run_decision_layer,
    run_lexical_layer,
    run_ontology_gates,
    run_small_model_layer,
    run_span_verifier,
)

__all__ = [
    "BULK_FREE",
    "TIEBREAK_OR",
    "VERIFY_CHEAP",
    "BehavioralContext",
    "BehavioralPipeline",
    "BenchmarkReport",
    "ContradictionAnchor",
    "GateDecision",
    "HFAdapter",
    "HTTPAdapter",
    "MissEntry",
    "ModelReceipt",
    "ModelScores",
    "PipelineResult",
    "ReactiveTurn",
    "RouterConfig",
    "SmallModelRunner",
    "TaskMetrics",
    "WarmthStretch",
    "concurrent_warmth_deception",
    "gate_negative_claim",
    "load_router_config",
    "load_small_model_config",
    "preceding_trigger_refs",
    "run_benchmark",
    "run_decision_layer",
    "run_lexical_layer",
    "run_ontology_gates",
    "run_small_model_layer",
    "run_span_verifier",
    "slot_templates",
]
