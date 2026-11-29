# Five audit and plan families — current record

**Reviewed November 28, 2026 (Eastern).** This register connects the complete source reports, current requirements, original visual assets and remaining implementation work. Its source inspection baseline is `6eb09fce18b2a2ddf334fa7cfe2f3dda1382820b`. It continues TASK-11; Docstore execution is tracked separately under TASK-33. Source reports retain their original dates and limitations.

**The graph and intermediate-work requirements are current working references. Their complete implementation remains unfinished.** The [conformance review](graph-verification.md) traces current code to the requirements and records the gaps. The final consolidated specification set has not received final v1 approval. CocoIndex's installed software version is a separate fact.

## Reports, plans and supporting evidence

| Family | Complete report or current plan | Supporting evidence and current disposition |
| --- | --- | --- |
| UI and workflow audit | [Full UI audit and owner amendments](../../design/ui-ux-audit-20261128/README.md) | [Seven original mockups and gallery](../../design/ui-ux-audit-20261128/GALLERY.md), original image hashes, rejected existing Search/Studio/intake experience, current concepts and acceptance gaps. TASK-72 retains prototype/adapter implementation; TASK-73 covered the audit text. |
| Code simplification, modularity and hardcoding | [Exact supplied audit](../../archive/documentation-reconciliation-20261128/three-audit-inputs/Propria_Modularity_and_Unified_API_Audit.md) | [Implementation handoff](../../handoffs/HANDOFF-2026-11-28-modularity-unified-api.md) and [all 22 audit dispositions](../../receipts/2026-11-28-three-audit-reconciliation.md). The original is historical evidence; later implementation receipts qualify its findings. TASK-27 owns the runtime refactor. |
| Donor source integration | [Full donor audit](../../specifications/donors/source-integration-audit.md) | Five source ledgers below, [original handoff](../../handoffs/HANDOFF-2026-11-28-donor-source-integration-audit.md), [current adoption contract](../../specifications/donors/adoption-contract.md) and [later audit reconciliation](../../receipts/2026-11-28-three-audit-reconciliation.md). Source reuse, tested behavior and live parity remain distinct. |
| Analysis graph | [Current graph specification](../../../modules/Probata/probata/docs/specifications/analysis-graph.md) | [Storage mapping](../../../modules/Probata/probata/docs/contracts/analysis-storage-mapping.md), [schema index](../../../modules/Probata/probata/docs/contracts/analysis-schema.md), [delivery plan](../../../modules/Probata/probata/docs/specifications/analysis-delivery-plan.md) and [current conformance review](graph-verification.md). TASK-16/22/23 retain typed publication and readback. |
| Intermediate work products | [Current work-product specification](../../../modules/Probata/probata/docs/specifications/intermediate-work-products.md) | [All 110 capabilities](../../../modules/Probata/probata/docs/specifications/work-product-capabilities.md), [work-product contract](../../../modules/Probata/probata/docs/contracts/intermediate-work-products.md), the six artifacts and eight living outputs, plus original templates, models and fixtures below. TASK-23/30/31/32/38 retain implementation and reserved design work. |

### Full donor ledgers

- [Catalog, processing and retrieval](../../specifications/donors/source-ledger-catalog-retrieval.md): Dremio, RAGFlow, turbopuffer-gui and Weavit UI.
- [Temporal investigation and communications](../../specifications/donors/source-ledger-timeline-comms.md): Timesketch and SBV.
- [Document and annotation](../../specifications/donors/source-ledger-document-annotation.md): Retab, Extend and Label Studio evaluation.
- [Context and investigation](../../specifications/donors/source-ledger-context-investigation.md): INITE Brain, Taro and Synapse.
- [VPS evidence](../../specifications/donors/source-ledger-vps-evidence.md): the actual attempted checks and their limits.

The full report, five ledgers and handoff are preserved with their original bytes. Later fixes do not rewrite the audit's inspected baseline. The current adoption contract and later receipts explain changes in disposition.

## Original assets and preservation

The [artifact manifest](artifact-manifest.json) records source identities, byte counts, SHA-256 digests and Git blob identities. The seven PNGs, original image manifest and original image README are included under the UI audit's `assets/` directory. No image was regenerated, cropped or recompressed. The saved source ZIP is identified in the manifest; the gallery links each original PNG.

