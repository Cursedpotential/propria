# ST slice A extraction: docs/planning/unity-duckdb-surreal-buildkit-20261104/

Columns: n / line / date / who / verbatim quote / topic tags / dead-system. The Unity / Delta catalog target is superseded (Holdings replaces it); items that only concern it are flagged "y: Unity/Delta". Pipes inside quotes are replaced with "/". Paths are relative to docs/planning/unity-duckdb-surreal-buildkit-20261104/.

### README.md (2026-11-04, Nov 5 update)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "The first deliverable is one usable export journey: discover an export, explain its grouping, normalize its available content into durable tables, open it from Surreal with exact source links, and later place the complete container at its verified home." | acceptance, first-slice | y: Unity/Delta tables |
| 2 | 9 | 2026-11-05 | owner-approved (per doc) | "Matthew approved `1.0.0-rc.1` with "Begin" on November 5 at 14:26 EST. That package governs the visual system, current domain cards, expanded workflows and acceptance checks." | design-system, approval | n |
| 3 | 9 | 2026-11-05 | agent | "This November 4 execution kit supplies backend/integration context; its older instruction to preserve the current shell is superseded. Do not restore the rejected frontend or prototype." | design-system, supersession | n |
| 4 | 11 | 2026-11-05 | agent | "Existing implementation owners retain their files; the design-system chat owns shell, overview and scoped design tokens." | ownership | n |
| 5 | 40 | 2026-11-04 | agent | "The kit lives inside the Propria monorepo. It is not a new standalone application or a second catalog authority. All runtime deployment, when authorized, follows main through Coolify on the VPS." | deploy, boundary | n |

### CONTRACT.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "The listed catalog-ingest routes are proposed, not deployed. ... never register two competing handlers for one path." | api, routes, proposed | n |
| 2 | 5 | 2026-11-04 | agent | "No new bearer token is introduced between Propria services. Credentials stay on the server. A browser receives opaque references and authorized source-opening links, not storage keys or connection strings." | auth, api | n |
| 3 | 9-19 | 2026-11-04 | agent | Proposed route table: POST /api/catalog-ingest/runs (root_id, subpath, provider=auto, idempotency_key -> 202; "does not relocate sources"); GET .../runs/{run_id} (RunStatus, readonly); GET .../runs/{run_id}/findings; GET .../runs/{run_id}/conversations ("only published generations"); GET /api/catalog-ingest/conversations/{conversation_id}; GET /api/catalog-ingest/records/{record_id}/sources ("never silently use newest version"); POST .../placement-plans ("plans only"); POST .../placement-plans/{plan_id}/execute (expected_plan_revision, expected_membership_revision, idempotency_key -> 202 operation_id); GET .../placement-operations/{operation_id} | api, routes, placement | n |
| 4 | 23 | 2026-11-04 | agent | "Required fields: contract_version, run_id, state, stage, source_scope, membership_revision, batch_id, projection_state, placement_state, counts, findings_count, updated_at, error. State represents processing, while projection_state and placement_state remain independent. completed means completed context processing with truthful findings; it does not imply physical placement or evidence promotion." | RunStatus, states | n |
| 5 | 25 | 2026-11-04 | agent | "Counters are explicit: observed source occurrences, detected conversation packages, published logical messages, message occurrences. Do not report one undifferentiated file/message count. ... Missing hashes do not block initial context availability." | counters, hashing | n |
| 6 | 29 | 2026-11-04 | agent | "All command/read failures return an actionable error object: code, message, retryable, stage, run_id (nullable), source_occurrence_id (nullable), expected_revision (nullable), observed_revision (nullable). Use 409 for stale revisions/idempotency-key payload mismatch, 404 for unknown references, 422 for invalid scope/unsupported inputs, 503 for an unavailable dependency." | error-shape, http | n |
| 7 | 33 | 2026-11-04 | agent | "Same key/same payload returns the same run/operation; same key/different payload returns 409. Persist the binding. Cursors pin a scan or publication generation; a page size is not a claim of complete coverage. Store UTC observation times separately from source timestamps and their original timezone/precision." | idempotency, pagination, time | n |
| 8 | 35 | 2026-11-04 | agent | "The UI never converts a selected detector proposal into a physical move just by opening it. Normal context processing needs no per-message approval. Physical placement uses the concrete reviewed plan and its expected revisions." | placement, ui | n |

