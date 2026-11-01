# Brain, Processing MCP and retired agent-code checkpoint

CRITICAL FINAL AVAILABILITY: ovh-app/100.72.169.40 became unresponsive to
Workbench HTTPS and targeted SSH commands during final verification. Brain native
reads stalled, with worker poll loops active and a cron deadline missed by18.9s.
Root requested STOP of existing Brain/tool-runtime app e1mshujml6bv8ldtoe8n7je0
through Coolify; request pending, NOT confirmed stopped. No host reboot/restart or
manual container lifecycle initiated. Do not launch further deployments until
availability returns. Brain API-only launcher fix is being prepared/pushed;
background queued jobs must be deferred, not claimed processed. UI restoration
b965602 deployment wz30vd18c18vp45nvkowqprp is queued/in-progress; actual browser
acceptance blocked by host reachability. Do not claim approved UI restored yet.

Prepared API-only fix pushed: 4fb333e487526ae86c06d8dba994f9b94698e59e,
codex/brain-runtime-20261030. One launcher file forces PROCESS_ROLE=api,
WORKER_LOOP_ENABLED=0, JOB_WORKER_POOL_SIZE=0, JOBS_QUEUE_MODE=enqueue.
NOT DEPLOYED. Use only after recovering host availability and coordinating the
existing stopped/running application state. Native reads still require acceptance.

LATEST VIEWER CORRECTION: The additional application the owner remembers is for
CHUNK VIEWING ONLY, not chunk creation. Recover its name later. References below
to unresolved vector/chunk management must not be interpreted as a chunking-engine
choice or permission to replace Chonkie.

## Latest owner correction - overrides earlier runner/atomic integration notes

DEFERRED DATASET UX REQUIREMENT: Owner cannot start with a blank dataset name
because he does not know what the corpus contains. Browse an existing B2 bucket,
directory or catalog-backed location, see its contents, select files/a complete
unit, then create a dataset FROM THAT SELECTION. Name/metadata follow selection.
Owner explicitly requested a note for later, not implementation in this low-usage
checkpoint. Preserve source versions and canonical unit membership; no upload-first
or manual name-first dataset workflow as the primary entry point.

RECOVERED DONOR DECISION: Owner's 'dremo' refers to Dremio. Engram
conv_1NThjqJ8u8oYTRn1Dok2F sequences27-28 records owner retaining its Spaces,
folders and virtual datasets for navigable atomic-unit collections/classification.
Borrow those source browsing/composition capabilities into Propria; RAGFlow's
name-first dataset form must not replace this choice. This is a documented design
decision, NOT verified live integration. Old PostgreSQL-canonical wording in that
historical note is superseded by the current hosted SurrealDB direction.

Owner further clarified: Dremio composition yields the datasets; integrated
RAGFlow manages/views those datasets INCLUDING chunks. A different previously
discussed vector/chunk-management application still needs its identity recovered.
Chonkie is the known chunking ENGINE, not proof of that separate management app.
Do not guess or substitute a new donor. This lookup is deferred until usage renews.

Brain acceptance limitation: health/readiness pass, but native lexical POST search
timed out for both unauthenticated and authenticated calls. Do not claim chat/native
retrieval usable yet. Exact tool-runtime host is ovh-app/ovh1-ts (not ovh-files).
Docstore handoff publication attempted but timed out; local/Git handoff is retained.

FINAL LOW-USAGE RECEIPT: Brain retry uksske9r6bezms8lpzxx6rc0 FINISHED.
At 18:58:51 UTC, /brain/health returned HTTP200 Brain2.5.1 and SurrealDB OK;
/brain/ready returned HTTP200 ready=true with scoped pool, embedder and evidence
store OK. Native authenticated lexical read still being verified at this receipt.
Workbench peer is deploying built card restoration b965602 immediately; new native
Processing UI controls are excluded from that release rather than blocking it.
Owner has 4% usage left: freeze new design, restore approved cards, finish current
wiring and record actual remaining work for renewal.

