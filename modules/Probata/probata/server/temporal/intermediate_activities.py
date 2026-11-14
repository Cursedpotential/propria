"""Register reference-only intermediate planning in the existing Python worker."""

from temporalio import activity
from temporalio.exceptions import ApplicationError

from server.analysis.intermediate.agent import PlanRequest, plan_context


@activity.defn(name="plan_intermediate_context_activity")
def plan_intermediate_context_activity(request: dict) -> dict:
    """Select bounded context tasks without replacing Go/Temporal orchestration.

    Inputs: exact snapshot, recipe revisions and optional routing result; no chat
    bodies. Output: source-preserving typed task handoff. Effects: Activity
    history only; no model, database or network calls. Pick after the existing
    generation verification/preprocessing steps, before individual extractors.
    """
    try:
        return plan_context(PlanRequest.model_validate(request))
    except ValueError as error:
        raise ApplicationError(str(error), type="IntermediatePlanSelection", non_retryable=True) from None


INTERMEDIATE_ACTIVITIES = [plan_intermediate_context_activity]
