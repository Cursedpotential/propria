# Messaging flow and integration ownership

This is an additive integration of the existing platform, with a verified phone-detector correction. Preserve the installed parsers, current DuckDB connector, Go/Temporal ownership, Studio membership and container-linked SurrealDB/SurrealFS views. New model selection, new namespaces and a replacement pipeline are not decided here.

```mermaid
flowchart TD
  A[Unity file and copy identities plus existing vectors] --> B[Filename/path and vector discovery]
  B --> C[Owner-started detector: candidate packages]
  C --> D[Matt creates container and adopts whole packages]
  D --> E[Consolidate packages into the B2 container vault]
  D --> F[Resolve committed membership and current source locations]
  F --> G[Existing DuckDB connector and native parsers through Temporal]
  G --> H[Native and normalized SurrealDB records with source locators]
  H --> I[Split/chunk with source coordinate maps]
  H --> J[People mentions, stated events and chronology]
  I --> K[Source-grounded tags and expressed-affect candidates]
  J --> L[Originals and results together through SurrealFS and existing cards]
  K --> L
  L --> M[Owner-directed analysis: relationships, behavior, mood and hypotheses]
  M --> N[Separate owner-directed evidence process]
```

Consolidation and processing are independently available after adoption. No closing, sealing or hashing prerequisite is introduced. AI records retain their AI labels and remain context.

Storage clarification, 2026-11-14 00:12–00:13 EST: original file bytes and extracted image/attachment payloads stay in B2. Normalized phone messages, including complete message bodies and native structure, stay in SurrealDB with their source/attachment references. Additional object-backed chunks cannot substitute for those message records. The database also holds metadata, entities, events, relationships, annotations and vectors.

| Responsibility | Existing owning component | Required integration |
|---|---|---|
| Discovery file/copy identity | Unity `casevault.index.files`; existing vector index | Replace remaining Studio `si` readers and prove copy/version completeness on a selected scope. |
| Candidate recognition | `ContainerStudio/src/propria_containerkit/detectors` | Keep candidates separate, whole-file packages, metadata-only pre-intake output. |
| Creation and adoption | Studio membership/proposals APIs | Owner intent, exact proposal revision, idempotency, stable container ID, committed membership revision. |
| Current B2 location | Existing Studio filesystem/placement resolver | Reuse the concurrent bridge correction; preserve saved source identity alongside current read pins. |
| Durable processing | `engine/packageprocess` and current registered Activities | Extend existing routes and archive/media handling; do not invent another orchestrator. |
| Native and normalized data | Existing ContextStore in SurrealDB | Preserve record identity, native fields, exact locators, parser generation and correctability. |
| Extraction and analysis | Existing extractor and intermediate modules | Read current generations, validate exact spans, keep interpretation type and phase explicit. |
| User views | Workbench Sources, Read, Context, People, Timeline and Graph | Render stored outputs and their actual completion/partial states; preserve conversation navigation. |

First useful live path: an owner-selected complete SMS Backup XML package, because a native SBV streaming route already exists. This is a recommendation for engineering validation, not an adoption or processing instruction already executed. Expand to Messenger, phone export groups and Snapchat after each route has its own connected proof.
