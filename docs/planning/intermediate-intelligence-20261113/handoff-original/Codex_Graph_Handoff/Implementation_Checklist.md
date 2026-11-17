# Repository integration checklist

## Map before adding

Locate the existing contracts for source revisions/spans, entities, event candidates, canonical writes, container membership and permissions, bitemporal records and snapshots, graph projections, orchestration, review decisions, tasks and created works. Read applicable repository instructions. Record the actual symbols, paths and responsible modules in a mapping note.

For each proposed model, choose reuse, extend, adapt or new. Do not create duplicate entities, events, temporal records or task systems solely to match these filenames. Treat the contracts as semantics to preserve rather than a demand for their exact field names or ID encoding.

| Proposed field or responsibility | Repository mapping to establish |
|---|---|
| item_id / revision_id | Existing identity, version token and optimistic concurrency mechanism |
| source_span_refs | Exact original source locator and extraction text revision |
| matter_ref / container_ref | Existing scope and accepted-container access rules |
| occurrence / statement / applicability bindings | Existing temporal interval or fact representation, including uncertainty |
| knowledge_snapshot_ref | Existing system-time or as-of snapshot capability |
| provenance and run_ref | Existing extraction-run, model/prompt/code version and lineage records |
| review_state | Existing review disposition; keep extraction acceptance distinct from factual support |
| evidence_relation | Existing relationship assertion or reified-edge implementation |
| packet persistence | Existing canonical write transaction, outbox and workflow retry semantics |
| created work revisions | Existing artifact content, branch, approval and issued-version records |

## Implement the thin vertical path first

Use one existing parsed conversation, not a new parser. Produce a ConversationAnalysisPacket referencing separately stored candidate statements, observations, questions and event candidates. Validate source anchors and references. Stage outputs through the existing write boundary. Propose event reconciliation; retain prior review history. Add one evidence assessment and one issue/gap record. Project those into the existing living outputs. Keep all intermediate revisions traceable.

The first useful path should show that an account can be preserved, qualified, compared, corrected and reflected in a live view without duplicating the underlying event or overwriting a human decision. Do not start by implementing every analysis recipe or all 110 capabilities.

## Add behavior analysis through the same path

Apply versioned descriptive definitions to source-grounded observations. Generate associations using existing temporal analysis outputs. Form pattern hypotheses only with explicit episode sets, comparison population, coverage and alternative explanations. Keep topic classification separate from severity, recurrence, intent, legal significance and psychological diagnosis.

Preserve both positive and adverse interactions. A label such as affection or reassurance describes content. A claim that affection was strategically used to conceal conduct is a different hypothesis with additional evidentiary needs. Existing parallel timelines supply temporal relationships; this layer supplies their typed interpretations and limits.

## Preserve long-term deliberation and works

Map the foundation theory, assessment, strategy, condition, decision and draft contracts. Keep independent lifecycle, viability, selection and action authorization states. Decisions point to the considered version and scope. Unclear historical decisions remain unresolved, not inferred from inactivity or model recommendations.

Recover exact created works from conversation branches and attachments where available. A summary saying a document was drafted is not a replacement for its text. Store immutable content revisions, parent branches, associated strategy versions and review/approval records. Keep latest, approved, sent and filed distinct.

## Persistence and graph consistency

The packet is a snapshot of a run, not the canonical storage location for all extracted objects. Retry identity should include source revision set, recipe/prompt version and relevant extraction configuration; the existing system must choose the actual idempotency key. A rerun with changed instructions should produce a new extraction snapshot while still reconciling against existing event and idea identities.

Use the existing graph projection boundary. Structural edges can be derived directly from stable source relationships. Semantic evidentiary edges must retain a resolvable assessment record. An updated projection must not delete a contradictory assessment or silently make one candidate true. No relation should be consumed without its scope and review state where those affect meaning.

Preserve source import provenance when deduplicating content. Several copies of one statement are not independent witnesses. Merge proposals should be reversible, with a later split identifying affected dependents.

## Required integration checks

1. A recalled occurrence from an earlier year retains occurrence uncertainty and a separate statement time; ingestion time does not fill either.
2. An as-of query excludes later knowledge, while a current query can use the new evidence to analyze the old occurrence.
3. Source-checked extraction does not become a verified event. Negation and “I think / I remember / perhaps” survive.
4. A source that proves a statement was made does not automatically become support for the statement's truth.
5. A repeated allegation preserves its reporting chain and does not count as independent corroboration.
6. Similar recurring exchanges remain separate unless identity evidence and the applicable review process support a merge.
7. Reprocessing a conversation creates the correct new snapshot without duplicate event identities or lost human review decisions.
8. Failed or missing source inputs produce partial coverage, not a complete-corpus claim.
9. A proposed behavior classification retains alternatives and the exact definition version.
10. Temporal overlap alone does not establish causation, concealment or motive. Affectionate exceptions and adverse counterexamples remain queryable.
11. A condition can be unknown or disputed. Selected strategies still require appropriate scope-specific action authorization.
12. Two alternative draft branches remain independently retrievable. Approved-for-review is not approved-to-send.
13. New evidence identifies affected assertions, assessments, strategies and draft revisions without rewriting issued history.
14. Cross-container and restricted-analysis permissions apply to source retrieval, graph traversal and rendered output, not only the primary record API.
15. A transaction or recoverable staged write prevents published packets from referencing objects that were never persisted.
16. Exact source spans, content hashes, model outputs and input revisions permit reproduction and review of a finding.

## Useful completion evidence for the receiving session

Report the repository mapping, reused versus added contracts, actual touched files, one end-to-end fixture through existing code, relevant integration-test results, unresolved semantic choices and any known migration limits. Commit work according to the repository's existing practices. Do not represent the standalone handoff checks as repository integration tests or detector accuracy benchmarks.

## Decisions to resolve from code or actual requirements

The exact temporal adapter API; proposition identity and its relationship to assertion occurrences; reified-link storage shape; preservation of contradictory review decisions; review thresholds for material merges; definition registry ownership; permissions on strategy/child-sensitive records; incremental invalidation boundaries; and document revision approval semantics. Prefer existing implementations where they preserve the meanings described here. Elevate actual semantic conflicts, not routine naming choices.
