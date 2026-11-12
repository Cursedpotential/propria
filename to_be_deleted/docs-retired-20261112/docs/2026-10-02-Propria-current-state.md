# Propria current-state assessment — 2026-10-02

Byline: Codex, orchestrator; independent source audits by the Probata, Consignatio, and Legal audit agents.

## Owner correction — 2026-10-04

Byline: Codex | Date: 2026-10-04 | Revision: 2 | Platform: Codex / win32 | Changes: correct operating-mode terminology and prevent reuse of a superseded model.

Live is the normal operating state wherever no specific blocker prevents it. Dev is an explicit feature flag used for a named test or blocker. Both use the same case, people, source identities, and actual data; the flag does not create a different kind of case. Any development security exception or rollback/non-retention behavior must be explicitly scoped and documented. Dev does not automatically mean that all writes are discarded.

The observations below are an October 2 historical snapshot, not current October 4 status. Old mode-specific identity/configuration gates mentioned below are findings about the implementation then, not instructions to recreate them. The current owner requirement supersedes that model; runtime migration and verification are separate work.


Snapshot window: approximately 02:30–02:58 EDT (06:30–06:58 UTC). This is a moving repository: Claude was committing and editing during the audit. Exact observations below have their own cutoffs.

## Answer first

Claude has delivered substantial repository, ingestion, catalog/recovery, and legal-toolkit work. The September 24 backlog is not a reliable current work queue. The repository is now one monorepo, the case identity is minted, the Go ingestion path and Case page exist, and the latest Proffer deployment is running. End-to-end ingestion and evidence-linked legal release are still not proven.

The immediate ingestion gate is the confirmed identifier seed and the Case-page/shared import readback, not the case mint. At 06:56 UTC there were zero aliases and zero context source versions in the live platform database. The legal toolkit is a useful deployed slice, but its signed evidence-package consumer is still held.

This was a read-only audit of the product repositories, deployment state, and database. No fetch, pull, merge, staging, deployment, restart, cleanup, corpus read, or database write was performed. This new report is outside the active product repository; existing source, worktrees, and synced project references were not changed.

## Current subsystem state

| Area | Established in this audit | Remaining or unproven |
|---|---|---|
| Repository | Root is `E:/AI_Workspace/Projects/Propria`; current root instructions establish the September 26 monorepo. Child module commands resolve to that root. Product build metadata points at `Cursedpotential/propria`. | Primary checkout is behind the live remote and has concurrent Legal changes. Old child-root instructions/import-status prose remain stale. Worktree existence is not proof of an active agent or delivered feature. |
| Probata / Proffer | Matter, court case, two people, and mint receipt independently read back. D04 Go activities, participation split, Weaviate-first routing, Case API/UI are in source. Starter is healthy and HTTP 200; worker is running with zero restarts. | Zero identity aliases at 06:56 UTC; 39-row identifier seed reported pending. Case page edit/readback and one governed SMS import remain open. Worker functional/queue proof was not repeated. D05 flag delegation/retry/resume and other review gates remain open. |
| Intake | Engine and superindex containers are healthy. Native name-search composition is implemented; bounded index/search and browser-sidebar receipts exist. | Native Tauri focus/IPC, original-content reopening, preview/source identity, current corpus coverage and Windows installation acceptance are not proven. Archive/image/large-object indexing gaps remain. |
| Case Bible | Recovery/hash/twin tools are committed; catalog best-copy/proof-level planning exists. Claude reports major October 1 recovery results. | Those large recovery counts were not independently reverified here. Pictures listing/occurrences and QuickXor verification, two unmatched hashes, 19 metadata-region twins, and per-source forensic packages remain open. |
| Legal desk / toolkit | Legal API/office and toolkit-console containers are healthy. Source has uncapped toolkit tables, factors and schema-validated manual calls with write confirmation. Handoff reports 321 references, 193 sources, 12 factors, 28 tools and successful console store operations. | Signed D09 consumer is held; active legacy import returns blocked. Passage-to-evidence support, facts loading, chat/Claude listener, office save/reopen proof, persisted tool history, PostgreSQL integration and release gates remain incomplete. A support-map fix is actively being edited, not counted as committed/deployed by this audit. |
| Portal / infrastructure | Tailnet/public portal and Authentik containers report healthy. Workbench live `/health` is HTTP 200 with `status=ok`, `lancedb=true`, `object_store=true`. | No fresh public/AuthentiK or native-browser journey was run. Devbox is running but its latest rebuild is reported failed; Kasm continuation and owner login remain unresolved. |
| Docstore | Health returned API/store up. Last sync reported 893 attributed sources with zero attribution count/hash discrepancies. | Sync is degraded on two documents; CDC was not verified. Cross-history reconciliation adapter returned unavailable. This report was not published to Docstore. |

