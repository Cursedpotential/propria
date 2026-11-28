# PRP-003 — Data, knowledge & storage architecture

**Status:** continuation review candidate · 2026-11-27 · [index](00_START_HERE.md)

## 1. The governing invariant: atomic structural integrity

**OWNER.** The existing corpus is fragmented because earlier agents dismantled directory and file structures that needed to remain together. Atomic grouping and package adoption exist to prevent that failure. Preserve original structure before optimizing storage, search or organization. An individual physical object is not necessarily an independently manageable unit. A file, directory, archive, multipart export, database bundle or dependent resource set can constitute such a unit. Do not distribute members by extension, subject or inferred usefulness. Classify the collection, preserve its internal structure, and move the entire approved boundary as a unit.

Recovery of previously fragmented material is a distinct operation from preservation of intact material. Establish relationships from original paths, archive manifests, export identifiers, references, contents, hashes and alternate copies; retain uncertainty where reconstruction is incomplete. Never silently manufacture a complete package or discard a candidate based on its location alone.

Examples: multipart Takeouts; Messenger thread folders with JSON/media; SMS/MMS XML plus attached resources; HTML with dependent resource directories; database backups with companion files; other archives and their required members. Prefer intact complete archives where equivalence is confirmed at file/member level; extracted copies may be useful for recovery. Do not assume archives are identical from names or total size.

## 2. Definitions and identity boundaries

| Term | Definition |
|---|---|
| Physical object | Individual stored bytes or provider-native file object |
| Source occurrence | Particular original or alternate representation at a source account, provider, location and version; distinguish from content identity |
| Atomic group | Dependent resources that must preserve their relationships and relative structure |
| Candidate | Proposed source/package boundary, not yet adopted; may be manual or detector-generated |
| Package | Adopted, typed, registered manageable unit preserving its original structure; associated manifest, metadata, container membership and catalog registration |
| Container | Persistent logical document store/information workspace spanning packages, associated files, derived works and structured records; not a Docker container, per-container database, bucket or mandatory archive |
| Derived work | Output of a recorded transformation; may be a file, document, record, graph relationship or other typed representation |
| Catalog entry | Discoverable registration of asset, occurrence, placement, relevant metadata and relationships; not a new content identity |
| Physical locator | Provider-specific account/bucket/Drive ID/path/version or equivalent reference; not the object's logical identity |

**TARGET.** One stable identity per logical entity/object/package/container at its appropriate granularity. A change in provider or path changes a locator record, not identity. Preserve occurrence and version relationships even when identical content can be represented once. Do not invent identities, conflate message/content identity with source occurrence, or build independent registries for each component. Exact current schemas and relationships are TBD-003.

## 3. Package and container representations

**OWNER / RECOVERED.** Each adopted package has a managed parent directory with a `.propria` metadata folder and manifest, retaining its original file/directory structure. Container membership and catalog registration identify its ownership. The container has a logical identity and larger document store in SurrealDB. SurrealFS provides a filesystem-oriented representation where appropriate; records can also exist directly as database objects rather than artificial JSON files.

Illustrative, not an approved new naming scheme:

```text
Container_Name/                   # meaningful container label
  .propria/                      # container metadata and manifest as applicable
  Package_A/                     # managed package directory, not a source rename
    .propria/                    # package metadata, manifest and locator references
    <original directory/file structure, unchanged>
  Package_B/
    .propria/
    <original directory/file structure, unchanged>
```

The original filenames and relative paths are retained. Exact manifest names/schema, metadata duplication policy, `.propria` rules for preexisting paths, ownership and lifecycle transitions must be recovered from existing contracts. Metadata sidecars and catalog projections are views/registrations of the same identity, not separate competing authorities. Provider-level directory relocation may not be transactional; coordinated workflow must detect and recover partial moves without presenting an incomplete package as complete.

One container workspace encompasses:

