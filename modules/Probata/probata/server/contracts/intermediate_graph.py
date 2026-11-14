"""Source-attributed intermediate graph contracts adapted from the owner-supplied handoff.

Requires pydantic>=2,<3. No persistence engine, temporal engine, model, or classifier
is implemented here. References bind to repository-owned identities and revisions.
"""

from __future__ import annotations

from typing import Annotated, Literal, Union
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

Text = Annotated[str, Field(min_length=1)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class RevisionRef(StrictModel):
    item_id: Text
    revision_id: Text


class TemporalBindings(StrictModel):
    """Bind to existing temporal objects; do not introduce competing time fields.

    Empty occurrence bindings mean unspecified, not the ingestion timestamp.
    Snapshot refs specify the knowledge available for this analysis. System-time
    persistence remains owned by the repository's temporal adapter.
    """

    occurrence_time_refs: list[RevisionRef] = Field(default_factory=list)
    statement_time_refs: list[RevisionRef] = Field(default_factory=list)
    applicability_time_refs: list[RevisionRef] = Field(default_factory=list)
    knowledge_snapshot_ref: RevisionRef
    unresolved: list[Text] = Field(default_factory=list)


class Provenance(StrictModel):
    origin: Literal["human_account", "document_extraction", "ai_proposal", "human_analysis", "deterministic_check"]
    author_ref: RevisionRef
    source_span_refs: list[RevisionRef] = Field(default_factory=list)
    input_revision_refs: list[RevisionRef] = Field(default_factory=list)
    run_ref: RevisionRef | None = None

    @model_validator(mode="after")
    def attributable_input_required(self):
        if not self.source_span_refs and not self.input_revision_refs:
            raise ValueError("Provide source spans or analytical inputs; unsupported origin is not traceable")
        return self


class AnalyticalRecord(StrictModel):
    schema_version: Literal["0.2-proposed"] = "0.2-proposed"
    item_id: Text
    revision_id: Text
    matter_ref: Text
    container_ref: Text | None = None
    temporal: TemporalBindings
    provenance: Provenance
    review_state: Literal["candidate", "source_checked", "reviewed", "rejected"] = "candidate"
    sensitivity: Literal["case_sensitive", "restricted_analysis"] = "case_sensitive"
    uncertainties: list[Text] = Field(default_factory=list)
    parent_revision_refs: list[RevisionRef] = Field(default_factory=list)
    source_role: Literal["user", "assistant", "system", "tool", "human", "unknown"] | None = None
    topics: list[Text] = Field(default_factory=list)


class BehaviorObservation(AnalyticalRecord):
    """A source-grounded description, not a diagnosis or a determination of motive."""

    type: Literal["behavior_observation"] = "behavior_observation"
    account_statement_refs: list[RevisionRef] = Field(min_length=1)
    actor_refs: list[RevisionRef] = Field(min_length=1)
    recipient_refs: list[RevisionRef] = Field(default_factory=list)
    described_conduct: Text
    knowledge_basis: Literal[
        "recorded_communication", "reported_firsthand_observation", "recollection", "reported_by_another", "unknown"
    ]
    context_span_refs: list[RevisionRef] = Field(default_factory=list)
    event_candidate_refs: list[RevisionRef] = Field(default_factory=list)
    observed_outcome_refs: list[RevisionRef] = Field(default_factory=list)
    missing_context: list[Text] = Field(default_factory=list)


class BehaviorAnnotation(AnalyticalRecord):
    type: Literal["behavior_annotation"] = "behavior_annotation"
    observation_refs: list[RevisionRef] = Field(min_length=1)
    definition_ref: RevisionRef
    classification: Literal["candidate_match", "does_not_match", "insufficient_context"]
    matched_criteria: list[Text] = Field(default_factory=list)
    unmet_or_unknown_criteria: list[Text] = Field(default_factory=list)
    rationale: Text
    alternative_readings: list[Text] = Field(min_length=1)


class AssociationMember(StrictModel):
    record_ref: RevisionRef
    role: Text


class AssociationCandidate(AnalyticalRecord):
    type: Literal["association_candidate"] = "association_candidate"
    members: list[AssociationMember] = Field(min_length=2)
    relation: Literal[
        "temporal_overlap", "sequence", "shared_participant", "possible_information_flow", "other_stated_relation"
    ]
    proposed_connection: Text
    temporal_evaluation_ref: RevisionRef | None = None
    alternatives: list[Text] = Field(min_length=1)
    unresolved_tests: list[Text] = Field(min_length=1)
    motive_status: Literal["not_assessed", "hypothesis_only"] = "not_assessed"


class EvidenceRelation(AnalyticalRecord):
    """Reified, scoped evidentiary link. Convenient graph edges are projections."""

    type: Literal["evidence_relation"] = "evidence_relation"
    evidence_ref: RevisionRef
    target_ref: RevisionRef
    stance: Literal["supports", "challenges", "qualifies", "context_for", "repeats", "insufficient_to_assess"]
    evaluated_question: Literal[
        "statement_was_made", "event_occurred", "identity", "interpretation", "impact", "condition"
    ]
    rationale: Text
    limitations: list[Text] = Field(default_factory=list)
    independence: Literal["independent_basis_identified", "dependent", "unknown"] = "unknown"
    origin_chain_refs: list[RevisionRef] = Field(default_factory=list)

    @model_validator(mode="after")
    def no_self_evidence(self):
        if self.evidence_ref == self.target_ref:
            raise ValueError("An item cannot serve as its own evidentiary support")
        return self


class PatternHypothesis(AnalyticalRecord):
    type: Literal["pattern_hypothesis"] = "pattern_hypothesis"
    definition_ref: RevisionRef
    proposition: Text
    episode_refs: list[RevisionRef] = Field(default_factory=list)
    evidence_relation_refs: list[RevisionRef] = Field(default_factory=list)
    counterexample_refs: list[RevisionRef] = Field(default_factory=list)
    coverage_receipt_ref: RevisionRef
    comparison_population: Text
    selection_method: Text
    alternative_explanations: list[Text] = Field(min_length=1)
    disconfirmation_tests: list[Text] = Field(min_length=1)
    evaluation: Literal[
        "untested", "insufficient_data", "supported_with_limits", "challenged", "reconciled_or_rejected"
    ]


class ProcessingIdentity(StrictModel):
    run_id: Text
    recipe_version: Text
    prompt_version: Text | None = None
    model_identifier: Text | None = None
    code_version: Text | None = None
    input_snapshot_ref: RevisionRef
    idempotency_key: Text
    raw_output_ref: RevisionRef | None = None


class CoverageReceipt(StrictModel):
    included_source_refs: list[RevisionRef]
    omitted_source_refs: list[RevisionRef] = Field(default_factory=list)
    failed_source_refs: list[RevisionRef] = Field(default_factory=list)
    search_or_selection_method: Text
    limitations: list[Text] = Field(default_factory=list)


class ConversationAnalysisPacket(AnalyticalRecord):
    """Immutable extraction snapshot referencing independently persisted objects."""

    type: Literal["conversation_analysis_packet"] = "conversation_analysis_packet"
    processing: ProcessingIdentity
    conversation_ref: RevisionRef
    context_span_refs: list[RevisionRef] = Field(min_length=1)
    extracted_record_refs: list[RevisionRef]
    proposed_link_refs: list[RevisionRef] = Field(default_factory=list)
    retained_prior_review_refs: list[RevisionRef] = Field(default_factory=list)
    coverage: CoverageReceipt
    errors: list[Text] = Field(default_factory=list)
    unresolved_questions: list[Text] = Field(default_factory=list)
    outcome: Literal["candidate_output", "no_supported_extractions", "partial", "failed"]

    @model_validator(mode="after")
    def coverage_and_outcome(self):
        if self.outcome == "no_supported_extractions" and self.extracted_record_refs:
            raise ValueError("No-extraction result cannot list extracted records")
        if self.coverage.failed_source_refs and self.outcome not in {"partial", "failed"}:
            raise ValueError("Failed sources require partial or failed outcome")
        if self.outcome == "failed" and not self.errors:
            raise ValueError("Failed packet requires an error explanation")
        return self


class EventReconciliationRecord(AnalyticalRecord):
    type: Literal["event_reconciliation"] = "event_reconciliation"
    candidate_ref: RevisionRef
    compared_event_refs: list[RevisionRef]
    match_evidence_refs: list[RevisionRef] = Field(default_factory=list)
    conflict_evidence_refs: list[RevisionRef] = Field(default_factory=list)
    proposed_resolution: Literal["new", "same_event", "related_distinct", "split", "defer"]
    selected_event_refs: list[RevisionRef] = Field(default_factory=list)
    rationale: Text
    application_decision_ref: RevisionRef | None = None

    @model_validator(mode="after")
    def non_destructive_proposal(self):
        if self.proposed_resolution in {"same_event", "related_distinct"} and not self.selected_event_refs:
            raise ValueError("A resolution selecting existing events must identify them")
        if self.proposed_resolution == "split" and len(self.selected_event_refs) < 2:
            raise ValueError("A split must identify at least two resulting candidates")
        return self


class EvidenceAssessmentCard(AnalyticalRecord):
    type: Literal["evidence_assessment"] = "evidence_assessment"
    proposition_ref: RevisionRef
    evidence_relation_refs: list[RevisionRef]
    assessment: Literal["unassessed", "disputed", "supported_with_limits", "insufficient_information", "challenged"]
    reasoning: Text
    alternative_explanations: list[Text] = Field(default_factory=list)
    missing_information: list[Text] = Field(default_factory=list)
    next_question_refs: list[RevisionRef] = Field(default_factory=list)


class IssueAnalysisCard(AnalyticalRecord):
    type: Literal["issue_analysis"] = "issue_analysis"
    issue_ref: RevisionRef
    proposition_refs: list[RevisionRef]
    assessment_refs: list[RevisionRef]
    adverse_material_refs: list[RevisionRef] = Field(default_factory=list)
    gap_refs: list[RevisionRef] = Field(default_factory=list)
    legal_research_refs: list[RevisionRef] = Field(default_factory=list)
    scope: Text
    conclusion: Text
    limits: list[Text] = Field(default_factory=list)


class InvestigationGapTicket(AnalyticalRecord):
    type: Literal["investigation_gap"] = "investigation_gap"
    question: Text
    target_refs: list[RevisionRef] = Field(min_length=1)
    why_it_matters: Text
    needed_information: Text
    custodian_refs: list[RevisionRef] = Field(default_factory=list)
    proposed_acquisition_route: Text
    discriminating_outcomes: list[Text] = Field(min_length=1)
    task_ref: RevisionRef | None = None
    closure_evidence_refs: list[RevisionRef] = Field(default_factory=list)
    status: Literal["open", "blocked", "resolved", "abandoned", "superseded"]

    @model_validator(mode="after")
    def closure_needs_basis(self):
        if self.status == "resolved" and not self.closure_evidence_refs:
            raise ValueError("Resolved gap requires a recorded basis")
        return self


class ImpactedRecord(StrictModel):
    target_ref: RevisionRef
    dependency_path: list[RevisionRef] = Field(min_length=1)
    reason: Text
    proposed_action: Literal["recheck", "reopen", "new_revision", "mark_stale", "no_substantive_change"]


class ChangeImpactRecord(AnalyticalRecord):
    type: Literal["change_impact"] = "change_impact"
    triggering_revision_refs: list[RevisionRef] = Field(min_length=1)
    affected: list[ImpactedRecord]
    state: Literal["proposed", "pending_review", "applied", "closed_no_change"]
    disposition_refs: list[RevisionRef] = Field(default_factory=list)

    @model_validator(mode="after")
    def applied_needs_receipt(self):
        if self.state == "applied" and not self.disposition_refs:
            raise ValueError("Applied impact requires disposition references")
        return self


GraphRecord = Annotated[
    Union[
        BehaviorObservation,
        BehaviorAnnotation,
        AssociationCandidate,
        EvidenceRelation,
        PatternHypothesis,
        ConversationAnalysisPacket,
        EventReconciliationRecord,
        EvidenceAssessmentCard,
        IssueAnalysisCard,
        InvestigationGapTicket,
        ChangeImpactRecord,
    ],
    Field(discriminator="type"),
]
graph_record_adapter: TypeAdapter[GraphRecord] = TypeAdapter(GraphRecord)


def parse_graph_record(data: dict) -> GraphRecord:
    """Validate one typed graph record without I/O or factual approval."""
    return graph_record_adapter.validate_python(data)


class CandidateBundle(StrictModel):
    """Transport bundle. Persistence still stores each record independently."""

    contract_version: Literal["0.2-proposed"] = "0.2-proposed"
    records: list[GraphRecord]
    external_refs: list[RevisionRef]

    @model_validator(mode="after")
    def unique_revisions(self):
        keys = [(r.item_id, r.revision_id) for r in self.records]
        if len(keys) != len(set(keys)):
            raise ValueError("Duplicate record revision in bundle")
        return self