## Repository snapshot and active work

At 06:56 UTC:

- Primary `main`: `230875ea68b46b96f60b9ba7ad8ecf27c9006f68`.
- Cached `origin/main` and independently queried remote HEAD: `1c527ef1242830b461fe09fb97ef26e81ab2ca8e`.
- Ahead/behind: **0 ahead, 16 behind**. The remote had advanced from `5414d0d7` through `59616fa7` and the catalog/identifier changes during this audit.
- Latest observed remote commit: `1c527ef1 feat(case-identity): identifiers are added, fixed in place or deleted; every change logged once`.
- Dirty tracked files: `modules/Legal-desktop/api/legal_workspace/domain/support_map.py` and `modules/Legal-desktop/tests/test_support_map.py`; diff was 80 insertions, 10 deletions. Untracked `.anchor/` remains untouched.
- Latest observed worktree inventory: **12 total**, including the primary checkout. Four new claim-related lanes appeared: `claim-support-20261002`, `claims-backend-20261002`, `claims-ui-20261002`, `claims-workspace-20261002`. Other lanes were case identity, catalog port, Docstore Git, go-live identity, Kasm, Vestigia continuation and Weaviate-first.

The go-live branch's earlier seven-commit gap is no longer a current merge blocker: its commits reached the live remote during the audit. The shared primary checkout has not absorbed them. Do not synchronize or clean that checkout from underneath the active Legal edits. No commit or worktree was removed or reconciled by this audit.

Authority: [root instructions](E:/AI_Workspace/Projects/Propria/AGENTS.md:3). The September 26 import decision still uses pending-cutover prose; current root boundaries and build metadata supersede that dated state description, but do not establish every migration exclusion or historical-secret rotation as closed.

## Independent live readbacks

### Platform database — 06:56:16 UTC

Read through SSH to ovh-files and `psql` inside the observed Probata PostgreSQL container. Transaction began `BEGIN READ ONLY`, with a ten-second statement timeout, and ended `ROLLBACK`. Only registry/count/schema metadata was queried; no corpus content was read.

| Check | Result |
|---|---:|
| Confirmed matter | 1 |
| Confirmed court case | 1 |
| People | 2 |
| Identity aliases | 0 |
| Case registry import receipts | 1 |
| Context source versions | 0 |
| Context activity executions | 0 |
| Evidence sources | 0 |

Earlier independent readback also found the owner-approved `live-case-registry-identity-v1` receipt (4,532-byte payload), the third-party `source_version_id` column and 11 retained immutable/audit triggers. This corroborates the case mint/development-sentinel cleanup report and contradicts older unchecked mint entries. It does not establish a completed import.

Source transaction: [go-live seed](E:/AI_Workspace/Projects/Propria/_worktrees/go-live-identity-20261001/modules/Probata/probata/sql/bootstrap/seed_live_case_registry_20261001.sql:2). **This script was inspected, not executed by this audit.**

### Runtime transition — observed and resolved during audit

Initially Coolify reported both Proffer apps `exited:unhealthy`; runtime-log requests said they were not running, and host container inventory had no Proffer containers. Historical deployment jobs had finished. That observation must not be mistaken for a diagnosed crash: the interruption occurred during Claude's identity/environment deployment transition and its cause was not established here.

By 06:55 UTC:

- Starter: `running:healthy`; direct `http://100.91.190.107:8091/healthz` returned **HTTP 200**.
- Worker: `running:unknown` in Coolify; Docker confirmed **running**, with **zero restarts**. No health result was configured/reported in the observed summary; this is not proof of successful activity execution.
- Both containers began at approximately **06:49:12 UTC** and still had zero restarts at 06:56 UTC.
- Workbench was healthy. Its declared host mapping is **9071 → container 8020**; `http://100.72.169.40:9071/health` returned **HTTP 200** and `{"status":"ok","lancedb":true,"object_store":true}` at 06:58 UTC. An earlier probe of host port 8020 failed because that was not its published port; it is not evidence of a Workbench outage.
- Legal API and office containers were healthy; renderer/web/gateway were running. Toolkit console, Intake engine, superindex, Docstore, portal and Authentik reported healthy.

