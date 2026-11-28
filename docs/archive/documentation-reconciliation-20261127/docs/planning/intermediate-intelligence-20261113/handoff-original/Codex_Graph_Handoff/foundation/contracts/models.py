"""Proposed Pydantic v2 exchange contracts for eight living litigation work products.
Requires pydantic>=2,<3. Models validate shape; see README.md for application invariants.
Examples are synthetic. No production storage adapter or legal validation is implied.
"""
from __future__ import annotations
from typing import Annotated, Any, Literal, Union
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

class RecordRef(StrictModel):
    item_id: str
    revision_id: str

class ConditionLeaf(StrictModel):
    condition: RecordRef

class AllConditions(StrictModel):
    all: Annotated[list[ConditionExpression], Field(min_length=1)]

class AnyConditions(StrictModel):
    any: Annotated[list[ConditionExpression], Field(min_length=1)]

ConditionExpression = Union[ConditionLeaf, AllConditions, AnyConditions]
AllConditions.model_rebuild()
AnyConditions.model_rebuild()

class RecordEffectiveInterval(StrictModel):
    start: Union[str, None]
    end: Union[str, None]
    precision: Literal['exact', 'day', 'month', 'year', 'range', 'unknown']
    timezone: Union[str, None]
    basis: Annotated[str, Field(min_length=1)]

class RecordSourceRefsItemLocator(StrictModel):
    kind: Literal['unicode_codepoint_range']
    start: int
    end: int

class RecordSourceRefsItem(StrictModel):
    source: RecordRef
    locator: RecordSourceRefsItemLocator
    exact_text: Annotated[str, Field(min_length=1)]

class SourceAccountPayload(StrictModel):
    speaker: Annotated[str, Field(min_length=1)]
    source_kind: Literal['conversation', 'message', 'document', 'draft', 'transcript']
    content: Annotated[str, Field(min_length=1)]
    captured_at: Annotated[str, Field(min_length=1)]
    external_locator: Annotated[str, Field(min_length=1)]
    synthetic: bool

class AssertionPayload(StrictModel):
    proposition: Annotated[str, Field(min_length=1)]
    asserted_by: Annotated[str, Field(min_length=1)]
    stance: Literal['affirmed', 'denied', 'qualified', 'uncertain']
    knowledge_basis: Literal['firsthand', 'reported', 'inferred', 'unknown']
    event_time: RecordEffectiveInterval
    factual_status: Literal['unassessed', 'disputed', 'supported_with_limits', 'unresolved']
    attribution_note: Annotated[str, Field(min_length=1)]

class RecollectionPayload(StrictModel):
    account: Annotated[str, Field(min_length=1)]
    knowledge_basis: Annotated[str, Field(min_length=1)]
    event_time: RecordEffectiveInterval
    recorded_memory_uncertainty: Annotated[str, Field(min_length=1)]
    prompt_context: Annotated[str, Field(min_length=1)]
    later_influence: list[Annotated[str, Field(min_length=1)]]

class EventCandidatePayload(StrictModel):
    description: Annotated[str, Field(min_length=1)]
    event_time: RecordEffectiveInterval
    participants: list[Annotated[str, Field(min_length=1)]]
    account_refs: list[RecordRef]
    disputed_attributes: list[Annotated[str, Field(min_length=1)]]
    resolution_state: Literal['candidate', 'reviewed_identity', 'unresolved']

class IssuePayload(StrictModel):
    question: Annotated[str, Field(min_length=1)]
    scope: Annotated[str, Field(min_length=1)]
    relevance_basis: Annotated[str, Field(min_length=1)]
    unresolved_points: list[Annotated[str, Field(min_length=1)]]

class InterestPayload(StrictModel):
    detail: Annotated[str, Field(min_length=1)]
    why_noticed: Annotated[str, Field(min_length=1)]
    possible_significance: list[Annotated[str, Field(min_length=1)]]
    revisit_triggers: list[Annotated[str, Field(min_length=1)]]

class LeadPayload(StrictModel):
    question: Annotated[str, Field(min_length=1)]
    target_information: Annotated[str, Field(min_length=1)]
    likely_source: Annotated[str, Field(min_length=1)]
    acquisition_route: Annotated[str, Field(min_length=1)]
    closing_criterion: Annotated[str, Field(min_length=1)]
    state: Literal['proposed', 'open', 'closed', 'blocked']

class QuestionPayload(StrictModel):
    question: Annotated[str, Field(min_length=1)]
    reason: Annotated[str, Field(min_length=1)]
    target: list[RecordRef]
    answer_state: Literal['open', 'partial', 'answered', 'withdrawn']