Do not scan local or remote files/inventories without an explicit owner request.
Sources are in B2; use existing catalog identities and exact references. Broad
local commands made the owner's machine unusable and are prohibited.

The old runner is a different retired workflow. Do not reskin it, embed it, or
present its atomic-tool catalog as the rebuilt platform. Retire its user-facing
route. Brain and current Intake operations belong INSIDE the main Propria cards,
using donor components and the new design. Processing MCP is a chat transport for
those capabilities. Replace its initially deployed old atomic alias with dedicated
native Brain/current workflow contracts. Moving/processing unit operations must
use current Intake/Go/Temporal; no legacy source approval or mandatory hash gate.

Workbench peer is restoring the nine-card default in b965602957916e2cbd4b4a04481d82e6fa8f8362,
based on served872ed1. Main UI worker owns new processing-tools.tsx and a fixed
authenticated native Brain BFF; peer owns card/page mounting and Workbench release.

Brain image built successfully, but deployment lw05stjeieljg80p27q2nvc9 failed
during replacement: Docker reported removal of the old container already in
progress. Retry uksske9r6bezms8lpzxx6rc0 is queued with cached image. Do not claim
Brain live until that retry and actual native calls pass. No manual container
lifecycle was used.

Owner-directed checkpoint, 2026-10-30. This file distinguishes prepared source,
deployment, and actual runtime acceptance. Update the live receipt below before
claiming either backend or the Processing connection works.

## Current owner decisions

- Both INITE Brain and the official Surreal Agent Memory service are production
  targets. No separate A/B environment or benchmark stack is requested.
- Defer SurrealKV conversion now. Keep the existing hosted SurrealDB online.
- Until a platform agent framework is selected, chats must call Brain on demand.
- Add one focused Processing MCP endpoint for Brain and actual platform processing
  operations through the existing gateway. No new infrastructure container.
- Agno/AgentOS is retired. AG2, Mastra and LangGraph are candidates, none selected.
- Go/Temporal retains durable workflow orchestration. Intake owns one authoritative
  unit-discovery and dataset-management workflow; RAGFlow contributes its interface.
- Preserve originals, current settings, shared operational memory and unrelated
  dirty work. Derived content stays in hosted SurrealDB/SurrealFS. No embedded DB.
- Low usage: commit completed work, provide exact pickup paths and TODOs, prioritize
  a usable live connection over additional test suites or architecture reports.
- Owner additionally asked whether Brain can process/store the knowledge base and
  form the basis of the filing system. Proposed direction: reuse its full document,
  extraction, semantic organization, provenance and retrieval backend against the
  SAME Intake unit/source identities; originals remain canonical B2 packages.
  This is a broader product direction, not completed filing-system integration.

## Source and preserved work

- Existing Brain worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/wb-sbv-messaging-20261026`.
- Full upstream Brain source: `modules/Probata/probata/modules/forks/inite-brain`,
  upstream `5ee96b159f31d3830187c4e784bc5acbe763ba17`; license retained.
- Prepared backend/runtime commit `825663c6796e008bf3798acb93efa980e36bddcf`, based on
  the actual previously deployed tool-runtime commit `2b24e15143c4cbee121fb30ca48a165f3bb92fb4`.
- Brain atomic bridge release `3274a780d7529c0255fdfa4ad38cebb22885f8b3`, pushed to
  `codex/brain-runtime-20261030`. Adds `brain.status`, `brain.search`, `brain.remember`.
- Build-context correction `323387f67d4b553312dc881bc93d4b697249c174` includes only
  Brain's required source/build inputs through the preexisting donor-fork exclusion.
- Retired Agno checkpoint `9915218154e4dce6ff114a8ae1be4b9f6a99dcb7`, pushed to
  `codex/retire-agno-20261030`: 13 retired agent modules, two obsolete tests removed
  from active source; three surgical repairs. Quarantine preserves every original:
  `E:/AI_Workspace/Projects/Propria/to_be_deleted/retired-agno-20261030`.
- Deferred SurrealKV helper `ee47291b8c1ea56b05894bf27e6526cd017720f8`, pushed to
  `codex/surreal-kv-prepared-20261030`. This is prepared tooling, not a migration.
- Alternate Git indexes were used. Shared working indexes, branches and unrelated
  edits were preserved. Do not merge whole old worktree histories for deployment.

## Brain implementation and verification

Native Node 24 backend runs inside the existing tool-runtime image, on loopback
8091, behind `/brain/v1/...` and `/brain/mcp`. The database remains remote at
`ws://100.91.190.107:8473/rpc` in namespace `analysis`, system DB `brain_system`,
tenant prefix `brain_tenant_`. No local/embedded database is introduced.

