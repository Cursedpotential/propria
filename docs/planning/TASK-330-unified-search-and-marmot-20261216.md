# One Search for Propria

16 December 2026 · [TASK-330](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-330) · Storage-first deployment plan

## Start here · storage first

**Current work is stage 1 only.** Finish and verify one stage before starting the next. A later request is queued behind its prerequisites. The initial sequence in 54f75d74f was wrong. Marmot was bootstrapped too soon. Its private, empty installation has no publishing role and stays idle until the final stage. The other deployment session owns Seafile, Filestash and the managed library migration. No second storage adapter or library migration.

### Physical storage and failure boundaries

```mermaid
flowchart BT
    L["Linode system disk · OS and replaceable image layers"]
    H["Hetzner system disk · OS and replaceable image layers"]
    LB["Linode /data · mounted ext4 block"] --> LP["PostgreSQL · MariaDB · operational state"]
    LB --> IX["Elasticsearch data · bounded scratch and mount caches"]
    HB["Hetzner mounted ext4 block"] --> SU["Single SurrealDB engine"]
    HB --> CP["Coolify Postgres and Redis · auth PG · Dragonfly"]
    DRIVE["Salem85 Drive · registered originals"] --> BR["Provider broker · exact ID and revision"]
    DRIVE --> BL["Dedicated Seafile blocks subtree"]
    BL --> FS["Filestash S3 gateway"]
    FS --> SF["Seafile Cells class"]
    OBJ["Linode object storage"] --> CM["Seafile commits and filesystem metadata"]
    OBJ --> EX["Verified database exports and approved operational objects"]
    CM --> SF
    LP --> SF
    BR --> SA["Shared storage access with caller grants"]
    SF --> SA
    SA --> CL["Studio · Intake · API · workers · tools"]
    SU --> CL
    LP --> CL
    L -.->|mount before Docker| LB
    H -.->|mount before Docker| HB
```

| Layer | Actual location and owner | Required behavior and proof |
| --- | --- | --- |
| System disks | Linode and Hetzner root filesystems | No application data stores. Linode API has a writable parent under cloud mounts. Remove that fallback. Hetzner BuildKit uses root for rebuildable cache. Keep cache pressure separate from database usage. |
| Critical state on Linode | `/data` on mounted block. PostgreSQL volume `pgdata`, Seafile MariaDB, existing Seafile shared folder, Elastic data, worker volumes and caches | Docker requires the block mount. Confirm the actual filesystem in each running service. Keep scratch bounded, classify large payload directories for offload. Do not sweep them as cache. |
| Critical state on Hetzner | `/mnt/HC_Volume_107813685` including `surreal/data`, auth PG, control-plane PG and Redis. `/data/coolify` is a bind on that block. | Linode Surreal address is a forwarder. Require both Hetzner mounts. Preserve one live primary. No database engine on a cloud filesystem. |
| Registered sources | Filestash and provider broker with the approved Drive and object-storage mounts | Lookup by authorized source, account, root, native ID and version. Block directory and duplicate mount views excluded. B2 retired. Fail explicitly on a missing mount. No writes to its bare parent and no silent redirection to a newer revision. |
| Managed files | Seafile library, commit and path. New Cells use Filestash S3 over the dedicated Drive block subtree. Metadata volume uses Linode object storage. | Seafile owner verifies migration of existing storage classes, revision history and links. Applications use the shared file abstraction. Only the provider boundary resolves physical locations. Preserve the move ledger and exact destination receipt. |
| Recovery | Approved object storage for exports, with source version, size, hash and readable manifest | Check existing exports and restore feasibility before consolidation. Same-volume cold copy is a previous cutover artifact. No new cold-copy scheme. An S3 path string in a catalog does not prove that the part exists. |
| Delivery | Linode Platform API and Proffer worker, shared subject and roots, Temporal coordination | Both services must see the same provider resolution and the same approved revision. No independent B2 settings or per-app backend fallback. Use the shared adapter under active development. |

### Database consolidation map