- SurrealDB document/record identity, package relationships, membership and relevant metadata.
- Registered original objects (Drive or B2 according to policy; current sources scattered).
- Associated and uncompressed/extracted files, attachments, working documents and derived reports.
- Structured records such as normalized messages, participants, events, assertions, observations, entities, vectors, graph relationships and temporal information.
- Source/version/generation references, provenance and processing history through their owning systems.

A database-native record need not be serialized into a physical file merely to become visible in a container; conversely, an associated file need not be fully embedded into a database document. The workspace is a logical association across representations. Retain the existing adopted SurrealFS direction; its physical storage bridge is specifically deferred (TBD-001). Do not assume all original or extracted bytes must live in SurrealDB.

## 4. Domain-specific authority, not one canonical database

| Domain | Intended owner / persistence | Status |
|---|---|---|
| Application relational and document state | SurrealDB target where compatible; existing service-owned PostgreSQL records retain authority until validated migration | OWNER direction; table-by-table mapping TBD |
| DuckLake internal catalog metadata and transaction snapshots | Existing PostgreSQL instance, isolated catalog database/schema using a supported DuckLake backend | OWNER / RECOVERED target; existing pilot, production binding TBD |
| Holdings operational checkpoints, errors, scan history, retries and migration receipts | Existing PostgreSQL for operational state; DuckLake for historical external catalog observations | OWNER / RECOVERED; reconcile overlapping receipt and Temporal ownership, no competing workflow journal |
| Remaining infrastructure state | Existing PostgreSQL service owners (including Temporal if configured) | Preserve required dependencies; no blanket PG retirement |
| Logical entity identity and aliases; semantic relationships; graph/vector/agent memory | SurrealDB domain records | OWNER / RECOVERED; verify registry and actual schemas |
| Container identity, package and membership decisions | Container Studio; intended persistence SurrealDB records/edges | OWNER / TARGET; verify conflicting legacy persistence |
| Structured normalized and derived information | SurrealDB under applicable data contracts | RECOVERED; source-specific schemas and namespace TBD |
| Filesystem-facing container workspace | SurrealFS, associated records and storage references | OWNER / RECOVERED; bridge TBD |
| Durable workflow execution and history | Go / Temporal; PG operational journaling where owned | RECOVERED; verify transitions |
| External file catalog, occurrence/locator history, recovery and migration observations | DuckLake tables, backed by B2 Parquet; DuckDB query/ELT | OWNER target; exact schema TBD |
| Adopted membership and placement decisions | Container Studio / existing SurrealDB contracts; catalog projects registered links and observed locators | OWNER target; reconcile actual authority |
| External lexical index | Tantivy inside Holdings; rebuildable projection keyed by stable content and source coordinates, persistent volume | OWNER target |
| External structural relationship graph | Embedded SurrealKV inside Holdings; rebuildable projection of catalog source/member/locator/recovery relationships, persistent volume | OWNER / RECOVERED target; no duplicate authoritative inventory |
| Ingested full-text, vector and graph indexes | SurrealDB | OWNER target |
| Catalog adapter and analytical execution | DuckDB | OWNER; exact connection and data contracts TBD |
| Original file bytes | Registered provider/location; permanent bulk Holdings in Drive, B2 platform operational store and protected Vault | OWNER; migration not completed |
| Development knowledge | Google Notebooks and Drive sources | OWNER |
| Development documents / data / bulk storage | Google Drive designated cleaner account | OWNER |
| Source code and approved engineering contracts | One monorepo/local canonical working tree synchronized with GitHub main | RECOVERED |

PostgreSQL is not the universal content store. Canonical authority describes which representation governs a particular domain, not where every record must be persisted. Earlier PostgreSQL canonical/container references require reconciliation, not automatic wholesale migration. Historical namespace rules (`intake` / `analysis`) conflict or differ in granularity from later `propria.platform`, `analysis/main` and other reported runtime records; inspect actual schema and permissions before fixing names or applying changes. No new namespace/database/schema is authorized here.