class InterpretationPayload(StrictModel):
    reading: Annotated[str, Field(min_length=1)]
    inferential_step: Annotated[str, Field(min_length=1)]
    assumptions: list[Annotated[str, Field(min_length=1)]]
    alternative_readings: list[Annotated[str, Field(min_length=1)]]

class TheoryPayload(StrictModel):
    theory_kind: Literal['factual_explanation', 'legal_theory', 'case_narrative']
    proposition: Annotated[str, Field(min_length=1)]
    assumptions: list[Annotated[str, Field(min_length=1)]]
    support: list[RecordRef]
    contrary: list[RecordRef]
    disconfirmation_tests: list[Annotated[str, Field(min_length=1)]]
    lifecycle: Literal['proposed', 'active', 'dormant', 'abandoned', 'superseded']

class ConditionPayload(StrictModel):
    predicate: Annotated[str, Field(min_length=1)]
    state: Literal['satisfied', 'unsatisfied', 'unknown', 'disputed']
    basis: list[RecordRef]
    evaluation_reason: Annotated[str, Field(min_length=1)]
    evaluated_at: Annotated[str, Field(min_length=1)]
    recheck_trigger: Annotated[str, Field(min_length=1)]

class AssessmentPayload(StrictModel):
    assessment_kind: Literal['strength', 'vulnerability', 'concern', 'opportunity', 'feasibility']
    target: RecordRef
    conclusion: Annotated[str, Field(min_length=1)]
    basis: list[RecordRef]
    reasoning: Annotated[str, Field(min_length=1)]
    counterconsiderations: list[Annotated[str, Field(min_length=1)]]
    consequence: Annotated[str, Field(min_length=1)]
    mitigation: Annotated[str, Field(min_length=1)]
    as_of: Annotated[str, Field(min_length=1)]

class StrategyPayload(StrictModel):
    objective: Annotated[str, Field(min_length=1)]
    proposed_actions: list[Annotated[str, Field(min_length=1)]]
    condition_expression: ConditionExpression
    assessment_refs: list[RecordRef]
    lifecycle: Literal['proposed', 'under_review', 'active', 'dormant', 'abandoned', 'superseded']
    viability: Literal['unassessed', 'plausible', 'conditional', 'unsupported', 'not_currently_viable']
    selection: Literal['unknown', 'not_selected', 'shortlisted', 'selected', 'deferred', 'rejected']
    authorization: Literal['none_recorded', 'unresolved', 'scoped_recorded']
    authorization_refs: list[RecordRef]
    alternatives: list[RecordRef]

class DecisionPayload(StrictModel):
    decision_kind: Literal['select', 'defer', 'reject', 'reopen', 'authorize_action', 'approve_draft', 'revoke_authorization']
    actor: Annotated[str, Field(min_length=1)]
    target: RecordRef
    scope: Annotated[str, Field(min_length=1)]
    reason: Annotated[str, Field(min_length=1)]
    effective_at: Annotated[str, Field(min_length=1)]
    permission_limits: list[Annotated[str, Field(min_length=1)]]
    explicitness: Literal['explicit_in_source', 'ambiguous_candidate']

class TaskPayload(StrictModel):
    action: Annotated[str, Field(min_length=1)]
    prerequisites: list[RecordRef]
    authorization_ref: Union[RecordRef, None]
    state: Literal['proposed', 'blocked', 'ready', 'completed', 'canceled']
    completion_evidence: list[RecordRef]

class DraftWorkPayload(StrictModel):
    title: Annotated[str, Field(min_length=1)]
    purpose: Annotated[str, Field(min_length=1)]
    audience: Annotated[str, Field(min_length=1)]
    work_kind: Annotated[str, Field(min_length=1)]
    branch_names: list[Annotated[str, Field(min_length=1)]]

class DraftRevisionPayload(StrictModel):
    work: RecordRef
    branch: Annotated[str, Field(min_length=1)]
    parent_draft_revisions: list[RecordRef]
    content: Annotated[str, Field(min_length=1)]
    content_sha256: Annotated[str, Field(pattern='^[0-9a-f]{64}$')]
    strategy_basis: list[RecordRef]
    status: Literal['rough', 'working', 'reviewed', 'approved_for_scope', 'abandoned', 'issued']
    approval_refs: list[RecordRef]

class ReviewPayloadChecksItem(StrictModel):
    check: Annotated[str, Field(min_length=1)]
    result: Literal['pass', 'fail', 'unresolved', 'not_applicable']
    reason: Annotated[str, Field(min_length=1)]

class ReviewPayload(StrictModel):
    target: RecordRef
    review_kind: Literal['source_extraction', 'factual_cite', 'legal_cite', 'schema', 'artifact']
    checks: list[ReviewPayloadChecksItem]
    remaining_issues: list[Annotated[str, Field(min_length=1)]]

