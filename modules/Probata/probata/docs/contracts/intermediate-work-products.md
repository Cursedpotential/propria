# Intermediate work products — behavioral and assembly contract

Read the [work-product design](../specifications/intermediate-work-products.md) and [Analysis graph](../specifications/analysis-graph.md). Use existing executable contracts, not duplicate DDL. Requirements below are semantic obligations; exact schema mappings and implementation acceptance are TASK-16/23/30/31. Do not use these as a new mandatory execution pipeline.

## 1. Revision and scope invariants

Resolve every reference within its authorized case/container/source scope and exact revision. Source excerpts must match pinned original text. Unicode codepoint bounds are start-inclusive/end-exclusive where that locator is explicitly used; bytes, native coordinates and derived text spans are different coordinate systems. Reject invalid/ambiguous ranges; map original export spans through the native source map. Preserve uncertain, unknown and conflicting date interpretations; never fill occurrence or known time with ingestion time.

Ordinary revision parents must be within the same item. Draft branches can have multiple parents in one work; ancestry is acyclic and self-parenting is invalid. Preserve origin IDs, use optimistic concurrency and retry identity, and retain alternate/contradictory versions. An approved merge may later be split without loss of original source occurrences. A later review or correction creates a new record/revision; it does not overwrite issued history. Re-extraction cannot reset human decisions. Enforce allowed reference types and cross-scope permission checks in both storage and retrieval, including graph traversal and rendered results.

Persist exact source/author attribution, knowledge basis, original output, changed fields, rationale, evidence basis, model/prompt/recipe/config version where known, input revisions, output revisions and review decisions. Distinguish raw model suggestions, owner accounts, third-party statements, and quotes from documents. Unknowns remain explicit. Do not treat structural validity or source-checked extraction as proof, admissibility, independent corroboration or a court finding.

## 2. Strategy, condition and work revision contract

Maintain independent lifecycle, viability, selection and authorization states. Assessments remain separate versioned evaluations; the current viability projection points to its actual assessment basis. A dormant/conditional/deferred/unauthorized option is valid. A new discussion may reopen it without deleting earlier decisions. An unclear decision remains unresolved; silence or a model suggestion is not owner authorization.

Condition expressions may combine exact condition references in all/any groups. Evaluate against pinned evaluations: an established unsatisfied required leaf blocks an all group; otherwise preserve unresolved disputed/unknown leaves. A satisfied any branch may satisfy the expression, but unresolved alternatives remain recorded. Recheck on changed prerequisites; a condition evaluation is not independent factual or legal proof.

An authorization reference must resolve to an explicit effective action authorization, exact action, scope, actor, expiry/revocation where applicable and conditions. A selected option or approval for internal review is not permission to send, serve, file or delete. Do not infer authorization from a model output.

Keep stable work identities and exact, correctable content revisions, branch names/parents, content identity, media type, size, availability, attachments, comments/redlines, source dependencies and strategy pins where applicable. Preserve actual content or a durable version-pinned reference. Distinguish latest created, latest reviewed, approved for a purpose, actually sent and actually filed. Approved-for-scope requires its actual approve-draft decision; issued/delivered/filed states require actual activity evidence. Hash checks on created document bytes serve integrity, not mandatory hashing of each input message.

## Shared document editing in Analysis and Legal

Owner correction, November 28: document editing is equally an Analysis and Legal capability. Intermediate work products are living, editable human/agent working material, not merely generated reports or legal-stage exports. Use the shared Retab/Extend-derived document workspace and existing editor functionality to create, annotate, compare, revise and assemble narrative documents, structured tables, investigations, assessments, strategies and reports from exact source and typed record revisions. Maintain source return, comments/redlines, branch alternatives, authorship and explicit review or save actions. Do not require a legal workdesk transition to edit an analytical document. Reference owns created-work identity and its content revisions, which stay correctable because created works are never evidence (owner, 2026-11-29); Analysis owns typed analytical records and report dependencies. Editing document content does not silently mutate source bytes or typed facts; use the owning correction and review contracts. Legal consumes the same work identities/revisions or creates a source-linked purpose-specific derivative, with separate authority verification and approval/release. One shared editor operation and revision model, no competing document store.

