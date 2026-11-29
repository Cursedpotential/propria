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

### MEMBERSHIP-API-CONTRACT-2026-11-05.md (2026-11-05, Codex backend membership chat 01a1ac26...)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-05 | owner (quoted) | "Once you have all the necessary plans, begin coding." | process, authorization | n |
| 2 | 20 | 2026-11-05 | owner (quoted) | "Wait and deploy with redesigned UI." (deployment held; safe merge b94718cc7; use tagged Coolify Write plugin for coordinated release, then verify live create/save/reload/stale-revision/manifest behavior) | deploy, hold | n |
| 3 | 25 | 2026-11-05 | agent | "Actor is the existing trusted `request.state.subject_uid` in hosted mode, or `desktop-owner` for embedded mode. Body-supplied actors, paths or source-version pins are not accepted. Extra body fields return 422. Errors are `{ "error": { "code": "...", "message": "...", ... } }`" | auth, error-shape | n |
| 4 | 27-39 | 2026-11-05 | agent | IMPLEMENTED route set under /api/studio/api: POST /membership/enumerations ({request_key, root_id, subpath?, scope direct/recursive, include_hidden?}; "coverage=complete/partial"; no content reads or detector run); GET /membership/enumerations/{id} (limit 1-1000 default 250); POST /containers ({request_key, label, basis_enumeration_id?} -> empty container revision 1); GET /membership/proposals/{package_id} (string SHA-256 metadata fingerprint proposal_revision); GET .../rescans; GET .../rescans/{proposal_id} (read-only diffs); GET /containers/{id}/membership; POST /containers/{id}/accept-packages; POST /containers/{id}/membership (edits remove_package, set_relative_path, create_package); POST /packages/{id}/reassign; GET /containers/{id}/membership/{revision}/bundle (contract=container-studio.membership/v1) | routes, contract | n |
| 5 | 52 | 2026-11-05 | agent | "Successful writes return container_id, membership_revision, membership_revision_id, parent_revision_id (empty string for the first revision), package_revisions, counts, findings, heads (both for reassignment), receipt_id, idempotent, source_files_modified: false, and projection: {state: "not_requested"}. A matching retry returns the original receipt with idempotent: true, even after the head advances." | response-shape, idempotency | n |
| 6 | 54 | 2026-11-05 | agent | "Each entry carries association_id, nullable package_id, source, role, required, decision, decision_origin, and nullable container_relative_path. ... Otherwise source_occurrence_id is explicitly prefixed `studio-observation:` and identity_basis=studio_observation; this is a provisional observation identity, not a claim that Unity registered it. version_state=observed_unpinned stays visible." | identity, entry-fields | partly Unity |
| 7 | 56 | 2026-11-05 | agent | "Persistence uses additive cs_membership_revision and cs_membership_entry tables in the existing workspace ... Historical revisions are immutable. ... owner_container_id is authoritative for working ownership; existing container_id remains the discovery/source association for legacy readers. Revisioned consumers must read the membership endpoints, not old container/package lists or graph edges." | tables, surreal, ownership | n |
| 8 | 58 | 2026-11-05 | agent | "Legacy move-first bundle/Accept rejects working containers. Legacy triage and detector replacement cannot overwrite a previously revisioned package ... Changed detector proposals for such packages are retained separately in cs_meta." | legacy-accept, protection | n |
| 9 | 60 | 2026-11-05 | agent | "Integration work still open: authoritative Unity source-ID resolution; provider-version revalidation at execution; UI wiring and live HTTP acceptance; platform catalog/outbox projection; native consumption of a frozen revision; adoption commands/UI for retained rescan proposal deltas ...; detector-backed all_detected_packages selection; paged/streamed execution manifests ...; Seal and Move. ... Source file enumeration is a live listing saved for selection, not an atomic filesystem snapshot." | open-items, limits | partly Unity |
| 10 | 62 | 2026-11-05 | agent | "`removed` means absent from that detector definition, not absent from disk, excluded from context, or noncanonical. No folder name/prefix determines authority." Comparison responses state `stored_definitions_only_no_provider_version_revalidation`; both routes report membership_modified=false and source_files_modified=false. | rescan, semantics | n |
| 11 | 64 | 2026-11-05 | agent | "This is server-side embedded-engine/HTTP validation, not production hosted-3.3.4 acceptance or a production FastAPI dependency-parity claim." (28 tests passed on ovh-files-ts devbox; SDK 3.0.0-beta.10, embedded 3.0.0b10) | verification | n |
| 12 | 70 | 2026-11-05 | agent | "24 passed in 21.10s ... Actual embedded SurrealKV and FastAPI HTTP requests were exercised; no mocked database." | verification | n |
| 13 | 76 | 2026-11-05 | agent | "memory allocation of 1073741824 bytes failed in the embedded engine. ... Hosted/Linux verification is still required for the release." | env-finding | n |
| 14 | 80 | 2026-11-05 | agent | "The user rejected use of the Propria wrapper; no deployment went through it." (Coolify discovery used tagged Coolify Write 1.4.3 plugin) | deploy-tooling, ruling (user, unquoted) | n |
| 15 | 88 | 2026-11-05 | owner (per doc: "Latest direct owner correction in this chat") | "a shared JSON file or archive belongs in the container; do not focus on hypothetical sharing problems for this data. Retain exact internal record locators where already supported. Do not add a shared-object placement subsystem, split-file workflow, or new dependency gate for that hypothetical case." | ruling, shared-json, placement | n |
| 16 | 90 | 2026-11-05 | agent | "Container identity is logical and persists independently of source folder, displayed name, and destination. A directory can seed a container or merely supply selected packages/supporting files to another container. Excluded loose items stay physically at source. Later script scope is accepted members of selected containers. The container-level directory is the top under its selected new parent home; old source ancestors above that level are not reproduced." | container, placement | n |
| 17 | 90 | 2026-11-05 | agent | "Only verified-empty physical source directories may later be removed non-recursively under the separately authorized placement task; hidden files, sidecars, excluded members and other contents prevent that cleanup. Nothing moves now." | placement, cleanup | n |
| 18 | 111 | 2026-11-05 | agent | "Package occurrence IDs currently derive from package ID, URI, pointer and role, without an explicit source version ... Neither is a safe universal logical identity. Keep existing IDs as aliases and retain old receipts; do not reinterpret them silently." | identity, aliases | n |
| 19 | 115 | 2026-11-05 | agent (proposal) | "the existing Studio workspace owns editable authoring intent and immutable membership revisions. Source identity/version resolution remains with the existing source adapter ... The platform catalog consumes committed membership by reference. These are authoring and consumption roles, not two independently writable source catalogs." | authority | partly Unity |
| 20 | 117 | 2026-11-05 | agent | "Never start an independent Unity membership writer alongside Studio. A future authority transfer must preserve the same IDs/revisions and switch the writer explicitly." | authority | y: Unity |
| 21 | 119 | 2026-11-05 | agent | "the native first draft uses an explicit pinned source; it does not establish a general Unity source-ID resolver. The durable occurrence/version resolver remains an open integration seam." | open-item | y: Unity |
| 22 | 121-131 | 2026-11-05 | agent | Record ownership table: cs_container (record_kind proposal/working; membership_revision_id; "A directory basis is provenance, never a recursive live binding"); cs_package (owner_container_id nullable; package_revision; "A package has at most one current owner"; discovery uses proposed_container_id); cs_occurrence; cs_audit (append-only receipts); cs_edge; proposed cs_membership_revision (build state preparing/committed/abandoned; "only committed revisions are consumable"); cs_membership_entry (deterministic (revision_id, entry_id) key; no original payload bytes); cs_meta (enumeration header); cs_outbox | tables, schema | n |
| 23 | 133 | 2026-11-05 | agent | "no new database/container is proposed. ... Never expose a partly written snapshot as current membership." | surreal, atomicity | n |
| 24 | 135 | 2026-11-05 | agent | "Draft, processing, seal, and placement are separate dimensions. Empty working containers are valid. ... A processing failure does not revert membership. A new edit after sealing advances the head; the older sealed snapshot stays immutable." | states | n |
| 25 | 139 | 2026-11-05 | agent | "All IDs are opaque API values, scoped by the existing matter and active scope resolved on the server. Clients never generate IDs from names or paths, supply a substitute matter, or invent source pins." | identity | n |
| 26 | 142-168 | 2026-11-05 | agent | SourceRef type: source_occurrence_id, source_version_id|null, source_locator, provider_version|null, observation_id, version_state 'pinned'/'observed_unpinned'/'missing'/'unreadable', internal_locator {kind archive_entry/json_pointer/record_range, value, entry_ordinal?}. MemberDecision type: association_id, package_id|null, package_revision, source, role, required, decision include/exclude, decision_origin owner/adopted_proposal, container_relative_path | contract, enums | n |
| 27 | 171 | 2026-11-05 | agent | "Two files named conversations.json in different folders remain distinct even when their relative paths match. ... a later scan cannot create a second owner by emitting a new detector ID." | identity | n |
| 28 | 173 | 2026-11-05 | agent | "Explicit exclusions are preserved as decisions tied to the stable occurrence and prior exact version. A later version is a new observation requiring review; it is not automatically included, and the exclusion is not widened to every file with the same name." | exclusions | n |
| 29 | 175 | 2026-11-05 | agent | "Required-member exclusion saves successfully and marks only the affected package incomplete ... There is no whole-container completeness, hash, seal, placement or evidence-admission gate." | gates | n |
| 30 | 179 | 2026-11-05 | agent | "New commands resolve actor/matter from the host; no service-to-service bearer layer is introduced." Route table incl. POST /containers/{id}/seals (later; "immutable seal reference only. No movement or processing dispatch.") | routes, seal | n |
| 31 | 195-199 | 2026-11-05 | agent | Enumeration rules: "coverage=complete means every page of the declared scope was visited with no unreported errors"; "Parent selection ... never means all future files, hidden filtered rows of unknown scope, or a recursive wildcard"; "a complete-scope selection is rejected with 409 enumeration_incomplete"; hidden-file visibility/filters/preview focus do not alter saved membership | enumeration | n |
| 32 | 240-247 | 2026-11-05 | agent | Transaction rules: key scope by matter/command/target; identical retry returns original result before rejecting old head; same key different input "409 idempotency_key_reused"; "package_owned_elsewhere" 409; one DB transaction publishes revision+heads+receipt ("An in-process lock alone is insufficient"); no distributed transaction across Studio, Unity/Delta, Surreal, B2, Temporal; error body {code, message, container_id, expected_revision, current_revision, conflicts, retryable}; 404/403/409 stale_membership_revision/422/503 | transactions, errors | partly Unity/Delta |
| 33 | 251 | 2026-11-05 | agent | "save_report becomes a proposal-generation write. It may supersede detector proposals, but not committed ownership, accepted definitions, manual decisions, sealed manifests or prior audit. Rescan result includes added_candidates, changed_versions, missing_observations, changed_package_definitions, and retained_manual_decisions." | rescan | n |
| 34 | 253 | 2026-11-05 | agent | "Matching an existing package requires established source/native identity or a retained alias, never just a basename or relative path. ... A manual exclusion remains effective until explicitly changed. If a detector stops proposing an accepted item, show that fact; do not remove it from the head." | rescan | n |
| 35 | 255 | 2026-11-05 | agent | "Legacy `keep` is a triage choice, not automatic proof of membership acceptance or a completed move. ... No bulk enrollment or reinterpretation of old rows ... Legacy v1 mutators must reject attempts to overwrite a revisioned working target." | legacy | n |
| 36 | 257 | 2026-11-05 | agent | "an execution bundle cannot use that broader view. New revisioned targets must never fall through to the old automatic loose-member builder or move-first Accept. Define container-studio.membership/v1 for the new manifest; do not silently send it as container-studio.unit/v1 to the legacy move workflow." | contract, manifest | n |
| 37 | 261-271 | 2026-11-05 | agent | Processing manifest header fields: contract, schema_version, matter/scope, container_id, membership_revision_id, membership_revision, manifest_digest, packages[{package_id, package_revision, definition_ref}], included_associations, physical_source_refs, exclusions_ref, counts, dependency_findings, source_observation_basis. "Its digest identifies manifest metadata for replay; it does not impose content hashing on every source." | manifest, hashing | n |
| 38 | 273 | 2026-11-05 | agent | "A draft edit after dispatch cannot change an existing run. ... Unchanged package input manifests may reuse an existing generation when parser/policy versions match" | processing, generation | n |
| 39 | 275 | 2026-11-05 | agent | "Later placement uses a separately reviewed manifest for the accepted members of selected containers. ... Validate traversal, absolute paths, destination collisions, reserved sidecar locations and destination-version changes. Source ancestors are not destination structure. ... no silent overwrite or filename-based deduplication." | placement | n |
| 40 | 292 | 2026-11-05 | agent | "Parent alone consolidates rz41 deployment; main-only explicit-path commits after implementation authorization. No broad staging or concurrent-index sweep." | git, deploy | n |
| 41 | 294 | 2026-11-05 | agent | "Binding constraint: every consumer must use the same committed membership revision instead of rebuilding it from a folder or current detector rows." Estimate 8-12 blocks +50% contingency | constraint | n |
| 42 | 298-310 | 2026-11-05 | agent | Eleven planned live verification checks (empty target + two packages + support + exclusion; second directory; direct vs recursive enumeration; rescan delta; same-name sources; competing writers; reassign; interrupted prepare/projection; required-member exclusion; process unsealed/unmoved package while editing draft; placement preview only accepted members) | acceptance | n |
| 43 | 314-318 | 2026-11-05 | agent (open decisions for coordinator) | "Confirm the native/infra adapter that supplies durable source_occurrence_id/source_version_id and aliases; do not invent a parallel source registry while Unity cutover is incomplete. Confirm the two revision tables as an extension of the existing Studio authoring store and a single writer... Assign transaction/enumeration and host projection paths" | open-decision | partly Unity |
| 44 | 324 | 2026-11-05 | agent | "Docstore related_updates ... returned partial literal coverage ... the October 31 Container Studio specification preserves logical containers and exact occurrence/internal locators, but its old standalone-repository/store directions are superseded by the November import and current workflow." | history, supersession | n |