## 5. Catalog, Holdings and DuckDB

**RECOVERED.** The original Unity adoption was intended to consolidate multiple catalogs/indexes/search systems. Holdings replaced SuperIndex. Distinguish the following responsibilities even if a single implementation covers several: physical inventory, occurrence/content identity, structural membership, storage locators, catalog registration/governance, search, and analytical access.

**OWNER — November 27.** Retire Unity and Delta after verified replacement. DuckLake is the transactional external catalog; its internal catalog metadata stays in PostgreSQL, and its table data resides in a dedicated B2 Parquet prefix. DuckDB provides query, reconciliation, validation and ELT. Tantivy provides bulk lexical discovery across external holdings. Embedded SurrealKV provides external structural graph projections and traversal, not a competing catalog. All three functions, DuckLake access, bounded workers and API/MCP run inside the one Holdings container with persistent volumes for index/graph state. Existing PostgreSQL owns DuckLake metadata and appropriate Holdings operational state; Temporal owns workflow execution history. The target is one standalone SurrealDB 4 instance for ingested full-text, semantic/graph search and appropriate platform relational data; do not create a duplicate ingested Tantivy index or treat the standalone Surreal instance as a bulk external catalog. D06/D07/D09/D10 in R10, with E15 owner clarification. Holdings replaced SuperIndex and remains the unified entry point. PostgreSQL protocol compatibility alone does not establish that SurrealDB can serve as a DuckLake metadata backend; keep the supported PostgreSQL backend unless compatibility is proven and separately approved.

**Boundary:** a physical file can be cataloged, externally indexed, classified or migrated without being adopted or ingested. Adoption and processing remain explicit Container Studio/Intake actions. A source move changes locator/occurrence history, not the identity of its bytes or derived content. DuckLake records external observations and references authoritative logical membership; it does not independently create containers or claim membership. Existing Surreal vector projections and unresolved locators are reconciled, not discarded.

Required catalog semantics include source occurrence, provider locator, parent/member relationships, structure, package/container association, file and content identity, version, condition, duplicate/supersession and derivation/provenance. Do not reduce the corpus to flat file rows disconnected from their structures.

## 6. Primary-copy policy and deduplication

**RECOVERED.** The primary discovery results should surface one usable copy. Keep duplicates, damaged/scrambled, zero-filled and empty occurrences independently discoverable in specialized searches, without allowing them to dominate normal Container Studio candidates. A readable/previewable file is not automatically corrupt; corrupt, scrambled, zero-filled and empty are not synonyms. Condition claims require evidence. Preserve distinction between identical content, independent source occurrence, alternate representation, partial backup and superseding backup. For overlapping full backups, do not lose unique records, metadata, attachment dependencies or source history; prove member-level coverage. If normalized messages are identical across exports, a shared content record can retain all occurrence/participant/version links without duplicating bytes. Preserve native schemas for original/source-specific representations; normalize only at the intended processing phase.

An older owner decision allowed dropping redundant full backups when all content is represented by a superseding backup. This is not blanket permission to delete files now. Current storage consolidation, archive retention and explicit deletion authority apply; verify any contemplated removal separately. Do not classify based solely on quarantine/backup paths.

## 7. Storage tiers and migration direction

**OWNER.** The current original corpus is scattered across multiple Google Drives, OneDrive, R2, B2, local storage and potentially other locations. The designated cleaner Google account, with already-paid 5 TB capacity, becomes the primary bulk original-file and development-library destination. Deduplicate as part of migration to the permanent Drive bulk Holdings library, not after copying everything. B2 final role is platform operational storage and protected Vault (including managed DuckLake Parquet and critical backups), not a permanent bulk corpus store. The current mixed B2 bulk corpus is a migration source. R2 is legacy; actual remaining data/dependencies must be reconciled before retirement.

