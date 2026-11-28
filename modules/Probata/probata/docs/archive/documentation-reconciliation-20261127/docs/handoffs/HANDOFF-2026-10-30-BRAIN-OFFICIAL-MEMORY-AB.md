# Brain and official Surreal Agent Memory comparison — 30 October 2026

Tags: propria, brain, official-agent-memory, temporal, comparison. Source chat: 01a188eb-a760-77c1-bb55-f4e76e2994a4.

## Owner direction

Brain is the full Propria data-processing/analysis backend used by platform agents, integrated into the existing application. Preserve the six selected donor packs (chat, file, legal, mail, relationship, web), adapted using retained vocabulary and parsers, plus the custom AI-chat pack. Brain is not limited to three retained Python helpers.

Shared operational agent memory has a distinct purpose: decisions, corrections, preferences, constraints and handoffs. It is populated; do not merge, replace or purge it merely because capabilities overlap.

The owner additionally requested the OFFICIAL SurrealDB Agent Memory product for agent A/B comparisons and temporal awareness in Brain comparable to its model. The owner explicitly rejected substituting a new version of our own custom Surreal memory service for that official comparison arm.

No new containers or worktrees. Use local Codex terminal/SSH, not Remote Desktop Commander. Preserve originals, dirty work, existing catalog, B2 originals and hosted Surreal/SurrealFS derived payload boundaries.

## Actual retained code and checks

Existing worktree: E:/AI_Workspace/Projects/Propria/_worktrees/wb-sbv-messaging-20261026.
Brain fork: modules/Probata/probata/modules/forks/inite-brain.
Pinned full upstream: 5ee96b159f31d3830187c4e784bc5acbe763ba17.
Original archive and modified-file backups remain in E:/backup/Propria-rebuild-current.

Prepared native full backend includes the seven pack manifests; hosted Surreal runtime configuration; NVIDIA embeddings; existing SurrealFS DAV blob adapter with digest readback; native REST/MCP proxy inside the existing tool-runtime image. It has NOT been booted against the hosted database or deployed. Pack JSON installation still needs the native install path; adapted JSON does not replace builtin TypeScript constants automatically.

Native build passed. Initial focused provider/pack/runtime/storage run: 13 suites, 119 tests passed. Wrapper: 5 tests passed; native proxy: 6 tests passed. These are source/mock checks, not live acceptance.

New comparison runner: modules/Probata/probata/scripts/memory_ab/runner.py, synthetic.json and README.md; focused tests in tests/test_memory_ab.py. It supports clearly named Brain, official Surreal Agent Memory and optional existing-custom-memory transports. Calls run sequentially; prepare/read phases are explicit; writes require an explicit synthetic fixture and isolated target. Official preparation batches the whole conversation. Native responses, request identity, source associations, timing and unsupported capabilities are retained. Scoring only inspects ordered result content; trace/query echoes cannot pass. Dedicated provenance walks remain unsupported. Historical knowledge questions without a known-time receipt are diagnostic/unscored. Final offline suite: 10 tests passed. No real A/B run occurred.

## Temporal implementation and limits

Do not equate the two APIs' asOf fields:
- Brain search/profile asOf means valid/world time.
- Official Agent Memory query asOf means known/belief time.
- Database system snapshot time is a separate axis.

Added native Brain entity profile/timeline knownAt (REST and MCP), preserving the existing recordedAt alias and independent valid-time asOf. Conflicting aliases and timezone-less new timestamps fail explicitly. knownAt means the fact's recordedAt/application knowledge; it is not actor discovery time or a historical observed-time write override.

Full known-time search across graph expansion, passages and backfill is still incomplete. Search and query MCP now reject knownAt with 501 before querying rather than silently returning a partial historical view. atInstant snapshots are explicitly unsupported. New knownAt plus later valid asOf is refused where pre-retraction intervals were not retained; legacy recordedAt behavior remains. Upstream retraction/revival can lose prior intervals, and entity metadata is not an MVCC snapshot.

Exact final temporal source: 9 source/test files hash-matched Windows mount to Kasm cache; build exit 0; 4 focused suites/37 tests passed. Logs in existing Kasm /home/kasm-user/.cache/propria-brain-build/{build-temporal-read.log,tests-temporal-read.log}. No DB mutation or migration.

Live read-only infrastructure check: existing surreal-case container uses surrealdb/surrealdb:v3.3.4 and rocksdb:/data/case.db, with no versioning flags in its command. Official VERSION documentation requires a version-capable datastore with versioning enabled. Do not claim exact system-time snapshots on this deployment or silently change storage while other services use it.

## Existing shared memory actually contains records

Live docstore_memory_recall returned six active, source-attributed records, including communications-reader requirements, the prohibition on restoring cc_guard.py, and fork/tooling decisions. This is not the total record count or proof all clients recall automatically.

Concrete implementation: modules/Probata/probata/scripts/docstore/remote_memory.py; REST /memory/{action}; Docstore memory tools; dedicated probata_memory/memory store. It has scoped hybrid recall, explicit remember, duplicate refusal, supersession and audit history, and non-destructive retraction. Its caller-driven reflect is not the full official engine.

Latest owner boundary was written as memory:gmbku755f247qwo5qavn. Official A/B direction was written and recalled as memory:hu4jwr6m0uj0j0mu3okj. Engram conversation conv_vzAuzfkBnPvVdpp7dG7i4 received the owner messages and attributed findings.

## Official engine build blocker, verified against current primary sources

The official examples inspected build agent/client applications that call an already running memory server. No official buildable extraction/reconciliation server source or server artifact was located:
- https://surrealdb.com/docs/agent-memory/cookbooks/build/multi-agent-shared-memory uses AsyncMemory(endpoint=..., api_key=...).
- https://surrealdb.com/docs/agent-memory/integrations/surfaces/embedded-library says no supported in-process extraction/recall engine API exists.
- https://surrealdb.com/docs/agent-memory/reference/cli describes the client.
- Both https://download.surrealdb.com/agent-memory/install.sh and https://download.surrealdb.com/spectron/install.sh returned HTTP 200; their contents install agent-memory and spectron clients only. They were read, never executed.
- https://surrealdb.com/agent-memory currently identifies the memory layer as closed source and self-hosted/air-gapped deployment under Enterprise.
- Published SDK/adapter manifests depend on surrealdb[memory] or @surrealdb/memory; no official engine build target was found in inspected public repositories.
- The old cargo install note applies to archived generic surrealmcp, not Agent Memory.

Historical D-154/D-157 conclusions conflict. Current distribution findings supersede neither the owner's desired architecture nor a potentially privately available server build. The missing execution input is actual official server source/distribution access or an official deployed Context endpoint. Do not relabel the existing custom schema or install a generic DB MCP server as the official product.

## Remaining concrete work

Obtain/locate the official server build source or distribution, then integrate it within existing approved runtime capacity and run the same agent tasks with comparable configuration. Complete Brain historical retrieval propagation and durable retraction history; actual database snapshots require a separately validated storage/history implementation. Wire and install the prepared full Brain backend and packs against hosted data, then perform live source-backed readback. Preserve the existing operational memory throughout. No new paid service, container, migration, activation or performance winner is claimed.