### COORDINATION-ACCEPTANCE-2026-11-05.md (2026-11-05, Codex orchestration ledger)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 5 | 2026-11-05 | owner (per doc: "Owner direction") | "reconcile first, then start; create new chats for new tasks; coordinate both chats every 15 minutes and prove the first export end to end on the live app before calling it done." | process, acceptance | n |
| 2 | 9 | 2026-11-05 | owner-approved (per doc) | "The coordinator verified the owner's actual "Begin" in the Find Propria design system chat at 14:26 EST. Version 1.0.0-rc.1, digest c4fdec8d40f9ae5ce528da0752b0ce94f4a551ddafdde7847eea51b35c19609f, is committed locally as a8c0f3a0e. It supersedes the earlier holds ... the legacy shell, the rejected prototype and the former fixed nine-card assumption." | design-system, approval | n |
| 3 | 9 | 2026-11-05 | agent | "The approved package has twelve domain cards, separates Messages from Context, uses Knowledge Processing with Proposed/Completed views, and makes Search and container-linked derived workspace contracts explicit. Source originals remain in B2; selection, membership, processing and later placement remain distinct." | design, domain-cards | n |
| 4 | 11 | 2026-11-05 | agent | Ownership: design owner 01a1ace3... owns shell, overview, scoped tokens; Sources owns expanded Sources/membership interactions; reader owner owns expanded Messages/SBV only; native owns generation-pinned Context adapter; BE2 owns read-only derived-publication status route | ownership | n |
| 5 | 13 | 2026-11-05 | agent | "the membership/release owner retains the single combined rollout, including native worker-before-dispatch ordering." | release-order | n |
| 6 | 17 | 2026-11-05 | agent | "new Studio native dispatch refuses before membership/Temporal unless PROPRIA_NATIVE_CHATGPT_STUDIO_DISPATCH_ENABLED=1 ... Keep the flag absent until the receipt-preserving worker has been verified." | config, release-gate | n |
| 7 | 19 | 2026-11-05 | agent | Native Context route params: native_unit, native_member, native_generation, optional native_conversation, native_branch, native_node, native_mode, internal Sources/Search/Workspace return_to. "Invalid native pins produce an explicit error and cannot select the human context_unit branch." | route, contract | n |
| 8 | 29 | 2026-11-05 | agent | "Automatic approval review rejected the Sources chat's new 647-file, 5.25 MB source upload ... no agent may relay the blocked payload through another tool or chat." | gate, transfers | n |
| 9 | 33 | 2026-11-05 | owner (quoted) | 15:35 EST owner authorization, owner answered with "Approve this scoped VPS verification". Scope: prepared 647-file Sources snapshot and subsequent Workbench source/test/compiled-asset snapshots to the same existing ovh-files devbox, "excluding env files/logs/dependencies/Git metadata". | ruling, vps-verification | n |
| 10 | 39 | 2026-11-05 | owner (per doc: "actual owner's newer reader-chat requests") | "The visible tree and scan form do not expose the required file/folder selection workspace. ... folder deselection must not silently remove a child independently checked by the user. ... No original scan, processing or mutation is authorized merely to diagnose latency." | ui, sources, scope | n |
| 11 | 41 | 2026-11-05 | agent | "The deployed handler ignores the new generation/view query parameters ... This requires the new Platform API deployment, not repair or reprocessing of the existing generation." | native-reader | n |
| 12 | 43 | 2026-11-05 | owner (per doc: "direct owner instruction at 15:49") | "to finish the combined VPS checks, fix failures and deploy with the redesigned UI using Coolify Write." Sole publisher: chat 01a1ac26...; deploy Platform with new Studio dispatch disabled until runtime checks pass. | release, deploy | n |
| 13 | 47 | 2026-11-05 | agent | "a SELECT ONLY object was indexed as a list, raising KeyError(0) instead of the intended 409 conflict. ... 47 passed in 7.88 seconds" (placement reservation conflict repair, commit dd8673657) | verification | n |
| 14 | 49 | 2026-11-05 | owner (per doc: "reader-chat messages rejecting the replacement prototype") | "rejecting the replacement prototype as unrelated to the code donor, functionality donor and supplied mockup, and directing that the old design system stop being referenced. E:/AI_Workspace/2026-11-05/con/propria-workspace-preview.html is rejected historical work." | ruling, design | n |
| 15 | 49 | 2026-11-05 | agent | "Use that existing machine transport, with one declared worker URL setting and no auth exemption." (f12 worker -> authenticated Studio via HTTPS Workbench 200; direct host-port 403) | auth, transport | n |
| 16 | 51 | 2026-11-05 | owner (per doc: "11:32 EST owner correction") | "objecting that each update drifts toward the rejected original design, and that connecting the new backend to the wrong frontend is counterproductive. Pending dashboard UI release and further production UI wiring are on hold across reader, Sources and native." | ruling, ui-hold | n |
| 17 | 53 | 2026-11-05 | owner-approved (per doc: "The owner approved deployment of the shared-parent Containers volume arrangement") | "Reconciled registration: casevault.placement.containers, EXTERNAL, s3://salem-data/consignatio/casevault/containers/. One directory per logical container; no per-container volumes, new service or original transfer. ... Placement UI stays inside expanded Sources as a separate sub-view/window." | path-layout, volume | y: Unity volume (registration) |
| 18 | 55 | 2026-11-05 | owner (per doc: "The owner directly released both Sources and shared reader planning holds") | "Sources implements staged membership acceptance and Head/Tail preview; the shared reader implements the reference dashboard and real SMS XML reader." | ruling, ui | n |
| 19 | 57 | 2026-11-05 | agent | "Shared-main reconciliation must preserve remote 5c2db1612 (duplicate Temporal YAML-key fix). ... No resets, stashes, overwrites or competing deployment." | git, deploy | n |
| 20 | 59 | 2026-11-05 | agent | "all 23 complete retained native conversation envelopes ... Original length 1,410,610 and SHA-256 1dd2177447f16ebb39e0cd3227fa86c640d4b9f5564626ff96bd16de8d1e58de match. All 658 mapping nodes are present. This export contains zero nodes with multiple children, so it cannot prove alternate-branch behavior." | verification, limits | n |
| 21 | 63 | 2026-11-05 | agent | "frozen-membership API/selection and worker projection receipt MERGE must be released together in the correct sequence ... older direct-draft generations must stay readable." | release-order | n |
| 22 | 85 | 2026-11-05 | owner (per doc: "explicitly requires") | "The owner supplied F:/Users/matts/Downloads/Propria Intelligence Workspace Dashboard.png and explicitly requires every UI-changing chat to open the actual image before editing." | ruling, ui | n |
| 23 | 87 | 2026-11-05 | agent | "Rebuild Intake and Probata alone owns unit-workspace/page.tsx, unit-workspace/workspace.css and components/context/context-message-reader.tsx ... Sources owns expanded Sources." | ownership | n |
| 24 | 89 | 2026-11-05 | owner (per doc: "The owner renewed the Sources and Context/SBV UI planning hold") | "Membership received separate direct owner authorization to begin backend coding after plans; that does not release the UI hold." | ruling, hold | n |
| 25 | 93 | 2026-11-05 | agent | "The single first native export was registered by the native chat and dispatched once by the coordinator through the live Catalog -> Activity / Workflow UI. It completed without moving or sealing the source." | receipt | n |
| 26 | 95-105 | 2026-11-05 | agent | Receipt: unit 206f286e-73be-5f6b-ab8f-81635e1b0f7d, member conversations; exact original b2://salem-data/consignatio/vault/v1/transcript/mattsalem85/conversations.json; 1,410,610 bytes; workflow native-chatgpt-7699a2fe...; projection receipt ab822db3...; 23 conversations, 658 mapping nodes, 635 message parts | receipt, data-identity | n |
| 27 | 109 | 2026-11-05 | agent | "Open exact original message link opened a browser error tab with ERR_HTTP_RESPONSE_CODE_FAILURE ... API success does not close the browser-link gate." | open-finding, acceptance | n |
| 28 | 115 | 2026-11-05 | owner (per doc: "The owner directly instructed that chat") | "to fix Delta, register the source volume and fix Temporal routing on existing services; coordinator verified the actual user message. That supersedes the earlier read-only assignment." | ruling, infra | y: Delta |
| 29 | 117 | 2026-11-05 | agent | "Sources coding was paused on the owner's planning instruction" (paused repairs neither committed nor deployed) | hold | n |
| 30 | 123 | 2026-11-05 | owner (per doc: "Owner's direct correction in the infrastructure chat") | "Discover -> Create container -> Accept packages -> Seal -> Move, workable throughout; later placement can be generated as one reviewable resumable script from exact accepted membership/catalog references." | workflow | n |
| 31 | 125-133 | 2026-11-05 | agent | Acceptance gates: reconciled implementation/infra; P0 worker/storage compatibility ("Worker reads exact source version and independently reads a Unity-registered committed Delta batch on actual B2/VPS configuration"); complete selected export normalization; publication recovery; Surreal projection and recovery; Workbench end-to-end journey ("Browse/find export, open selected message in full conversation and branch, inspect attachment gaps, open exact original"); completion receipt | acceptance | partly Unity/Delta |
| 32 | 135 | 2026-11-05 | agent | "Source tests, a deployment marked finished, HTTP 200, or a rendered shell cannot close these gates. Physical placement and global source-catalog cutover remain outside this first slice." | acceptance | n |
| 33 | 139 | 2026-11-05 | agent | "Direct XML preview FAILED: ... the preview requested vault-v1/Call data/.../sms-20250218025955.xml, dropping Evidence." (legacy child-root path bug routed to Sources) | open-finding | n |
| 34 | 141 | 2026-11-05 | agent | "Native implementation alone creates the one idempotent pinned draft registration ...; parent alone dispatches the first workflow through the live UI. Infrastructure alone deploys workers, Sources alone fixes preview and runs one bounded scan ... Independent parent readback is verification, not a second registration, scan, workflow." | ownership | n |
| 35 | 153 | 2026-11-05 | owner (per doc: "At approximately 09:03 EST the owner clarified") | "no package has been discovered or selected to move. The coordinator's earlier word "selected" meant only the highlighted browser folder. No move is selected, scheduled or authorized by that browser action." | ruling, no-move | n |
| 36 | 155 | 2026-11-05 | agent | Scan failure: "No Superindex prefix configured for root vault-v1/transcript (CS_SUPERINDEX_PREFIXES_JSON)" | open-finding | y: Superindex |
| 37 | 157 | 2026-11-05 | owner (per doc: "The owner requires") | "independent Folders, Archives, and Files checkboxes, all enabled by default, supporting any combination; hidden entries remain a separate control. Files must be previewable directly from the vault before detection or acceptance." | ruling, sources-ui | n |
| 38 | 159 | 2026-11-05 | agent | Running config: scan roots {"vault-v1":"/mnt/b2-vault-v1/*"}; Superindex prefixes {"vault-v1":"consignatio/vault/v1/"}; "the scan route's exact lookup misses the generated child root IDs" | config | y: Superindex |
| 39 | 165 | 2026-11-05 | agent | "Main commits 19936d04a, ca8ef553e, and fd0265314 concern PostgreSQL full-text/pgvector retrieval. Unity's planned source-catalog authority is a distinct responsibility and does not justify reverting that retrieval work." | postgres, retrieval | y: Unity |
| 40 | 169 | 2026-11-05 | agent | "Unity ... returned casevault.messaging_trial.normalized_messages as EXTERNAL, format PARQUET, not Delta ... s3://salem-data/consignatio/casevault/DerivedKnowledge/messaging/exports/unity-trial-20261104/normalized_messages.parquet ... preserve the existing trial." | unity-trial | y: Unity |