### DATA-CONTRACT.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 7 | 2026-11-04 | agent | "source_occurrence_id identifies one observed copy and its history. source_version_id pins the bytes when the provider supplies a version; record observation freshness/verification separately when it does not." | identity | n |
| 2 | 8 | 2026-11-04 | agent | "object_content_id links byte-equivalent occurrences only after a verified checksum. It does not erase their separate acquisition/location history." | identity, hashing | n |
| 3 | 9 | 2026-11-04 | agent | "container_id identifies the logical export independently of its current path. package_id identifies a processing unit inside one container. Keep legacy/discovery IDs as aliases." | identity, container, package | n |
| 4 | 10 | 2026-11-04 | agent | "conversation_id and message_id are scoped by provider/account identity and native IDs where trustworthy. Unknown account scope stays provisional; do not accidentally merge two accounts." | identity, conversation | n |
| 5 | 11 | 2026-11-04 | agent | "message_version_id identifies an observed content/metadata version. The source occurrence and record pointer remain separate, so the same message/version can have multiple witnesses." | identity | n |
| 6 | 12 | 2026-11-04 | agent | "membership_revision freezes an explicit set of members/record ranges. processing_generation records parser, policy, schema, and extraction versions." | membership, generation | n |
| 7 | 14 | 2026-11-04 | agent | "Do not use current URI as permanent identity. Do not mint an authoritative native message ID from text similarity. Exact-text deduplication is insufficient across different conversations." | identity | n |
| 8 | 18-22 | 2026-11-04 | agent | Table families (proposed): propria.sources {occurrences, location_observations, containers, packages, memberships, identity_aliases}; propria.normalized {conversations, message_versions, message_occurrences, message_parts, attachments, message_attachment_refs, batch_manifests} | tables, schema | y: Unity schema names |
| 9 | 24 | 2026-11-04 | agent | "Operational run status, attempts, worker leases, and move/verify receipts may use the existing PostgreSQL journal. They are not another canonical file/message store. Surreal's platform catalog consumes stable references; owner annotations remain a separate preserved overlay." | stores, postgres-role | n |
| 10 | 28 | 2026-11-04 | agent | "Keep raw role, raw timestamp, timezone/precision, native IDs, parent pointers, ordered parts, native metadata and source pointers. ... Retain complete conversation navigation and alternate branches. Created works get their own derived records linked to their producing messages. An assistant's statement remains attributed to that assistant; extracted entities/assertions are not automatically facts." | fidelity, branches, attribution | n |
| 11 | 30 | 2026-11-04 | agent | "An attachment reference can be verified, candidate, missing, or unreadable. Same basename or same image bytes alone does not establish which message used the file. Store native-reference matching basis and searched scope. Preserve orphan attachments and unfamiliar files as visible inventory." | attachments, state-enum | n |
| 12 | 34 | 2026-11-04 | agent | "A batch manifest identifies the input membership revision, deterministic batch key, per-table version/generation, row counts, parser/schema/policy versions, and publication time. Publish after all required tables are read back. Consumers select only a completed manifest ... No global atomic transaction across Delta, Unity, PostgreSQL, Temporal, and Surreal is assumed." | publication, manifest | y: Delta/Unity |
| 13 | 36 | 2026-11-04 | agent | "Start with one writer per export revision and generation-scoped staging ... Surreal records/edges have deterministic keys and a separate applied-batch cursor/receipt." | idempotency, surreal | n |
| 14 | 40 | 2026-11-04 | agent | "casevault/containers/ai-chats/<platform>/<container-folder>/ contains compressed/, uncompressed/, and .propria/. ... The .propria/inventory.parquet file is a published snapshot with its generation, not the catalog. Table files are outside source volumes. A topic classification never moves one message out of its physical export." | path-layout, casevault | n |

