# Contract, component and lifecycle reconciliation

Inspected source: Propria main/origin-main `1cc3da700`, plus the supplied ZIP. This is a source reconciliation, not a deployment or corpus-processing receipt. The source snapshot already had unrelated concurrent edits. The owner explicitly corrected the voice-transcribed claim that the pipeline was resolved: it remains unresolved.

## What the new material settles

The handoff describes the meanings and validation requirements of reusable records. It supplies eleven extension variants and twenty foundation payload variants, under eight living outputs and a 110-capability crosswalk. It does not supply a replacement pipeline, a second person/event registry, a new temporal engine, or 110 separate documents.

The new temporal-binding envelope supersedes the foundation's generic timestamp envelope for integration. Reuse foundation payload semantics with existing source and temporal authorities. A recorded strategy or assessment can be extracted during context; generating a new strategic assessment is a later analysis operation. The operation and provenance determine the phase, not the filename or the word “analysis.”

## Existing ownership and concrete reuse

Paths in this table are relative to `modules/Probata/probata/` unless explicitly rooted at the monorepo.

| Responsibility | Current owning code | Disposition and real limit |
|---|---|---|
| Source spans and assertion occurrence identity | `server/work_product/atoms.py:35` SourceSpan, `:70` MentionAtom, atom_id | Reuse exact end-exclusive Unicode code points, unnormalized source text and source/version/origin identity. Caller must verify excerpts. |
| Repeated extraction observations | Same file, reconcile_observations | Reuse separate delivery/observation counts and retained conflicts; repetition is not independent corroboration. |
| Container/package membership | Monorepo `modules/Consignatio/ContainerStudio/src/propria_containerkit/membership.py` MembershipStore | Reuse; this is the only container/package writer. Search hits and detector candidates do not grant membership. |
| Existing connection to platform data | `server/studio/mount.py` StudioMount.workspace; Studio PlacementStore sibling | Reuse the connected hosted workspace/session and existing namespace/database. No new service or test database. |
| Adopted source/turn reader | `server/studio/documents.py:29` decode_conversation; Studio package_turns.py | Reuse native IDs and export-absolute JSON pointers. Whole-ZIP packages currently lack the conversation-pointer selector expected by the old reader; close that connection without recreating per-conversation packages. |
| Package orchestration | `modules/engine/packageprocess/workflow.go:71` PackageProcessWorkflow, `:234` MemberExtractWorkflow | Reuse selection, source registration and per-stage execution. This path currently stops after SBV/DuckDB extraction/verification/enrichment; created-work/Brain stages are not connected. |
| Atomic AI preprocessing | `modules/engine/proffer/context_atomic_ai.go:15` | Reuse decode → tangible works → prepare/chunk → embed → publish/readback → optional enrichment stage contracts. This is a separate existing path, not proof current Studio processing reaches it. |
| Tangible work extraction | `server/analysis/ai_content.py:1058` full_work_product_spans; `server/analysis/ai_context.py:712` extract_work_products | Reuse exact full text, roles, source pointers and code-point spans. Adapt retention/publication to B2/container document records; do not create server-disk staging. |
| B2 retention/readback pattern | `modules/engine/activities/ai_context_package.go:247` RetainAIContextPackage | Reuse reference manifest and independent readback. Current catalog adapter is explicitly unavailable; B2 existence alone is not document registration. |
| Graph source/statement/proposition/event-account roles | `modules/engine/surrealsink/context_graph_contract.go:26–82` | Reuse the scoped ContextGraphBundle and root source pins; adapt the finite node/edge vocabulary for typed intermediate references instead of flattening them into accusatory person edges. |
| Atomic graph publication and replay | `modules/engine/surrealsink/context_graph.go` ProjectContextGraph, VerifyContextGraph, TraverseContextGraph | Reuse immutable generation/hash identity, bounded transaction/readback and uncertain-outcome recovery. Deactivated generations cannot be silently replayed active. |
| Existing projection snapshots | Workbench `api/app/types/analysis.py` ProjectionPin, ProjectionSnapshot; Go approvedgraphqueryflow | Reuse completed approved projection/version pins only for that lane. Do not force adopted Studio context through the older PostgreSQL approval prerequisites. |
| Brain application-known-at | Brain `src/common/temporal-store.ts`, `src/search/temporal-search.ts`, migration 0173 | Reuse native clocks and actual coverage metadata. Eleven families are covered; candidates, source documents, reviews and new platform records are not automatically covered. Actor discovery time is separate. |
| Owner-bound append-only review | Go contextreview/types.go; postgres/context_review_store.go; ai_content_review_store.go | Reuse actor, expected revision, idempotency and immutable supersession semantics. Legacy PostgreSQL analytical payload placement is not the new storage target. |
| Early Brain vocabulary | Brain `packs/ai-chat.pack.json` version 0.2.0; src/ai/domain-packs/manifest.ts | Extend/customize versioned predicates, guidance and examples. Packs are advisory to the strict output schema; a description alone cannot implement a typed store, revision history or exact-span validator. |
| Pre-extracted Brain candidate ingress | Brain `src/documents/external-candidates.controller.ts:26`, SubmitCandidatesDto, ExternalCandidatesService.submit | Reuse POST `/v1/documents/:id/candidates` for compatible externally extracted entities/facts/relations. Requires an existing Brain source document and external pack/run binding; does not rerun document extraction. Commit may still embed and use an entity judge. |
| Candidate grounding limit | Brain `candidate-grounding.ts`, external-candidates.service.ts | Native grounding checks normalized object strings and entity names, not LangExtract's exact offsets. Max 200 per kind; fact object max 2,000 characters. Full document/strategy/intermediate payloads cannot be pushed through this shape unchanged. Do not disable grounding to make JSON fit. |
| LangExtract | `server/tools/extractors/entity_events/langextract_extractor.py` | Existing 1.7.0 adapter handles people/place/organization/event pages through LiteLLM and verifies exact source text. Extend with a typed intermediate adapter; preserve per-record alignment failures/coverage instead of treating omitted invalid extractions as a successful empty corpus. |
| Existing legal work products | Monorepo `modules/Legal-desktop/api/legal_workspace/domain/work_product.py`; services/workspace.py | Reuse exact-content release approval patterns later. Unreleased sections currently mutate, released edits fork UUIDs; full immutable rough-draft branches are missing. |
| Existing strategy/tasks | Legal domain/strategy.py StrategyNote; domain/todos.py | Existing private notes/todos are useful later consumers. Missing full independently versioned theory/condition/assessment/decision semantics; no second task system is justified. |