### SOURCES-WORKFLOW-PLAN-2026-11-05.md (2026-11-05, Codex orchestration)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-05 | owner-approved (per doc) | "the owner approved the completed Workspace Design System with "Begin" at 14:26 EST; APPROVAL.md supersedes its retained pending-approval wording." | design-system, approval | n |
| 2 | 7 | 2026-11-05 | agent | "Sources and Knowledge Processing are approved names; Knowledge Processing keeps Proposed/Completed views. Messages, Context, Geo Data and Audio & Video have distinct roles; Photos is deferred. First-class Search covers authorized content, SuperIndex, catalog, bucket discovery and SurrealFS derived works, excluding Docstore/development indexes." | design, domain-cards, search-scope | partly Superindex (search scope names) |
| 3 | 9 | 2026-11-05 | agent | "The existing live interface, the old graphite/indigo or warm-paper design contract, the old General/Advanced mockups, and the rejected reader prototype are historical material, not specifications for the rebuilt UI. ... An invented approximation, a nine-card count or a passing browser/build check does not satisfy that requirement." | design, supersession | n |
| 4 | 13 | 2026-11-05 | owner (per doc: "The owner explicitly requires a plan before further viewer coding") | "This plan incorporates the whole correction sequence" - requirements 1-10: (1) see files, folders and archives together with independent checkboxes; (2) preview source files before discovery, container creation, acceptance, movement or sealing; (3) scan displayed authorized roots successfully; (4) a directory can be a container with several packages and loose unrelated items, select packages together and exclude individual items; (5) a directory can be only a source location; (6) "Container membership can span directories. Co-location alone does not establish membership, account identity, or package boundaries."; (7) "Processing does not wait for movement, sealing or completion."; (8) "Excluded items may remain at their original paths while included members are placed elsewhere. No preliminary cleanup/move of leftovers is required."; (9) keep originals, exact occurrences/versions, detectors/templates; (10) report navigation, discovery, membership, processing and placement as distinct observed states. "No move is currently selected or scheduled." | requirements, workflow | n |
| 5 | 26 | 2026-11-05 | agent | "This is a task-specific implementation contract, not a new global agent rule. ... older documents that require moving before ingestion do not govern this new flow." | supersession, scope | n |
| 6 | 28 | 2026-11-05 | owner (per doc: "Latest owner wording, independently read in the infrastructure chat") | "Discover -> Create container -> Accept packages -> Seal -> Move, with the container workable throughout. Accept packages means accepting explicit package membership into the working container. Seal records a stable revision; Move changes physical placement later. ... The owner also wants the accepted structure and exact catalog references to generate a reviewable complete placement script in one run." | workflow, placement | n |
| 7 | 34 | 2026-11-05 | agent | "The binding constraint is an explicit, editable membership revision that both the UI and execution workflows honor. Fixing the tree alone cannot solve accidental inclusion if Scan, Process or Accept still reconstructs membership from a folder." | constraint | n |
| 8 | 40 | 2026-11-05 | owner (per doc: "Owner-supplied visual reference") | "F:/Users/matts/Downloads/Propria Intelligence Workspace Dashboard.png ... The owner explicitly requires every UI-changing chat to inspect the actual image before any UI changes. A forwarded description alone is insufficient." | ruling, ui | n |
| 9 | 44-48 | 2026-11-05 | agent | Reference card order (nine-card, now superseded by twelve-card design): Row1 Source Package / Metadata / Provenance; Row2 Conversation / Viewer / RAGFlow Chunks / Timeline; Row3 Claims & Knowledge / Graph Relationships / Activity / Workflow | ui-layout | n (superseded by 12-card kit) |
| 10 | 50 | 2026-11-05 | agent | "Use the reference's dark palette, blue accents, persistent left navigation and selected-source breadcrumb/header. ... The pictured names, counts and records are sample data, not values to hardcode." | ui | n |
| 11 | 52 | 2026-11-05 | owner (per doc: "The owner reported that expanded views lack an obvious way back") | "Preserve a clearly labeled Back to all cards control and a stable home destination throughout Sources and expanded card routes. ... Returning home preserves the selected source, working container, saved membership and useful browser state." | ruling, navigation | n |
| 12 | 54 | 2026-11-05 | agent | "Activity / Workflow starts processing and shows progress/receipts; Conversation / Viewer is the reading destination." | ui, roles | n |
| 13 | 56 | 2026-11-05 | agent | "Offer Original file, Ingested view and Side by side where supported. XML message backups use the existing SBV Previewer ... A message-to-original link highlights the exact source message only when the stored locator supports it; a file-only locator must say that the exact message location is unavailable." | viewer, original-vs-ingested | n |
| 14 | 58 | 2026-11-05 | agent | "Processing receipts pin the generation used by the reader; a later membership edit must not make an already completed generation disappear." | generation | n |
| 15 | 62-64 | 2026-11-05 | agent | Three-pane behavior: left location browser (include loose files at configured vault root); center contents/preview with independent Folders / Archives / Files checkboxes "start enabled; hidden entries are a separate checkbox. Clicking a row opens its preview/details. A distinct checkbox selects it."; right working container (choose or create; accept selected packages, add supporting, remove from draft, leave at source, show counts) | ui-contract | n |
| 16 | 66 | 2026-11-05 | agent | "Large files use bounded/range/streamed reads and honest truncation/page controls. A 1.78 GB SMS XML must not be fetched whole just to preview it." | preview | n |
| 17 | 68 | 2026-11-05 | agent | "the current vault preview identifies a mounted root and relative path without a B2 version/ETag. That is a browsing locator, not an exact-version source receipt. ... A mounted current file must not silently substitute for the version named by a completed generation." | identity, versions | n |
| 18 | 70 | 2026-11-05 | agent | "Container Studio preview.py caps generic raw preview at 512 MiB, while the existing Go sourcepreview provider performs conditional, version-aware range reads with a 1 MiB scan window and bounded message pages. The real SMS XML is 1,775,320,597 bytes. ... Do not route the entire XML through generic raw preview or raise that global limit as the solution." | preview, limits | n |
| 19 | 72 | 2026-11-05 | agent | "Filters affect visibility only. They neither change membership nor clear selected items. Show counts of selected items hidden by filters. ... All eight combinations of the three entry-type checkboxes must behave predictably, including an explicit empty-view state when all are off." | filters | n |
| 20 | 76-83 | 2026-11-05 | agent | Path A (directory as container basis): detectors discover; "Use directory as container ... editable draft based on a concrete enumeration, not a permanent recursive wildcard"; Select all detected packages, package and member checkboxes, parent partially checked; unrelated loose items unchecked and stay physically where they are; work on draft without moving/sealing | assembly | n |
| 21 | 85 | 2026-11-05 | agent | "Known-pattern detector suggestions may arrive preselected as a clearly labeled proposal, honoring the existing auto-recognition requirement. They must not silently commit membership or include unnamed siblings. The owner can adopt the proposal in one operation rather than reviewing every message." | detectors, proposals | n |
| 22 | 87-93 | 2026-11-05 | agent | Path B (add selected packages/items to chosen container): no container inferred from path; target and draft selections persist across navigation, filters and refresh; show each member's original location and role; "No physical move occurs during Add." | assembly | n |
| 23 | 95 | 2026-11-05 | agent | "A package is a logical processing unit, not necessarily a directory. One JSON export may produce many conversation packages; each package still points to its exact original file and internal locator. Loose files can be attached as container support without being mislabeled as a package." | package | n |
| 24 | 99-106 | 2026-11-05 | agent | Selection rules: focus/checkbox/saved membership/placement intent are different states; folder-level selection enumerates declared scope (direct or include subfolders), no unseen pages or future files; shared physical members counted once for copying; excluding parser-required member marks package incomplete, "Do not report it as a complete original export, silently put the item back, or prevent unrelated available packages from being worked on"; preserve Takeout part/account/gap review; "Remove from draft / Leave here removes only the association ... does not delete, quarantine or move source bytes"; "A directory can contribute to several containers. A package has one container owner ... reassignment is an explicit revisioned operation"; manual exclusions survive rescans | membership-rules | n |
| 25 | 110-115 | 2026-11-05 | agent | Lifecycle dimensions: Assembly / Processing ("available while the container is still being assembled") / Sealing ("optional later snapshot ... does not become a prerequisite for preview, parsing, search or analysis") / Placement ("independent of processing and sealing") | states | n |
| 26 | 117 | 2026-11-05 | agent | "There is no forced chain of assemble -> move -> seal -> process. A valid journey is create draft -> add packages -> process available packages -> add/exclude more members -> continue work -> optionally seal a revision and/or plan placement later." | workflow | n |
| 27 | 119 | 2026-11-05 | agent | "Workflows receive frozen references to the selected membership/package revision and exact source versions. Editing the draft does not mutate an already-running job's inputs. ... Do not impose a whole-container readiness gate on an available package." | processing | n |
| 28 | 123 | 2026-11-05 | owner-approved (per doc: "The owner approved deploying the shared-parent Containers volume arrangement") | "one catalogued home volume with one directory per logical container, managed by the existing placement workflow. The implementation uses the existing B2 home registered as an external Unity volume." | placement, volume | y: Unity volume |
| 29 | 127 | 2026-11-05 | owner (per doc: "The owner requests") | "a separate Placement sub-card/window: list logical containers, select several, choose a common destination parent or per-container overrides in the same batch, and preview the complete plan and conflicts. Organizing remains catalog-based before movement" | ruling, placement-ui | n |
| 30 | 129 | 2026-11-05 | agent | "Generate the complete placement script from the reviewed member manifest ... Do not imply an atomic all-or-nothing operation across B2 objects. ... placement moves/copies only the included members; the note stays at the original path. Preserve relative paths needed by each package and retain old and new locators." | placement | n |
| 31 | 131 | 2026-11-05 | agent | "Under the new parent home, the container-level directory is the top of the placed subtree. Do not reproduce old source ancestors above that root. ... Logical container identity persists when its placement changes." | path-layout | n |
| 32 | 133 | 2026-11-05 | owner (per doc: "The owner explicitly permits") | "removing only verified-empty source directories after placement. Recheck emptiness immediately, operate non-recursively, and retain any directory with excluded, hidden, sidecar or other contents. Never remove contents to make a directory empty. B2 virtual prefixes are not physical directories to delete." | ruling, cleanup | n |
| 33 | 135 | 2026-11-05 | owner (per doc: "The requested product flow"; "The owner explicitly requested no quarantine stage for this product flow") | "Copy -> Validate -> Show results -> Owner clicks Remove verified source copies. Keep both copies for inspection until that final human action. ... changed or unverified sources remain intact. The owner explicitly requested no quarantine stage for this product flow. This specification is not authorization for the agent to remove originals or move a particular source today." | ruling, placement, deletion | n |
| 34 | 137 | 2026-11-05 | agent | "The current backend Accept operation combines movement and publication. It cannot be wired unchanged to the newly required Accept packages action ... keep later Seal and Move actions explicit and labeled by their actual effects." | accept | n |
| 35 | 141 | 2026-11-05 | agent | "Use the existing React/TypeScript/Vite Workbench, Python/FastAPI Platform/Container Studio routes, and Go/Temporal workflows with the existing Python Activity worker. No .NET/C#/ASP.NET application layer is proposed. PowerShell is only local Windows tooling." | stack | n |
| 36 | 143 | 2026-11-05 | agent | "Use Unity source IDs/versions through the reconciled adapter ... durable normalized Delta generations and Surreal readback. Do not introduce another source catalog. PostgreSQL full-text/pgvector retrieval remains a separate existing role." | stack | y: Unity/Delta |
| 37 | 145 | 2026-11-05 | agent | "The required behavior is a revisioned server-owned membership manifest with explicit included/excluded references and package associations, idempotent edits and revision-conflict responses." | membership | n |
| 38 | 149-155 | 2026-11-05 | agent | Ordered stages 1-5: contract; browser foundation (Sources); explicit target-container + package/member selection with persisted revisions; connect process/read to exact draft revision; later placement preview/execution ("owner selects actual target/revision and destination before execution") | plan | n |
| 39 | 157 | 2026-11-05 | agent | "preserve the intentional Go workflow/Python Activity queue split. Apply a change only when concrete tests and deployment target are known; completion is independently verified on the live app." | queues, acceptance | n |
| 40 | 163-179 | 2026-11-05 | agent | Pre-mortem/live-acceptance table (15 cases), e.g. "Owner's Evidence/Call data/SMS Backup & Restore Data lists its eight current API entries with all filters enabled"; "Exercise all eight checkbox combinations"; "Process a selected package in an unsealed/unmoved draft and read it in the Workbench; original source remains intact"; "Browse/find -> select target/members -> process draft -> open conversation/branch/message -> exact original, with deployed revision and workflow/batch/source receipts" | acceptance | n |
| 41 | 181 | 2026-11-05 | agent | "the owner's SMS folder API returned eight files, including sms-20250218025955.xml at 1,775,320,597 bytes ... The current live UI hides files by default and ignores file clicks." | baseline | n |

