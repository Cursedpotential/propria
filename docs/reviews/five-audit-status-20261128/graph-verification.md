# Graph and intermediate work products — conformance review

**Reviewed November 28, 2026 (America/New_York). Source baseline:** [`6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b`](https://github.com/Cursedpotential/propria/commit/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b).

**Finding:** the current working graph and work-product requirements are preserved and correctly routed. The implementation follows important parts of them, but the complete reviewed-extraction → typed graph → six artifacts/eight living outputs path is not yet demonstrated. The plan must remain the implementation target. Neither the existence of the contracts nor the latest P3 held-candidate screen establishes complete delivery.

This review inspected the nine current specifications/contracts, current transport models, current intermediate store/service/view routes, the active S5 publisher/projection, the committed-result validator, the current graph UI and the Reference works schema. It also read current Stele TASK-16, TASK-22, TASK-23 and TASK-32 and the latest committed TASK-22 runtime handoff. It did not apply schema, change a review decision, execute project tests, deploy, or query live case records. Runtime facts below are attributed to the dated handoff; they are not a new runtime test.

## 1. What is current and retained

The [graph specification](https://github.com/Cursedpotential/propria/blob/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b/modules/Probata/probata/docs/specifications/analysis-graph.md) and [work-product specification](https://github.com/Cursedpotential/propria/blob/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b/modules/Probata/probata/docs/specifications/intermediate-work-products.md) contain current owner boundaries:

- PostgreSQL owns operational processing state; Temporal owns execution history.
- Platform indexes adopted sources. Reference owns shared identity, definitions, reference knowledge and exact created-work revisions. Analysis owns selected native messages and reviewed typed analytical objects.
- AI chats remain source context; selected owner-kept derivatives enter Analysis. Native human conversations use their selected whole-thread route without mandatory Brain.
- Assertions, recollections, events, interpretations, behavior observations, hypotheses, evidence relations, reviews and work revisions keep distinct meaning and provenance.
- Source-checked extraction does not establish factual truth or promote evidence.
- Editing belongs in both Analysis and Legal through the shared document/revision model.
- Substantive forensic analysis, Evidence and the unresolved semantic/Geo/Reference design questions remain explicitly assigned and deferred where the owner reserved them.

The source inspection counted **110 unique capability IDs, 001–110, with no missing ID**, in the [capability catalog](https://github.com/Cursedpotential/propria/blob/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b/modules/Probata/probata/docs/specifications/work-product-capabilities.md). All **31 transport forms** are present: 20 foundation forms and 11 extension forms in the [unified contract](https://github.com/Cursedpotential/propria/blob/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b/modules/Probata/probata/server/contracts/intermediate.py) and its two payload modules. These counts establish retained source scope, not working persistence.

The retained scope is eight living outputs, twelve record families, seven reusable views, six optional packet presets, ten future recipe obligations, six intermediate artifacts, sixteen integration checks and eight graph-query obligations. The [reconciliation receipt](https://github.com/Cursedpotential/propria/blob/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b/docs/archive/documentation-reconciliation-20261127/analysis-storage-reconciliation-20261128.md) maps the original 44 record/artifact obligations and 32 relation obligations and records preservation of the original 42-file handoff. It distinguishes its earlier field-name comparison from type, constraint and runtime equivalence.

The shared specification index still labels this a **working baseline**, not a finalized publication. The application transport still uses `0.2-proposed` for `schema_version` and `contract_version`. These version labels are independent of the CocoIndex software upgrade.

## 2. Requirement-to-implementation evidence

| ID | Required behavior | Current source or recorded result | Assessment / existing owner |
|---|---|---|---|
| G01 | Preserve full graph and work-product scope | The current nine documents, 110 IDs and 31 transport forms are present. The original coverage receipt retains 44/32 obligations. | **Satisfied for documentation presence and routing.** Exact semantic equivalence and complete runtime coverage remain TASK-16/23. |
| G02 | Exact original source and approved P2 chunk lineage | The latest TASK-22 handoff records all 63 Brain documents indexed, all 153 source text turns matched to the original ZIP, exact source-link navigation and native candidate-to-run version joins. | **Recorded progress through held P3.** This is not a completed typed publication. TASK-22. |
| G03 | Apply native Brain review and verify each candidate's exact commitRef before typed publication | `package_analysis_publish.run` reads the P3 journal, reads the held batch, and calls `project_and_store`. Its Brain client usage in this path reads documents; it does not perform or join the required native per-candidate committed-result readback. The stronger `filter_committed_candidate` helper exists separately. | **Active integration gap.** Reuse and connect the native review/result contract and typed filter. TASK-22/23. |
| G04 | One versioned mapping from actual namespaced predicate and pack/version to the full applicable typed outputs | `selected_type` strips the pack namespace and recognizes only `asserts`, `reports`, `quotes` as claims and `event_occurred` as events by default. Legacy correction kinds can override the choice. The publisher also refuses `_general` candidates. | **Does not meet the current mapping contract.** Keep unmapped candidates held with reasons; do not broaden by generic fallback. TASK-22/23. |
| G05 | Original-export spans without mandatory permanent AI per-turn rows | `_read_retained` still queries `context_record` by generation/ordinal and rejects missing rows. The projection constructs turn/span/packet references from those IDs. The repaired P2/source reader does not remove this separate S5 dependency. | **Active integration gap.** Resolve the exact original/native source map through the existing reader while preserving pins and historical references. TASK-22/23/16. |
| G06 | Analytical objects in their owning Analysis/Reference stores, with qualified revision references | `IntermediateStore.prepare_schema` requires `propria/platform`; `publish` explicitly refuses non-context/Analysis publication. `IntermediateService.store` uses it. The eight-view and impact routes read its saved publications. The transport `RevisionRef` has only `item_id`/`revision_id`, while the current storage contract and SQL use a four-part scoped reference. | **Partial infrastructure, not the target analytical authority.** Reconcile actual callers and retained rows into the existing typed owner, and verify the reference adapter. No duplicate store or speculative DDL. TASK-16/23. |
| G07 | Graph queries over typed records and grounded relationships | `AnalysisGraph` reads event and claim pages from the Timeline API, then builds person/event/claim nodes. It performs two paging loops, each capped at 100 × 200 rows, and displays truncation. | **Useful bounded projection, not the complete typed graph.** Full semantic/query acceptance remains TASK-23. |
| G08 | Separate occurred, stated, known/as-of and recorded meanings | The graph's `when` helper falls back from occurred time to `said_at`. The contracts preserve temporal distinctions, and S5 contains separate statement/occurrence handling, but the inspected UI does not qualify that fallback in its shared date label. | **Presentation and semantic verification remain open.** Preserve unknown occurrence time and test actual as-of queries; do not infer known-at from ingestion. TASK-23 and the temporal design owner. |
| G09 | Six artifacts and eight full living outputs assembled from exact analytical revisions | All six artifact types exist. S5 constructs conversation packets for its claim/event subset. `render_living_views` groups a supplied validated bundle into eight homes and explicitly limits coverage to that bundle. Its current route remains attached to the old intermediate publications. | **Partial helpers and limited path.** Eight output headings do not prove 110 capabilities or six completed artifact workflows. TASK-23/30/31/38. |
| G10 | Immutable created-work revisions, branches, source return, integrity metadata and independent approved/sent/filed dispositions | Reference SQL contains draft_work, draft_revision, parent references, immutable events and a separate disposition table. The transport has content_sha256; the inspected SQL has content/content_ref but does not establish the full hash/media/size/attachment/redline/delivery mapping. | **Current documented mapping gap.** Verify the existing artifact/revision implementation and shared Analysis/Legal editing. TASK-23/32/38. |
| G11 | Held/rejected/cancelled work never becomes successful publication | The current P3 journal path checks owner, exact workflow/batch/revision, applied outcome and digest; source/quote checks and transaction/revision safeguards exist. Latest recorded P3 has no applied decision. | **Important safeguards present; integrated acceptance incomplete.** Native commit joins, complete candidate review and exact readback still required. TASK-22. |
| G12 | Preserve reserved downstream design work | Current delivery plan stages G/H keep substantive multipass analysis, Geo integration, Evidence and legal release with their existing owners. | **Correctly retained.** Do not invent these algorithms or silently mark them complete during documentation cleanup. TASK-29/30/31/38. |

### Exact code references

- [Active S5 publisher](https://github.com/Cursedpotential/propria/blob/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b/modules/Probata/probata/server/temporal/package_analysis_publish.py): `_decision`, `_selected`, `_read_inputs`, `_read_retained`, `run`.
- [Active S5 projection](https://github.com/Cursedpotential/propria/blob/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b/modules/Probata/probata/server/temporal/package_analysis_projection.py): `selected_type`, `_anchor_records`, `_packet`, `_materialize`, `project_and_store`.
- [Existing committed-result validator](https://github.com/Cursedpotential/propria/blob/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b/modules/Probata/probata/server/analysis/intermediate/committed_publication.py): validates document/decision membership, native commitRef readback, pack/version, namespaced mapping, original span, typed payload and source attribution. This is reusable code, not proof the active publisher calls it.
- [Intermediate store](https://github.com/Cursedpotential/propria/blob/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b/modules/Probata/probata/server/analysis/intermediate/store.py), [service](https://github.com/Cursedpotential/propria/blob/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b/modules/Probata/probata/server/analysis/intermediate/service.py), [API routes](https://github.com/Cursedpotential/propria/blob/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b/modules/Probata/probata/server/api/intermediate_routes.py), and [living views/impact helper](https://github.com/Cursedpotential/propria/blob/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b/modules/Probata/probata/server/analysis/intermediate/views.py).
- [Graph UI](https://github.com/Cursedpotential/propria/blob/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b/modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/analysis-graph.tsx).
- [Transport reference and graph forms](https://github.com/Cursedpotential/propria/blob/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b/modules/Probata/probata/server/contracts/intermediate_graph.py), [foundation payloads](https://github.com/Cursedpotential/propria/blob/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b/modules/Probata/probata/server/contracts/intermediate_payloads.py), and [Reference works schema](https://github.com/Cursedpotential/propria/blob/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b/docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/typed-analysis-20261123/2026-11-23-01-reference-works-and-definitions.surql).

## 3. Latest recorded real-run boundary

The [TASK-22 S4 handoff](https://github.com/Cursedpotential/propria/blob/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b/docs/handoffs/HANDOFF-2026-11-28-task22-s4-rate-limit.md) records a continuation that retained the same workflow/source/P2 approval and the completed Brain receipt after an approved, scoped Temporal reset. The resulting P3 revision 1 contains **5,954 held candidates**:

| Actual native pack | Version | Candidates |
|---|---:|---:|
| _general | 3 | 4,325 |
| ai_legal_strategy | 0.1.1 | 662 |
| ai_personal_history | 0.2.0 | 967 |

The Workbench returned **5,000**, reported truncation, and left **954** beyond that view's review coverage. It supplied 4,659 source-text spans that matched the original ZIP and 4,652 comparable single-turn quotes that matched; another 341 displayed candidates had no exact text span available. No P3 decision was submitted.

The current [held-batch reader](https://github.com/Cursedpotential/propria/blob/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b/modules/Probata/probata/server/review/held_batch.py) still defines `MAX_CANDIDATES = 5000`. The active S5 `_selected` rejects a truncated/incomplete batch. Consequently, approving only the displayed portion must not be presented as a complete route through the current full batch. Complete review access and publication integration are concrete remaining work.

## 4. Eight graph-query obligations

The [graph specification §6](https://github.com/Cursedpotential/propria/blob/6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b/modules/Probata/probata/docs/specifications/analysis-graph.md#6-required-query-and-acceptance-behavior) retains all eight obligations. No new actual-data execution of these eight was performed in this review.

| Query obligation | Current evidence boundary |
|---|---|
| Incompatible accounts and their knowledge bases | UI has claim/event/conflict representation; complete source-grounded typed publication and knowledge-scope query are unverified. |
| Behavior hypotheses with contrary episodes and review scope | Types and requirements exist; current graph UI is not a behavior-hypothesis reader. |
| Affectionate/adverse temporal association without inferred motive | Association, alternatives and counterexample requirements remain; no completed integrated query receipt inspected. |
| Independently documented transmission paths and explicit unknowns | Storage contract explicitly leaves exact writer/schema mapping open. |
| Conditional/dormant strategies and alternative draft branches | Transport/Reference contracts preserve these states; integrated persistence and retrieval proof remains open. |
| Report dependencies at a pinned knowledge snapshot | Dependency helpers exist over selected bundles; complete qualified report graph readback is unverified. |
| Affected reports/paragraphs after correction without rewriting history | Current helper returns recheck paths with history_rewritten=false; authoritative Analysis/Reference integration remains open. |
| Source-checked status distinct from factual establishment | The contracts distinguish these states; substantive/live acceptance is still required. |

All **IC01–IC16** remain recorded acceptance obligations. This review does not turn source inspection, a generated schema or historical standalone fixtures into passed production tests.

## 5. Preservation and next execution

The relevant current files are the four specifications (`analysis-graph.md`, `intermediate-work-products.md`, `work-product-capabilities.md`, `analysis-delivery-plan.md`) and five contracts (`intermediate-work-products.md`, `analysis-storage-mapping.md`, `analysis-schema.md`, `brain-reviewed-publication.md`, `selected-messaging.md`) under `modules/Probata/probata/docs/`. The schema index retains exact existing SQL paths. The original handoff is preserved under the documented archive path; its synthetic fixtures and original manifest are evidence, not current operational instructions.

The accompanying delivery-plan correction replaces “eight views” in stage A with **“eight living outputs and seven reusable views”**. It clarifies the already retained scope and does not change a requirement.

Continue within the existing tasks:

1. TASK-22 finishes full P3 review access, exact native reviewed-result joins, versioned typed mapping and original-span publication. The separate owner P3 choice remains distinct from general implementation authorization.
2. TASK-16/23 reconcile actual storage/reference/consumer contracts and perform the scoped reviewed-publication → graph/readback acceptance, preserving applied history and original source identity.
3. TASK-23/32/38 verify created-work revision and shared editing integration.
4. TASK-29/30/31/38 retain the owner-reserved downstream designs and later work-product acceptance.

The preservation/commit work can finish while these implementation tasks remain open. Final specification approval, complete graph/work-product delivery, the CocoIndex software version and current Docstore synchronization are separate claims and require their own evidence.

## Sources and reproduction boundary

The paired `graph-verification-sources.json` records the inspected Git commit, paths, exact Git blob SHAs and source URLs. Current task records used: [TASK-16](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-16), [TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22), [TASK-23](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-23), [TASK-32](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-32). Historical runtime and original-manifest results are explicitly attributed to their existing receipts. No case excerpts or credentials are included.

