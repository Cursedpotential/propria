# Analysis graph — design specification

**Scope:** semantic design for Reference, native messaging, Brain-reviewed knowledge, Analysis graph and intermediate work products. Working specification under TASK-11; explicitly approved owner boundaries govern. Detailed field-level reconciliation and substantive analysis/Evidence design remain open. Executable definitions are separately routed by the [schema contract index](../contracts/analysis-schema.md). No DDL or deployment is authorized by this document.

## 1. Ownership and inputs

Follow [PRP-003 §4](../../../../../docs/specifications/PRP-003_Data_Knowledge_and_Storage.md#4-domain-specific-authorities). PostgreSQL owns operational processing state and receipts. Temporal owns execution history. The adopted-source index, Reference and Analysis own distinct tables in `analysis/main`. Reference owns shared identity, aliases, definitions, documents and knowledge base. Analysis owns selected native messaging, normalized messages, reviewed knowledge and typed relationships. The [Chats workflow decision](../../../../../docs/decisions/2026-12-02-bulk-ai-chat-conversation-documents.md#reading-imported-conversations) governs current AI chat retrieval. Brain-specific workflow references in this design describe historical extraction and provenance. Geo remains in its existing scope until authorized integration, and the separate Evidence layer is deferred.

An AI chat itself does not enter Analysis. Only the owner-kept derivative knowledge and links enter it. A human-message thread is selected as a whole and retained using the native format contract; it need not pass through Brain. Review is not formal evidence promotion.

## 2. Record and relationship semantics

Keep each source occurrence and exact source revision/span, attributed account, proposition, reconstructed event candidate, observation, interpretation, hypothesis, assessment, review and created-work revision distinguishable.

| Graph role | Required meaning |
|---|---|
| Source foundation | Exact original occurrence, version, member/native locator and span |
| Account | Attributed statement, recollection or observation report, knowledge basis and uncertainty |
| Proposition | Specific statement content evaluated independently of its expression |
| Reconstructed subject/event | Stable identity, contested attributes and attributed supporting accounts |
| Behavior observation and annotation | Specific conduct and versioned definition, criteria, rationale, alternatives and missing context |
| Association and pattern hypothesis | Independently grounded member episodes, basis, comparison population, counterexamples and review |
| Evidentiary assessment | Exact proposition/question, stance, rationale, limitations, independence and time; not a finding of truth |
| Deliberation | Theory, strategy, condition, assessment and decision, separately versioned |
| Created work | Stable work identity and correctable exact revisions, parent branches and reviewed dispositions; never evidence |

Structural edges may link precise source spans, attributed speakers and typed objects. Semantic assertions, reconciliation proposals, classifications, dependencies and evidence relationships require their own source basis, revision and review semantics. Reify support/challenge relationships; a direct edge is a projection, not independent authority. A statement proving that something was said does not establish the event described. Preserve independent origins and distinguish repetition from corroboration. Do not infer transmission from later agreement or create unqualified person-to-person accusation/diagnosis edges.

Retain scoped revision references for cross-database work, strategy, approval, dependency, input/output and coverage references. Keep draft parent references and protect referenced review decisions. Reports explicitly enumerate their included revisions. Association candidates require more than one independently recorded member; change-impact paths are nonempty. Forbid self-evidence on create and update. Preserve exact evaluated questions. Empty arrays/defaults do not establish completeness. Table and field decisions belong to the separate schema contract and verified forward migration.

## 3. Identity, native source and review

Use one shared Reference identity authority and revision-pinned same-ID copies where needed. Preserve stable UUIDs, raw aliases and their assertions, external identifiers and account/source scope, dated applicability, source provenance, history, redirects and unresolved triage. Display names are not identity keys. Unknown numbers remain identifier records without invented people; only approved identity decisions attach them. Use actual holder and participant identity, retain unresolved native values, and apply the third-party-device/account flag with the recorded acquisition basis where applicable. Do not infer a holder from a message address. Use existing registry-first matching to enrich native Brain matching, not a duplicate registry.

Capture every native SMS/MMS/call attribute verbatim under its native name, including provider-specific extras, root/envelope metadata, nested parts, addresses and attachment references. Use the provider's documented fields and export's parse keys; do not scan case data merely to invent a schema. Verify attributes and nested element counts against stored keys for actual ingests. For other selected native formats, follow their exact schema and source-map contract. Preserve original version, occurrence, package, native positions and attachment relationships independently of content identity.

A selected thread is bound to the exact adopted package/generation/source-version and conversation key. Preserve durable owner decisions, request/retry identity and reviewed revisions. Reconcile raw selected records before publishing normalized message projections. Native positions and storage ordinals are different coordinates; preserve both when applicable. Use actual native record identity and preserve independent occurrences and multiplicity. No mandatory per-message cryptographic hash or body digest; efficient versioned matching fingerprints MAY be used with collision/equality verification. File/attachment integrity checks remain distinct. See PRP-003 for the full matching contract.

For AI chats use approved P2 Chonkie chunks; there is no metadata step (PRP-002 §8). analysis_candidate rows are proposed through the current ExtractApprovedChatClaims → ReviewClaimAndAssess durable child workflow (modules/engine/chatshistory/claims_workflow.go:26-100); each kept candidate is decided under /v1/review/* using P3 owner choices Keep | Modify to keep | Not now | Drop. Persist exact reviewed payload and checked links only after validating actual pack ID/version, versioned namespaced predicate mapping, source span, speaker attribution, knowledge snapshot and candidate/review coordinates. Unmapped, invalid or unresolved candidates remain held with reasons. A modification preserves the original and a distinct reviewed revision. Cancellation/rejection is not successful publication.

Reopen the pinned original export using occurrence/version, archive member if applicable, native conversation/message identifiers, and exact source span. Preserve source maps across chunking. Do not introduce durable per-message AI context rows or require old domain/segment labels to publish. Preserve provenance through every transformation.

## 4. Time and knowledge

Bind occurrence, statement, applicability and transaction/recorded meanings to existing temporal contracts. Discovery/known time reflects when the information became known to the relevant person, not ingestion. Preserve original time wording, uncertainty, clock/source metadata and exact revision/knowledge snapshots. Unknown occurrence dates remain unknown. Keep believed, literal and Geo-derived timeline views distinct. As-lived versus hindsight is a query over accurate temporal labels and knowledge scope, not a separate walk process. Grounded chronological links may describe supported sequence; they do not replace temporal fields.

Retrieve both current understanding of a past event and understanding at the earlier knowledge snapshot. Later corrections create new revisions and impact review; never silently rewrite an issued report.

## 5. Intermediate artifacts

| Artifact | Responsibility |
|---|---|
| Conversation Analysis Packet | Bounded extraction/run scope, exact proposed record/link revisions, errors and processing provenance |
| Event Reconciliation Record | New/same/related/split/defer proposals, evidence and reviewed application to stable identities |
| Evidence Assessment Card | Scoped source-to-proposition assessments, distinguishing support for an account from its contents |
| Issue Analysis Card | Relevant propositions, assessments, adverse information and gaps |
| Investigation Gap Ticket | Missing fact, discriminating information, possible custodian, proposed route and closure basis; not action authorization |
| Change Impact Record | Affected revisions and dependency paths, proposed rechecks or new revisions |

The six artifacts support the [eight living work products and 110 capabilities](intermediate-work-products.md). Use the [storage and typed publication contract](../contracts/analysis-storage-mapping.md) for each record destination and the [delivery plan](analysis-delivery-plan.md) for implementation sequence. Reuse existing typed models; graph roles are not instructions to create a table or service per name. Store independently versioned objects; packets and reports pin those exact revisions rather than creating another canonical store. Validate references before publication; use existing transaction/workflow mechanisms. Re-extraction preserves prior reviewed decisions, creates new candidates and marks affected outputs for reevaluation.

Behavior definitions are versioned with inclusion/exclusion criteria, examples, scope and evaluation notes. Record positive and adverse conduct separately. Compare temporal associations against counterexamples, non-overlap and a meaningful reference population; do not infer motives from overlap. Third-party communication analysis distinguishes actual messages, reported messages, repeated allegations, reactions and unknown links.

## 6. Required query and acceptance behavior

The retained query obligations include incompatible accounts and their knowledge bases; behavior hypotheses with contrary episodes and review scope; affectionate/adverse temporal association without inferred motive; independently documented transmission paths and unknowns; alternative, conditional and dormant strategies and draft branches; report dependency reconstruction at a pinned knowledge snapshot; affected reports and paragraphs after corrections; and source-checked status distinct from factual establishment.

Verify actual typed publication, revision lineage, qualified relationship constraints and source readback against the existing original integration checks. TASK-16/17/18/21/22/23 hold implementation and verification work. TASK-29/30/31/32 track Geo integration, substantive analysis, Evidence and Reference. No claim of completed deployment or entire 110-capability coverage follows from this design specification.