### LIVE-RECONCILIATION-2026-11-05.md (2026-11-05, Codex infrastructure chat 01a1abf6...)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-05 | owner (quoted) | "Fix it on the existing services: use Delta, register the source volume, and get the Temporal workflow routing working. Coordinate with the implementation chat and verify the whole export flow live before calling it done." | ruling, infra | y: Delta/Unity |
| 2 | 3 | 2026-11-05 | agent | "No source removal, host power action, new infrastructure, or global catalog cutover is authorized by this bounded repair." | scope | n |
| 3 | 22 | 2026-11-05 | owner (per doc: "Latest owner lifecycle wording") | "Discover -> Create container -> Accept packages -> Seal -> Move. The container remains workable throughout. Package acceptance establishes membership, sealing records a stable revision, and placement changes location; processing/review are not gated on seal/move. A source directory is not automatically a container. The requested later single-run move script must derive its exact membership and target layout from catalog references, retain excluded source items, and resume partial work without redoing verified copies." | workflow, placement | n |
| 4 | 24 | 2026-11-05 | owner (per doc: "Owner further corrected the two-layer model") | "the logical container is not its physical source folder. Moving a selected container carries its accepted packages/members to the destination and updates placement references while preserving logical identity. The original physical folder remains, with excluded items left there. ... Owner selected the script scope accepted members of selected containers, not the whole vault. A recursive folder move is not an implementation of that operation." | ruling, container, placement | n |
| 5 | 26 | 2026-11-05 | owner (per doc: "Final folder-cleanup clarification") | "after the selected move, remove only confirmed-empty source folders. Never remove files to empty a folder; excluded, hidden and sidecar files count as remaining contents. Use a non-recursive empty-directory removal that fails if anything appears between the check and removal." | ruling, cleanup | n |
| 6 | 28 | 2026-11-05 | owner (confirmed with "bingo") | "Placement-root clarification, explicitly confirmed by the owner ("bingo"): the container-level directory is the top of the placed structure under its new parent home. Preserve the intended paths inside it, but never reproduce source ancestor folders above the container root. A manifest maps selected members from their various original locations into that container-relative layout and resolves collisions before execution." | ruling, path-layout | n |
| 7 | 30 | 2026-11-05 | owner (per doc: "Owner requires") | "structural evolution as discoveries arise: additional layers, clarifications, membership changes and destination-layout revisions must remain practical. ... Revising structure does not automatically move bytes, rewrite results or require unrelated reprocessing. Re-plan only affected placement and reprocess only affected selections." | ruling, versioning | n |
| 8 | 32 | 2026-11-05 | owner (per doc: "Owner's rationale") | "keep the organization in the catalog before moving, with everything workable at its present locations. Logical revisions avoid pressure to make premature permanent physical changes. Placement applies a chosen catalog revision later and does not freeze the logical model." | ruling, rationale | n |
| 9 | 34 | 2026-11-05 | owner (per doc: "Owner explicitly rejects quarantine ... requires a final human click") | "Placement should have a separate card/window listing containers with bulk selection, a common destination and per-container overrides in one batch. ... Owner explicitly rejects quarantine for this product flow and requires a final human click on Remove verified source copies. Both copies remain until that click. Only the exact source versions whose destination copies passed validation may be removed; changed/unverified items remain." | ruling, placement, deletion | n |
| 10 | 44 | 2026-11-05 | agent | Observed DuckDB worker: DuckDB 2.0.0 on dedicated worker :9495 /health; Platform API container rz41wqhpjfh1rj796ixvjhfs; Surreal 3.3.4 main at 100.91.190.107:8473; Temporal 1.29.7 at 100.91.190.107:7233; Go worker queue proffer-desktop-v1; Superindex worker queue superindex | topology, versions | partly dead (Superindex) |
| 11 | 54 | 2026-11-05 | agent | "casevault.messaging_trial.normalized_messages ... type EXTERNAL, format PARQUET, not Delta. ... Preserve this existing external Parquet table and bytes while introducing a verified Delta generation; no destructive replacement is necessary." | unity-trial | y: Unity/Delta |
| 12 | 81 | 2026-11-05 | agent | "This confirms deployed PostgreSQL retrieval routes, not Unity source-authority cutover." | postgres, retrieval | y: Unity |
| 13 | 89 | 2026-11-05 | agent | "An early environment-output filter ... exposed credential-valued fields in tool output. Subsequent probes use explicit value allowlists and names-only credential reporting. ... no credential rotation was performed under this task." | security-incident | n |
| 14 | 97-101 | 2026-11-05 | agent | Registered: schema casevault.ai_chat_intake; volume casevault.ai_chat_intake.original_mattsalem85 EXTERNAL at s3://salem-data/consignatio/vault/v1/transcript/mattsalem85; "Intended derived root s3://salem-data/consignatio/casevault/DerivedKnowledge/ai-chat/native-exports, disjoint from that original volume." "Name is a source-path label, not an account-identity assertion." | paths, volume, identity | y: Unity |
| 15 | 103 | 2026-11-05 | agent | "the existing key is bucket-bound to salem-data with readFiles, writeFiles, listFiles, listBuckets, deleteFiles, and no name-prefix restriction. ... Publication must enforce original/derived prefix boundaries and expose no delete operation. Do not claim server-enforced prefix restrictions that do not exist." | b2, credentials | n |
| 16 | 107 | 2026-11-05 | agent | "TEMPORAL_ADDRESS=100.91.190.107:7233, TEMPORAL_NAMESPACE=default, TEMPORAL_TASK_QUEUE=superindex, and PROPRIA_WORKSPACE_WORKFLOW_QUEUE=proffer-desktop-v1. Thus the existing split is intentional and configured correctly ... The baseline absence of Workflow pollers on the Python Activity queue is not a defect." | temporal, queues | partly Superindex queue name |
| 17 | 113 | 2026-11-05 | agent | "Direct attached Unity SQL: /temporary-table-credentials returns HTTP 400 FAILED_PRECONDITION, S3 bucket configuration not found ... direct B2 conditional log PUT's HTTP 501 If-None-Match. ... No credential-vending compatibility is claimed." | finding, b2 | y: Unity/Delta |
| 18 | 131 | 2026-11-05 | agent | Unity external Delta registrations: batch manifest 0538c722-51fd-4d8a-9906-38c69a3d2ffc; conversations 47f26add-...; mapping nodes ffd0b12e-...; message parts f09f1aa5-... (23/658/635) | receipt | y: Unity/Delta |