| Tier | Target purpose |
|---|---|
| Drive | Bulk originals, development documents/data, ordinary archives, legacy imports, noncritical or redundant historical representations retained as appropriate |
| B2 | Platform operational objects including DuckLake Parquet, protected Vault, critical backups and evidence where required; current bulk B2 data is a migration source |
| VPS | Active engine database/index volumes, embedded SurrealKV and Tantivy segments, bounded processing/cache/scratch; not a permanent bulk archive |
| Workstation | Canonical source editing/control endpoint and existing local holdings awaiting controlled migration; not a data-transfer or processing hub |

Storage moves should be cloud-to-cloud or server-to-server where possible, preserve original structure, source identity, version/occurrence metadata and verifiable integrity, register the new locator and avoid unnecessary copies. Do not silently overwrite a mismatched destination. Reconcile B2 version-retention rules with Drive semantics; do not presume equivalence to object lock or independent backups. No paid storage retirement or migration performed by this checkpoint.

## 8. Development knowledge environment

**OWNER.** Google is Propria's working development knowledge platform and general library/storage, not its actual application runtime. Use a cleaner, designated destination account as a curated library, progressively migrate recovered legacy material into it without inheriting fragmented structures. Drive holds files, data, documents and archival sources; lean heavily into Google Notebooks (NotebookLM/Gemini Notebook) for source-grounded knowledge, research and shared understanding. Use native Drive Projects and notebook integrations across supported products, plus Google Search, Gemini personalization, Skills and Tasks where appropriate. No requirement to integrate each into runtime. Actual product/plan availability, synchronization and agent access remain to verify; do not assume unsupported automation or bidirectional synchronization. Gems are not the target customization mechanism.

Gemini is a collaborative librarian/knowledge curator alongside Claude, Codex and ChatGPT. It discovers, classifies and organizes approved collections, helps other agents find relevant current material and archives superseded work. It must not sort atomic members independently, create parallel hierarchies, flatten source structure, overwrite original content or silently dispose of files. Establish destination taxonomy and policy before bulk migration; use shared instructions and reusable Skills referencing one policy. Design the Drive hierarchy for development knowledge, not a mirror of every runtime module. Notebooks can form logical research contexts referencing the same sources rather than physical duplicates. Approved specifications have one version-controlled authority; library references and exported copies are labeled accordingly.

## 9. Deferred integration

**TBD-001 — REQUIRED:** SurrealFS ↔ Google Drive integration. Keep both architectural roles. Candidate approaches: existing OpenList/WebDAV, Rclone, native Drive API, SurrealDB-supported file buckets, existing adapters. These are options, not a decision to deploy all of them. Resolve after structural/document consolidation and initial refactor. Requirements: stable identity, atomic structure, membership, provenance, file access, associated/derived resources, controlled writes and no competing storage/catalog authority. Provider API semantics, streaming, file IDs, duplicate names, performance, versioning and interrupted-operation recovery must be verified in that later technical review.

Source basis: current discussion; R1–R6, E1–E8, E11–E12, E14; [index](00_START_HERE.md). All physical placements and live schema details remain unverified or migration targets unless separately established.


## 10. Data contract glossary — November 27 clarification

| Concept | Authority / meaning | Must not imply |
|---|---|---|
| External holdings | Original or alternate source material outside adopted analytical knowledge; catalog in DuckLake | Ingestion or evidence status |
| Content identity | Comparable verified digests and size, with provenance; candidate IDs retained when hashes are missing or suspect | All occurrences or packages are interchangeable |
| Source occurrence | Provider/account/native ID/version or dated observed path with historical provenance | Canonical bytes or independent corroboration merely because there is another copy |
| External text index | Tantivy projection keyed by content ID, extraction version, segment/source coordinates | Authoritative text, automatic semantic extraction or evidence admission |
| Ingested knowledge | Selected, processed, typed records and derived work in applicable SurrealDB contracts | Automatically verified fact or evidence |
| Logical membership | Container Studio decision; SurrealDB persistence target | Physical folder placement alone establishes adoption |
| Migration receipt | Observed verified transfer/reuse, exact destination ID, member coverage, source/destination integrity, status | Authorization to delete source or change evidence status |
| DuckLake catalog metadata | SQL-backed internal table/snapshot/transaction metadata in PostgreSQL | A second application-wide relational database authority |