### DECISIONS.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "The owner's current chat governs this proposed lane. Source findings describe what exists; they do not certify deployed behavior." | authority | n |
| 2 | 7 | 2026-11-04 | owner (per doc: "Explicit owner answer in this chat") | "D1 Unity replaces si as source catalog authority. ... Not a completed cutover." | catalog-authority | y: Unity (superseded by Holdings), si |
| 3 | 8 | 2026-11-04 | owner (per doc: "Owner's selected direction") | "D2 Preserve durable normalized message tables that Surreal consumes." | normalized-messages | n |
| 4 | 9 | 2026-11-04 | owner (per doc: "Explicit owner instruction") | "D3 Reuse Container Studio detectors and templates." | container-studio | n |
| 5 | 10 | 2026-11-04 | owner (per doc: "Explicit owner instruction") | "D4 Identify/group first; programmatically relocate later from a reviewed plan. ... physical placement is independent of parsing." | placement | n |
| 6 | 11 | 2026-11-04 | agent | "D5 Preserve originals, occurrences, versions, and source pointers." | provenance | n |
| 7 | 12 | 2026-11-04 | agent | "D6 Go/Temporal coordinates execution; existing Platform API and Workbench host the flow." | engine | n |
| 8 | 13 | 2026-11-04 | agent | "D7 AI chats are searchable context; uncertainty does not block all context; evidence promotion is separate. ... No per-message review queue." | ai-chats, evidence | n |
| 9 | 14 | 2026-11-04 | owner (per doc: "Latest owner request and correction that prior work over-focused on schema") | "D8 Create scaffold and handoff now; execution must be specified and proved later." | process | n |
| 10 | 18 | 2026-11-04 | agent | "Keep si identifiers as migration aliases and reconcile consumer parity before cutover. ... owner-authored platform annotations remain durable platform data." | authority, aliases | y: si |
| 11 | 20 | 2026-11-04 | agent | "ADR-0101 originally specified AI conversations without per-turn relational rows. This chat requests durable normalized message tables feeding Surreal. ... Retain native parent/branch structure; do not flatten away the conversation." | adr-0101, messages | n |
| 12 | 22 | 2026-11-04 | agent | "The November 4 placement amendment supplies the final layout: casevault/containers/<type>/<subtype>/<container-folder>/ with compressed/, uncompressed/, and .propria/. This replaces the earlier chat's illustrative originals/ path." | path-layout | n |
| 13 | 24 | 2026-11-04 | agent | "The workspace's current no-permanent-deletion instruction governs this scaffold. ... A future placement scope must state how obsolete source occurrences are retained or quarantined." | deletion | n |
| 14 | 28 | 2026-11-04 | agent | "Container is the whole logical export; package is a bounded processing unit inside it. A package never spans containers. Multiple representations remain individually traceable even if normalized content overlaps." | container, package | n |
| 15 | 29 | 2026-11-04 | agent | "Topics/domains are graph associations, not reasons to tear apart a physical export." | topics | n |
| 16 | 30 | 2026-11-04 | agent | "Hashes may be pending during discovery/context ingestion; hashes are required when asserting byte equivalence or completing verified placement." | hashing | n |
| 17 | 31 | 2026-11-04 | agent | "Source account/person labels retain their basis and uncertainty. A directory name alone does not verify identity." | identity, person-labels | n |
| 18 | 32 | 2026-11-04 | agent | "PostgreSQL may hold service metadata and operational journals; it does not become a competing source inventory or canonical message store for this target design." | postgres-role | n |
| 19 | 33 | 2026-11-04 | agent | "No new global admission gate, evidence namespace, local model install, recurring worker, or corpus sweep is implied." | scope | n |

### BE2-BOOT-GATE-2026-11-05.md (2026-11-05)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 7 | 2026-11-05 | agent | "20 passed, 8 existing startup-deprecation warnings, 11.47 seconds on the existing Linux devbox. ... The exact FastAPI version assertion remains 0.141.1." | test-receipt, version-pin | n |
| 2 | 15 | 2026-11-05 | agent | "The workspace route is already included by app.runtime.proffer, whose prefix is /api/proffer. Its effective public path is /api/proffer/workspaces/units/{unit_id}/revisions/{revision}." | route, proffer | n |
| 3 | 21-30 | 2026-11-05 | agent | Reproducible scope: host ovh-files 100.91.190.107; base 6d3c258f3500e274ae61ee1f3129ef594b6f5442; Python 3.12.3; FastAPI 0.141.1, Starlette 1.6.0, SurrealDB SDK 3.0.0-beta.10, Pydantic 2.13.4 | env, versions | n |
| 4 | 58 | 2026-11-05 | agent | "The coordinator owns shared-main reconciliation and combined release. The new derived-publication HTTP route still requires authenticated post-deployment readback ... Passing these tests does not certify source-catalog publication, content indexing, a pre-placement derived workspace, or an end-to-end user workflow." | release-gate | n |