### RECONCILIATION-2026-11-05.md (2026-11-05, Codex)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-05 | owner (quoted) | "first reconsile then start", then "new chats for new tasks". "This is implementation scope, superseding the kit's scaffold-only scope for this bounded journey." | process | n |
| 2 | 9 | 2026-11-05 | agent | "Implement a bounded new lane; retain si aliases and source authority until B5 parity. Do not globally replace catalog callers now." | authority | y: si/Unity |
| 3 | 10 | 2026-11-05 | agent | "Retrieval is distinct from source catalog authority. Preserve these commits and their routes." (PostgreSQL FTS/pgvector commits 19936d04a, ca8ef553e, fd0265314) | postgres, retrieval | n |
| 4 | 12 | 2026-11-05 | agent | "A Unity class alone cannot switch the app. Reader factory, pagination and exact version opening must be wired before B1 completion." | catalog-adapter | y: Unity |
| 5 | 15 | 2026-11-05 | agent | "UUIDs, flattening, system/empty drops, whole-file limits and missing pointers are unsuitable for durable native publication. ... Do not expand its production adoption or use its display rows as native normalization authority." (ChatMiner wrapper chatgpt_official.py) | parser, chatminer | n |
| 6 | 16 | 2026-11-05 | agent | "Extend the existing DuckDB native lane for all mapping slots, preserving original representation, parts and source pins; keep active-path consumers unchanged. Avoid importing the parked ChatMiner package." | parser, duckdb | n |
| 7 | 17 | 2026-11-05 | agent | "Probata pins DuckDB 2.0.0 and ijson; ContainerStudio analytics/all still declare DuckDB >=1.2,<2." | versions | n |
| 8 | 18 | 2026-11-05 | agent | "A source-preserving decode can be implemented independently, but cannot be reported as B2/B3 completion." | acceptance | n |
| 9 | 25 | 2026-11-05 | agent | "Do not infer account identity from its folder name." (conversations.json candidate for 1,410,610 bytes) | identity | n |
| 10 | 26 | 2026-11-05 | agent | "retain all slots, ordered parts, raw metadata, parent/children/current-node, exact pointers and source-version/generation references. Verify against source values and real DuckDB; no mock acceptance." | parser, acceptance | n |
| 11 | 37 | 2026-11-05 | agent | "Direct Delta creation ... stopped at the first _delta_log/00000000000000000000.json PUT. The B2 S3 endpoint returned HTTP 501 NotImplemented identifying If-None-Match. ... Shared external Delta append remains unsupported on the observed direct B2 path." | finding | y: Delta |
| 12 | 42 | 2026-11-05 | owner (per doc: "Owner's dependency preference is a minimum version") | "Set DuckDB to >=2.0.0 across the affected Container Studio, Probata and DuckDB worker declarations and aligned the worker health check with the minimum major version." | dependency, duckdb | n |
| 13 | 41 | 2026-11-05 | owner (per doc: "The owner reported no package discovery or selection in the Workbench") | "Its in-memory detector results do not establish UI discovery, persistent membership, or authority to move it." | scope | n |

### PLACEMENT-VOLUME-PROPOSAL-2026-11-05.md (2026-11-05, Codex coordinator)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-05 | owner (quoted) | "OK well, let's go with that deployment" - approval to deploy the shared-parent arrangement: "one shared destination volume with one directory per logical container, not one volume per container." | ruling, placement, volume | partly Unity volume |
| 2 | 5 | 2026-11-05 | owner (quoted) | "Wait and deploy with redesigned UI" (12:18 EST membership release chat) | deploy, hold | n |
| 3 | 9 | 2026-11-05 | agent | "When the owner considers a logical container complete enough for placement, choose a catalogued destination home and start one operation. ... Assembly, preview and processing remain usable before this point; sealing is not a new prerequisite." | placement | n |
| 4 | 19 | 2026-11-05 | agent | "Register the existing intended home s3://salem-data/consignatio/casevault/containers/ as an external Unity volume ... Each logical container gets its reviewed container-relative directory and member paths." | path-layout, volume | y: Unity volume |
| 5 | 23 | 2026-11-05 | owner (per doc: "The owner's final clarification rejected the coordinator's temporary interpretation") | "Keep one volume per case/vault with a common storage/access policy, then container directories beneath it. ... A verified placement adds the chosen volume ID and container-relative home to that same container identity. Separate volumes are reserved for a future independently required storage/access boundary; do not provision them automatically for every container." | ruling, volume | partly Unity |
| 6 | 27-34 | 2026-11-05 | agent | Placement action steps 1-6: select containers + revisions; "Show the exact included member manifest ... Never substitute a folder wildcard for selected membership."; durable idempotent Temporal operation, revalidate each source version; "Verify destination versions, lengths and content against the pinned originals; record the old and new locators and the verification receipt. A successful copy HTTP response is insufficient."; publish after checks; "Remove verified source copies is a separate owner action after review"; "object-store placement is not advertised as a multi-file atomic rename." | placement, acceptance | n |
| 7 | 38 | 2026-11-05 | agent | "casevault.placement.containers: volume ID dd857ee3-0054-43b4-aedc-61df43638913, type EXTERNAL, location s3://salem-data/consignatio/casevault/containers" | registration | y: Unity |
| 8 | 44 | 2026-11-05 | agent | "The existing legacy move/Accept workflow also removes source versions and couples movement to publication. It must not be invoked unchanged for this new operation." (reuse CaseVaultStore.copy_version, digest, exact-version readback, sidecar receipts in container_move.py) | placement, legacy | n |
| 9 | 48 | 2026-11-05 | agent | "Original data only enters a placement run after the owner selects its exact container revision and destination." | gate | n |

### PLACEMENT-TRANSACTION-VERIFICATION-2026-11-05.md (2026-11-05)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-05 | owner (per doc: "Owner requested backend work that can be completed independently of the UI deployment") | "This task verifies and repairs the placement store; it does not deploy the held application." | scope | n |
| 2 | 7-9 | 2026-11-05 | agent | "The error remains a MembershipError with status 409." destination_reserved conflict; "Transaction SQL, ownership rules, and source locations are unchanged." | placement, errors | n |
| 3 | 20-28 | 2026-11-05 | agent | Real-engine checks: exact plan retries keep original revision; stale plan start leaves no outbox/reservation/home-registry change; different containers cannot reserve same home, its parent or child ("sibling homes remain independent"); conflict rolls back earlier insert; publication retries preserve membership/exclusions; conflicting receipts rejected, "later progress writes cannot regress a published operation"; incomplete publication leaves no overlay; later revision may reuse a published location | placement, invariants | n |
| 4 | 30 | 2026-11-05 | agent | "Publication receipts in these database tests are explicitly synthetic metadata. They do not establish B2 copy or content-hash correctness" | acceptance, limits | n |
| 5 | 49 | 2026-11-05 | agent | "A deployed hosted-database transaction, authenticated HTTP dispatch, real Temporal retry/lost-ack flow, complete B2 publication readback and redesigned Sources UI are still distinct release gates." | release-gate | n |

### SOURCE-INSPECTION-CONTRACT-2026-11-05.md (2026-11-05)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 5-9 | 2026-11-05 | owner (verbatim, per doc heading "Latest owner instructions, verbatim") | "Commit all that to all three memory stores." / "The preview can read a head or tail." | ruling, memory, preview | n |
| 2 | 11 | 2026-11-05 | agent | "A bounded head or tail is sufficient for original-file preview. Preview does not require loading the entire XML or completing conversation parsing." | preview | n |
| 3 | 23-31 | 2026-11-05 | agent | Read-only routes: GET /api/studio/api/vault/tree?root&path; /vault/preview?root&path&entry&page; /vault/raw?root&path&entry; and package siblings /packages/{id}/tree, /preview, /raw | routes | n |
| 4 | 35-44 | 2026-11-05 | agent | Identity limits table: "No durable source-ref object returned by vault preview ... identifies a current mounted location, not an immutable provider version"; version null in vault mode; "Do not claim pin enforcement"; no provider ETag; kind from filename suffix ("not an SMS schema detector"); archive-member identity member/entry/path | identity, preview | n |
| 5 | 46 | 2026-11-05 | agent | "exact provider-version reading needs an explicit source-resolution contract. Do not populate missing identity fields with invented values." | identity | n |
| 6 | 50-54 | 2026-11-05 | agent | "TEXT_PAGE = 100000 bytes ... Present this as a raw excerpt, not as a complete XML document or parsed conversation. A Head/Tail interface should identify which end is shown, byte range and total size, and that it is partial." Archive tail is not a cheap seek. | preview | n |
| 7 | 56 | 2026-11-05 | agent | "The raw endpoint currently caps plain files at 512 MiB and entries at 64 MiB." | limits | n |
| 8 | 63-67 | 2026-11-05 | agent | Real XML: root vault-v1; path Evidence/Call data/SMS Backup & Restore Data/sms-20250218025955.xml; 1775320597 bytes; page-1 kind=text, pages=17754 | data-identity | n |
| 9 | 71 | 2026-11-05 | agent | "The previously observed browser navigation defect loses Evidence/ when mixing canonical and legacy roots. Preserve the full root-relative path." | defect | n |
| 10 | 82 | 2026-11-05 | agent | "Check whether the reader provides an equivalent explicit Back to all cards and selected-source context before acceptance." | ui, acceptance | n |
| 11 | 86-91 | 2026-11-05 | agent | Open tasks: head/tail controls; reuse inspection adapter for bounded reads ("keep complete XML parsing a separate reader capability"); provider-pinned source resolution; repair root navigation; Back to all cards; "Resolve Engram redaction and Memsearch retrieval verification separately." | open-tasks | n |

