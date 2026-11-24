"""Build an append-only Analysis transaction for an already approved manual reconciliation."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from server.contracts.intermediate_graph import EventReconciliationRecord, RevisionRef

MANUAL_EVENT_RECONCILIATION_SQL = """
BEGIN TRANSACTION;
IF session::ns() != $intent.namespace OR session::db() != $intent.database {
  THROW 'event_reconciliation_wrong_scope';
};
LET $target = <record<event_reconciliation>>$intent.record.item_id;
LET $version = type::record('item_revision', [$target, 1]);
IF <record<item_revision>>$intent.record.revision_id != $version {
  THROW 'event_reconciliation_requires_new_identity';
};
LET $decision = <record<review_decision>>$decision_id;
LET $approval = SELECT * FROM ONLY $decision;
IF $approval = NONE OR $approval.target != $target
    OR $approval.target_field != 'event_identity' OR $approval.verdict != 'apply'
    OR $approval.decided_by != 'matt' OR $approval.decided_value != { v: $intent } {
  THROW 'event_reconciliation_exact_owner_approval_required';
};

LET $existing = SELECT * FROM ONLY $target;
LET $existing_version = SELECT * FROM ONLY $version;
IF $existing != NONE OR $existing_version != NONE {
  IF $existing = NONE OR $existing_version = NONE
      OR $existing.application_decision != $decision OR $existing.rev != 1
      OR $existing_version.item != $target OR $existing_version.item_table != 'event_reconciliation'
      OR $existing_version.rev != 1 OR $existing_version.cause != 'reconciliation'
      OR $existing_version.decision != $decision OR $existing_version.payload.approved_intent != $intent {
    THROW 'event_reconciliation_existing_identity_conflict';
  };
} ELSE {
  LET $request = $intent.record;
  LET $refs = $intent.scoped_refs;
  FOR $pin IN array::concat([$request.candidate_ref], $request.compared_event_refs, $request.selected_event_refs) {
    LET $event_id = <record<event>>$pin.item_id;
    LET $revision_id = <record<item_revision>>$pin.revision_id;
    LET $event = SELECT matter_ref FROM ONLY $event_id;
    LET $snapshot = SELECT * FROM ONLY $revision_id;
    IF $event = NONE OR $event.matter_ref != $request.matter_ref OR $snapshot = NONE
        OR $snapshot.item != $event_id OR $snapshot.item_table != 'event'
        OR $snapshot.rev < 1 OR $revision_id != type::record('item_revision', [$event_id, $snapshot.rev])
        OR $snapshot.payload.matter_ref != $request.matter_ref OR $snapshot.payload.review_state != 'reviewed' {
      THROW 'event_reconciliation_event_pin_invalid';
    };
  };

  LET $candidate = <record<event>>$request.candidate_ref.item_id;
  LET $candidate_revision = <record<item_revision>>$request.candidate_ref.revision_id;
  LET $selected = $request.selected_event_refs.map(|$ref| <record<event>>$ref.item_id);
  LET $selected_revisions = $request.selected_event_refs.map(|$ref| <record<item_revision>>$ref.revision_id);
  LET $members = array::distinct(array::concat([$candidate], $selected));
  LET $member_revisions = array::distinct(array::concat([$candidate_revision], $selected_revisions));
  IF array::len($selected) != array::len(array::distinct($selected))
      OR array::len($members) != array::len($member_revisions) {
    THROW 'event_reconciliation_ambiguous_selection';
  };

  IF $request.proposed_resolution = 'split' {
    LET $prior_refs = $refs.input_revision_refs.filter(|$ref| string::starts_with($ref.item_id, 'event_reconciliation:'));
    LET $prior_ref = $prior_refs[0];
    IF array::len($prior_refs) != 1 OR $prior_ref.namespace != $intent.namespace OR $prior_ref.database != $intent.database {
      THROW 'event_reconciliation_split_requires_prior';
    };
    LET $prior_id = <record<event_reconciliation>>$prior_ref.item_id;
    IF $prior_id = $target { THROW 'event_reconciliation_split_requires_separate_identity'; };
    LET $prior_revision_id = <record<item_revision>>$prior_ref.revision_id;
    LET $prior = SELECT * FROM ONLY $prior_id;
    LET $prior_revision = SELECT * FROM ONLY $prior_revision_id;
    IF $prior = NONE OR $prior_revision = NONE OR $prior_ref.item_id != <string>$prior_id
        OR $prior.matter_ref != $request.matter_ref OR $prior.proposed_resolution != 'same_event'
        OR $prior_revision.item != $prior_id OR $prior_revision.item_table != 'event_reconciliation'
        OR $prior_revision.rev != $prior.rev OR $prior_revision_id != type::record('item_revision', [$prior_id, $prior.rev])
        OR $prior_revision.cause != 'reconciliation' OR $prior.application_decision = NONE
        OR $prior_revision.decision != $prior.application_decision {
      THROW 'event_reconciliation_prior_same_event_invalid';
    };
    LET $prior_approval_id = $prior.application_decision;
    LET $prior_approval = SELECT * FROM ONLY $prior_approval_id;
    LET $prior_intent = $prior_revision.payload.approved_intent;
    IF $prior_intent = NONE OR $prior_approval = NONE OR $prior_approval.target != $prior_id
        OR $prior_approval.target_field != 'event_identity' OR $prior_approval.verdict != 'apply'
        OR $prior_approval.decided_by != 'matt' OR $prior_approval.decided_value != { v: $prior_intent }
        OR $prior_intent.namespace != $intent.namespace OR $prior_intent.database != $intent.database
        OR $prior_intent.record.proposed_resolution != 'same_event'
        OR $prior_intent.record.matter_ref != $request.matter_ref
        OR <record<event_reconciliation>>$prior_intent.record.item_id != $prior_id
        OR <record<item_revision>>$prior_intent.record.revision_id != $prior_revision_id
        OR <record<item_revision>>$prior_intent.record.candidate_ref.revision_id != $prior.candidate_revision
        OR $prior_intent.record.selected_event_refs.map(|$ref| <record<item_revision>>$ref.revision_id)
            != $prior.selected_event_revisions {
      THROW 'event_reconciliation_prior_owner_approval_invalid';
    };
    LET $prior_members = array::distinct(array::concat([$prior.candidate_revision], $prior.selected_event_revisions));
    IF array::sort($member_revisions) != array::sort($prior_members) {
      THROW 'event_reconciliation_split_members_differ';
    };
  };

  LET $now = time::now();
  LET $content = object::extend($refs, {
    matter_ref: $request.matter_ref, container_id: $request.container_ref,
    occurred_stated: { precision: 'unknown' }, occurred: { precision: 'unknown' },
    recorded_at: $now, rev: 1, stage: 'analysis', review_state: 'reviewed',
    sensitivity: $request.sensitivity, uncertainties: $request.uncertainties,
    unresolved_time: $request.temporal.unresolved,
    provenance: {
      origin: $request.provenance.origin, author: $request.provenance.author_ref.item_id,
      run: $request.provenance.run_ref.item_id
    },
    candidate: $candidate, candidate_revision: $candidate_revision,
    compared_event_refs: $request.compared_event_refs.map(|$ref| <record<event>>$ref.item_id),
    compared_event_revisions: $request.compared_event_refs.map(|$ref| <record<item_revision>>$ref.revision_id),
    selected_event_refs: $selected, selected_event_revisions: $selected_revisions,
    proposed_resolution: $request.proposed_resolution, rationale: $request.rationale,
    application_decision: $decision
  });
  CREATE ONLY $target CONTENT $content;
  CREATE ONLY $version SET item = $target, item_table = 'event_reconciliation', rev = 1,
    payload = object::extend($content, { approved_intent: $intent }),
    recorded_at = $now, cause = 'reconciliation', decision = $decision;

  IF $request.proposed_resolution = 'same_event' {
    IF array::len($members) < 2 {
      THROW 'event_reconciliation_same_event_requires_distinct_members';
    };
    FOR $first IN $members {
      FOR $second IN $members {
        IF <string>$first < <string>$second {
          LET $edge = type::record('same_event_as', [$target, $first, $second]);
          RELATE $first->same_event_as->$second SET id = $edge, reconciliation = $target;
        };
      };
    };
  };
};
COMMIT TRANSACTION;
"""


def manual_event_identity_intent(
    record: EventReconciliationRecord,
    *,
    namespace: str,
    database: str,
    reference_scopes: Mapping[RevisionRef, tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Return the exact value the existing owner route must place in decided_value.v.

    The caller pins the Analysis store. Nonlocal source and analytical references
    retain their resolved scopes through reference_scopes. Event and split pins
    use native Analysis record IDs in both fields of RevisionRef.
    """
    if not namespace.strip() or not database.strip():
        raise ValueError("An explicit Analysis namespace and database are required")
    if record.provenance.origin != "human_analysis":
        raise ValueError("Manual event reconciliation requires human analysis provenance")

    def scoped(ref: RevisionRef) -> dict[str, str]:
        ref_namespace, ref_database = (reference_scopes or {}).get(ref, (namespace, database))
        if not ref_namespace.strip() or not ref_database.strip():
            raise ValueError("A scoped reconciliation reference is missing its store")
        return {"namespace": ref_namespace, "database": ref_database, **ref.model_dump()}

    provenance = record.provenance
    temporal = record.temporal
    input_refs = [scoped(ref) for ref in provenance.input_revision_refs]
    refs = {
        "author_ref": scoped(provenance.author_ref),
        "source_span_refs": [scoped(ref) for ref in provenance.source_span_refs],
        "input_revision_refs": input_refs,
        "parent_revision_refs": [scoped(ref) for ref in record.parent_revision_refs],
        "match_evidence_refs": [scoped(ref) for ref in record.match_evidence_refs],
        "conflict_evidence_refs": [scoped(ref) for ref in record.conflict_evidence_refs],
        "occurrence_time_refs": [scoped(ref) for ref in temporal.occurrence_time_refs],
        "statement_time_refs": [scoped(ref) for ref in temporal.statement_time_refs],
        "applicability_time_refs": [scoped(ref) for ref in temporal.applicability_time_refs],
        "knowledge_snapshot_ref": scoped(temporal.knowledge_snapshot_ref),
    }
    if provenance.run_ref is not None:
        refs["run_ref"] = scoped(provenance.run_ref)

    if record.proposed_resolution == "split":
        prior_refs = [ref for ref in input_refs if ref["item_id"].startswith("event_reconciliation:")]
        if len(prior_refs) != 1 or (prior_refs[0]["namespace"], prior_refs[0]["database"]) != (namespace, database):
            raise ValueError("A split requires one exact prior reconciliation revision in the same Analysis store")
        if prior_refs[0]["item_id"] == record.item_id:
            raise ValueError("A split must append a separate reconciliation record")

    return {
        "namespace": namespace,
        "database": database,
        "record": record.model_dump(mode="json", exclude={"application_decision_ref"}, exclude_none=True),
        "scoped_refs": refs,
    }


def build_manual_event_reconciliation(
    record: EventReconciliationRecord,
    *,
    namespace: str,
    database: str,
    reference_scopes: Mapping[RevisionRef, tuple[str, str]] | None = None,
) -> tuple[str, dict[str, Any]]:
    """Build a bound transaction for the exact applied manual decision.

    Execute on the existing Analysis connection and check every statement
    status. The owner route authenticates and records the immutable decision
    before invoking this writer with its native ID in both application-ref
    fields, because review_decision records have no separate revision table.
    """
    approval = record.application_decision_ref
    if approval is None or approval.item_id != approval.revision_id:
        raise ValueError("An exact immutable owner decision reference is required")

    intent = manual_event_identity_intent(
        record, namespace=namespace, database=database, reference_scopes=reference_scopes,
    )
    return MANUAL_EVENT_RECONCILIATION_SQL, {"intent": intent, "decision_id": approval.item_id}
