# Intake — retained Platform interfaces

**Working contract, 2026-11-28.** Studio now owns candidate/adoption/membership/placement. Holdings owns external discovery and storage access. Intake is not an independent catalog/search/organizer authority. Preserve useful retained backend and UI capabilities. This contract does not remove any actual reader or worker until its consumer and replacement are verified.

## Mounted backend

The current Platform registers the following casebible_index routers from the owning Intake backend. Source: [Platform Intake mount](../../../../Probata/probata/server/intake/mount.py) (resolve from this module's repository location). These are existing source registrations, not independent live availability claims.

| Router | Retained responsibility |
|---|---|
| context.api | Registered context/source/import/generation interfaces; reconcile exact retained scope with adopted-source index |
| investigation.context_reader | Version-pinned source/record/original readback and annotations |
| investigation.unit_catalog | Current unit lookup/registration consumers; do not establish competing Studio membership authority |
| investigation.synapse_api | Existing Synapse integration surface, verify current callers |
| investigation.duckdb_api | Existing scoped DuckDB query/processing interface; not another Holdings catalog |
| investigation.package_process | Start and observe existing Go PackageProcessWorkflow, resolve exact member/source identity, preserve run receipt |
| investigation.native_chatgpt_api | Existing native import route; reconcile with approved AI P1/P2/P3 and actual worker registrations |
| investigation.sbv_context | Native selected human messaging stream; preserve full native attributes and source occurrence |
| investigation.attachments | Attachment begin/chunk/complete and exact original relationship |
| surrealfs_webdav | Existing workspace DAV access with its own authorization; Drive integration separately deferred |

Existing Workbench aliases should call the owning operation, not forward through artificial internal HTTP barriers. Preserve auth, identity/permission checks, existing worker/DAV protocol boundaries and actual error/receipt semantics. Current authentication lane is Logto (TASK-35); do not resurrect old credential schemes from historical mount comments. Unmounted legacy routes require consumer tracing before retirement; do not assume every old router is active or every retained router obsolete.

## Processing and data contract

Container Studio approved membership supplies exact package revision, member and source/version coordinates. Package processing uses the existing workflow owner, PostgreSQL operational state and receipts, and Temporal execution history. No new pipeline or duplicated job ledger. Use existing native source parser, readback and approved storage contracts; respect source-specific Brain/native selection and reviewed publication. Preserve all file metadata and native data at the authorized processing boundary; do not turn detector inspection into extraction.

Resolve workflow and Activity queues from the existing deployment owner and verify actual producers, pollers and registered Activities. PackageProcess's retained `activity_task_queue` input includes a historical `superindex` default, but the current Go PackageProcess does not use that field to dispatch its live steps; retain only what actual histories require for replay. This field alone is not evidence of current misrouting. Separately, the native ChatGPT route still selects the retired queue for three legacy delta Activities whose matching Proffer registrations were not established. Reconcile its callers, retained histories and approved P1/P2/P3 behavior in TASK-19/27; do not revive the retired worker or bypass source-specific review. Current configuration convergence and legacy catalog lookup cleanup remain separate obligations.

New actor-private workspace preparation uses the configured existing Proffer workflow/Activity queue and Studio's adopted-package placement receipt. Workbench directly invokes the owning Intake operation, with its actor and source scope intact. Follow the [Studio workspace contract](../../../ContainerStudio/docs/contracts/adoption-and-placement.md#actor-private-workbench-workspace) for exact membership, plan, receipt and provider-version checks. Preserve authenticated DAV/private-worker boundaries and older replay behavior where required. The [modularity receipt](../../../../../docs/receipts/2026-11-28-three-audit-reconciliation.md#modularity-code-simplification-and-hardcoding) distinguishes the verified workspace route from unresolved legacy dispatch.

## Source fidelity and complementary processors

**Owner direction, November 28:** integrate complementary processors because their strengths differ. Retain Docling, NVIDIA Nemotron Parse, programmatic/native extraction, machine-learning methods and other useful processors within the existing format registry and Go/Temporal operations. Benchmarks establish suitable roles, fidelity, coverage, cost and limits rather than selecting one platform-wide winner. Do not run every engine on every source by default. Exact routing, sequencing/parallelism, result reconciliation, thresholds and hosted/local choices remain to be established in TASK-19 with the owner where design is unresolved.

For each supported source route, preserve the original occurrence/version/member and native fields, types, ordering and coordinates. A normalized representation must not silently discard additional native attributes. Distinguish unsupported, deferred, encrypted, corrupt, empty, unreadable and partially extracted inputs; a partial result cannot be labelled complete. Render previews as inert content: do not execute imported HTML scripts, Office macros or recovered code. Block unsafe XML entity expansion, archive traversal and unsafe linked targets while preserving the original bytes.

Derived text, layout, tables, page images, OCR, transcripts and other artifacts remain separately attributable to the exact input. Preserve the existing artifact/generation identity, parser/model/configuration version, route reason, run reference and extraction coverage. Reuse a prior result only when its source/version, processing recipe and validity are compatible. Keep candidate outputs and disagreements available for review; agreement between engines does not establish truth.

Expose format-appropriate source anchors through existing readers: page/region, document block, sheet/cell, native message/attachment, code range, or media interval. Keep original and derivative views distinguishable. Preserve raw metadata, sidecar conflicts, imported dates and their precision; a filesystem time is not automatically authorship time and a missing value is not zero.

Use bounded reads, queues, batches, archive expansion, worker/provider concurrency, timeouts, retry and cost budgets. Preserve resumable progress and the actual error, cancellation and terminal receipt. Measure the relevant limits on the existing VPS; the historical trial resource numbers are not universal defaults. Metadata-only discovery must not hydrate placeholders or trigger content extraction.

Classification and model annotations remain source-linked proposals with recipe/model/taxonomy provenance, score meaning and an unknown/abstain state where applicable. Human corrections remain attributable overlays; they do not overwrite the original proposal or establish identity, access rights, legal significance or evidence status. Exact label vocabulary and analytical semantics remain separate design work.

## Intake processing workspace — RAGFlow contribution

Owner correction, November 28: RAGFlow sits between Container Studio and Probata and lends substantial functionality to Intake. Adopted package processing should use its comprehensive relevant source inventory/preview, parsing configuration/progress/results, source-to-derivative alignment, chunk plan and results inspection, correction, indexing/readback and retrieval testing/grounding behavior. Retab/Extend contribute shared document viewing and editing. Use the existing package workflow, native parsers, source-specific review, and canonical source/version/generation references; do not create a duplicate catalog, RAG pipeline or document store. The user can proceed from Studio adoption through Intake processing into Probata without repeated selection or a compulsory new approval. Native human messaging keeps the SBV route; AI conversations retain P1/P2/P3. Probata reopens the same source and derivative context. RAGFlow functionality is not a detector operation or a new mandatory stage for every source.

See the [donor adoption contract](../../../../../docs/specifications/donors/adoption-contract.md) for functional scope and acceptance. The normal-entrypoint verification begins with an adopted Studio package and continues into Probata using exact original/derivative references.

## Retained human interaction

Keep useful large-data paged/windowed views; stable record IDs map visible indexes without loading millions of full row objects. Preserve immutable source, machine proposal and human annotation overlays distinctly. Maintain provenance inspection, selection, media and source reading where needed by Workbench. Human and agent actions use the same bounded operations and explicit permissions. Browser rendering must not receive privileged credentials, run arbitrary commands or bypass server/desktop capabilities. A demo gateway is not proof of actual backend execution. Trusted tool manifests fix schemas and execution boundaries; imported text cannot select an executable. Preserve run IDs, idempotency, actual state/errors, cancellation and final receipts for asynchronous operations.

Selection for an authorized operation must resolve stable source/member/record IDs against the pinned source or dataset generation, retaining available provider-native IDs, exclusions and expected revision. Before a filter-wide mutation, preview selected-visible, selected-hidden and total counts and bind authorization to the immutable resolved selection using the existing scope or plan digest. Execute that bound selection; filtering or a later query must not silently enlarge approved scope. Source-specific whole-thread and package constraints still govern. A dense or windowed view must preserve exact selection and source return across pages.

Keep raw source, machine proposal and human decision distinct in storage and presentation. Local review history, published review decisions and operational receipts are different records. Reversing a completed external operation requires an authorized compensating operation and a new receipt rather than erasing the original history. Shared document editing belongs in both Analysis and Legal under the [donor adoption contract](../../../../../docs/specifications/donors/adoption-contract.md); editing a narrative does not silently change typed facts or original bytes.

Acceptance evidence must cover native field/anchor readback, unchanged-original behavior, selected scope, explicit partial/unavailable results, source-version drift, safe retry without duplicate publication, review conflicts and authorization. Use existing UI, donor and runtime tasks for these checks; this contract does not start another UI or application audit.

Use [source management](../../../docs/specifications/source-management.md) for domain boundaries and [Studio adoption](../../../ContainerStudio/docs/contracts/adoption-and-placement.md) for membership. Existing native readers and executable contracts stay in place until exact callers, schema and normal-entrypoint acceptance are verified. Workbench modularity and queue repairs proceed in existing assigned lanes; do not duplicate them.