### SOURCES-APPROVED-SLICE-BRIEF-2026-11-05.md (2026-11-05)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-05 | agent | "Approved baseline 1.0.0-rc.1, digest c4fdec8d... Implementation permission does not establish deployment or final owner acceptance." | approval | n |
| 2 | 7 | 2026-11-05 | agent | "A folder is an explicit selection scope, never automatically a container. Stage freezes a reviewable candidate; Accept commits durable membership metadata. Physical saving and movement remain a separate later operation." | sources, stage-accept | n |
| 3 | 9 | 2026-11-05 | agent | "Dremio-derived navigation at left, listing or exact-source preview in the center, organization and membership review at right. ... Compact cards remain read-only navigation owned by the shell lane. One shared module heading and return action; no extra nested workspace heading." | ui-layout | n |
| 4 | 13-19 | 2026-11-05 | agent | Donor mapping: Dremio Apache-2.0 release 26.0.5, revision 799ccbda47e6f2e1bfacf1ccbded174e00d4150a in web/src/donors/dremio/UPSTREAM.json; "Preserve LICENSE, NOTICE, upstream reference copies and existing adaptations."; resource-tree.tsx, tree-node.tsx, catalog-listing.tsx, bread-crumbs.tsx; "Wiki/label writes stay absent until a real backend contract supports them." | donor, dremio | n |
| 5 | 21 | 2026-11-05 | agent | "The donor CAPABILITIES.md contains historical semantics (folder-as-container, old marking routes and name-first restrictions). These are not current domain authority. The owner's explicit membership rule and approved kit supersede those portions." | donor, supersession | n |
| 6 | 25 | 2026-11-05 | agent | Client methods bound to /api/studio/api: enumerate (/membership/enumerations), enumerationPage, allEnumeration, create (/containers), proposal (/membership/proposals/{id}), membership/allMembership, accept/edit/reassign with expected revisions and retained request keys | client-contract | n |
| 7 | 27 | 2026-11-05 | agent | "An unknown acknowledgement retains the same request for retry. A confirmed conflict retains choices and requires explicit review; no silent rebase. Acceptance does not call the old move-first route." | idempotency, ui | n |
| 8 | 31 | 2026-11-05 | agent | "The approved shared container sections are Originals, Extractions, Derived works and Processing history. ... Do not synthesize zero counts or expose disconnected actions. Saved, cataloged and content-indexed states require actual receipts." | ui, derived-workspace | n |
| 9 | 35-37 | 2026-11-05 | agent | Owned paths: assembly-browser.tsx, assembly-pane.tsx, use-studio-assembly.ts, intake-mode.tsx, scoped studio.css; "Do not edit unit-workspace/page.tsx, workspace.css, compact-card registry, shared tokens, reader components, native ChatGPT processing, membership backend or placement backend." | ownership | n |
| 10 | 41-43 | 2026-11-05 | agent | "Preserve selected references and draft across supported module navigation and refresh; bind restored drafts to their target and revision. Keep preview focus separate from checked membership." "Use existing VPS only for build, lint, smoke, Storybook and browser checks. ... No new test infrastructure, no deployment, and no physical source movement" | verification | n |
| 11 | 47 | 2026-11-05 | agent | "Smoke: 252 passed, 3 failed, 8 skipped; two CRLF donor hash mismatches and one prior composition assertion ... Live membership enumeration returned 404" | receipt | n |
| 12 | 56 | 2026-11-05 | agent | "Resolve Engram automatic redaction and Memsearch retrieval metadata-depth error; do not label incomplete readback as verbatim success." | memory, open-item | n |

### SOURCES-FINAL-FREEZE-2026-11-05.md (2026-11-05, Codex Sources lane)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 5-7 | 2026-11-05 | agent | "Final combined application commit: 203eb99231d9c4488dfa3e46dd5f8cbdc1ddfd91 ... Exact source manifest: 1453e9e4...; 649 files, 7,050,134 bytes." (final freeze identity; earlier candidates superseded) | receipt | n |
| 2 | 25 | 2026-11-05 | agent | "This lane's source scope is closed at independent selection preservation, explicit empty/filter messages, narrow Sources layout and per-item pending state. Physical movement, processing and evidence promotion are outside it. The release owner is the sole publisher/deployer; this lane does not push or deploy." | scope, ownership | n |

### SOURCES-FINAL-VPS-RECEIPT-2026-11-05.md (2026-11-05)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-05 | agent | "Source candidate: b2054686295603350c27b694140a69ef1e892ed8. All four build gates pass. ... This is candidate verification, not deployment or owner acceptance." | acceptance-labels | n |
| 2 | 18-23 | 2026-11-05 | agent | Gates: TS/Vite build pass; lint 0 errors 41 warnings; full smoke 282 tests, 274 pass, 0 fail, 8 skip; Storybook pass. "No assertion was relaxed." | verification | n |
| 3 | 31-35 | 2026-11-05 | agent | Browser checks: hide/reopen pass (EventSource CLOSED while hidden, same panel DOM, draft retained); native reconnect pass; pending-selection responsiveness pass; no application writes pass; "External mutation plus populated membership/staged draft: untested." | verification | n |
| 4 | 41 | 2026-11-05 | agent | Exact owner folder scope: vault-v1 / CaseManagement/Legal_Knowledge_Base_Obsidian/Case_Strategy; renders at 685x941 and 1672x941 without horizontal overflow; "does not reproduce or disprove the owner's reported intermittent ten-minute wait." | ui, acceptance | n |
| 5 | 50 | 2026-11-05 | agent | "Sources preserves individual selection/exclusion provenance, overlapping folder scopes, mixed-folder removal, explicit scope enumeration, empty/filter states and pending-item responsiveness. A folder never automatically becomes a container. Stage and durable Accept precede later saving/export and physical placement. Compact cards remain read-only; expanded views contain editing." | contract, sources | n |
| 6 | 56-59 | 2026-11-05 | agent | Open: "Full accepted-membership lifecycle and external-update recovery with populated drafts"; sole release owner publishes/deploys; persist receipt to all three stores; "Resolve Engram automatic redaction; whitespace-only differences are acceptable to the owner."; repair Memsearch metadata-depth errors | open-tasks | n |
| 7 | 61 | 2026-11-05 | agent | "No original source was moved, saved out, processed, or accepted into a container by these browser checks." | scope | n |

### SOURCES-FORM-VISIBILITY-CHECK-2026-11-05.md (2026-11-05)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-05 | agent | "New container name has no visible input boundary while Target container does. Design owner is adjusting scoped input borders." | ui-finding | n |
| 2 | 5 | 2026-11-05 | agent | "A CSS selector restricted to input[type="text"] would miss the bare input; scoped text-like inputs must include absent type and exclude checkbox/radio controls. Setting border-color alone cannot restore a zero-width border." | css-contract | n |
| 3 | 7-13 | 2026-11-05 | agent | Design-owner acceptance checklist: empty/unfocused New container name visibly writable using approved control border/surface/radius/padding; keyboard focus clear; disabled fields readable; consistent treatment for package-group, planned-relative-destination, accepted-member search; "avoid changing native checkbox dimensions/behavior"; Folders/Archives/Files remain independent; Back to all cards discoverable; inspect at 1672x941 and narrower | acceptance, ui | n |

### SOURCES-LIVE-SHELL-RECONCILIATION-2026-11-05.md (2026-11-05)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 5-7 | 2026-11-05 | agent | "src/components/studio/use-sources-live.ts closes EventSource when enabled becomes false. On reactivation ... does not invalidate Studio/catalog queries immediately or on open. ... Required follow-up: refresh authoritative Studio/catalog reads on activation and successful stream connection/reconnection, without altering assembly draft, staged request or selected source; verify real hidden-update-return behavior on the existing VPS." | defect, requirement | n |
| 2 | 17 | 2026-11-05 | agent | Correction: "invalidates Studio/catalog read queries immediately on activation ... and on every native EventSource open ... No assembly, selection, staged command or request-key state is written." | contract | n |
| 3 | 21 | 2026-11-05 | agent | "Automatic approval review rejected transfer of this changed payload because prior human approval specifically named the 636-file snapshot. ... No transfer workaround or desktop test was attempted." | gate | n |

### SOURCES-REFRESH-VPS-RECEIPT-2026-11-05.md (2026-11-05)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 5 | 2026-11-05 | owner-approved (per doc) | "owner approved the original 647-file candidate in this chat and separately approved subsequent Workbench source/test/compiled-asset verification in coordinator chat user message 01a1ad6c-1a66-71b2-aa4b-66b5e23279c5 at 15:35 EST." | authorization | n |
| 2 | 15 | 2026-11-05 | agent | "No application/test assertion was edited to hide a failure." (smoke failure intake-selection.contract.test.mjs:338: tokens.css fixture missing from flattened snapshot; corrected-layout rerun 271 passed, 0 failed, 8 skipped) | verification | n |
| 3 | 19-22 | 2026-11-05 | agent | Focused browser PASS hide/reopen; PASS real reconnect; PASS no application writes; UNTESTED missed external mutation plus populated membership/staged recovery | verification | n |
| 4 | 28 | 2026-11-05 | agent | "no scan or move is authorized by this receipt." | scope | n |

### SOURCES-VPS-BUILD-2026-11-05.md (2026-11-05)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 14 | 2026-11-05 | agent | "SMOKE_BROWSER was explicitly unset: skipped browser journeys are not browser proof." | acceptance | n |
| 2 | 48-54 | 2026-11-05 | agent | Smoke failures: two Dremio donor CRLF pin mismatches (104 pinned records differ only CRLF vs LF; "No files were rewritten") and Source Package composition assertion expecting ContainerStudioPanel in unit-workspace/page.tsx (fails on committed HEAD b052ec0b6) | open-finding | n |
| 3 | 40 | 2026-11-05 | agent | "Commands ran sequentially with NODE_OPTIONS=--max-old-space-size=4096, RAYON_NUM_THREADS=2, CI=1 ... nice +10." "No package installation, new container/service, model execution, source mutation, Git action or deployment occurred." | verification-method | n |
| 4 | 44 | 2026-11-05 | agent | "regl-scatterplot@1.16.0 was absent ...; remote and current lockfiles differ, so this is not a clean npm ci proof." | dependency | n |
| 5 | 87 | 2026-11-05 | agent | "Automatic approval review rejected the source upload because it could not establish destination trust and exact user authorization ... It explicitly prohibited bypassing the rejection through a workaround or indirect execution." | gate | n |
| 6 | 91 | 2026-11-05 | owner (quoted) | "Approve this VPS transfer and verification" (naming the 4.84 MB / 636-file snapshot, ovh-files-ts devbox destination, four gates plus browser verification) | ruling, vps-verification | n |
| 7 | 106 | 2026-11-05 | agent | "Real membership enumeration remains unavailable on the live backend: the earlier actual POST returned 404 ... Head and Tail show the explicit service-mismatch error when the old live endpoint omits requested range metadata" | live-state | n |
| 8 | 110 | 2026-11-05 | agent | "Production UI deployment remains held by the owner's separate design decision, including the rejection of the approximation prototype and instruction to stop referencing the old design system. Isolated verification is not visual acceptance or release approval." | hold, design | n |

