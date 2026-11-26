# Propria: product and architecture

> Historical product and architecture reference, first recorded October 11, 2026, with later annotations. For current document routing, start with the [specification index](blueprint/index.md).

Propria is the umbrella for the owner's source vault, case knowledge, evidence record, investigation and legal work. Its everyday purpose is to help the owner find a source, check its relevance and integrity, choose an extractor, review the result, and fill gaps in context. These are the [owner's six steps](../modules/Probata/probata/docs/PURPOSE.md).

## Product map

| Part | Responsibility |
|---|---|
| **Consignatio / Case Bible** | The vault and source context. |
| **Intake** | Filesystem exploration, organization and review. |
| **Indicia Probata** | The evidence record: custody, parsing, normalization, provenance and export. Workbench is its operator surface. |
| **Indagatio Veri** | Downstream analysis, including the difference between what was knowable then and what is known now. |
| **Advocatio** | Legal research, claims, working drafts and owner review. |
| **Geo Data** (Workbench card; formerly Vestigia/TraceIQ, old app archived 2026-11-12) | Geodata investigation. Locations: `modules/vestigia-geodata_processor/README.md`. |
| **Family Court Workbench** | A local desktop surface for case records and the Family Court toolkit. |
| **Docstore** | Shared project documentation, decisions and agent recall. |

The [repository contract](../AGENTS.md), [naming canon](../modules/Probata/probata/docs/NAMING.md) and [system boundaries](../SYSTEM-BOUNDARIES.md) define these roles. One repository preserves their histories without combining their storage or authority.

## Architecture

These are the accepted product and data boundaries.

- **Sources retain their identity.** Originals, package membership, versions, hashes and source locators remain traceable through derived work. Context and search do not promote material into formal evidence; that remains an explicit owner action.
- **Storage follows the material's role.** PostgreSQL holds canonical evidence/control records. Weaviate serves semantic content search; raw AI chats may enter it directly, and selected derived canonical facts may go to PostgreSQL. SurrealDB is the governed, rebuildable relationship and temporal-analysis surface. Docstore has its own documentation store and tracking state. Case/corpus search excludes Docstore and development material. [Authority and storage boundaries](DOCUMENTATION-RECONCILIATION-2026-10-11.md).
- **Durable work is modular.** Temporal owns durable sequencing and retries; parsing, hashing, normalization and other Activities each do one job. Visual workflows and agent reasoning keep those boundaries. [Activity contract](../modules/Probata/probata/AGENTS.md#atomicity--every-unit-must-be-assignable-to-a-temporal-activity).
- **Time has two perspectives.** The as-lived view uses what was knowable at that point; hindsight uses later knowledge. Source availability and event time remain distinct, and unknown dates remain unknown. [Temporal contract](../modules/Probata/probata/AGENTS.md#the-horizon-delta-analysis-agent--downstream-and-not-an-intake-input).

## Implemented features

These are implemented building blocks with source and focused verification evidence. Their presence does not declare every product integration complete. Open work stays in the [current handoff](DOCUMENTATION-RECONCILIATION-2026-10-11.md).

**Docstore**

- Semantic documentation search, bounded recall and document retrieval.
- Notes and decisions with revision history, status and authority flags.
- Hash-checked source updates that preserve replaced originals, plus index freshness and change-processing verification. [Feature verification](receipts/docstore-original-return-20261011/ACCEPTANCE.json) and [retrieval verification](receipts/docstore-original-return-20261011/CANONICAL-SIX-INDEXED-BODIES.json).

**Indicia Probata**

- Parser selection pinned to an exact parser and version. [Implementation](../modules/Probata/probata/modules/engine/activities/parser_runtime.go).
- Distinct custody hashes, context-integrity fingerprints and reproducibility digests. [Implementation](../modules/Probata/probata/modules/engine/activities/hashing.go).
- Modular normalization with lineage, validation, sealing and publication checks. [Implementation](../modules/Probata/probata/modules/engine/activities/normalized_pipeline.go).

These Activity contracts have [parser](../modules/Probata/probata/modules/engine/activities/parser_runtime_test.go), [hashing](../modules/Probata/probata/modules/engine/activities/hashing_test.go) and [normalization](../modules/Probata/probata/modules/engine/activities/normalized_pipeline_test.go) tests.

**Advocatio**

- Claim records with revision history, source links, gaps and follow-ups. [Behavioral tests](../modules/Legal-desktop/tests/test_claims.py).
- Draft editing, with a fork when a released section changes. [Behavioral tests](../modules/Legal-desktop/tests/test_draft_edit.py).
- Owner review and gated release candidates. [Behavioral tests](../modules/Legal-desktop/tests/test_review_release.py).

**Intake**

- Bounded CSV/JSON import for review and column inference. [Behavioral tests](../modules/Consignatio/Intake/src/features/import/dataset.test.ts).
- Review search, filtering, sorting and stable selection. [Behavioral tests](../modules/Consignatio/Intake/src/domain/reviewQuery.test.ts).

**Family Court Workbench**

- Case summary, search, graph, timeline and factor-map views.
- Docket, memos, status, sources, references, evidence log and evaluations.
- Case exports and a Claude chat pane. [Implemented surface](../modules/family-court/workbench/sidecar/server.mjs) and [sidecar tests](../modules/family-court/workbench/sidecar/tests/server.test.mjs).

_Byline: Codex · GPT-6 · 2026-10-11. Product reference distilled from owner contracts, implementation and verification sources; operational histories remain in their linked receipts._
