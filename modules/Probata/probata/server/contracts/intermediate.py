"""Unified intermediate records, operation phases, captured inputs and source pins.

Inputs are bounded, version-pinned candidate records. These contracts perform no
I/O, do not authorize an action, and do not convert extraction checks to factual
findings. Runtime source resolution, membership and review authority remain in
the platform's application boundary.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal, Union

from pydantic import Field, TypeAdapter, model_validator

from server.contracts.intermediate_graph import (
    AnalyticalRecord,
    AssociationCandidate,
    BehaviorAnnotation,
    BehaviorObservation,
    ChangeImpactRecord,
    ConversationAnalysisPacket,
    EventReconciliationRecord,
    EvidenceAssessmentCard,
    EvidenceRelation,
    InvestigationGapTicket,
    IssueAnalysisCard,
    PatternHypothesis,
    RevisionRef,
    StrictModel,
)
from server.contracts.intermediate_payloads import (
    AssessmentRecord,
    AssertionRecord,
    ConditionRecord,
    CorrectionRecord,
    DecisionRecord,
    DraftRevisionRecord,
    DraftWorkRecord,
    EventCandidateRecord,
    InterestRecord,
    InterpretationRecord,
    IssueRecord,
    LeadRecord,
    QuestionRecord,
    RecollectionRecord,
    ReportRecord,
    ReviewRecord,
    SourceAccountRecord,
    StrategyRecord,
    TaskRecord,
    TheoryRecord,
)

IntermediateRecord = Annotated[
    Union[
        SourceAccountRecord,
        AssertionRecord,
        RecollectionRecord,
        EventCandidateRecord,
        IssueRecord,
        InterestRecord,
        LeadRecord,
        QuestionRecord,
        InterpretationRecord,
        TheoryRecord,
        ConditionRecord,
        AssessmentRecord,
        StrategyRecord,
        DecisionRecord,
        TaskRecord,
        DraftWorkRecord,
        DraftRevisionRecord,
        ReviewRecord,
        ReportRecord,
        CorrectionRecord,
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

record_adapter: TypeAdapter[IntermediateRecord] = TypeAdapter(IntermediateRecord)
Phase = Literal["context", "analysis"]
Intent = Literal["source_extraction", "recorded_interpretation", "new_analysis"]


class IntermediateBundle(StrictModel):
    """Bounded transport; each revision is stored independently before publication."""

    contract_version: Literal["0.2-proposed"] = "0.2-proposed"
    records: list[IntermediateRecord] = Field(max_length=500)
    external_refs: list[RevisionRef] = Field(default_factory=list, max_length=5000)
    phase: Phase = "context"
    intent: Intent = "source_extraction"

    @model_validator(mode="after")
    def unique_and_scoped(self) -> IntermediateBundle:
        keys = [(r.item_id, r.revision_id) for r in self.records]
        if len(keys) != len(set(keys)):
            raise ValueError("Duplicate record revision in bundle")
        if len({(r.matter_ref, r.container_ref) for r in self.records}) > 1:
            raise ValueError("Bundle records must share their matter and container scope")
        if self.intent == "new_analysis" and self.phase != "analysis":
            raise ValueError("New analytical judgments require the analysis operation phase")
        return self


class ExternalObject(StrictModel):
    """An exact resolved input; declared references alone never establish existence."""

    ref: RevisionRef
    kind: str = Field(min_length=1, max_length=80)
    payload: dict[str, Any]
    synthetic: bool = False
    matter_ref: str | None = None
    container_ref: str | None = None
    sensitivity: Literal["case_sensitive", "restricted_analysis"] = "case_sensitive"


class CapturedInputSnapshot(StrictModel):
    """Exact input set, with existing temporal authority pins and explicit coverage.

    This is reproducibility for a captured set, not a corpus-wide known-at clock.
    Native Brain/projection temporal metadata is preserved without reinterpretation.
    """

    ref: RevisionRef
    matter_ref: str = Field(min_length=1)
    container_ref: str = Field(min_length=1)
    package_refs: list[str] = Field(min_length=1, max_length=100)
    membership_revision: int = Field(ge=1)
    generation_ref: RevisionRef
    available_revision_refs: list[RevisionRef] = Field(max_length=5000)
    native_temporal_pins: dict[str, Any] = Field(default_factory=dict)
    coverage: Literal["captured_input_set"] = "captured_input_set"
    limitations: list[str] = Field(default_factory=list)


class ValidationFinding(StrictModel):
    """One attributable validation failure; never a substituted empty result."""

    code: str
    message: str
    record_ref: RevisionRef | None = None


class BundleValidation(StrictModel):
    """Structure/reference/span checks, explicitly distinct from factual truth."""

    valid: bool
    record_count: int
    checked_source_spans: int
    findings: list[ValidationFinding]
    factual_status: Literal["not_assessed"] = "not_assessed"
    evidence_promoted: Literal[False] = False


def parse_intermediate_record(value: dict[str, Any]) -> AnalyticalRecord:
    """Parse one of 31 payload variants without reading, storing or approving it."""
    return record_adapter.validate_python(value)