### BUILD_GUIDE.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "Reuse Container Studio's detector library, the Platform API, the Workbench, the Go/Temporal engine, and existing storage adapters. Add Unity-backed source inventory and durable normalized Delta tables. Surreal consumes published generations for platform queries and graph processing." | architecture | y: Unity/Delta |
| 2 | 24 | 2026-11-04 | agent | "1. Find and understand an export without already knowing its path or unit ID. 2. Read its searchable conversations and available attachments, including uncertainty and exact source navigation. 3. Review a complete-container destination and later place it with verifiable byte identity and preserved historical locations." | acceptance | n |
| 3 | 32 | 2026-11-04 | agent | "This is not authorization to ingest the owner's corpus, deploy new infrastructure, retire si, change live schemas, or move files." | scope | y: si |
| 4 | 40 | 2026-11-04 | agent | "Physical placement does not block context ingestion. Missing attachments and unresolved labels become visible metadata." | placement, ingestion | n |
| 5 | 56-62 | 2026-11-04 | agent | Failure modes: "require a message opened in its conversation with its source before declaring the first slice done"; catalog metadata works but file reads do not; retries create duplicate logical records; "retain location-independent IDs and append location history"; legacy state mislabelled as fresh | acceptance | partly Unity |
| 6 | 64 | 2026-11-04 | agent | "Do not add approval or hash gates in front of normal context/search processing once that scope is authorized." | gates, hashing | n |
| 7 | 54 | 2026-11-04 | agent | "These are unmeasured estimates, not prior throughput evidence" (10-17 sessions, 42-95 hours with 40% buffer) | estimate | n |

### EXECUTION-MAP.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 7-14 | 2026-11-04 | agent | Eight-step execution map (select / discover / identity / normalize / publish / project / use / place) with "required observable result" per step, e.g. step 3 "Same message from two exports remains one logical message with two occurrences; move leaves identity intact"; step 5 "Only complete batches visible to consumers; lost acknowledgement does not republish a logical batch" | acceptance, workflow | partly Unity |
| 2 | 18 | 2026-11-04 | agent | "Begin with exact/full-text retrieval; embeddings are not a prerequisite. Missing classification or attachment links must not create an approval-before-context gate." | ingestion, embeddings | n |
| 3 | 20 | 2026-11-04 | agent | "Normalize per package within a container; do not require the whole corpus to be categorized first. ... Paging limits control memory, not silent omission. Record whether scanning is complete and where the next page starts." | paging, coverage | n |
| 4 | 24 | 2026-11-04 | agent | "Workflows schedule Activities; they never fetch files, call databases, or invoke models directly." Ingest flow: resolve_scope, scan_pages, detect_and_reassemble, record_membership, parse_pages, publish_normalization, project_surreal_pages, verify_source_navigation, complete_context_receipt. Placement flow: resolve_plan_revision, copy_member, verify_member, publish_location_revision, finalize_receipt, independent_readback | temporal | n |
| 5 | 36 | 2026-11-04 | agent | "Workflows retain IDs and cursors, not exports or transcripts. Permanent malformed inputs produce scoped findings; transient network failures retry. A failure in one export does not stop unrelated exports." | temporal | n |
| 6 | 40 | 2026-11-04 | agent | "Use a stable run/batch key derived from source membership revision plus parser, policy, and output-schema versions. Use deterministic row/edge keys. ... A uniqueness check in process memory alone is insufficient." | idempotency | n |
| 7 | 42 | 2026-11-04 | agent | "Rebuilding machine-derived graph output must preserve separately durable owner annotations." | surreal, annotations | n |
| 8 | 46-56 | 2026-11-04 | agent | Fault table: duplicate/overlapping export "Preserve occurrences; add changed message versions instead of erasing them"; missing attachment "explicit missing reference with searched scope"; source changes after plan "Reject stale plan/source version"; copy succeeds receipt lost "Verify destination exact version before another copy"; destination collision "never overwrite it" | acceptance, faults | n |
| 9 | 60 | 2026-11-04 | agent | "Every runtime phase returns a receipt with source IDs/versions, membership revision, batch and table generations, workflow ID, deployed source revision, observed counts, unresolved count, and independent readback results. Do not put credentials or transcript text in operational logs." | receipts | n |