## Every proposed variant: mapping and phase

“New” below means a missing contract/payload in the existing store boundary, not a new service, database, registry or mandatory report.

| Variant | Reuse / extend / adapt / new | Earliest operation and later use |
|---|---|---|
| source_account | Adapt existing retained source/turn + SourceSpan | Context: preserve source and speaker; never copy an assistant claim into the owner's account |
| assertion | Extend MentionAtom/ctx_statement occurrence | Context: extract attributed proposition and stance; analysis: assess contents |
| recollection | Extend attributed statement | Context: preserve hedge, knowledge basis, statement time and uncertain occurrence references |
| event_candidate | Adapt ctx_event_account and existing event identity references | Context: stated event account; analysis: reconcile identities or infer occurrence |
| issue | Adapt existing issue references; add missing typed payload | Context: recover a stated issue; analysis: evaluate relevance |
| interest | New payload over source-bound candidate | Context: retain noticed detail and stated significance |
| lead | Adapt open-item/task references | Context: recover stated lead; analysis: develop inquiry; no contact authorization |
| question | New typed open-item payload | Context: stated unresolved question; analysis: answer with scoped support |
| interpretation | New attributed payload | Context: recover an interpretation someone expressed; analysis: generate/test a new one |
| theory | Extend existing strategy-note semantics | Context: recover each theory; analysis: compare and assess |
| condition | New versioned condition payload | Context: recover prerequisite; analysis: evaluate satisfied/unsatisfied/unknown/disputed |
| assessment | Extend existing review/strategy-note references | Context: preserve attributed evaluation; analysis: make a new assessment |
| strategy | Extend existing strategy-note semantics | Context: retain each option independently of draft adoption; analysis: evaluate viability/selection |
| decision | Adapt actor-bound decision/reference pattern | Context: recover exact recorded choice, including ambiguity; current action permission requires separate authenticated authorization |
| task | Reference the existing task/todo identity | Context/analysis: a proposed task does not execute itself |
| draft_work | Adapt created-work identity | Context: retain title, purpose and independently retrievable alternatives |
| draft_revision | Extend exact ELT work extraction | Context: immutable exact text, source spans, parents/branch; later purpose-specific approval/issued state |
| review | Adapt append-only revision-pinned review | Source extraction check in context; analytical/evidence/legal review scopes remain distinct |
| report | Adapt retained analysis/work artifact references | Context: recover an existing report; analysis: generate a new scoped report; evidence/legal: approved purpose-specific issue |
| correction | Adapt immutable review/correction overlay | Any applicable phase: preserve the original and exact corrected revision |
| behavior_observation | Extend source-grounded observation/statement | Context: descriptive conduct or reported account; new interpretive judgments require analysis |
| behavior_annotation | New version-pinned classification payload | Context: retain a label found in source as attributed content; analysis: apply a definition anew |
| association_candidate | New typed semantic link | Analysis: proposed overlap/sequence/information-flow relationship; retrieve stated source relationships earlier as accounts |
| evidence_relation | New reified relationship payload at graph boundary | Analysis: scoped question/support/challenge/independence; does not promote evidence |
| pattern_hypothesis | Extend hypothesis/strategy semantics | Analysis: episode set, comparison population, contrary episodes and falsification |
| conversation_analysis_packet | New immutable extraction-attempt manifest | Context: bounded source scope, independently stored output refs, errors and coverage; also reusable for later analyses |
| event_reconciliation | New proposal/decision linkage | Analysis: new/same/related/split/defer; no similarity-only merge |
| evidence_assessment | New aggregation of reified relationships | Analysis: distinguish statement-made support from event-occurrence support |
| issue_analysis | New issue/assessment/gap aggregation | Analysis; later legal consumer may add separately checked legal authority |
| investigation_gap | Extend existing task/open-item linkage | Context/analysis: missing information, discriminating outcomes and closure basis; external acquisition later needs its own authority |
| change_impact | New revision dependency traversal result | Context: changed source/work dependencies; analysis: assess consequences; issued legal history remains immutable |

