# Analysis storage and typed publication contract

**Status:** reconciled working target, 2026-11-28; implementation and field-level verification remain open. This contract binds the [graph semantics](../specifications/analysis-graph.md), [work products](../specifications/intermediate-work-products.md) and [assembly contract](intermediate-work-products.md) to the owner-approved [storage responsibilities](../../../../../docs/specifications/PRP-003_Data_Knowledge_and_Storage.md). The [schema index](analysis-schema.md) points to the existing executable artifacts. No new schema, duplicate store, migration or live apply follows from this document.

## 1. Storage and authority

| Domain | Owns | Does not own |
|---|---|---|
| Holdings (DuckLake, PostgreSQL metadata, B2 Parquet, Tantivy and embedded SurrealKV) | External inventory, occurrences/locator history, recoverable indexes and quality/recovery records | Reviewed case knowledge or adopted-source authority |
| Drive and B2 | Registered original file/version bytes; Drive permanent bulk library, B2 operational objects and protected Vault | A second authored graph |
| PostgreSQL | Application processing state, execution checkpoints, stage status, idempotency and operational receipts | Canonical people, claims, events, or duplicate analytical graph |
| Temporal | Workflow execution, scheduling, retry/history | A second application processing journal |
| SurrealDB `analysis/main` — adopted-source tables | Adopted source index, metadata, membership references, source/version and reader pointers, and rebuildable search projections such as approved Chats passages and embeddings | Permanent AI conversation store or canonical reviewed analytical objects |
| SurrealDB `analysis/main` — Reference tables | Shared people, identifiers, aliases, device/holder, definitions, shared reference documents, created-work identity and exact revisions, reference citations | Case-specific conclusions or runtime review queue |
| SurrealDB `analysis/main` — Analysis tables | Selected human native and normalized messages; reviewed typed case knowledge, relationships, analytical revisions, snapshot and run provenance | Mutable workflow journal, independent identity registry or copied AI conversation store |
| Geo scope | Native geographic observations and reproducible derived geography, current analysis scope; eventual integration separate | Premature relocation into Main |
| Future Evidence layer | To be designed under TASK-31 | Automatic promotion from extraction, source verification or review |

The [December 2 storage decision](../../../../../docs/decisions/2026-12-02-one-analysis-database.md) governs database placement. Older `propria/platform` and `reference/case` references identify legacy stores or implementation history. Retain scoped references with the owning records, stable identity and exact revision. Original exports and derived conversation documents stay in the B2-backed Cell package. The search projection reopens those documents by registered version, member, native occurrence and source span. Authored analytical records and reviewed relationships have independent lineage and review.

## 2. Typed record destinations

Current code has all 20 foundation and 11 extension discriminators in server/contracts/intermediate.py, intermediate_payloads.py and intermediate_graph.py. The previous field-name audit found 122/122 foundation payload fields and 101/101 directly declared extension fields by name. This is lexical source parity, not runtime or schema parity. The shared envelope adds source_role and topics; it uses temporal and provenance references instead of the old flat envelope. Preserve exact meanings, not arbitrary older field names. Do not generate another schema from this table.

A = Analysis tables; R = Reference tables. Both belong in `analysis/main` under the December 2 decision. The destination names below are existing schema artifacts unless expressly identified as a mapping gap. Reviewed publication requires the exact supported payload, provenance and owner decision. Later analysis outputs are not required during extraction. Authored case tasks are not workflow jobs.

