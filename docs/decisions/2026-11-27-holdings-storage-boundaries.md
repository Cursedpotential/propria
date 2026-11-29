# Holdings, catalog, platform persistence and storage boundaries — 2026-11-27

**Status:** Re-established owner directions; implementation and schema details remain subject to verification. Incorporate into the existing PRP-001–005 specification consolidation, not a competing blueprint. This record documents architecture, not completed deployment.

## 1. Decisions

| ID | Direction |
|---|---|
| D01 | Distinct external Holdings and ingested platform knowledge domains. |
| D02 | Holdings is the unified discovery interface; Superindex stays retired. |
| D03 | DuckLake replaces Unity/Delta catalog implementation after verified migration. |
| D04 | DuckDB is the analytical, reconciliation and ELT engine. |
| D05 | Tantivy handles external bulk full-text search. |
| D06 | Embedded SurrealKV handles external relationship projections and traversal where useful; no duplicate authoritative inventory or standalone service. |
| D07 | One Holdings container hosts catalog, indexing, search, graph access, workers, API and associated MCP. |
| D08 | Expose Holdings MCP through existing ContextForge. |
| D09 | Reuse existing PostgreSQL for DuckLake metadata and durable Holdings operational state. No new PostgreSQL server. |
| D10 | Consolidate standalone SurrealDB deployments into one SurrealDB 4 instance. |
| D11 | SurrealDB is primary ingested platform knowledge/application store, including appropriate relational records; reconcile individual PG tables before migrating. |
| D12 | Ingested native SurrealDB full-text, graph and vector search. |
| D13 | No duplicate ingested Tantivy index without demonstrated benefit. |
| D14 | Retain SurrealFS logical workspace/filesystem; verify B2 backing. Existing Drive integration requirement remains deferred under blueprint TBD-001. |
| D15 | Google Drive is the permanent bulk Holdings destination and general library. |
| D16 | B2 is platform object storage and protected Vault only, including DuckLake Parquet as platform operational data and critical backups. Current bulk B2 corpus is a migration source. |
| D17 | Deduplicate while migrating to Drive, not after copying everything. |
| D18 | Bulk processing and transfers server-side; Windows is development/control endpoint. |
| D19 | Preserve identity, occurrences, historical locators, package integrity, quality evidence, hashes, lineage and recovery records. |
| D20 | Verify data, functionality and consumer cutover before retiring obsolete implementations. No implicit authorization to destroy originals or historical versions. |

The owner clarified that reuse of the existing PG was a question, not a prohibition. PostgreSQL-backed metadata and operational state supersede the briefly proposed embedded DuckDB-only catalog. Embedded SurrealKV is not another standalone SurrealDB instance.

## 2. Architecture diagrams

### 2.1 Unified architecture and adoption boundary

```mermaid
flowchart TB
  UI["Propria / Probata Workbench / agents"]
  CF["Existing ContextForge"]
  UI --> CF
  UI --> HAPI
  CF --> HAPI
  subgraph H["External Holdings — one container"]
    HAPI["Shared discovery API / MCP"]
    DL["DuckDB + DuckLake"]
    T["Tantivy external full-text"]
    KV["Embedded SurrealKV relationships"]
    W["Indexing and reconciliation workers"]
    HAPI --> DL
    HAPI --> T
    HAPI --> KV
    W --> DL
    W --> T
    W --> KV
  end
  CS["Container Studio → Intake → approved processing"]
  TEMP["Existing Go / Temporal"]
  HAPI --> CS --> TEMP
  subgraph P["Ingested platform"]
    S["One SurrealDB 4 instance: records, relational, graph, vectors, native FTS"]
    SF["SurrealFS logical workspace"]
    S --- SF
  end
  TEMP --> S
  HAPI -->|"ingested search scope"| S
  GD[("Drive: permanent bulk holdings")]
  B2[("B2: platform / Vault / DuckLake Parquet")]
  PG[("Existing PostgreSQL: metadata / state")]
  VOL[("Persistent volumes: DB and indexes")]
  GD --> W
  DL --> PG
  W --> PG
  DL --> B2
  SF -. "backing to verify" .-> B2
  KV --> VOL
  T --> VOL
  S --> VOL
```

### 2.2 Single Holdings runtime

```mermaid
flowchart TB
  C["Platform callers / ContextForge"]
  subgraph H["ONE replaceable Holdings container"]
    API["API and MCP / scope routing"]
    D["DuckDB / DuckLake"]
    T["Tantivy"]
    K["Embedded SurrealKV"]
    W["Bounded indexing workers"]
    API --> D
    API --> T
    API --> K
    W --> D
    W --> T
    W --> K
  end
  C --> API
  PG[("Existing PostgreSQL: metadata, checkpoints, receipts")]
  B[("B2: managed Parquet / operational objects")]
  G[("Google Drive: bulk source bytes")]
  V[("Persistent volume: graph / index segments")]
  D --> PG
  D --> B
  W --> PG
  W --> G
  T --> V
  K --> V
  API -->|"platform scope"| S["Existing SurrealDB 4 target"]
```