## Snapshot decision for integration

Use a captured input-set manifest containing exact existing source/turn revisions, independently stored record revisions, processing/recipe/prompt/model identifiers, and optional existing graph projection pins and Brain temporal metadata. This is an honest reproducible input snapshot, not a claim to corpus-wide historical replay. Historical reads must resolve exact pinned revisions and current access; they must not silently read latest content. Extend new platform record history deliberately. Keep unknown occurrence/statement dates unknown, and preserve existing uncertainty.

## Decision-model results actually found

The current saved Nov 12 scorecards are `modules/Probata/probata/docs/receipts/jev-eval/decision-test-20261112*.json`; raw corpus samples/rationales remain on the existing devbox. The router test used 150 turns from 29 conversations and six questions. Jev 1.14 matched the Opus reference on 92.8% of 900 answers, but identified only 39 of its 48 positive created-work examples. Luna's 93.0% aggregate agreement identified 32 of 48. These samples do not establish safe exclusion or detector acceptance.

The messaging gate distinguishes Matt-reviewed references from Opus-selected examples. For example, Clef matched 43/63 owner checks while matching 40/40 Opus checks; the Fable spot check also found shared misses on subtle tension. Preserve those reference sources and disagreements. A model-agreement score is not owner validation or a reason to discard an unflagged source.

The same recipes, exact input snapshots, few-shot examples and per-task model settings should be reusable by runtime extraction and evaluations. Prompt examples and held-out test samples need explicit separate roles to keep the evaluation interpretable. Model selection remains per task and measured; no single aggregate winner is installed by this reconciliation.