### SOURCES-VPS-HELPER-AVAILABILITY-2026-11-05.md (2026-11-05)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 7 | 2026-11-05 | agent | "sources-live-refresh.mjs cannot run unchanged using the inspected server helpers. ... No missing helper was uploaded or reconstructed remotely." | verification | n |
| 2 | 12 | 2026-11-05 | agent | "No approval is inferred for this smaller payload." (helper payload 43,356 bytes; sources-membership.mjs sha 8e398685..., sources-live-refresh.mjs aae3600f...) | gate, authorization | n |

### PHASES.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "These are future implementation phases. None is marked runtime-complete by creating this kit." | status | n |
| 2 | 7-15 | 2026-11-04 | agent | Phase exit criteria. P0 "Worker reads one selected source version and independently reads a committed Unity-registered table batch using the actual VPS/B2 configuration"; B1 "every observed occurrence is classified or explicitly unresolved, with complete coverage reported honestly"; F0 typecheck/display all documented processing/error states "without inventing successful results"; B2 "native-to-normalized loss accounting, branches/parts, exact source pointers, and missing attachments preserved; replay does not duplicate logical records"; B3 "Surreal reads back ... resumes an interrupted projection, and returns an exact resolvable original reference"; F1 "find the export, open a message in its full conversation and branch, inspect attachment gaps, and open its exact original"; B4 whole-container plan copy/verify/publish/readback; F2 UI previews the same guarded plan that executes; B5 "Unity is the selected source authority, old si IDs resolve, and rollback does not lose source or annotation data" | acceptance, phases | y: Unity (P0, B1, B5 premise) |
| 3 | 17 | 2026-11-04 | agent | "P0-B3/F1 is the first useful vertical slice. B4/F2 adds physical organization. B5 widens the catalog cutover." | sequencing | n |

### PHASES.backend.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 5 | 2026-11-04 | agent | "Reuse existing VPS services through Coolify. Run existing focused checks before changing integration code. No new production service or catalog write is implied by reading this kit." | scope | n |
| 2 | 13 | 2026-11-04 | agent | B1 scope: "proposed catalog_unity.py adjacent to catalog.py ... Preserve InventoryRow and DiscoveryReport behavior. Do not mint a new scanner framework." | catalog-adapter | y: Unity |
| 3 | 21 | 2026-11-04 | agent | B2: "Native attachment matching and streaming are execution work in this phase, not future schema notes." | normalization | n |
| 4 | 29 | 2026-11-04 | agent | B3: "Match the deployed Surreal SDK before writing. Embeddings remain optional." | surreal | n |
| 5 | 37 | 2026-11-04 | agent | B4: "Preserve compressed/uncompressed/.propria layout. Normalize and place independently; place only from the selected revision and explicit scope." | placement | n |
| 6 | 45 | 2026-11-04 | agent | B5: "Do not backfill historical rows as freshly processed context. No dual independent source-catalog writers after cutover." | cutover | y: si/Unity |

### PHASES.frontend.md (2026-11-04, Nov 5 header)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-05 | agent | "Current visual and interaction authority is Propria Workspace Design System, approved in APPROVAL.md. ... "Existing UI" below names integration entry points and services, not permission to preserve the retired shell or rejected layouts." | design, supersession | n |
| 2 | 7 | 2026-11-04 | agent | "Proposed catalog-ingest-client.ts belongs beside studio-client.ts, not in a new app. ... Do not mount synthetic fallback data in the real UI." | frontend | n |
| 3 | 15 | 2026-11-04 | agent | "Display source versus normalized versus projected status separately. Retain branch navigation, missing-attachment explanation and exact source opening." | frontend, states | n |
| 4 | 23 | 2026-11-04 | agent | "Bind plan and membership revision into the command; show actionable collisions and stale-plan errors. Do not make the owner choose parsers or manually classify every message." | frontend, placement | n |
| 5 | 29 | 2026-11-04 | agent | "A screenshot or successful typecheck is not the end-to-end result." | acceptance | n |

### PROMPTS.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "Sending this file is not permission to deploy, ingest a corpus, or move original files." | scope | n |
| 2 | 15-19 | 2026-11-04 | agent (restating owner decisions) | "The owner chose Unity as source catalog authority replacing si, durable normalized tables queried/transformed with DuckDB, and Surreal as their downstream message/graph consumer. ... AI chats remain searchable context, never evidence." | decisions | y: Unity/si |
| 3 | 21-26 | 2026-11-04 | agent | "The previous work over-focused on schema and did not complete execution. ... Show the first real message journey before expanding providers or designing the full knowledge/memory architecture." | process | n |
| 4 | 36-38 | 2026-11-04 | agent | "A table definition, test suite, endpoint health check or finished deployment is not a completed export journey. ... Deploy only from main through Coolify on the VPS when authorized. Never delete originals or erase other sessions' work." | acceptance, deploy | n |
| 5 | 41 | 2026-11-04 | agent | "all new entry points must carry the repository-required docstrings/comments." | code-standard | n |

### PROMPTS.backend.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3-20 | 2026-11-04 | agent | P0 prompt: "Do not silently add a new service."; baseline commands pytest ContainerStudio tests/test_ai_chat_detector.py tests/test_detector_audit_fixes.py and `go test ./placement` from modules/engine; "Do not invent an RPC URL." | prompt, commands | y: Unity probe |
| 2 | 22-35 | 2026-11-04 | agent | B1: own catalog_unity.py (new) + test_catalog_unity.py; "adding an unused adapter does not complete this." | prompt | y: Unity |
| 3 | 37-52 | 2026-11-04 | agent | B2: parser changes in server/tools/parsers/ai_chat and _chatminer_adapter.py, new server/intake/catalog_ingest/{normalization,publication}.py, Go modules/engine/catalogingest | prompt | partly Unity |
| 4 | 54-67 | 2026-11-04 | agent | B3: projection.py, server/studio/catalog_ingest.py; "Do not merge the old LangChain runtime or require embeddings." | prompt | n |
| 5 | 69-83 | 2026-11-04 | agent | B4: "Use the actual approved casevault/containers layout. ... No permanent deletion or automatic old-source cleanup is authorized by this kit." | prompt, placement | n |
| 6 | 85-98 | 2026-11-04 | agent | B5: "First inventory all si readers/writers ... Do not claim an unreviewed broad consumer search is an executable cutover plan." | prompt, cutover | y: si/Unity |

### PROMPTS.frontend.md (2026-11-04, Nov 5 header)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-05 | agent | "Preserve the existing same-origin API, source identity and router contracts while implementing the approved visual and interaction design. The old instruction to preserve the current Workbench shell is superseded; the current legacy interface and rejected prototype are not design references." | design, supersession | n |
| 2 | 10-20 | 2026-11-04 | agent | F0: "No fake successful response, local-storage source authority, new standalone app, or parser-selection form." | frontend | n |
| 3 | 24-35 | 2026-11-04 | agent | F1: "Missing media must not hide available text. Preserve searchable context labels, never evidence labels." | frontend, ai-chats | n |
| 4 | 39-47 | 2026-11-04 | agent | F2: "Show stale-source errors and collisions without hiding them or retrying against different source bytes. ... No automatic source deletion." | frontend, placement | n |

### SOURCE-MAP.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "Inspected against canonical main f21befb99c9eeccd8134066c1c609d6ab7ccb32b ... Recheck paths and drift before implementation. Runtime health was not inferred from these files." | source-map | n |
| 2 | 5-24 | 2026-11-04 | agent | Reuse/change table of existing seams (propria_containerkit models.py, detectors/ai_chat.py, grouping.py, catalog.py, reassembly.py, engine.py, api.py, server/studio/mount.py, studio-client.ts, intake-mode.tsx, catalog-mode.tsx, chatgpt_official.py parser wrappers, engine/placement/workflow.go OrdinarySourcePlacementWorkflow, ADR-0101 amendment). Key: "name-only matches remain candidates"; "/api/reassemble and /api/reassemble/ai-chat directly instantiate si readers; bounded call-site change required"; "Avoid a new relay/service." | code-map | partly Unity/si |
| 3 | 26 | 2026-11-04 | agent | "modules/Consignatio/chat-rag-surreal ... is historical integration material, not a deployment prerequisite or proof of ingest. Do not silently merge that runtime while publishing this kit." | chat-rag-surreal | n |

### SPLIT.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "No new standalone application is proposed." | scope | n |
| 2 | 11 | 2026-11-04 | agent | "No new database selection screen or owner-facing parser-selection form. Preserve the Unity web UI as a catalog administration interface if installed; it does not replace the Workbench export flow." | frontend | y: Unity UI |
| 3 | 13 | 2026-11-04 | agent | "The synthetic JSON is an explicit contract example, not a fake backend or production fallback. Follow the repository's no-mock live acceptance rule." | no-mocks | n |
| 4 | 17-20 | 2026-11-04 | agent | Synchronization points P0 / B1-F0 / B3-F1 / B4-F2 | sequencing | n |

### STACK.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 7 | 2026-11-04 | owner (per doc: "Owner-selected replacement for si source catalog authority") | "Source catalog: Unity Catalog OSS ... cutover remains future work." | stack | y: Unity, si |
| 2 | 8 | 2026-11-04 | agent | "Original storage: Existing B2 objects exposed through external volumes. Preserve versions and exact locators; use separate non-overlapping table storage." | stack, b2 | partly Unity |
| 3 | 9 | 2026-11-04 | agent | "DuckDB 2.0 candidate ... Root instructions specify 2.0, but ContainerStudio analytics dependencies still specify duckdb>=1.2,<2." | stack, duckdb | n |
| 4 | 10 | 2026-11-04 | agent | "Versioned Delta tables registered in Unity. Prefer catalog-managed tables after real provider verification; externally registered Delta ... is the fallback, not an untested claim." | stack | y: Unity/Delta |
| 5 | 12 | 2026-11-04 | agent | "Parsing: Existing Probata server/tools/parsers/ai_chat. Audit fidelity and streaming; do not replace native parsing with an LLM." | stack, parsing | n |
| 6 | 14 | 2026-11-04 | agent | "Existing Go engine + Temporal. Checked go.mod declares Go 1.26.6 and Temporal SDK 1.48.0. These are source pins, not verified deployed versions." | stack | n |
| 7 | 16 | 2026-11-04 | agent | "UI: Existing React/TypeScript Workbench ... and the nine-card unit workspace. No standalone replacement UI." | stack | n (nine-card superseded by 12-card kit) |
| 8 | 17 | 2026-11-04 | agent | "Deployment: Existing Coolify VPS resources. Deploy from main only when runtime work is authorized. No desktop service installation." | stack, deploy | n |
| 9 | 25 | 2026-11-04 | agent | "No new memory framework is required for the first ingest. INITE Brain, Cognee, Semantica, and agent-state memory are later consumers or analyses, not prerequisites." | exclusions | n |
| 10 | 26 | 2026-11-04 | agent | "retained chat-rag-surreal scaffold ... declares langchain-surrealdb with surrealdb~=1.0.8, while Container Studio pins the embedded SDK at 3.0.0b10. Do not combine those environments blindly." | dependency | n |
| 11 | 27 | 2026-11-04 | agent | "Embedding provider/dimensions remain deferred. Exact message retrieval, source links, and full-text behavior must work without embeddings." | embeddings | n |
| 12 | 28 | 2026-11-04 | agent | "DuckDB is the query/transform engine. A worker-local .duckdb file is not the durable shared catalog authority." | stack, duckdb | n |
| 13 | 29 | 2026-11-04 | agent | "No Spark deployment is assumed for the first slice." | stack | n |

