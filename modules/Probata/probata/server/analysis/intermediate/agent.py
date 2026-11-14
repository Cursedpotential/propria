"""Bounded LangGraph task selection inside the existing Temporal execution model."""

from __future__ import annotations

from typing import Literal, TypedDict

from pydantic import Field

from server.contracts.intermediate import CapturedInputSnapshot
from server.contracts.intermediate_extraction import ExtractionRecipe
from server.contracts.intermediate_graph import RevisionRef, StrictModel


class RoutingDecision(StrictModel):
    """A versioned small-model/operator task choice, never permission to discard source."""

    ref: RevisionRef
    input_snapshot_ref: RevisionRef
    selected_recipe_refs: list[RevisionRef] = Field(max_length=32)
    model_route: str | None = None
    prompt_ref: RevisionRef | None = None
    basis: str = Field(min_length=1)


class PlanRequest(StrictModel):
    """Reference-only planning input; includes no chat bodies or model credentials."""

    snapshot: CapturedInputSnapshot
    recipes: list[ExtractionRecipe] = Field(max_length=32)
    decision: RoutingDecision | None = None
    phase: Literal["context"] = "context"


class State(TypedDict, total=False):
    request: PlanRequest
    selected: list[ExtractionRecipe]
    result: dict


def plan_context(request: PlanRequest) -> dict:
    """Select typed extraction recipes with LangGraph; Temporal executes the operations.

    Inputs: exact captured generation, versioned task recipes and optional pinned
    routing result. Output: selected/deferred task references and preservation
    requirements. Effects: none, including no model calls or persistence. Pick
    for the bounded decision step; native parsers, chunking and ingestion remain
    upstream, and each downstream processing operation retains its own Activity.
    """
    from langgraph.graph import END, START, StateGraph

    def validate(state: State) -> State:
        """Check recipe scope and the decision's exact input revision; no side effects."""
        data = state["request"]
        keys = [(r.ref.item_id, r.ref.revision_id) for r in data.recipes]
        if len(keys) != len(set(keys)):
            raise ValueError("Duplicate extraction recipe revision")
        if any(r.phase != "context" or r.intent == "new_analysis" for r in data.recipes):
            raise ValueError("Context agent cannot select a new analytical operation")
        if data.decision:
            if data.decision.input_snapshot_ref != data.snapshot.ref:
                raise ValueError("Routing decision belongs to a different captured input set")
            selected = {(r.item_id, r.revision_id) for r in data.decision.selected_recipe_refs}
            if selected - set(keys):
                raise ValueError("Routing decision selected a recipe outside the installed task set")
        return {}

    def select(state: State) -> State:
        """Apply a pinned routing result or retain all explicitly supplied tasks; no model call."""
        data = state["request"]
        selected = (
            set((r.item_id, r.revision_id) for r in data.decision.selected_recipe_refs) if data.decision else None
        )
        return {
            "selected": [r for r in data.recipes if selected is None or (r.ref.item_id, r.ref.revision_id) in selected]
        }

    def emit(state: State) -> State:
        """Emit a bounded handoff; deferred tasks never remove loaded context or tangible works."""
        data, selected = state["request"], state["selected"]
        selected_keys = {(r.ref.item_id, r.ref.revision_id) for r in selected}
        return {
            "result": {
                "contract": "intermediate-context-plan-v1",
                "phase": "context",
                "snapshot_ref": data.snapshot.ref.model_dump(),
                "generation_ref": data.snapshot.generation_ref.model_dump(),
                "routing_ref": data.decision.ref.model_dump() if data.decision else None,
                "selected_recipe_refs": [r.ref.model_dump() for r in selected],
                "deferred_recipe_refs": [
                    r.ref.model_dump() for r in data.recipes if (r.ref.item_id, r.ref.revision_id) not in selected_keys
                ],
                "preserve_loaded_context": True,
                "recover_tangible_works": True,
                "execution_authority": "existing_go_temporal_activities",
                "model_calls": 0,
                "evidence_promoted": False,
            }
        }

    graph = StateGraph(State)
    graph.add_node("validate", validate)
    graph.add_node("select", select)
    graph.add_node("emit", emit)
    graph.add_edge(START, "validate")
    graph.add_edge("validate", "select")
    graph.add_edge("select", "emit")
    graph.add_edge("emit", END)
    return graph.compile().invoke({"request": request}, config={"recursion_limit": 5})["result"]