See the [donor adoption contract](../../../../../docs/specifications/donors/adoption-contract.md#6-retab-and-extend--near-whole-adoption-of-both-document-applications). The acceptance path must cover editable Analysis work and subsequent Legal use, not only a legal document export.

## 3. View/packet assembly

Every assembled view/packet identifies purpose, audience, source scope, disclosure scope, selected exact revisions, knowledge snapshot and relevant filters. Present findings, adverse material, unresolved dependencies, review disposition and next work. Do not turn unavailable sources into negative factual findings. Freeze issued outputs and their dependencies; current dashboards can be regenerated from source-grounded records.

Tabular cell contract: row item revision, question ID/version, answer, answer state, source refs, reasoning, review state, reviewer and checked time. Keep answered, not found in this source, not applicable, insufficient context and unreviewed distinguishable. Cite each cell independently when passages differ.

Deviation view: baseline ID/revision, authority type, clause locator, trigger, expected action, observed event revision, exception, explanation, assessment revision, materiality reason and next action. Distinguish actual court order, agreement, adopted workflow, organizational procedure, proposed practice and other documented baseline.

Processing receipts preserve actual run/recipe/prompt/model/provider/config identity, input/output and snapshot pins, source/permission scope, start/completion time, proposed links, errors, skipped inputs, token/cost measurements when available, validation and review disposition. PostgreSQL owns operational processing state and receipts; typed derived objects link to them with analytical provenance. Partial or failed coverage must not be reported complete. Use existing export/representation contracts: exact original created files, JSON/JSONL structured outputs, Markdown narrative and approved rendered formats as needed. A rendered PDF/Word report is not the only copy of underlying knowledge.

## 4. Future analytical capability requirements (not installed workflows)

| ID | Purpose and output requirements |
|---|---|
| R01 Story decomposition | Exact speaker/source/context, split assertions, recollections, interpretations, event candidates, interests and questions; preserve attribution, negation, uncertainty and explicit decision scope. Zero outputs is valid when unsupported. |
| R02 Long-term idea reconciliation | Propose repeats/revises/narrows/broadens/competes/replaces/reopens with evidence, conflicts, exact target revision and retained draft alternatives. Latest alone does not win. |
| R03 Event reconstruction | Compare actor, place, time intervals and continuity; preserve conflicting attributes; propose reversible merge/split and unknown date worksheet, neutral chronology and coverage. |
| R04 Contradiction and countercase | Compare actual propositions, actor, event, time, scope, modality, quantifiers and knowledge basis. Retain compatible readings and adverse search scope. No deception or motive finding from textual difference. |
| R05 Conditional strategy | Evaluate prerequisites, consequences, assumptions, adverse factors, reversibility, alternatives and recheck triggers. Do not conflate viability, selection and action authorization. |
| R06 Investigation/discovery | Identify discriminating information, custodian, justified narrow scope, route and burden. If procedural context missing, keep a worksheet rather than ready-to-serve request. No invented deadlines; preserve privilege and privacy. |
| R07 Draft and cite check | Pin purpose, source statuses, strategy, prior revisions; preserve branches and sentence-to-source links; factual and legal cite checks separate, quote versus paraphrase, actual approval/release separately recorded. |
| R08 Change impact | Traverse direct/indirect version-pinned dependents; distinguish changed interpretation from unchanged source, mark stale/reopen and propose new revisions; preserve historical reports. |
| R09 Tabular review | Version questions, answer each cell from its own evidence; preserve contradictory passages, unanswered/failed/unreviewed counts and meaningful coverage sampling. |
| R10 Report assembly | Pin precise question/audience/as-of/scope; manifest before rendering, distinguish source facts, interpretations and decisions; preserve adverse material, assumptions and limits; no supported conclusion is valid. |

The selected future design may reuse, combine or subdivide these capabilities without losing their required semantics. No recipe authorizes a legal act, data migration or external disclosure. Model agreement is not proof. Do not implement new forensic recipes ahead of verified extraction and owner-approved substantive design.

## 5. Required integration acceptance

A first useful vertical path should reuse an actual existing parsed source, produce source-pinned typed candidates, preserve review and event identity, publish only the approved outputs, and demonstrate source-grounded readback and a living view. Evidence assessment/issue/gap and full work-product rendering follow the approved downstream design, not an invented prerequisite for context extraction.

| ID | Required check |
|---|---|
| IC01 | Earlier recalled occurrence preserves uncertainty and separate statement time; ingestion fills neither. |
| IC02 | As-of excludes later knowledge; current query can analyze earlier occurrence using later evidence. |
| IC03 | Source-checked extraction is not verified event; negation, modal/uncertain phrasing survive. |
| IC04 | Proof a statement was made is not automatically proof of its content. |
| IC05 | Repetition retains reporting chain and is not counted as independent corroboration. |
| IC06 | Similar recurring exchanges remain distinct absent sufficient reviewed identity evidence. |
| IC07 | Reprocessing produces correct new snapshot without duplicate events or lost review. |
| IC08 | Missing/failed inputs cause partial coverage, not complete-corpus claim. |
| IC09 | Behavior classification retains alternatives and exact versioned definition. |
| IC10 | Overlap does not establish causation/concealment/motive; positive and adverse counterexamples remain queryable. |
| IC11 | Conditions can be unknown/disputed; selected strategy still requires scoped action authorization. |
| IC12 | Alternative draft branches independently retrievable; review approval is not approval to send. |
| IC13 | New evidence identifies affected assertions, assessments, strategies and draft revisions without rewriting issued history. |
| IC14 | Cross-container/restricted permissions apply to source retrieval, graph traversal and output. |
| IC15 | Atomic or recoverable staged publication cannot reference unpersisted objects. |
| IC16 | Exact spans, original-file/created-work integrity where applicable, actual model outputs and input revisions reproduce the finding; no mandatory per-message crypto. |

The eight graph query acceptance obligations are in [Analysis graph §6](../specifications/analysis-graph.md#6-required-query-and-acceptance-behavior). Record actual run/fixture and scope, separate structural tests from live data acceptance and substantive accuracy. Do not treat the original standalone fixture receipt as production integration proof.
