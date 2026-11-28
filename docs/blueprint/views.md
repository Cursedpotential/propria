# Propria architecture views

Working logical views. The [shared specifications](../specifications/00_START_HERE.md) govern; these diagrams do not claim deployed services, table names or approved Evidence design.

## Lifecycle

```mermaid
flowchart TD
 H[External Holdings discovery] --> C[Container Studio candidate and bounded preview]
 C --> A[Explicit adoption and placement]
 A --> P[Source-specific processing]
 P --> M[Owner-selected native human threads]
 P --> B[AI metadata and chunk approval]
 B --> R[Brain held candidates and owner review]
 M --> N[Analysis Main]
 R --> N
 G[Geo] --> N
 Ref[Shared Reference knowledge] -.-> B
 Ref -.-> N
 N -. future design .-> E[Evidence layer]
```

Geo and Analysis Main remain physically separate for now. Evidence promotion is not automatic. The Geo arrow denotes analytical integration, not a database migration.

## Data authority

```mermaid
flowchart LR
 T[Temporal execution history] --> J[PostgreSQL operational state and receipts]
 J -. status projection .-> P[SurrealDB Platform adopted-source index]
 D[DuckLake external inventory / B2 Parquet] --> H[Holdings API]
 D --> L[Tantivy lexical projection]
 D --> K[Embedded SurrealKV structural projection]
 H --> P
 Ref[SurrealDB Reference] -. shared IDs and revision pins .-> B[Brain context]
 Ref -. shared references .-> A[Analysis Main and Geo]
 B --> A
```

PostgreSQL also holds DuckLake metadata and Holdings operational state. Analytical provenance remains attached to derived records. Drive is the permanent bulk library; B2 is platform storage and protected Vault.

## Development/runtime boundary

```mermaid
flowchart TD
 Git[Version-controlled specifications and source] --> Agents[Scoped development agents]
 Stele[Stele decisions and task ownership] --> Agents
 Engram[Engram original discussions and handoffs] --> Agents
 Agents --> VPS[Existing VPS devbox and authorized release workflow]
 VPS --> Runtime[Propria runtime]
 Git -. after approval, repair and redesign .-> Docstore[Docstore publication and retrieval]
```

Development knowledge and agent memory are not case intelligence or runtime processing authority. Follow PRP-004 for progressive discovery and PRP-005 for acceptance.