### Index/storage lifecycle

Use existing digest evidence before rehashing. Exact deduplication groups content without erasing occurrence history or required member multiplicity. Near matches are candidates only. Tantivy may index selected supported external content once per content/extractor version and link all eligible occurrences; absent stored text, snippet reconstruction needs the source or extracted text. Keep index shards on suitable VPS storage with bounded disk usage and consistent object-storage backups. Do not use FUSE/WebDAV as a writable database/index filesystem without verified filesystem semantics. Use remote execution, selective parsing and bounded scratch; no workstation-scale transfers. Google Drive is the permanent bulk library target, while B2 is reserved for platform operational data and the protected Vault. Deduplicate during migration, using verified destination copies and intact atomic groups; preserve source occurrence and version history. Active database/index volumes remain durable engine-managed state, not object mounts. No indiscriminate deletion, flattening or overwrite. SurrealFS physical bridge remains TBD-001.

## 11. Source-grounded knowledge and graph bindings

**RECOVERED:** original `Graph_Semantics.md`, corrected `05-graph-adviser-rev.md`, COVERAGE owner corrections and Nov 26 handoff (Engram `conv_hNvt1pdyuYHSAOUZdIZi3`). These are semantic requirements and references, not a substitute DDL.

- Keep source revision/exact span, statement occurrence, asserted proposition, reconstructed event, attributed observation, classification, association candidate, hypothesis, evidentiary assessment, working analysis, decision and immutable created-work revision distinguishable. One shared proposition can have multiple independent or non-independent assertions. A record that an allegation was made is not proof that the alleged event happened.
- Preserve separate occurrence, statement, applicability and system/transaction meanings, plus knowledge-snapshot reference. The tri-temporal/parallel timeline design distinguishes believed, literal and GPS views and with/without-hindsight retrieval. Bind to existing time contracts; retain uncertainty and undated material. Never substitute ingest time for an unknown event date. A proposed same-event link is not an applied reconciliation.
- Preserve native identity/aliases/external IDs and reviewed `identifies` semantics. Unknown numbers remain identifiers without invented people. Device holder and third-party device/account flag are not inferred from message address; record acquisition basis where applicable. **OWNER, November 24:** migrate the shared registry to SurrealDB, available to the rest of the application as well as Brain (`conv_1QLcSP8U6qwrhTMXIWsG6`, seq 1–2). Preserve existing stable entity/person UUIDs, not names as record identities; names are display/lookup values, and two people with the same name remain distinct. The reviewed lossless import defines one Reference authority (`reference/case`), with same-ID/revision Analysis projections. Keep raw alias assertions and their original IDs separately from normalized identifiers; preserve kind/status, temporal applicability, free-text periods, provenance, prior revisions, merge redirects and triage. Preserve unsupported entity/history forms instead of silently coercing them to people or dropping them. Registry-first matching enriches the native Brain matching ladder; an external ID, inferred name match, or registry outage does not prove an identity. Exact target, source/proposal/registry revision and authenticated owner decision govern canonical changes. Physical migration, non-person mappings, triage, consumer cutover and current live parity remain TBD-003/010; no claim of applied migration.
- Keep behavior observations separate from versioned classifications and pattern hypotheses (including favorable and unfavorable observations, alternatives and falsification criteria). Do not create unqualified person-to-person accusation edges. Evidentiary stance is a reified, revisioned assessment with source, proposition, rationale, limits and independence, not an unqualified true/false edge.
- Selected messaging retains all native attributes (and an extra catch-all where contract calls for it), versioned source references and normalized read projections. AI-chat kept typed objects point to original export, conversation and exact source turn/span rather than raw Analysis chat turns. Created-work revisions remain retrievable, never overwritten as if they never existed.
- Source locator, stable native-record identity, matching fingerprint and cryptographic integrity digest are different concepts. **OWNER, November 26–27:** no required cryptographic hash on individual messages; database-level line deduplication where needed; a record-level hash is acceptable where useful and must be placed at the most effective point of the existing flow. This clarifies, rather than reverses, the earlier ruling (`conv_1S0r2jCvzSSxZx5iG-ciW`, sequences 16–18; current owner clarification). Preserve original-file integrity and existing digest evidence. A retry/source-return identity must resolve the source occurrence, exact version, native record/member position and applicable scope independently of any content fingerprint. **TARGET recommendation:** use a lightweight, versioned non-cryptographic matching fingerprint only where needed, computed once from already-available fields in the existing raw-ingest/normalization/database-reconciliation path and reused; prefer the existing database-side reconciliation after raw records have been captured when its inputs are already present. Do not add a detector pass, separate hashing activity or review gate. The fingerprint accelerates candidate matching; verify identity using native IDs, source context, direction, timestamps, record values and multiplicity, not the fingerprint alone. Preserve every source occurrence, attachment association, native field and original position even when a normalized projection is deduplicated. The exact algorithm, canonical input encoding, database placement and legacy ID/reference migration remain TBD-003/010 implementation choices pending source/benchmark verification, not another owner decision about mandatory cryptographic hashing. This is not DDL, destructive cleanup or deployment permission.