### 2.3 Deduplicate during migration

```mermaid
flowchart TD
  SRC["Consolidated B2 bulk corpus + legacy sources + existing Drive"]
  REC["Recover historical inventory, occurrence and package records"]
  INV["Inventory destination Drive"]
  MATCH["Compare compatible hashes, sizes, native IDs and quality"]
  PKG["Resolve atomic groups and placement"]
  REUSE{"Verified usable destination copy with correct structure?"}
  COPY["Necessary server-side transfer"]
  VERIFY["Verify bytes/version, member paths, destination native ID"]
  SAVE["Record receipt; update locators and indexes"]
  FINAL["Google Drive: permanent deduplicated bulk library"]
  KEEP["B2: platform / Vault / critical backups"]
  RET["Verified redundant bulk B2 retirement per retention policy"]
  SRC --> REC --> INV --> MATCH --> PKG --> REUSE
  REUSE -->|Yes| VERIFY
  REUSE -->|No| COPY --> VERIFY
  VERIFY --> SAVE --> FINAL
  SAVE --> RET
  PKG -->|"platform or Vault"| KEEP
```

## 3. Responsibilities and non-scope

| Component | Owns | Does not own |
|---|---|---|
| Holdings | Shared discovery, external search, catalog access | Ingested intelligence or package adoption |
| DuckLake | Bulk catalog tables, snapshots, history | Platform identity registry |
| DuckDB | Queries, joins, ELT, reconciliation | Competing authoritative catalog |
| Tantivy | External lexical projection | Canonical document store |
| Embedded SurrealKV | External structural relationship projection | Duplicate authoritative inventory |
| Holdings workers | Scans, hashes, bounded extraction, incremental indexes | Independent workflow authority |
| Holdings MCP | Catalog and retrieval tools | Authentication gateway |
| Gemini Librarian | Library organization, classification, assisted discovery | Unrestricted destruction or competing catalog |
| SurrealDB 4 | Ingested records, appropriate relational data, identity, graph, vectors, native FTS | Entire external corpus |
| SurrealFS | Logical filesystem, workspace and file association | Independent physical storage authority |
| Container Studio | Container identity, package membership and structural integrity | Object storage or parser |
| Intake | Adoption, registration and controlled placement | Parallel engine |
| Brain | Applicable typed extraction and intelligence | Independent identity registry or compulsory route for all formats |
| CocoIndex | Incremental extraction/indexing where applicable | Identity/storage ownership |
| Probata / SBV | Discovery, preview, review, results | Duplicate persistence/search |
| PostgreSQL | Catalog metadata, operational state and required relational infrastructure | Universal content store |
| Go / Temporal | Durable orchestration and workflow history | Competing identity authority |
| ContextForge | Existing MCP gateway | Catalog ownership |
| OpenList / rclone | Provider access and verified transfers | Package/identity authority |
| LiteLLM | Model routing | Source storage |
| Authentication infrastructure | Access controls | Content ownership |

Logical functions do not imply separate containers. Evaluate existing DuckDB ELT consumers before possible absorption into Holdings. Original intermediate work-product handoff and tri-temporal graph plan remain governing; no change to their contracts.

## 4. Persistence and physical boundaries

| Data | Owner / location |
|---|---|
| External inventory, content identities, occurrences, quality observations, historical locators, bulk reconciliation | DuckLake / B2 Parquet |
| External graph projection | Embedded SurrealKV, persistent volume |
| External lexical index | Tantivy, persistent volume |
| DuckLake transaction/catalog metadata | Existing PostgreSQL |
| Holdings operational checkpoints, scan history, errors, retry state, migration receipts | Existing PostgreSQL; coordinate with Temporal, no competing workflow journal |
| Workflow execution history | Temporal |
| Entity/alias registry, adopted container identity and membership | SurrealDB target |
| Ingested messages, structured records, events, claims, observations, temporal relationships, vectors and native FTS | SurrealDB target |
| Platform agent memory | SurrealDB where applicable; existing shared-agent memory services not implicitly retired |
| Original bytes | Registered physical provider, Drive for bulk / B2 for platform and Vault |
| Development library | Google Drive; Google notebooks and Gemini librarian as knowledge environment |
| Persistent volumes | Active database files, Tantivy segments, embedded SurrealKV |
| Scratch | Bounded, very short lifetime, not stored on the server, explicit and working cleanup (owner 2026-11-29; PRP-003 §10) |
| Workstation | Canonical source editing/control, not bulk processing or transfers |

Keep container replaceable, state durable and index/checkpoint recovery resumable. Do not mount database engine storage directly on an object-storage filesystem without a supported durability model. SurrealDB physical database storage and SurrealFS object references are different.

## 5. Definitions and invariants