### GOTCHAS.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 7 | 2026-11-04 | agent | "S1 Container Studio stable_id inputs include paths/scope -> Add persistent aliases and move-independent IDs; open the same normalized record before and after placement." | identity | n |
| 2 | 8-9 | 2026-11-04 | agent | S2 duplicate writes after lost acknowledgements -> deterministic batch keys, writer serialization, commit reconciliation; S3 "Publish a manifest only after every required table completes; use independent Surreal checkpoints." | idempotency, publication | y: Unity/Delta |
| 3 | 10 | 2026-11-04 | agent | "S4 Placement can split marked membership or overwrite collisions -> Plan the entire membership revision, pin versions, verify destination independently, preserve old occurrences. No deletion in this scaffold." | placement | n |
| 4 | 11 | 2026-11-04 | agent | "S5 Native mapping-tree parsers may omit branches, parts or metadata -> Measure native-to-normalized loss accounting on the selected format; retain originals and unsupported fields." | parsing | n |
| 5 | 12-14 | 2026-11-04 | agent | A1 duckdb pin conflict (>=1.2,<2 vs 2.0); A2 "AWS-specific IAM assumptions are not B2 proof"; A3 api.py constructs SuperindexCatalog directly | versions, b2 | y: Unity/si |
| 6 | 15-17 | 2026-11-04 | agent | A4 "no arbitrary cap presented as complete"; A5 "keep missing and orphan entries visible"; A6 "do not infer a B2 URL is a local mount path" | parsing, attachments | n |
| 7 | 18 | 2026-11-04 | agent | "A7 ... Keep the current Workbench and same-origin API; test search -> message -> original. No empty replacement panel acceptance." | ui, acceptance | n |
| 8 | 20 | 2026-11-04 | agent | "A9 ... Import as historical observations with legacy IDs; reconcile and select one source authority at cutover." | cutover | y: si/Unity |
| 9 | 22 | 2026-11-04 | agent | "B2 ... Pass references/cursors, page Activities, heartbeat long I/O, use bounded child workflows or continue-as-new." | temporal | n |

### HANDOFF.md (2026-11-04, Nov 5 section)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 5 | 2026-11-05 | agent | "Its `1.0.0-rc.1` baseline supersedes this execution kit's older visual/shell assumptions. ... Reconcile them with current implementation and acceptance receipts ... before repeating P0, native export, membership or placement work." | supersession | n |
| 2 | 11 | 2026-11-04 | owner (per doc: "Owner intent") | "The previous conversation concentrated on schema and did not advance execution far enough. ... Start with one export that becomes usable; do not begin another broad memory-architecture redesign." | process | n |
| 3 | 13 | 2026-11-04 | owner (per doc: "Owner intent") | "Target: existing detectors -> Unity source catalog -> DuckDB normalization -> durable normalized Delta tables -> Surreal message/graph consumer. Preserve originals and complete conversations. Programmatic physical organization follows an explicit versioned placement plan. Unity replaces si source authority only after a demonstrated cutover." | target-architecture | y: Unity/Delta/si |
| 4 | 26 | 2026-11-04 | agent | "Ask only for source scope/access that cannot be obtained from authorized configuration. Do not let unknown embeddings or larger memory choices block this slice." | process | n |
| 5 | 36 | 2026-11-04 | agent | "No corpus scan, source move, live catalog mutation, model call, deployment, new service, or automatic cleanup is part of scaffold delivery." | scope | n |
| 6 | 40 | 2026-11-04 | agent | "Label source-complete, test-complete, deployed, live-read-back and owner-accepted separately. Never populate a proof field from an assumed expected result." | acceptance, labels | n |