Each row is an observed SurrealDB database on the Hetzner primary. These are dispositions to verify in stage 3. No drops or data movements in this plan.

| Namespace / database | Reader or writer and current purpose | Destination and check before retirement |
| --- | --- | --- |
| `analysis/main` | Current Studio, context, message and assessment writers | Keep as the case graph. Preserve distinct raw tables by holder, source versions, native anchors, approvals and typed dates. |
| `container_studio/workspace` | Historical Studio records still named by the old search reader | Match Cell, Package, membership revision, occurrence and placement receipts against main. Move readers before retirement. |
| `consignatio/intake` | Earlier occurrence and source relationships | Reconcile original identity and version against inventory and adopted records. Preserve unresolved edges and original locators. |
| `intake/context` | Native ChatGPT records with part and message pointers | Reconcile all 1,316 parts, source versions and access paths with main. Reopen exact passages and check purge callers. |
| `propria/platform` | Earlier context records and a legacy graph binding | Compare unit, version, generation, ordinal and digest with main. Repair the writer binding before retiring the scope. |
| `reference/case` | Reference identities, definitions, revisions and drafts | Preserve original revisions. Compare person, identifier and relation IDs, effective dates and changed fields. Retain graph-required identities in main with explicit provenance. |
| `analysis/geo2` | Selected track, place and verification source | Carry the entire reviewed source into main with sequence, coordinates, typed times, verified places, changes and links. Check original point navigation. |
| `analysis/geo` | Legacy source and window reader | Replace remaining readers using the Geo2 mapping. Resolve any unique point pointers first. Retire only after exact-window parity, recovery and authorized disposition. |
| `propria/index` | Existing vector and source mappings | Keep until every mapping and unresolved locator has been reconciled. Do not count rows as proof of retrievability. |
| `cnf/memory` | CNF plugin | Retain plugin state. |
| `court_filing_system/documents` | Court filing plugin | Preserve document links and revisions. |
| `probata/docs` | Docstore | Preserve document, ADR and version records. |
| `probata_memory/memory` | Memory transport | Preserve existing client bindings. |
| `think/workspace` | Saved Think graphs | Preserve saved graphs separately from embedded run state. |

Plugin namespace organization is distinct from the case graph. Preserve current bindings and logins. Compare identities and access first. No target database count.

**Other engines are separate.** Linode PostgreSQL hosts `platform` receipts, `casebible` working/source state, `casebible_operational`, `holdings_ducklake`, `temporal`, `temporal_visibility`, `dawarich` and the empty Marmot catalog. Trace `archive`, `traceiq`, older `contextforge`, `logto`, `litellm_admin` and staged copies before cleanup. Hetzner hosts Coolify and the active auth/ContextForge/LiteLLM PostgreSQL databases and pre-cutover copies. Seafile owns MariaDB `ccnet_db`, `seafile_db` and `seahub_db`. A zero connection count is not removal authority.

### Deployment order

1. **Host storage.** Remove B2 startup, mounts, active aliases and obsolete storage routes. Verify block and cloud boundaries, fail-closed underlays and provider availability on both hosts. Stop on any affected active writer. Roll back configuration only, preserve original data.
2. **Shared file access and recovery.** Coordinate with the current Filestash/Seafile owner. Check authorized listing, exact reopen and receipt through the same adapter from API and worker. Verify existing library links, version history and a readable independent object-store export before database changes. No direct Drive shortcut from applications.
3. **Database reconciliation and consolidation.** Use the preceding map. Record per-source matches, field and version conflicts, application readers and restored graph links. Keep unresolved originals readable. Validate before retiring any old reader or scope.
4. **Inventory and placement.** Confirm active DuckLake parts or re-observe authorized sources without fabricating history. Verify a real selection through placement, updated membership and metadata, exact reopen and processing by the single workflow.
5. **Unified search.** Only now switch the lexical implementation, publish, verify caller rights and retire Tantivy. Studio consumes the Holdings scope.
6. **Marmot last.** Register verified assets and lineage only after the underlying stack passes. Catalog availability must never gate storage, processing or search.