- Physical object: stored bytes or provider-native object.
- Content identity: equivalent bytes/content supported by verified compatible digests.
- Occurrence: a particular source/provider/account/location/version representation.
- Locator: address used to retrieve an occurrence, not identity.
- Version: particular revision of an object or record.
- Atomic group: resources whose relative paths and dependencies must remain intact.
- Candidate: proposed collection/package before adoption.
- Package: adopted typed registered source unit preserving structure.
- Container: persistent logical workspace of packages, associated files, typed records and derived works.
- Quality observation: condition determination with evidence and observation time.
- Recovery candidate: possible usable replacement for missing/damaged material, not verified equivalent until checked.
- Derived work: output of a recorded transformation.
- Catalog registration: discoverable asset/association representation, not a second identity.
- Migration receipt: recorded transfer, destination identity and verification.

Move changes locator, not logical identity. Preserve every valid historical occurrence and member relationship even when bytes are deduplicated. Compare digest algorithm, size and provenance; filename/size is only candidate evidence. Distinguish unknown, empty, zero-filled, scrambled, suspected damage and verified good. Indexes are rebuildable projections. External discovery/indexing is not ingestion; detectors only detect, and adopted package parsing follows existing approved workflow. Bulk full-text extraction must not bypass adoption or create platform-derived records. No flattening, renaming or fragmenting packages; no new identities without reconciliation. Default discovery prefers a usable copy while retaining specialized damaged/duplicate/recovery access.

## 6. Migration requirements

Recover legacy records and preserve source snapshots; inventory Drive before copying; reconcile equivalent content and atomic groups; define destination placement; reuse verified destination copies only when required structural relationships remain intact; transfer only necessary material server-to-server; verify native Drive IDs, bytes, version and member structure; update catalog and search projections incrementally; retire redundant B2 bulk copies only under verified move and retention rules. No unauthorized destruction. Keep B2 operational objects and Vault. Use existing Go/Temporal where applicable.

## 7. Recovered data scope

| Historical dataset | Rows / units |
|---|---:|
| Unity files v7 | 3,204,376 |
| Archived copy records | 5,020,594 |
| Historical source occurrences | 1,577,233 |
| Historical atomic units | 610 |
| Historical package members | 128,862 |
| Historical zero-hash references | 196,344 |
| Archived vectors | 447,730 |

Counts refer to different snapshots/scopes, not additive unique files. Preserve provenance and verify actual live coverage. Existing code-catalog Unity dependencies also require reconciliation. Source: November 27 external index recovery checkpoint and catalog pilot receipts.

## 8. Observed status vs target

- DuckLake and postgres extensions loaded from dedicated writable devbox directory; local DuckLake catalog persisted and reopened.
- Existing PG dedicated `holdings_ducklake` database/restricted login created; 1,000 real records imported and reattached successfully using local smoke-test Parquet, not B2 production tables.
- Embedded SurrealKV 10,000-record pilot tested; not full production graph.
- Tantivy 0.27.0 installed in isolated devbox dependency directory; not a deployed service.
- Native B2 remote works. Existing S3-compatible access returned 403; production DuckLake storage pending. Desktop existing rclone config and `~/.secrets` directory located; credentials must stay out of Git and chat.
- Existing standalone SurrealDB v4.0.1 and v3.3.4 observed; consolidate to one v4 instance only after verification. Analysis DB and exchange mounts currently local ext4; SurrealFS source integration exists, B2 object mapping not verified.
- One Holdings service, ContextForge registration, full inventory migration, Drive migration and Unity/Delta retirement pending. No source files moved/deleted by this checkpoint.

## 9. Retirement and unresolved contracts

Unity/Delta catalog replacement and SurrealDB 3 consolidation are planned cutovers, not completed retirement. Preserve historical snapshots, reconcile all consumers, compare reads, verify backups/restores and confirm safe cutover. Superindex remains dead; do not revive it. R2 is legacy; reconcile remaining dependencies. Evaluate existing DuckDB ELT container and duplicate search deployments before consolidation.

Resolve exact namespaces/database permissions, per-table PG-to-Surreal migration, embedded graph materialization, Tantivy fields/analyzers/extraction boundaries, S3 credentials via existing secret management, table paths, operational-state reuse, search scopes/fusion/authorization/source links, Drive destination account/hierarchy, vector lineage/reuse, MCP contracts, resource limits and mounts. These are not silent schema choices.

## 10. Documentation and assignment

Integrate decisions into PRP-001 governance, PRP-002 component boundaries/diagrams, PRP-003 ownership/definitions, PRP-004 agent scope, PRP-005 migration and acceptance criteria. Catalog assignment owns Holdings implementation; separate documentation assignment owns overall consolidation. Review existing governing paths and newer decisions before editing. Engram continuation: conv_WF-N9RtotWOGX9SOlcd6N. See `../blueprint/index.md`, `../DEAD-PIVOTED.md`, `../OWNER-RULES.md` and original intermediate intelligence handoff.

No production migration or service retirement authorized by this document alone. The exact B2 mapping, individual table migrations and final embedded graph schema are unverified.