Build completion alone was not counted as working behavior. Direct front-end/browser acceptance and the Temporal workflow were not repeated.

## Recovery results: reported, not independently reproduced

[Claude's October 2 compact summary](E:/AI_Workspace/Projects/Propria/docs/COMPACT-SUMMARY-2026-10-02.md:109) reports:

- 40,304 recovery-copy files verified; 324 old versions restored; 103 zero-filled objects quarantined.
- 6,060 R2-to-B2 files copied and byte-matched.
- 1,355 twin pairs classified: 1,138 different-content, 197 zeroed-block, 19 metadata-region, one sparse.
- 788 of 790 hash checks proven (416 MD5, 196 SHA-256, 176 QuickXor).
- Two unmatched: `moved/Evidence/SMS Backup and Restore/sms-20251204002238.xml` and `onedrive/Pictures/20140707_071259.mp4`.

The September 30 catalog log records best copies for 434,837 distinct contents and proof assignments for 548,121 visible objects. It explicitly leaves D154 per-source forensic packages unbuilt. Those are distinct populations/proof claims; they must not be added together or called full-corpus court readiness. The roughly 42,000 Pictures verification/occurrence work and 19 metadata-region comparisons remain substantive gates. No metered object read, restore, copy, quarantine or deletion was performed here.

Sources: [catalog plan](E:/AI_Workspace/Projects/Propria/modules/Consignatio/docs/URGENT-TODO.md:3734), [proof levels](E:/AI_Workspace/Projects/Propria/modules/Consignatio/docs/URGENT-TODO.md:3764), [packages unbuilt](E:/AI_Workspace/Projects/Propria/modules/Consignatio/docs/URGENT-TODO.md:3790), [remaining recovery work](E:/AI_Workspace/Projects/Propria/docs/COMPACT-SUMMARY-2026-10-02.md:177).

## Evidence-to-legal boundary

The useful toolkit browsing/manual-call slice is distinct from a complete legal evidence/release workflow. The active package-import route calls an importer that returns `blocked`; the signed v1 implementation is a protocol plus a rejecting adapter. Release creation requires an imported package, so D09 remains a functional gate, not merely an old checklist entry.

Current citation validation resolves an assertion/version and nonempty locator, but does not establish exact paragraph support. The working-tree support-map change now conservatively marks factual paragraphs unsupported; that is still a concurrent uncommitted edit at this cutoff. Exact passage support, authority propositions and the signed-package acceptance path remain required.

Sources: [active import](E:/AI_Workspace/Projects/Propria/modules/Legal-desktop/api/legal_workspace/api/main.py:448), [held importer](E:/AI_Workspace/Projects/Propria/modules/Legal-desktop/api/legal_workspace/services/source_package.py:51), [signed boundary](E:/AI_Workspace/Projects/Propria/modules/Legal-desktop/api/legal_workspace/integrations/legal_source_package_v1.py:135), [release prerequisite](E:/AI_Workspace/Projects/Propria/modules/Legal-desktop/api/legal_workspace/services/workspace.py:1090), [toolkit deployment report](E:/AI_Workspace/Projects/Propria/docs/HANDOFF-2026-10-02-legal-desk-toolkit-devbox-docstore.md:13).

## Recommended next work — not executed in this status audit

1. **Probata acceptance:** complete the owner-confirmed identifier seed; read back confirmed aliases; prove the Case page edit/audit log; then the one governed SMS run through participant resolution, Weaviate, preview/owner decision, PostgreSQL messages/threads and exact run/deployment receipts. Verify the worker actually processes that queue. No repeat case-mint task is needed.
2. **Intake usability:** prove the native Windows launch/search/selection/original reopen/preview path and source identity. Healthy engine/index services and a browser-sidebar proof are not native app acceptance. Preserve original content and active source work.
3. **Case Bible readiness:** finish Pictures occurrence/QuickXor work, resolve the two unmatched hashes and metadata twins, then build and independently verify D154 per-source packages. Do not retire originals on the current deduplicated vault alone.
4. **Legal evidence flow:** coordinate with the active claims lanes; finish passage support and the signed D09 fixture/consumer gates before claiming evidence-linked release. Load approved case facts, then prove office save/reopen and wire the requested chat/listener slice.
5. **Infrastructure/release:** resolve the failed devbox rebuild/Kasm path with the owner, keep persistence/owner-login proof, then close D05/retry/resume and tool-history/coverage gaps. Current owner choices in Claude's session must be checked before taking action.
6. **Coordination hygiene:** reconcile the shared checkout only with its current writer; refresh stale ledger entries and deployment receipts. Remove no worktree merely because its branch appears merged. Docstore's two sync errors and unavailable reconciliation adapter need their own bounded follow-up.

The next bounded deliverable should be the **confirmed-identity → Case page → one context-import receipt**, coordinating with Claude's current lane. Acceptance requires deployed revision, alias readback, exact workflow ID, owner decision and Weaviate/PostgreSQL thread readback—not another build-only completion report.

## Evaluation card

### Roles

- Author: Claude and earlier delivery lanes.
- Judge: this independent Codex audit and three domain source-audit agents.
- Strict mode: off for reviewing separate authors; no self-scored PASS is claimed for this report.

### 1. Evidence inventory

Fresh artifacts are the current Git status/remote queries, module-boundary checks, source reads, Coolify summaries, SSH Docker inventory/state, direct health responses and read-only PostgreSQL result tables above. Mint and service availability are independently corroborated. Recovery counts, browser journeys and broad test-suite claims remain reported, not freshly reproduced. Import and legal release are UNVERIFIED/incomplete rather than scored as done.

### 2. Red-team challenges

1. **Scenario: global green deployment badge.** A build can finish while no application container exists; this happened in the initial Proffer observation. Mitigation is current runtime and endpoint proof, not replaying build status.
2. **Scenario: case exists but owner cannot resolve.** The independent registry read found zero aliases; D04 requires a confirmed owner identifier. A correct case mint cannot make the import ready by itself.
3. **`source_package.py:51` / `workspace.py:1090`.** A usable toolkit page can coexist with blocked package import and release. Toolkit counts are not proof of an evidence-to-legal workflow.
4. **Scenario: recovery summary treated as source-package proof.** Classified twins and deduplicated-vault copies do not establish intact original-source packages; D154 is explicitly unbuilt.

### 3. Strongest case against a release-ready verdict

The owner still cannot rely on a demonstrated source-to-thread-to-legal release journey. Identity aliases were empty, the ingestion receipt is absent, native Intake acceptance is incomplete, and the legal consumer rejects packages. The honest claim is substantial delivered slices, not a finished product.

### 4. Pre-mortem — three likely causes of a failed handoff

1. Mixing stale checklists, live remote revisions and a behind/dirty primary checkout, causing duplicate work or an overwritten concurrent change.
2. Substituting container health/build completion for case identity, participant, ingestion and package acceptance proof.
3. Treating recovery/classification counts as full source provenance and exact legal factual support, then retiring content or releasing an unsupported document.

### 5. Falsification tests

The case-mint claim would fail if independent registry/receipt queries returned no confirmed case; it survived this readback. The current service-availability claim would fail if runtime containers/health were absent; the initial Proffer state did fail, then the latest deployment recovered and starter answered 200. End-to-end readiness fails its necessary confirmed-alias condition at the 06:56 snapshot. A ingestion/release test was not run because this request authorized assessment, not data ingestion, owner decisions or deployment mutations.

### 6. Verdict

**PARTIAL — 85–95% judgmental confidence that substantial delivery exists but the overall ingestion-to-legal workflow is not release-ready at this cutoff.** This is not a percentage of project completion or a measured statistical interval. The fact that would change the verdict is a successful governed source-file end-to-end acceptance receipt, including current revisions, owner identity/decision, thread readback and legal package acceptance.

### Gate check

- [x] All six analysis sections populated and roles separated.
- [x] Every claim scored independently verified has a fresh artifact; reported counts are labeled.
- [x] At least three anchored red-team challenges.
- [x] Falsification probes run; omitted workflow has an explicit scope reason.
- [x] Verdict expresses a confidence range, not a point estimate or completion percentage.
- [x] No overall PASS and no unauthorized implementation/cleanup action.

## Documentation and verification limits

The October 2 handoff contains both the successful console-login fix and an earlier paragraph still saying it awaits deployment. The module TODO was refreshed during this audit to record the mint but retains older alias-immutability/seed prose. The Legal compliance document calls import PASS while the active route is blocked. Current source and exact live readbacks override those descriptions; a report should not silently turn them into new completed work.

The latest handoff reports four pre-existing toolkit test failures (88/92 passing) and five Legal desk failures. No full suite, native browser journey, public proxy/Authentik flow, recovery checksum replay or production workflow was rerun. History lookup used read-only recall; cross-store reconciliation was unavailable. Hyperfocus and the required evaluation workflow kept completion claims separated from reported or missing proof. No new persistent behavioral rule was created.