Temporal source builds successfully: eight focused suites, 59 tests passed.
Thirty exact files match Windows source and Kasm build-cache hashes. See
`propria/TEMPORAL-FILES.json` and `propria/TEMPORAL.md` inside the fork.
New migration 0173 journals eleven content families. Valid time `asOf`, knowledge
time `knownAt`, and database snapshot `atInstant` stay independent. Current access
controls intersect historical visibility. History before installation is unavailable.
`BRAIN_VERSIONED_READS_SINCE` remains unset while SurrealKV is deferred; do not claim
working database VERSION reads. `EMBEDDING_SPACE_TRACKING=1` is explicit.

Seven adapted JSON domain packs are included but require native installation and
readback: chat_memory 0.1.1, file_memory 0.4.1, legal 0.4.1, mail_memory 0.1.1,
relationship 0.2.1, web_memory 0.3.1, ai_chat 0.1.0. POST the complete manifests to
`/brain/v1/admin/packs` with `acceptSources=true, acceptModalities=true`; do not select
the unchanged upstream TS versions by ID. Verify installed versions/checksums.

Chat models: explicitly free OpenRouter Nemotron 3 Ultra, Super alternative.
Embeddings: existing NVIDIA Nemotron 3 embed 1b, 2048 dimensions. No paid fallback.
Derived payload adapter uses the existing authenticated SurrealFS DAV endpoint.

## Live configuration and deployment receipt

- Existing Coolify app: `e1mshujml6bv8ldtoe8n7je0`, probata-tool-runtime, ovh-app.
- Branch/pin: `codex/brain-runtime-20261030` / `323387f67d4b553312dc881bc93d4b697249c174`.
- First deployment `aueeclvhwz46qunlovwvhpfo` failed before replacement because
  `.dockerignore` excluded donor forks. Prior running service remained present.
- Corrected deployment `lw05stjeieljg80p27q2nvc9` passed source inclusion and was
  building production dependencies at this checkpoint; terminal receipt pending.
- Existing hosted namespace `analysis` created; namespace-scoped `brain_deployer`
  and `brain_caller` provisioned. Namespace login passed. Other namespaces untouched.
- Protected host credential bundle: `/data/probata/secrets/brain-runtime/credentials.json`.
  Contains owner/operator keys and namespace credentials; never print or commit it.
- Coolify received 23 runtime environment settings. Owner and operator API keys
  are separate; operator has read/write, no admin authority. Secrets reused/generated
  through protected runtime configuration, never embedded in committed source.
- Brain process boot, migration 0173 application, native ingestion, search, seven-pack
  installation and chat tool calls are still pending at initial handoff creation.
- Processing endpoint work is scoped to existing tool-runner app
  `bd12dh0rta210otkr98xlxuv`, actual live base `76a959f0322f667a9f55a4583e970fbf8dde0af7`.
  Its deployment/verification receipt must be appended when available.

## On-demand native tool contracts

The existing atomic MCP exposes registry IDs after tool-runtime deployment:

- `brain.status`, input `{}`: native process health, not full acceptance.
- `brain.search`, input `{query, searchMode: "lexical", limit, requireProvenance}`:
  complete native result. Optional clocks and scope remain native.
- `brain.remember`, input `{text, contextRef: {vertical, recorder,
  conversationId?, messageId?, eventId?}, emittedAt, userId?, timezone?}`:
  native `POST /v1/ingest/mention`. Requires actual attribution/time, no invented
  source IDs. Returns processing state unchanged; acceptance is not completed extraction.

Transport is fixed to local Brain; callers cannot supply URLs, credentials or tenant
overrides. No agent framework is required. The Processing endpoint must expose only
registered operations: do not claim canonical placement or all Go workflow controls
are present unless actually discovered and called.

## Official Surreal Agent Memory blocker

The official service remains unbuilt/unavailable. Actual current and legacy release
archives were downloaded, checksum-verified and inspected; they contain only the
`agent-memory` and `spectron` clients. No `spectrond` server binary/source/build target
was obtained from official docs, public repositories, release archives, Docker namespace
or existing hosts. The old management API URL now redirects to Cloud quickstart.
The database `latest-dev` image adds a shell/package manager; it is not that service.
Do not substitute generic MCP, the populated custom operational memory, or a custom
schema and label it the official product. Needed: actual server distribution/source
and supported configuration. Existing operational shared memory remains preserved.

## Deferred SurrealKV work

Production stays v3.3.4 RocksDB, app `qkcbapa8ozh4ynda2u69055z`, branch
`codex/surreal-upgrade-20261028`, pin `a9a0b491b5c6b3acd2f9f48e7c0576b32d1521ac`.
No storage conversion, stop, data replacement or writer pause occurred.
The prepared helper uses pinned 3.3.5 native crates; compiled in existing Kasm.
One small raw-key conversion/reopen check passed; real server/auth acceptance unverified.
Source/receipts: `scripts/surreal_kv_migrate/`. Host binary:
`/data/probata/volumes/devbox/home/propria-surreal-kv-migrate-20261030/target/debug/propria-surreal-kv-migrate`.
SHA256 `ed2d191e41789209a397aeb88195e561234b21306af1d3c952ef84fe8980e8a0`.
Requires a verified cold working clone distinct from original and untouched backup;
native Rocks constructor can alter clone metadata. Preserve all namespaces/auth/indexes.
Coordinate writers with Intake and RAGFlow chats before any future cutover.

## Prioritized pickup

1. Finish/read back active Brain and Processing deployments; fix real boot failures.
   Verify tools through the actual chat connection and Processing endpoint.
2. Install/read back seven domain packs; capture one genuinely attributed operational
   note, follow its real processing receipt, retrieve its source-backed result.
3. Verify selected source content through native temporal search/fact/provenance paths.
   Do not claim database snapshot queries until the deferred engine work is accepted.
4. Expose canonical Intake unit placement and Go/Temporal process/status operations on
   Processing MCP using their real existing contracts; no parallel dataset authority.
5. Acquire/build the actual official Agent Memory server, then expose it separately
   through the same processing surface. Preserve existing shared operational memory.
6. Select AG2, Mastra or LangGraph with the owner; construct platform operators using
   these tools and both memory interfaces. Do not revive retired Agno constructors.
7. Revisit SurrealKV only after owner resumes it; coordinate cold backup/write pause,
   all-key/auth parity, version behavior and client acceptance with both Intake chats.
8. Diagnostic `surreal export --help` unexpectedly included an environment credential
   in tool output. Do not repeat it; coordinate credential rotation across consumers.

Peers: Intake `01a18cbe-ee89-7d10-a0ce-8c3103b7c6c4`; RAGFlow
`01a18cbf-0c73-7ad3-846f-5dcb4344ea1d`. RAGFlow is the current agreed shared
Workbench/SuperIndex/worker/starter release integrator. This chat owns Brain/tool-runtime
and proposed database migration; the migration is explicitly deferred.