class ReportPayload(StrictModel):
    title: Annotated[str, Field(min_length=1)]
    audience: Annotated[str, Field(min_length=1)]
    question: Annotated[str, Field(min_length=1)]
    as_of: Annotated[str, Field(min_length=1)]
    included_revisions: list[RecordRef]
    findings: list[Annotated[str, Field(min_length=1)]]
    limits: list[Annotated[str, Field(min_length=1)]]
    review_refs: list[RecordRef]

class CorrectionPayload(StrictModel):
    target: RecordRef
    changed_fields: list[Annotated[str, Field(min_length=1)]]
    correction: Annotated[str, Field(min_length=1)]
    reason: Annotated[str, Field(min_length=1)]
    scope: Annotated[str, Field(min_length=1)]

class RecordBase(StrictModel):
    schema_version: Literal['0.1-proposed']
    item_id: Annotated[str, Field(min_length=1)]
    revision_id: Annotated[str, Field(min_length=1)]
    matter_ref: Annotated[str, Field(min_length=1)]
    container_ref: Union[str, None]
    recorded_at: Annotated[str, Field(min_length=1)]
    effective_interval: RecordEffectiveInterval
    origin: Literal['human_statement', 'ai_proposal', 'imported_record', 'derived_analysis', 'imported_draft']
    authored_by: Annotated[str, Field(min_length=1)]
    source_refs: list[RecordSourceRefsItem]
    derived_from: list[RecordRef]
    parent_revision_ids: list[Annotated[str, Field(min_length=1)]]
    review_state: Literal['proposed', 'source_checked', 'reviewed', 'rejected', 'superseded']
    sensitivity: Literal['private', 'sensitive', 'restricted']

class SourceAccountRecord(RecordBase):
    type: Literal['source_account']
    payload: SourceAccountPayload

class AssertionRecord(RecordBase):
    type: Literal['assertion']
    payload: AssertionPayload

class RecollectionRecord(RecordBase):
    type: Literal['recollection']
    payload: RecollectionPayload

class EventCandidateRecord(RecordBase):
    type: Literal['event_candidate']
    payload: EventCandidatePayload

class IssueRecord(RecordBase):
    type: Literal['issue']
    payload: IssuePayload

class InterestRecord(RecordBase):
    type: Literal['interest']
    payload: InterestPayload

class LeadRecord(RecordBase):
    type: Literal['lead']
    payload: LeadPayload

class QuestionRecord(RecordBase):
    type: Literal['question']
    payload: QuestionPayload

class InterpretationRecord(RecordBase):
    type: Literal['interpretation']
    payload: InterpretationPayload

class TheoryRecord(RecordBase):
    type: Literal['theory']
    payload: TheoryPayload

class ConditionRecord(RecordBase):
    type: Literal['condition']
    payload: ConditionPayload

class AssessmentRecord(RecordBase):
    type: Literal['assessment']
    payload: AssessmentPayload

class StrategyRecord(RecordBase):
    type: Literal['strategy']
    payload: StrategyPayload

    @model_validator(mode="after")
    def authorization_requires_reference(self):
        if self.payload.authorization == "scoped_recorded" and not self.payload.authorization_refs:
            raise ValueError("scoped_recorded requires authorization_refs; application must verify their scope")
        return self

class DecisionRecord(RecordBase):
    type: Literal['decision']
    payload: DecisionPayload

class TaskRecord(RecordBase):
    type: Literal['task']
    payload: TaskPayload

class DraftWorkRecord(RecordBase):
    type: Literal['draft_work']
    payload: DraftWorkPayload

class DraftRevisionRecord(RecordBase):
    type: Literal['draft_revision']
    payload: DraftRevisionPayload

class ReviewRecord(RecordBase):
    type: Literal['review']
    payload: ReviewPayload

class ReportRecord(RecordBase):
    type: Literal['report']
    payload: ReportPayload

class CorrectionRecord(RecordBase):
    type: Literal['correction']
    payload: CorrectionPayload

Record = Annotated[Union[SourceAccountRecord, AssertionRecord, RecollectionRecord, EventCandidateRecord, IssueRecord, InterestRecord, LeadRecord, QuestionRecord, InterpretationRecord, TheoryRecord, ConditionRecord, AssessmentRecord, StrategyRecord, DecisionRecord, TaskRecord, DraftWorkRecord, DraftRevisionRecord, ReviewRecord, ReportRecord, CorrectionRecord], Field(discriminator="type")]
record_adapter = TypeAdapter(Record)

def parse_record(value: dict) -> Record:
    return record_adapter.validate_python(value)