### IMPLEMENTATION-TASKS-2026-11-05.md (2026-11-05)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 9 | 2026-11-05 | agent | "Ship the receipt-preserving `superindex-worker` before exposing Studio native dispatch." | release-order | y: Superindex worker name |
| 2 | 15 | 2026-11-05 | agent | "Workspace System 1.0.0-rc.1 assigns native AI turns and branches to expanded Context and keeps human Messages in the SBV reader." | ui-routing, ai-chats | n |
| 3 | 26 | 2026-11-05 | agent | "The Platform API blocks new saved-Studio native export runs until `PROPRIA_NATIVE_CHATGPT_STUDIO_DISPATCH_ENABLED=1` is explicitly configured. Enable it only after the receipt-preserving Superindex worker is live and verified." | config, release-gate | partly (Superindex worker) |
| 4 | 32 | 2026-11-05 | agent | "/read with the exact native unit, member and generation. A branch or turn requires its conversation index. The reader preserves this selection when switching Original, Readable and Twin. Unsafe return URLs fall back to Workspace." | route, reader | n |
| 5 | 36 | 2026-11-05 | agent | "The probe permitted only SELECT queries and a versioned B2 GET." (read-only acceptance check on generation 7699a2fe...) | verification | n |
| 6 | 38 | 2026-11-05 | agent | "GET /context/native-chatgpt/{unit_id}/conversations ... The deployed handler accepts neither the view nor generation query field and returns the retained native JSON envelope." | api-gap | n |
| 7 | 42 | 2026-11-05 | owner (per doc: "Owner instruction") | "Owner instruction: reconcile first, then start." | process | n |
| 8 | 44 | 2026-11-05 | agent | "A checked box requires the recorded live check. Source/test completion is recorded separately from deployment and product acceptance." | acceptance | n |
| 9 | 52 | 2026-11-05 | owner (per doc: "Declared >=2.0.0 per owner") | "DuckDB compatibility floor: Declared `>=2.0.0` per owner; health probe accepts 2.x or newer" | dependency, duckdb | n |
| 10 | 49 | 2026-11-05 | agent | "Direct B2 log writes fail on `If-None-Match`; attached Unity SQL fails credential vending" | finding, b2 | y: Unity |
| 11 | 51 | 2026-11-05 | agent | "23 conversations, 658 mapping nodes and 635 ordered message parts" published at Delta snapshot version 1 per table | receipt | y: Delta |
| 12 | 59 | 2026-11-05 | agent | Live run receipt: Platform release 6dac4983e, worker release 8a34435d3; Temporal workflow native-chatgpt-7699a2fe...; Surreal projection receipt ab822db3...; independent API read matched one native message to exact B2 version and JSON pointer | receipt | partly Unity/Delta |
| 13 | 61 | 2026-11-05 | agent | "Physical placement and global source-authority cutover remain later phases B4/F2/B5. No source is moved by the first parsing slice." | scope | n |

### LIVE-TEST-FINDINGS-2026-11-05.md (2026-11-05 20:30 EST; Claude Code Opus 5.5)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 13 | 2026-11-05 | agent | "Every "done" claim today stops at commit or VPS-snapshot level." | acceptance | n |
| 2 | 17-26 | 2026-11-05 | agent | Ten live breakages: /knowledge blank; /case stuck and "still sends mode=LIVE, although Dev/Live mode was removed 2026-10-31"; Search & Read drops into old Probata shell; Activity shows No imports; knowledge review 503; native reader API 404; Studio live stream 404; workspace rail does not change URL; Expanded Sources layout overflows | findings | n |
| 3 | 26 | 2026-11-05 | agent | "Matt's 19:57 screenshot" (Expanded Sources layout: Organize pane overflows, long names wrap, kind labels wrap, Bytes shows dashes for folders) | ui-finding | n |
| 4 | 30 | 2026-11-05 | agent | "/api/unit-catalog total is 1 (the ChatGPT export, category ai-chats); /api/studio/api/containers lists 58 working containers." | state | n |
| 5 | 34 | 2026-11-05 | agent | "Sources Stage -> Accept -> reload (writes; needs Matt's say-so)." | gate | n |
| 6 | 39 | 2026-11-05 | agent | SI domain review: Postgres full-text + pgvector search (482,261 chunks); "image search and the filesystem MCP lane still on Weaviate" | finding | y: Superindex, Weaviate |
| 7 | 43 | 2026-11-05 | owner (quoted: "(owner, 11:41 EST)") | "The fix must be content-based: no path/folder filtering (owner, 11:41 EST)." | search-ranking, ruling | y: Superindex domain |
| 8 | 58 | 2026-11-05 | owner (quoted: "Verdict (Matt, 22:15 EST, overrides the session's own read)") | "detection and containerization are **still very broken**. The endpoints below answer, but answering is not working detection; the session's "done" claim does not stand." | acceptance, container-studio | n |
| 9 | 61 | 2026-11-05 | agent | "Waiting on Matt: the C4 si mark DDL for Accept; merging the old generic sms row ctr_1278ed6f..." | open-decision | y: si |
| 10 | 62 | 2026-11-05 | agent | "Not built: C5 move, Seal, native consumption of a frozen revision, and adoption commands for rescan deltas." | status | n |
| 11 | 81 | 2026-11-05 | agent | "unit 206f286e-73be-5f6b-ab8f-81635e1b0f7d is real: Matt's ChatGPT export (casevault.ai_chat_intake.original_mattsalem85, pinned B2 original, 23 conversations). It is not test data. Do not purge it." | data-identity | n |
| 12 | 82 | 2026-11-05 | agent | "Open for Matt: take /workspaces off the Superindex now?" | open-decision | y: Superindex |
| 13 | 101 | 2026-11-05 | agent | "uv.lock (FastAPI 0.136.3) and requirements.txt (0.141.1) disagree; owner decision." | open-decision | n |
| 14 | 98 | 2026-11-05 | agent | "Opening a real workspace returns 503 "Shared source placement is not configured" from the Go proffer starter: placement was made opt-in in 35140b6ed and its settings don't exist yet." | finding | n |