Four original Mermaid diagram sources are preserved inside their source reports: one in the modularity audit, two in the donor report and one in the context/investigation ledger. Their source hashes and locations are listed in the manifest. There is no separate original graph-plan illustration to recover from the inspected handoff.

The [original graph handoff](../../archive/documentation-reconciliation-20261127/docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/START_HERE.md) contains 42 committed files. All 41 file entries in its [original manifest](../../archive/documentation-reconciliation-20261127/docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/MANIFEST.json) were rechecked for exact size and SHA-256; all 42 Git blob identities also matched. This includes the original typed models, synthetic examples, fixtures, templates, crosswalk and validation receipts. [Source provenance](../../archive/documentation-reconciliation-20261127/docs/planning/intermediate-intelligence-20261113/handoff-original/SOURCE.md) and the [storage reconciliation](../../archive/documentation-reconciliation-20261127/analysis-storage-reconciliation-20261128.md) remain accessible for targeted audit.

The older [approved workspace image](../../design/workspace-system/assets/approved-workspace.png) remains preserved under its existing design package. Its dated approval and the later owner UI corrections are recorded in [APPROVAL.md](../../design/workspace-system/APPROVAL.md).

No independently verified frontend prototype code was recovered from the source ZIP, current UI audit directory, TASK-72 evidence or bounded workstation filename search. The saved images are complete as images; the frontend skeleton and adapter implementation remain open under the existing owner.

## Whether the plans are being followed

Documentation retains 110 capabilities, 31 typed transport forms, six intermediate artifacts, eight living outputs, seven reusable views, six optional packet presets, ten recipe obligations, sixteen integration checks and eight graph queries. These counts establish preserved scope.

The current code still needs the native per-candidate committed-result join, full namespaced pack/type mapping, exact original-source publication references, the Analysis/Reference storage and qualified-revision adapters, complete review access, and actual typed graph queries. The latest recorded P3 batch contains 5,954 held candidates; the current 5,000-candidate reader limit leaves 954 outside that view, and no P3 decision or typed publication was recorded. The [12-row conformance matrix](graph-verification.md) supplies source links and existing owners.

Keep the approved requirements as the target. Existing helpers, schemas, screenshots and audit preservation do not complete the required workflows. Substantive analysis, Evidence, Geo and unresolved identity/Reference and legal choices remain with their existing owner discussions.

## Docstore publication boundary

The owner's November 28 instruction authorizes preserving and committing these materials, cleaning Docstore, verifying CocoIndex v1 and maintaining file synchronization. This permits retrieval of the current working documents and dated audit evidence. It does not grant final normative approval to every specification or mark the implementation complete.

Preserve historical source bodies and revisions, exclude archived and retired material from ordinary active guidance, and retain explicit historical lookup. Index the committed current source bytes through the existing seven-root registry and governed publisher. Original PNGs remain Git assets linked from searchable Markdown; a Markdown index does not imply image embedding or image-content search. Runtime version, source-plan/application receipts, exact indexed hashes, ongoing scheduling and actual retrieval require separate live evidence.

The [Docstore publication and cleanup record](../docstore-publication-20261128/README.md) now preserves deployed CocoIndex 1.1.0 evidence, the exact source-upload receipts, provider-error diagnostics, partial-index readback, historical-preservation checks and scheduler status. The ordinary run was cancelled after NVIDIA embedding rejections; the index and recurring publication are not certified complete. The source mirror, indexed content, current-authority classification and final specification approval remain distinct verification boundaries.

## Verification boundaries

The independent artifact review verified all 16 formerly missing files, both newly archived originals, all 102 active relative link occurrences, and the original graph handoff. The artifact commit contains 29 explicit paths: 22 text files and seven original PNGs. The paired [source manifest](graph-verification-sources.json) pins the code inspected for graph conformance. Updated navigation preserves the original UI audit and delivery-plan bodies in owner-scoped archives. Only the delivery-plan wording was clarified from “eight views” to “eight living outputs, seven reusable views”; no requirement was reduced.

This record completes source accounting for the five named families. UI runtime acceptance, prototype code, donor parity, complete graph/work-product behavior and final specification approval remain explicitly open.
