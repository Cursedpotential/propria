# Proposed exchange contracts

The record schema specifies 20 intermediary record types. The relationship schema adds version-pinned analytical links. These contracts describe the meaning of outputs; they are not database migrations or production integrations.

## What a schema check does

It checks object structure, required keys, supported enumerations, typed payloads, condition-expression structure and draft hash shape. It requires a nonempty authorization reference list if a strategy claims scoped authorization. It does not prove that the referenced decision actually permits the action.

## Application invariants

1. Resolve every item/revision reference inside the authorized matter and container scope. A valid-looking ID is not sufficient.
2. Match exact source excerpts to pinned text revisions. Offsets in this example are Unicode code points, start inclusive and end exclusive. Require end greater than start; check boundary and source type. Other locator formats need explicit extensions.
3. Validate dates and timezone semantics in the application. The starter schema permits strings so approximate dates are not silently forced into timestamps. Check interval ordering and precision separately.
4. Keep revision ancestry acyclic. An item revision cannot parent itself, and each ordinary revision parent must belong to the same item. Draft branches can have multiple parents within one work.
5. Enforce type-specific reference targets: condition leaves point to condition records; draft work links point to draft_work; decision targets have the intended type; source refs point to actual source content.
6. Resolve an authorization reference to an explicit, effective authorize_action decision from the authorized actor. Check exact action, scope, expiry, revocation and conditions. An ambiguous candidate, selection, or approval for internal review is not permission to send or file.
7. A draft marked approved_for_scope must cite the appropriate approve_draft decision. Issued status requires a separate activity record with delivery evidence. The starter schema does not fully encode these workflow transitions.
8. No model response may set human review completion or court finding status on its own. Proposed AI assessments remain attributable to the model or analyst.
9. A material correction or new source can mark descendants stale. Preserve all historical revisions, decisions and issued reports. Staleness does not mean deletion.
10. Reject unexpected state combinations rather than silently normalizing them. Preserve the returned raw model output and create a correction record explaining accepted changes.
11. Recompute condition expressions from pinned evaluations. Keep unknown and disputed states. A dependency evaluation is not itself legal or factual proof.
12. Use authorization-aware retrieval for all indexes. A board or embedding result must not reveal restricted source text outside the viewer's scope.

## Identity and concurrency

IDs in the example are deliberately readable demonstration identifiers. Map them to your existing identity scheme. Do not introduce a new Container Studio encoding here. Use optimistic version checks when accepting updates, preserve origin IDs from imports, and make ingestion idempotent by source identity plus revision and extraction run. Identical text in two different conversations is not necessarily the same event or decision.

Keep current projections as rebuildable conveniences. Persist links to exact revisions for decisions and reports. A merge proposal should retain old IDs and provenance, and a later split should be reversible. Do not overwrite concurrent branches by last-write-wins merely because one model finished later.

## Processing receipt fields

Each run needs run_id, recipe_version, prompt_version, model/provider identifier, input_revision_refs, source_scope, permission_scope, started_at, completed_at, output_revision_refs, proposed_links, errors, skipped_inputs, token/cost measurements if available, validation_results and reviewer disposition. Record actual model/version values; do not invent them for imported history.

## Board cell contract

For tabular review use row_item_revision, question_id, question_version, answer, answer_state, source_refs, reasoning, review_state, reviewer and checked_at. Answer states should distinguish answered, not_found_in_this_source, not_applicable, insufficient_context and unreviewed. Cell-level provenance is mandatory whenever answers depend on different passages.

For playbook deviations add baseline_id, baseline_revision, authority_type, clause_locator, trigger, expected_action, observed_event_revision, exception, explanation, assessment_revision, materiality_reason and next_action. Authority type distinguishes order, agreement, adopted_workflow, organizational_procedure, proposed_practice and other_documented_baseline. These views can use the existing record/relationship interfaces rather than require new storage.

## Portable handoff

Export JSONL for record streams, JSON for individual records and schemas, Markdown for narrative analysis, and exact original files for created draft revisions. Include source IDs and locators, media type, content hashes, and a manifest of unresolved external references. Parquet may suit large derived tables already supported by your pipeline. Word/PDF are rendered presentations, not the only surviving form of the underlying analysis.

## Verification scope

The included receipt verifies the synthetic fixture against both schemas, resolves example references, compares exact excerpts, verifies draft content hashes and checks ordinary parent identity. Production adapter behavior, authorization enforcement, full temporal validation, permission filtering, model accuracy and condition evaluation require integration-specific checks. No production adapter or migration is included.