### MEMBERSHIP-SOURCES-FINDINGS-2026-11-05.md (2026-11-05, Codex Sources UI chat)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 7 | 2026-11-05 | owner (per doc: "Owner wording") | "Discover -> Create container -> Accept packages -> Seal -> Move", workable throughout. Physical folders and logical container identity are separate. Accept packages saves explicit membership without movement; the current backend Accept must not be reused unchanged. Processing/review do not require a seal or move. Later placement scope is the accepted members of selected containers, from exact frozen references, never every physical sibling in a directory. | workflow, membership, placement | n |
| 2 | 9 | 2026-11-05 | agent | "Both assembly paths are required: (A) use a concrete directory enumeration as the basis of a container ... (B) add selected packages/supporting items across locations ... A directory can contribute to several containers. A package retains one explicit container owner." | assembly, ownership | n |
| 3 | 17 | 2026-11-05 | agent | "Accepted member decisions and exclusions need durable revision history separate from replaceable detector observations. Rescan must present a proposal delta rather than overwrite accepted intent." | rescan, revisions | n |
| 4 | 19 | 2026-11-05 | agent | "UI rows cannot define select-all or complete execution scope. Authoritative enumeration and manifest reads must page to completion and verify counts." (inline cap 500; bundle read 30,000) | paging | n |
| 5 | 21 | 2026-11-05 | agent | "Cross-location equal names and multiple record pointers must remain distinct source occurrences/associations. Destination/display path conflicts cannot overwrite identity." | identity | n |
| 6 | 23 | 2026-11-05 | agent | "New Accept packages is a membership command with no physical move, not an alias for this route." | accept | n |
| 7 | 28 | 2026-11-05 | agent | "Proposed ... Extend existing Studio working records rather than introducing a source catalog. ... Add append-only membership revision history with complete, paged association records." | membership-schema | n |
| 8 | 30 | 2026-11-05 | agent | "Each association preserves source occurrence ID, exact source version, original locator, internal record pointer, package association or loose-support role, include/exclude decision and decision origin. ... do not invent a pin or impose an unrelated whole-container processing gate." | membership, fields | n |
| 9 | 34-42 | 2026-11-05 | agent | Proposed routes under /api/studio/api: POST /membership/enumerations; POST /containers; GET /containers/{id}/membership?revision&after; POST /containers/{id}/accept-packages; POST /containers/{id}/membership; POST /packages/{id}/reassign; GET /containers/{id}/membership/{revision}/bundle | routes | n |
| 10 | 44 | 2026-11-05 | agent | "Write replies should return ... `source_files_modified: false`. Same request key and identical input replays its original result; changed input or stale revisions returns 409. Revision append, head transition and receipt must commit atomically." | idempotency, response | n |
| 11 | 46 | 2026-11-05 | agent | "Seal is a separate immutable snapshot of one revision, not acceptance or placement. Later Move generates one complete reviewable/resumable script ... It must not claim atomicity across B2 objects, recursively move a source directory, include excluded siblings, or gate ongoing work." | seal, move | n |
| 12 | 50 | 2026-11-05 | agent | "Reuse ... donors/dremio/tree-node.tsx TreeSelection (true/false/mixed ...). Row focus/preview, pending checkbox selection, saved membership and placement intent remain separate. ... Parent folder selection requires a declared enumerated scope, not unseen rows or future files." | ui, donor | n |
| 13 | 52 | 2026-11-05 | agent | Required proofs: both assembly paths; exclusions survive save/reload/rescan; excluded source readable at original locator; equal relative names keep separate occurrences; stale revision/retry; complete manifest pagination; partial required-member exclusions visible; processing uses frozen references without Accept-move/Seal dependencies | acceptance | n |

