"""Bind reviewed analysis_candidate records to exact approved publication records.

Replaces the retired BrainOutcomeReceipt / BrainRelationshipReceipt contracts.
Multi-type records (event, behavior_observation, pattern_hypothesis,
contradicts_candidate, claim) publish directly from reviewed analysis_candidate
rows decided through /v1/review/* instead of Brain-applied owner decisions.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from server.contracts.intermediate_graph import StrictModel, Text

from .committed_publication import PublicationHold, PublicationKeep


class AnalysisCandidateReceipt(StrictModel):
    """One reviewed analysis_candidate and its stable readback reference."""

    candidate_id: Text
    commit_ref: Text
    review_decision: Literal["keep", "modify_to_keep", "not_now", "drop"]
    reason: Text | None = None


class ReviewDecisionReceipt(StrictModel):
    """One /v1/review/* owner decision on an analysis_candidate."""

    decision_id: Text
    candidate_id: Text
    candidate_table: Text
    commit_ref: Text
    disposition: Literal["keep", "modify_to_keep", "not_now", "drop"]
    rationale: Text | None = None


@dataclass(frozen=True)
class BoundReviewDecision:
    receipt: ReviewDecisionReceipt
    primary: PublicationKeep


@dataclass(frozen=True)
class ReviewedAnalysisCandidate:
    receipt: AnalysisCandidateReceipt
    primary: PublicationKeep


def filter_reviewed_analysis_candidate(
    *,
    receipt: AnalysisCandidateReceipt,
    primary: PublicationKeep,
    resolved_keeps: Mapping[str, PublicationKeep],
) -> ReviewedAnalysisCandidate | PublicationHold:
    """Preserve the explicit owner review decision and bind the approved record.

    The caller supplies a normalized analysis_candidate receipt and an authorized
    record accepted by the committed publication filter. No outcome is inferred;
    kept candidates publish directly from reviewed analysis_candidate rows.
    """
    if (receipt.candidate_id, receipt.commit_ref) != (primary.candidate_id, primary.committed_id):
        return PublicationHold(primary.candidate_id, "analysis_candidate receipt does not bind the approved commitRef")
    return ReviewedAnalysisCandidate(receipt, primary)