[Storage move record](../handoffs/HANDOFF-2026-12-16-vps-storage.md) · [Storage policy](../specifications/PRP-003_Data_Knowledge_and_Storage.md#7-storage-tiers-and-migration-direction) · [Shared gateway configuration](../../modules/Probata/probata/deploy/linode/storage_classes.py)

## What Matt will see

**Search** opens one box in Workbench. Enter a term once. Results from available, authorized sources appear together. An optional Holdings filter limits that search to files before intake. **Studio starts in Holdings automatically**. Its picker keeps folder navigation, previews, Type and Location filters, and selection through Apply. No extra application, login, index picker or manual synchronization step. Search never adopts a file.

After intake, the same search opens the exact managed file in Seafile or the typed record in SurrealDB through Propria. A single file with both representations gets one result with both destinations when an explicit identity link proves the relationship. Preserve distinct occurrences and revisions. Matching names, weak hashes and text never suffice to merge records. Hide technical details until requested. Show “Names only” when content is unavailable and show an unavailable scope separately from zero matches.

These owner decisions supersede the Tantivy target in PRP-002/003 and KNOW-271. Keep its access and identity requirements. Propria is the application. Holdings is the pre-intake scope. There is no additional Propria content index. Marmot will catalog the technical systems last. The existing Seafile deployment owns the shared Elasticsearch service. Other services use their authorized interfaces. TASK-66/69/24 retain their prior work and owners.

## Dependency map

Arrows mean “calls or depends on”. Dotted lines carry technical metadata or indexing signals outside the user request. The diagram is the intended route. See the baseline below for missing connections.

```mermaid
flowchart TD
    W[Workbench Search] --> A[Platform API /v1/search]
    S[Studio picker] -->|Holdings| A
    C[Agents and MCP] --> A
    A --> U[Existing subject and grants]
    A -->|pre-intake| H[Holdings search adapter]
    H --> E[Private Elasticsearch]
    H --> D[DuckDB reading DuckLake]
    D --> PG[Existing Postgres metadata]
    D --> P[Approved Parquet storage]
    H --> B[Provider resolver and exact preview]
    B --> F[Authorized Drive and other provider roots]
    S -->|explicit Apply| T[Existing placement and processing via Temporal]
    T --> B
    T --> M[Cell and Package membership plus receipts]
    M --> DB[SurrealDB]
    T --> SF[Seafile managed files]
    T --> DB
    A -->|after intake| SF
    A -->|after intake| DB
    SF --> E
    G[Graph and Timesketch source links] --> DB
    R[RAGFlow retrieval] --> A
    X[Authorized indexing activities] --> D
    X --> E
    T -.->|verified outcome| X
    T -.->|run and dataset references| K[Marmot catalog]
    A -.->|OpenAPI metadata| K
    D -.->|schema| K
    DB -.->|schema| K
    SF -.->|dataset description| K
    K --> PG
```

## Storage and responsibility map

| Component and maintainer | Authoritative data or responsibility | Storage and failure behavior |
| --- | --- | --- |
| Workbench, Studio, agent and MCP clients | Submit the same operation with the signed-in identity. Studio supplies the existing external scope. | No parallel index, no browser credentials for storage. Preserve the query when navigating back. |
| Platform API search | Apply caller permissions, route scopes, bound per-source work, group explicit identities, return source links and coverage. | Existing Linode runtime. Preserve existing per-scope clients and cursors. Fail closed on identity errors. Other sources remain usable during one source outage. |
| External providers and existing resolver | Original bytes and provider identity. Filestash is a gateway. Drive binary reopening requires file ID and exact revision. | Approved provider locations only. Distinguish moved, historical, missing and inaccessible. Do not move files for this migration. |
| Holdings inventory and worker | Current and historical observations, account, root, occurrence, observation, version, sizes, source coordinates and quality. DuckDB queries DuckLake. | Existing Linode PostgreSQL catalog metadata on mounted block. Active Parquet must be on verified approved storage. A metadata entry alone cannot establish readable bytes. Structural projections only if needed for traversal. |
| Studio and Intake | Approval, package membership, exact destination, verified placement, .CELL and .PACK. | Read memberships and receipts from their owning stores. A successful placement changes visibility only after the destination reopens. A failed Apply keeps the source visible. |
| Temporal and existing activities | Durable checkpoints, retries, waits, publication, recovery and affected record IDs. | Existing Temporal persistence. Pass IDs and bounded offsets. File bodies, credentials and raw messages stay outside task history. A catalog outage must not halt placement. |
| SurrealDB | Typed raw and normalized records, messages, claims, relationships, review, document content and revisions. | Hetzner mounted block, existing analysis/main and applicable existing scopes. Keep effective, knowledge and recorded times, approvals and exact passage IDs. No database consolidation here. |
| Seafile rebuild owner | Managed representations, library permissions and file search. | Linode configured library storage and MariaDB on block. Preserve library, commit and file path. Its independent storage rebuild owns changes to backing stores. Reopen via Seafile under caller grants. |
| Elasticsearch | Rebuildable search data. Seafile owns its indexes. Holdings writes only its own generation. | Existing private Linode service on mounted block. No public endpoint. No direct global index query. Isolate access before sharing. Bound indexing memory and disk growth. Keep rebuild scratch off root. |
| Marmot | Searchable technical registry of assets, schema, producers, consumers, definitions and lineage. | One private service using a dedicated database and restricted role in existing block-backed PostgreSQL. Use its built-in PostgreSQL metadata search. No corpus copies or second Elasticsearch deployment. Keep privileged connectors out of the default installation. |
| RAGFlow, Graph, Timesketch and work products | Consume authorized, version-linked matches for retrieval, comparisons, timelines and assessment. | Keep existing owners. Search hits do not automatically promote claims or change review status. No paid inference. |

## Baseline and scope

- Baseline source [c8457eec3](https://github.com/Cursedpotential/propria/commit/c8457eec36dc58abf34df1e54d8477d95cf24c50). [Seafile manifest](../../modules/Probata/probata/deploy/linode/seafile.yaml) and live Linode inspection agree on Elasticsearch 8.19.26, 2 GiB container, private network, no published port, engine authentication off. Only Seafile should have access until isolation is solved. The rebuild is independently owned. At inspection the block mount had 18 GiB free. Budget for merges, retained old generations and all other applications before bulk indexing.
- [Search adapter](../../modules/Probata/probata/modules/workbench/api/app/service/holdings_search.py), [scope router](../../modules/Probata/probata/modules/workbench/api/app/runtime/intake_discovery.py), [legacy platform filters](../../modules/Probata/probata/modules/workbench/api/app/service/search_scopes.py) and [lexical projection](../../modules/Probata/probata/deploy/duckdb-elt/holdings/lexical.py) identify the replacement points. Retire the live search dependency on Unity and constructed B2 locations. Preserve unrelated code search and historical identifiers.
- Live DuckLake metadata points at retired storage for 309 active parts, 3,217,040 observation rows. The local pilot holds only six rows. No complete replacement has been located. [Last published projection](../handoffs/HANDOFF-2026-12-03-holdings-salem85-catalog.md) had 3,204,071 indexed documents including 60 bodies. Counts measure different things. The local index lacks complete original paths and revisions. Never infer a version from a filename.
- The existing Salem85 Drive grant returned a native ID and binary revision for an existing public package. The old broker failed to browse all three configured Drive roots. Verify roots individually. Re-observed files receive current observations. Missing history remains a visible gap.
- Published authority for the original boundaries is [PRP-003 §5](../specifications/PRP-003_Data_Knowledge_and_Storage.md#5-catalog-holdings-and-duckdb). The owner changed the search engine and reduced Holdings to a scope on December 16. No authority to delete historical records, move source files, provision another VPS or widen credentials is implied.

## Stage 4–6 implementation detail

1. **Resolve the actual inputs.** Confirm the running cluster with Seafile's owner. Keep its current network private. Use restricted engine access or a narrowly scoped authenticated service that cannot reach other indexes. Read through the approved Drive adapter. Restore catalog parts only by exact metadata match. Where unavailable, use the existing inventory writer to enumerate authorized provider metadata in bounded pages into a distinct current generation. Never rewrite prior observations to point to unrelated files. Report covered roots, exclusions and unresolved history.
2. **Replace the lexical implementation.** Keep search and projection interfaces and exact authorized CURRENT validation. Index current filenames and stable IDs first. Carry forward only bodies and source coordinates matched to the exact observation. Prevalidate batches, check individual bulk results, and checkpoint after success. Deterministic IDs make retries idempotent. Preserve extension, exact ID, phrase, quality and name/body queries. Bind paging to query, identity, grants and generation. Reject stale cursors. Keep the replacement off the read alias until reconciled.
3. **Wire one search.** Keep the existing Platform operation. Workbench defaults to combined results. Studio fixes the request to Holdings when selecting sources. Reuse the same authorized opening operation for preview and Apply. Query post-intake sources through their respective readers with the signed-in user's permissions. Retain source IDs, revision, exact record link, availability, coverage and optional excerpt. Preserve old explicit scope requests for existing clients. No duplicate global application index or new search application.
4. **Switch and verify.** Compare current eligible occurrence IDs per root, exact source pins, body counts and hashes. Confirm no unacknowledged failed writes. Switch only a verified generation. Exercise one real Studio search and exact preview, the same result in Workbench, one post-intake file and one typed record reopened, and a denied scope. Repeat a failed check only after correcting the cause. Keep gaps visible even if another provider succeeds.
5. **Retire Tantivy from serving.** Remove the runtime dependency, mounts and old writer path after parity and reopen checks. Retain irreplaceable historical data until separately reconciled. Record deployment revision, coverage and remaining exceptions in TASK-330, Engram and the handoff.
6. **Complete private Marmot setup last.** Pin a released image and digest. Verify existing PostgreSQL block mount, deploy a separate least-privilege role and metadata database, keep keys in existing protected runtime configuration, change bootstrap credentials before enabling access. Verify authenticated UI, denied anonymous metadata access and a real asset reopened by its ID. Use the deployed Platform OpenAPI and technical names only. Leave the query path independent.
7. **Publish technical lineage.** Record actual dataset identifiers in Marmot. Link confirmed inputs, processing job and outputs using the run and receipt. Separate proposed relationships from observed ones. Emit only after durable receipt. Deduplicate retry events. Reopen lineage through the catalog. Avoid taking a second inventory of private Drive files.

## Failure and rollback map

| Observation | Response and downstream effect |
| --- | --- |
| Metadata exists but source or version cannot reopen | Return unavailable or historical with the reason. No silent newest-version fallback or Apply. |
| One provider is down or the authorization grant changed | Keep healthy authorized results, invalidate affected cursors and exclude denied data before counts, snippets or links. |
| Rename, duplicate name or cross-Cell move | Track stable source identity and membership revision. Keep old locators in history. Recompute visibility after verified receipt. |
| Bulk item rejected, catalog changes mid-run or disk budget exhausted | Pause that writer. Keep the prior read target, retry only uncommitted work and account for body coverage. Do not rebuild Seafile indexes. |
| Shared engine failure | Surface affected scopes explicitly. Keep authoritative records and direct source reads available. Restore service configuration or the last verified alias. |
| Catalog publishing fails | Record the failed delivery and retry separately. Successful intake stays committed. |
| Release fails | Restore the last verified manifest or image for the affected component only. Preserve volumes, versions, PostgreSQL metadata and receipts. A previously broken reader remains unavailable until repaired. |

**Done means** one Workbench search, Studio using the same operation in Holdings, real results opening with original rights and correct versions, and a usable private Marmot catalog. A running container or an index count alone is insufficient.