| # | Typed discriminator | Target owner / existing candidate destination | Required disposition |
|---|---|---|---|
| 01 | source_account | Original source/version + adopted Platform index; A native message/source_provenance or typed span reference | Preserve original attribution and text. No permanent AI per-message source_account rows; map the adapter to native spans, unresolved source pointers held. |
| 02 | assertion | A claim; A proposition for reconciled statement content | Preserve distinct assertion occurrence, quote, stance, knowledge basis, factual status and attribution; observation/report/allegation/admission/denial not flattened. |
| 03 | recollection | A recollection | Account, memory basis, stated certainty, prompt/later exposure and time uncertainty. |
| 04 | event_candidate | A event | Distinguish reviewed identity from factual establishment; disputed attributes, participants and account refs. |
| 05 | issue | A issue; R issue_definition | Case instance versus versioned definition. |
| 06 | interest | A interest | Detail, why noticed, possible significance, revisit triggers. |
| 07 | lead | A lead | Question, needed information, likely source, route, closure basis and state; no action authorization. |
| 08 | question | A question | Exact question/reason/target and answer state. |
| 09 | interpretation | A interpretation | Reading, inference, assumptions, alternatives and thought function, not a factual claim. |
| 10 | theory | A theory | Type, proposition, assumptions, support/contrary, tests and lifecycle. |
| 11 | condition | A condition | Predicate, state, basis, reasoning, evaluation and applicability. |
| 12 | assessment | A assessment | Kind, target revision, basis, reasoning, adverse considerations, consequence, mitigation and as-of. |
| 13 | strategy | A strategy | Objective, actions, condition expression, assessments, alternatives and four independent states; verify actual authorization references. |
| 14 | decision | A decision | Subject-matter decision, actor, exact target revision, scope and limits; not processing status or Brain review journal. |
| 15 | task | A task as case analytical/action-planning record | Reuse existing task interface for execution; preserve prerequisites, authorization, state and closure evidence. Operational execution remains PG/Temporal. |
| 16 | draft_work | R draft_work; pinned A projection only as needed | Stable work identity, purpose, audience, kind and branches. |
| 17 | draft_revision | R draft_revision and draft_revision_disposition; pinned A projection | Correctable exact content/locator, parents, strategy and approval pins; distinct created/reviewed/approved/sent/filed. Content hash/media/size and availability mapping require verification; do not fabricate a field. |
| 18 | review | A review for analytical review checks | Distinguish from Brain held-candidate disposition and PG operational receipt. Existing A review_decision preserves domain field/revision decision; do not use it as workflow state. |
| 19 | report | A report; actual issued content/reference pinned to appropriate work revision | Included revisions, audience, question, as-of, findings, limitations and review. Preserve issued history. |
| 20 | correction | A item_revision + scoped domain review/decision and corrects where endpoints fit | Preserve changed fields, previous value, reason and scope; no new standalone table without proven need. |
| 21 | behavior_observation | A behavior_observation | Actual described conduct, attributed account, actor/recipient refs, basis, context, events/outcomes and missing context. |
| 22 | behavior_annotation | A behavior_annotation; R behavior_definition pinned | Grounded observation, definition revision, classification, matched/unmet criteria, rationale and alternatives. |
| 23 | association_candidate | A association_candidate | Two or more independently recorded members, relation/basis, temporal evaluation, alternatives, unresolved tests; motive remains hypothesis. |
| 24 | evidence_relation | A evidence_relation | Reified source-to-proposition evaluation; exact stance, evaluated question, endpoint revisions, rationale, limits, independence and origin chain; not formal Evidence promotion. |
| 25 | pattern_hypothesis | A pattern_hypothesis; R definition pinned | Proposition, scoped episodes, evidence, counterexamples, coverage, comparison population, alternatives and disconfirmation. |
| 26 | conversation_analysis_packet | A conversation_analysis_packet | Bounded analytical snapshot of processing and exact extracted/link/review revisions, errors, outcome and coverage. PG retains operational run state. |
| 27 | event_reconciliation | A event_reconciliation | Compared/candidate/selected revisions, support and conflicts, new/same/related/split/defer, applied decision; no destructive automatic merge. |
| 28 | evidence_assessment | A evidence_assessment | Proposition revision, qualified evidence relations, reasoning, alternatives, missing information and next questions. |
| 29 | issue_analysis | A issue_analysis | Exact issue, propositions, assessments, adverse material, gaps, research refs, scope, conclusion and limits. |
| 30 | investigation_gap | A investigation_gap | Question, target refs, why important, required info, custodians, proposed route, discriminating outcomes and closure evidence. |
| 31 | change_impact | A change_impact | Trigger revision pins, nonempty dependency paths, proposed changes and actual disposition; do not overwrite issued output. |

Auxiliary obligations: R person/identifier/identifies/device/holder_of/reference_revision/parse_key; R behavior_definition and issue_definition; R case_law_reference (citation as written, source span, unverified until independently checked); A selected native source_file/thread/message/SMS/MMS/calls/Messenger records and provenance; A proposition and item_revision; A timeline_entry/lane_mismatch; A analytical processing_run/knowledge_snapshot. These are not extra 31 record discriminators. Application workflow tasks and case analytical task records are different responsibilities. Keep actual references, not invented cross-database record IDs.

## 3. Relationship and graph destinations

All semantic relationships require appropriate source/revision scope, basis, status and review. Physical relation/table declarations are referenced in schema index; do not expand endpoint unions silently.