[Original graph semantics](https://github.com/Cursedpotential/propria/blob/66d20159aa7ba7ac9de101f26480323139b82cd1/docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/Graph_Semantics.md) · [Corrected graph proposal](https://github.com/Cursedpotential/propria/blob/66d20159aa7ba7ac9de101f26480323139b82cd1/docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/05-graph-adviser-rev.md) · [Coverage](https://github.com/Cursedpotential/propria/blob/66d20159aa7ba7ac9de101f26480323139b82cd1/docs/planning/intermediate-intelligence-20261113/COVERAGE.md). The corrected graph file labels its DDL advice only; separately authorized later applies must be tracked by individual receipt. Preserve the existing proposals and schema rather than introducing a parallel envelope or new namespace.


## 12. Source-specific schema continuity — review consolidation

Use the original graph semantics and typed contracts, not a new generalized ontology. This section extracts requirements from the historical schema streams recorded in PRP-005 §10. Dated SQL remains evidence of earlier implementation or a candidate, not an automatically governing target.

- **Native versus normalized:** actual format schemas, parse keys and upstream source definitions govern incoming records. SMS, MMS, call and Messenger JSON/HTML preserve their own fields, nested attachments/addresses, extra attributes and source/version positions. Normalized message/call views are distinct rebuildable projections. Exact original/native occurrence retrieval, selected whole thread, source-side direction, multiple observed numbers and independent occurrences must survive normalization. No mandatory per-message cryptographic digest or generic incoming-data table. A lightweight record-level fingerprint is permitted where it materially helps the existing database deduplication path; compute it once at the effective boundary, retain independent source-occurrence identity, and verify matching without treating the fingerprint as unique identity. Preserve existing historical keys until the replacement is verified; dedup is database behavior where needed, not loss of source occurrences.
- **Identity and provenance:** one shared SurrealDB identity authority, with dated identifiers, holder and attribution decisions, explicit unknowns, preserved revisions and lossless import. Analysis copies are scoped projections, not second authorities. Preserve source acquisition and original version/locator on each occurrence independently of content digest. Do not collapse original occurrences into a scalar content-addressed record that loses history. Exact physical key/namespace migration remains under TBD-003/010.
- **Typed graph:** retain original artifact and record families, proposition vs attributed claim, revisions, evidence-relation stance and evaluated question, distinction between candidate and decided links, behavior observations/definitions/classifications/hypotheses, strategy/condition/assessment/decision, immutable draft history, and knowledge snapshots. No new ungrounded person-to-person accusation edges. Native Brain matching and conflict holds govern its candidate outcomes; Analysis projects applied outcomes and exact relation grounds, not a competing conflict solver.
- **AI extraction provenance:** actual native Brain relevance-selected pack and version, one versioned predicate-to-contract mapping, extraction run and exact source/version/span anchors. The previous domain and segment-domain taxonomy is not a current Analysis authority. Preserve historical provenance and verify every dependent field/type/writer/reader before changing the schema. Held items remain held when mappings, exact spans or endpoints cannot be validated; no per-message AI-context persistence prerequisite. No authority inversion between Brain, Analysis and formal evidence promotion.
- **Time and review:** keep occurrence, statement, applicability, transaction and available-knowledge semantics distinct; preserve believed/literal/GPS views and uncertainty/undated records, exact revision pins, idempotent review and correction replay. Only applied reconciliations establish decided event identity. Existing locked review and actor semantics need exact mapping to authorized review versus delegated workflow actions; do not add unrelated approval gates.

**Retained constraint semantics from the November 16→22/23/24 comparison (RECOVERED, reconcile exact runtime contracts before implementation):** preserve scoped revision references for cross-database strategy/approval/input/raw-output/coverage/dependency references; immutable draft revision lineage with protected parent references; explicit included revision set for reports; independently grounded association members (more than one member) and nonempty change-impact dependency paths. Evidence links may evaluate a proposition directly, separately from an attributed statement or reconstructed event; forbid self-evidence on create and update, retain exact evaluated question, and protect referenced review decisions. Preserve the locked review journal and its idempotent replay, without inheriting an obsolete test-delete exception as a production rule. Empty default arrays in definition criteria/examples and branch names are storage defaults, not proof of complete criteria or branch recovery. Confirm which namespaces consume `time_bound`/`postal_address`; the older Reference definitions are absent from the inspected later Reference streams, while Analysis contains concrete types and consumers. Do not create unused duplicate types simply to match a historical inventory. See PRP-005 §12 for statement anchors and disposition.

The canonical field-level specification must preserve applicable types, defaults, nullability, enums, assertions, endpoints, referential behavior, indexes, function signatures, constraints and tests from all contributing designs. PRP-005 §10 records the bounded source comparison and remaining checks. The original corrected graph and later SQL files have not been retired or rewritten. Final target and archive disposition await the existing owner HITL checkpoint.

## 13. Cross-module schema authority: current investigation boundaries

The monorepo contains separate legacy and current schema lineages for the adopted source registry, Probata SQL/Surreal contracts, INITE Brain native migrations, Vestigia raw/derived geo schemas, Docstore document/memory schemas, Consignatio/Container Studio and Intake, Legal-desktop and Family Court. Do not flatten them into one generic table or reapply historical migrations. The single SurrealDB 4 instance is a **target deployment**: it does not decide namespace/database ownership or make every store eligible for migration. Preserve actual local/remote authorities until each migration is validated.

- Separate physical source, content, occurrence, version, locator, native record, normalized projection, typed analytical object, evidence and reviewed relationship identities. This is compatible with the existing D02 historical source-identity packet but its exact field representation still needs reconciliation.
- Preserve format-specific incoming records and raw provider fields, precise source and parser/generation pins, typed normalized/derived forms and exact versioned review records. Remove mandatory per-message crypto only from the intended working-message contract; never rewrite already-applied SQL or infer a bulk DROP/UPDATE grant.
- Preserve raw geo data independently of derived visits, trips, points, classifications and corrections; retain precision, provider semantics, source/subject scope and verified identity. Earlier PostGIS canonical guidance is historical in light of the Nov 10 Surreal-only geo ruling; retain geometric and temporal accuracy requirements. Actual physical geo database placement and final migration remain unresolved. **OWNER, November 16, 21:53–21:56 EST (Engram `conv_X-QQmtKiywxvEYoU5v0vB`, seq 63–69):** Geo, normalized messaging and owner-kept Brain-derived knowledge belong in the same Analysis home for combined analysis. Shared reference data such as aliases may be copied into Analysis and later Evidence when required for use; copies are scoped projections with stable identity/revision, not independent authorities. Keep this logical direction settled; the adviser’s physical `analysis/main` consolidation recommendation, current Geo schemas, and a held move require separate exact verification and authorization. Do not invent a new graph store or infer authority to relocate Geo now.
- Retain private legal work and review state independently of court-ready products, including strategy/draft branches, source-pinned authority references and immutable issuance/adoption facts. Existing Legal-desktop SQLite and Family Court shared-store configurations need exact table and interface mappings, not a blanket migration decision.
- Docstore and shared-agent memory schemas remain separate logical ownership domains. Root `scripts/docstore/schema` and Probata-local Docstore schema copies are both in scope; identify exact caller, revision and applied history before declaring either obsolete. Donor native migrations are not automatically Propria-wide schemas.

Full inventory and individual current/superseded/pending dispositions are in PRP-005 §11. This section does not introduce new table names or authorize DDL.

## 14. Record identity and matching — owner clarification, revision 6

The following is a review contract and migration specification, not a live schema change. Keep the existing A-06/A-08/A-11/A-12 requirements and TBD-003/010, rather than introduce a separate dedup system.

| Logical concern | Required meaning | Recommended execution boundary (TARGET) |
|---|---|---|
| Source file integrity | Original-byte digest and algorithm, provider/account, version and retained locators; equivalent bytes do not erase occurrences. Reuse a verified digest rather than hash the same original again merely to navigate it. | File inventory/registration and existing integrity workflow |
| Native occurrence/retry identity | Source occurrence, exact version/member, native record ID or exact native coordinate and applicable scope. Preserve duplicate-looking records within one export; parser/generation lineage is distinct from original occurrence identity. | Native parse and durable raw persistence; enforce idempotency on the existing write boundary |
| Matching fingerprint | Optional lightweight record-level digest over versioned matching inputs from retained native fields. Do not use body text alone, do not treat it as custody evidence, and do not create a globally unique constraint on fingerprint values. Keep content/attachment changes and representation differences available for verification. | Prefer existing DB-side dedup/normalization after raw capture; alternatively compute once during the same ingestion write if already-materialized fields and measured performance make that better. Reuse existing implementation/registry and persist only useful results. No second complete pass solely for hashing. |
| Duplicate reconciliation | Match candidates with native IDs when available, device/source-side perspective, native time and precision, sender/recipient context, source record attributes and attachment/part identity as relevant. Check actual comparable values and occurrence multiplicity; a hash collision is not a merge. Same text and same time may still be distinct communications. | Existing database-level reconciliation and normalized projection |
| Graph/review continuity | Original source links, historical raw and normalized IDs, typed graph relations, kept/reviewed decisions, source spans, attachments and old imports continue to resolve. | Controlled migration and consumer cutover, verified before legacy-key retirement |

Preserve existing generation-key/idempotency digests where their purpose is distinct from mandatory per-message crypto. Attachment file checks remain file-level byte integrity, not a requirement to hash every enclosing message. A change in export format, native ordering, parser or matching recipe must not silently redefine earlier identities; record the version and reconcile known equivalents. Do not hardcode a new algorithm or hash width until comparing existing parser/DB capabilities and measured compute/IO, storage, throughput, collision handling and retry behavior on the intended VPS/engine. No new service or schema apply authorized.