### TASKS.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "No deployment, corpus ingestion, catalog cutover, or physical relocation in this task." (task list for the scaffold deliverable; items checked complete) | scope, status | n |

### TOOL-CATALOG.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "This is a handoff dependency inventory, not a generated runtime API registry. Actual tool/Activity catalogs continue to be generated from docstrings under repository rules." | tool-catalog, docstrings | n |
| 2 | 20 | 2026-11-04 | agent | "Do not put secrets in this kit, workflow inputs, fixtures, command history, receipts, or Git. The deployment contract requires VPS/Coolify; the local machine is for development and bounded checks. Respect existing E: cache/temp routing." | secrets, deploy | n |
| 3 | 7-18 | 2026-11-04 | agent | Dependency inventory: B2 source reads; Unity Catalog OSS metadata; DuckDB + Unity/Delta extensions; Delta writer ("single writer and publication receipts"); Go/Temporal; PostgreSQL process journal ("no second canonical message store"); Surreal; Workbench/Platform API; Coolify; LiteLLM deferred; Docstore related-update query; Prompt Perfect not exposed | inventory | partly Unity/Delta |

### VERIFICATION.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 5 | 2026-11-04 | agent | "The validation scope is local build-kit integrity and actual detector reuse on synthetic files. It is not production ingest, real storage compatibility, parser completeness, or runtime acceptance." | acceptance-limits | n |
| 2 | 11-16 | 2026-11-04 | agent | Checks: validate_kit.py (24 md, 8 py, 3 json, 1 toml, 37 links); preview_existing_detector.py read 3 synthetic files, emitted 2 conversation packages with json:/[0] and json:/[1]; unresolved output ai_work_product_not_transcript; TS --noEmit --strict; gofmt | receipt | n |
| 3 | 22-24 | 2026-11-04 | agent | "The 41-file kit was copied into ... docs/planning/unity-duckdb-surreal-buildkit-20261104 ... Every copied file matched its authoring SHA-256. ... No remote push, Coolify deployment, or hosted Docstore indexing is claimed." | receipt | n |
| 4 | 30 | 2026-11-04 | agent | "Do not convert these unchecked runtime phases into completed work because the scaffold exists." | acceptance | n |

### WALKTHROUGH.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "All names, content, IDs and counts in this example are synthetic. ... The full scattered archive/duplicate/placement scenario below is the future acceptance specification, not a claim it has already run." | acceptance-scenario | n |
| 2 | 21 | 2026-11-04 | agent | "Discovery in place ... persist every occurrence with original locator, storage version/observation and checksum status. Register appropriate existing source roots as external volumes; put detailed file records in Unity-registered inventory tables. Do not rename or move anything during discovery. No checksum prerequisite blocks initial context." | acceptance, discovery | partly Unity |
| 3 | 27 | 2026-11-04 | agent | "Preserve the whole JSON and ZIP. The current detector emits record pointers rather than splitting JSON files." | detector | n |
| 4 | 33 | 2026-11-04 | agent | "Hash verification proves identical JSON/note bytes; native-reference matching establishes which message uses the note. Names alone remain candidates. Missing.txt is recorded as missing with searched scope, not invented or dropped." | attachments | n |
| 5 | 39-41 | 2026-11-04 | agent | "preserve all five message nodes including the alternate branch ... A four-message output that silently dropped the alternate branch fails acceptance." | acceptance | n |
| 6 | 45-47 | 2026-11-04 | agent | "Semantic domains may overlap without splitting the original container. ... AI-generated statements remain attributed context rather than established facts/evidence." | surreal, ai-chats | n |
| 7 | 51-63 | 2026-11-04 | agent | Container home layout: casevault/containers/ai-chats/chatgpt/<container-folder>/ {compressed/chatgpt-export.zip; uncompressed/conversations.json, chat.html, note.txt; .propria/container.yaml, manifest.json, inventory.parquet, verification.json, transfer-receipt.json, packages/<package-id>/} | path-layout | n |
| 8 | 65 | 2026-11-04 | agent | "Each duplicate occurrence gets an explicit destination/retention disposition. ... The table-storage root is outside this source volume. A graph association is not a physical destination." | placement | n |
| 9 | 69-71 | 2026-11-04 | agent | "Existing paths remain recorded. Stable IDs and source navigation survive. Source retirement/quarantine is explicitly separate; no deletion behavior is supplied here. ... Placement is not evidence promotion and does not manufacture completeness." | placement | n |
| 10 | 75 | 2026-11-04 | agent | "Interrupt after normalized-table commit, during Surreal projection, and after destination copy. ... Change a source version after planning and require a stale-plan result. Seed a different-byte destination collision and require preservation of both existing source and destination." | failure-exercises | n |

### scaffold/MAP.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "All production-facing functions here are inert stubs. ... do not install this kit as another runtime." | scaffold | n |
| 2 | 5-15 | 2026-11-04 | agent | Destination map: contracts.py -> server/intake/catalog_ingest/contracts.py; catalog.py -> ContainerStudio/.../catalog_unity.py; normalization.py -> server/intake/catalog_ingest/{normalization,publication}.py; projection.py; placement.py -> placement_plan.py; temporal/workflow.go -> modules/Probata/probata/modules/engine/catalogingest/workflow.go; frontend contracts.ts/client.ts -> src/lib/catalog-ingest-client.ts | destinations | partly Unity |
| 3 | 17 | 2026-11-04 | agent | "Deployment compose files are deliberately absent: actual existing Coolify resource and worker composition must be verified in P0 rather than invented here." | scaffold | n |

### scaffold/backend/AGENTS.md and scaffold/frontend/AGENTS.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | backend 9 | 2026-11-04 | agent | "No evidence processing, new global context gate, silent dependency downgrade, permanent deletion, or host lifecycle action." | rules | n |
| 2 | backend 10 | 2026-11-04 | agent | "New APIs/Activities/workflows need docstrings/comments describing inputs, outputs, side effects, and selection purpose." | docstrings | n |
| 3 | backend 11 | 2026-11-04 | agent | "E: is the development/cache/temp location. No silent C: dependency cache fallback." | environment | n |
| 4 | frontend 6-10 | 2026-11-04 | agent | "Show run, projection, and placement state separately; never fabricate a success state. ... no file move is a side effect of browsing. ... Do not add a new database/graph service, token layer, standalone app, or parser-selection form." | rules | n |

### contracts/run-status.schema.json (2026-11-04) - contract, "Proposed RunStatus v0.1"

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 7 | 2026-11-04 | agent | Required: contract_version, run_id, state, stage, source_scope, membership_revision, batch_id, projection_state, placement_state, counts, findings_count, updated_at, error; additionalProperties false | contract | n |
| 2 | 10-17 | 2026-11-04 | agent | Enums: contract_version const "0.1"; state queued/running/completed/failed; stage discovery/normalization/projection/readback; projection_state pending/running/completed/failed; placement_state unplanned/planned/running/verified/failed; source_scope {root_id, subpath} | contract, enums | n |
| 3 | 18-28 | 2026-11-04 | agent | counts object: source_occurrences, conversation_packages, logical_messages, message_occurrences (integers >= 0) | contract | n |
| 4 | 30-41 | 2026-11-04 | agent | error object or null: code, message, retryable, stage, run_id, source_occurrence_id, expected_revision, observed_revision | contract | n |

### scaffold/temporal/workflow.go and scaffold/backend/src/propria_catalog_ingest/contracts.py (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | workflow.go 10-31 | 2026-11-04 | agent | Inert Temporal stub: RunRef{RunID, MembershipRevision}, Completion{BatchID, ProjectionReceiptRef}; "Inputs: durable run/membership refs. Outputs: verified completion refs. Effects: none in this scaffold"; returns error "scaffold only: catalog ingest Activities are not registered" | scaffold | n |
| 2 | contracts.py 6-39 | 2026-11-04 | agent | Reference dataclasses: SourceScope(root_id, subpath, provider="auto"), BatchRef(batch_id, container_id, membership_revision, manifest_ref), ProjectionReceiptRef(batch_id, receipt_ref), PlacementPlanRef(plan_id, plan_revision, container_id, membership_revision); "never a credential or arbitrary server path" | scaffold, contract | n |

## Files with no normative content

(none; every .md file contained at least one normative or acceptance item)

## Artifacts, no requirements

- examples/run-status.json (synthetic RunStatus example, run_id "synthetic-example-not-a-live-run")
- examples/native-export/conversations.json
- examples/native-export/note.txt
- examples/native-export/unrelated-invoice.txt
- scaffold/backend/preview_existing_detector.py
- scaffold/backend/pyproject.toml
- scaffold/backend/src/propria_catalog_ingest/__init__.py
- scaffold/backend/src/propria_catalog_ingest/catalog.py
- scaffold/backend/src/propria_catalog_ingest/normalization.py
- scaffold/backend/src/propria_catalog_ingest/placement.py
- scaffold/backend/src/propria_catalog_ingest/projection.py
- scaffold/frontend/client.ts
- scaffold/frontend/contracts.ts
- scripts/validate_kit.py

## Not read / partially read

- The 14 artifact files listed above were classified from SOURCE-MAP.md, scaffold/MAP.md, VERIFICATION.md and the sizes/paths only; not opened individually (scaffold stubs are described as inert; examples are described as synthetic). contracts.py, workflow.go, contracts/run-status.schema.json and examples/run-status.json were opened and are extracted above.
- All 41 .md files were read in full (MEMBERSHIP-API-CONTRACT, COORDINATION-ACCEPTANCE and SOURCES-WORKFLOW-PLAN in parts).
- Rows quoting long tables abbreviate with "..." where lines were elided; line numbers point to where the quote starts.