| Required graph role | Owning representation / disposition |
|---|---|
| Source contains span | Platform original-source pointer plus exact A anchor/source_span_refs; preserve native coordinates, not durable AI context rows. |
| Attribution and mentions | A said_by, mentions; unresolved identifier and source role retained; R identity is authoritative. |
| Account/event and participant | A describes, participated_in; basis and reviewed identity required. |
| Sequence and same event | A occurred_before and same_event_as; uncertain/overlapping events must not force order; same_event_as projects applied reconciliation. |
| Contradictory accounts | A contradicts_candidate with exact endpoints, reasons and review; no deception finding. |
| Evidence stance | A evidence_relation to proposition with evaluated question, independent basis and no self-evidence; distinct supports projection for theory/assessment dependencies. |
| Behavior classification | A behavior_annotation pins observations and R definition revision. |
| Pattern/association | A pattern_hypothesis and association_candidate, explicit membership and alternatives. |
| Information transmission | Actual source-grounded communication/account chain; unknown links explicit. Do not infer transmission from similar later claims. Exact typed representation remains a writer/schema mapping obligation. |
| Decision and strategy | A records_decision_about, depends_on, reopens; exact strategy/condition revision and distinct action authorization. |
| Draft and theory | R work revision with pinned A expresses/forks_from; no cross-database bare ID assumptions. |
| Report lineage | A report.included_revisions and depends_on, exact knowledge snapshot and issued content pin. |
| Timeline disagreement | A lane_mismatch; Geo stays separately scoped read source. |
| Identity | R identifies and holder_of; same-ID pinned Analysis projections as needed. |
| Same communication | A same_message only after approved matching; preserve both occurrences. |
| Foundation links | A supports, repeats, elaborates, narrows, broadens, competes_with, replaces, forks_from, depends_on, reopens, expresses, assesses, records_decision_about, corrects, contradicts_candidate. Use exact existing allowed endpoints and scoped revision pins; preserve unresolved/rejected links. |

Structural edges and reified semantic records serve different purposes; no direct unqualified person-to-person accusation edges. Revision ancestry, dependency paths and evidence endpoints require actual type and scope validation. Keep original relationship requirements even where the representation is a field or record rather than a physical relation.

## 4. Publication and readback

1. Pin adopted original occurrence, member, version, selection, generation and exact source coordinates. Preserve source-independent metadata and native fidelity.
2. For selected native human conversations, write native observations then normalized projections in Analysis. Never require Brain or publish unselected neighboring conversations.
3. For AI, P2 chunk plan approval precedes native Brain extraction; AI chats have no metadata step. Use actual selected pack and namespaced predicate mapping. Keep original proposed payload and native hold/decision/result references; Keep / Modify to keep / Not now / Drop remain distinct. Unmapped predicates, invalid payloads, unresolved identity or source links stay held; no old domain or generic assertion fallback.
4. Resolve exact references, validate applicable typed contract and owner scope, verify native per-candidate commit result. Persist only reviewed authorized objects/revisions in owning R/A stores. Store analytical lineage and provenance separately from PG operational receipt. Use a transaction or recoverable staged publication; cannot report success with absent referenced records.
5. Verify original-reader round trip, scoped identity, time, review and link readback. Retain prior reviews on retry/re-extraction. Assemble views from pinned records; do not overwrite issued history.

## 5. Exact source gaps for implementation

The existing intermediate_store implementation at server/analysis/intermediate/store.py explicitly requires propria/platform, defines intermediate_revision/publication/review and rejects analysis publication. It is not the target analytical authority. Preserve useful validation/contract helpers and trace actual callers/retained data; reconcile selected routes into the existing Analysis publication owner. Do not introduce a parallel store or permanent compatibility path.

The P3 package_analysis_projection.py and package_analysis_publish.py source still references context_record, old type/label dispatch and turn-based span pointers. Reconcile actual pack contract and native original source map before broad publication. The complete 31-form transport union does not prove the writer accepts or persists all 31. Some original schema artifacts still contain obsolete domain/source_chunk_refs or SHA fields; do not edit applied migrations. Compare exact current field and reader/writer requirements, then authorize reviewed forward changes separately.

Reference draft_revision currently has content/content_ref, parent references and immutable event, but the inspected field list does not prove full content_sha256, media, size, attachment/redline and delivery evidence mapping. Preserve these required semantics through existing artifact metadata and exact revision links where available. Verify rather than assume. The selected native record-hash issue remains TASK-18. Scope of persistent review versus operational receipts remains TASK-15/16. All source-based findings are static, not live deployment acceptance.
