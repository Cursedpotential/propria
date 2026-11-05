# First-export coordination and live acceptance

Byline: Codex orchestration, 2026-11-05. This is a working verification ledger, not a completion receipt.

Owner direction: reconcile first, then start; create new chats for new tasks; coordinate both chats every 15 minutes and prove the first export end to end on the live app before calling it done.

## Ownership and cadence

| Chat | Scope |
|---|---|
| `01a1a9be-ae35-7531-9c9c-2674d738437b` | Coordination, reconcile cross-chat findings, independent acceptance readback and browser journey |
| `01a1abf5-278a-7c73-bb7a-c1b87d04e88c` | Reconciliation, implementation task list, bounded native ChatGPT export implementation |
| `01a1abf6-8a2f-76d1-9cb5-789151745ebb` | Infrastructure reconciliation and owner-authorized existing-service repair, Go workflow registration and worker deployments; `LIVE-RECONCILIATION-2026-11-05.md` |
| `01a1ac07-5a99-7310-af8f-577441e35712` | Owner-prioritized Sources repair: independent entry-type checkboxes, direct vault preview, expanded-root scan mapping |
| `01a1ac26-d372-73f3-9fe7-8f384ab194cb` | New task: reconcile the backend membership contract before coding; UI chat retains frontend ownership |

Check-ins run in the active coordination task, with bounded waits and direct status/messages. First coordination check and follow-ups: 08:55 EST (13:55 UTC). Next scheduled check: 09:10 EST. Actionable findings are relayed earlier.

09:10 EST check-in completed for all three chats; next regular check 09:25 EST. The infrastructure chat hit a model-capacity failure and resumed. The owner directly instructed that chat to fix Delta, register the source volume and fix Temporal routing on existing services; coordinator verified the actual user message. That supersedes the earlier read-only assignment. Infrastructure owns runtime/storage wiring, native implementation owns decode/publication/projection, and Sources repair owns the viewer/scanning changes. Dependency/Dockerfile ownership must be coordinated; parent consolidates rz41 deployments.

09:28 EST check-in completed while incorporating the owner's additional workflow corrections. Next regular check 09:43 EST. Sources coding was paused on the owner's planning instruction; preserved repairs were neither committed nor deployed. The coordinator wrote `SOURCES-WORKFLOW-PLAN-2026-11-05.md` using the requested Think router/combination and relayed it before allowing Stage 2 repair work to resume. Membership implementation must follow that explicit contract. The infrastructure chat owns three explicit Temporal defaults in `exec.yaml` and commits them separately. The source-volume registration and Delta canary are reported live by the infrastructure chat; actual export workflow/Surreal/browser acceptance remains open.

## Acceptance gates

09:43 EST scheduled check-in completed across the implementation, infrastructure, Sources and new membership-contract chats. Next regular check: 09:58 EST; actionable findings relayed sooner. rz41 deployment finished but initially returned 502 during application startup. Independent container inspection subsequently showed running/healthy with successful startup; a fresh Workbench browser tab rendered the new independent Folders/Archives/Files checkboxes enabled. Actual folder, preview and scan checks continue. Infrastructure commit `8a34435d3` is pushed, with worker deploys owned by that chat; runtime Platform queue values already match its declarative defaults, so those defaults alone do not require another rz41 deploy.

09:36 EST reconciliation: native source committed locally as `c9788eb1960842e47ae984226f543e94607f4d0d`; combined push/deployment awaits the infrastructure and Sources commits. Coordinator reviewed the new API's exact member revision/B2 pins and the panel's actual Catalog -> Open package -> UnitProcessProgress mount. These remain source observations. Infrastructure hit a second capacity error and was resumed in the same chat on another model. Its focused Go checks are still being completed; no deployment or full-suite success claimed. Sources is closing the loose-vault-root-files gap before commit. Owner's direct correction in the infrastructure chat was read and integrated: Discover -> Create container -> Accept packages -> Seal -> Move, workable throughout; later placement can be generated as one reviewable resumable script from exact accepted membership/catalog references.

| Gate | Status | Evidence needed |
|---|---|---|
| Reconciled implementation and infrastructure | In progress | Current source and deployed revisions; old catalog versus retrieval roles separated |
| P0 actual worker/storage compatibility | Open | Worker reads exact source version and independently reads a Unity-registered committed Delta batch on actual B2/VPS configuration |
| Complete selected export normalization | Open | Source pins, mapping-slot/part coverage, branches, malformed or unresolved records, durable generation manifest |
| Publication recovery | Open | Lost acknowledgement reconciles without duplicate logical batch; incomplete tables never become visible as a completed generation |
| Surreal projection and recovery | Open | Independent identity/count readback; partial projection resumes; original and branch links remain resolvable |
| Workbench end-to-end journey | Open | Browse/find export, open selected message in full conversation and branch, inspect attachment gaps, open exact original |
| Completion receipt | Open | Workflow ID, deployed revision, source version, batch/table generations, counts, unresolved references and actual observed readbacks |

Source tests, a deployment marked finished, HTTP 200, or a rendered shell cannot close these gates. Physical placement and global source-catalog cutover remain outside this first slice.

## Independent baseline observations

09:52 EST independent live viewer check on `6dac4983e`: expanding vault-v1 -> Evidence -> Call data -> SMS Backup & Restore Data renders all eight expected file names. Loose root files also render. All eight filter combinations were exercised: Files and Archives toggle independently; all-off hides entries; directory navigation paths remain available in filtered views. Direct XML preview FAILED: after a legacy child-root deep link and navigation through the canonical vault root, the preview requested `vault-v1/Call data/.../sms-20250218025955.xml`, dropping `Evidence`. The UI displayed File not found. Routed exact browser reproduction to Sources owner; preview acceptance remains open. Parent did not run a rescan.

09:54 EST duplicate-work reconciliation sent to all four active chats. Native implementation alone creates the one idempotent pinned draft registration after worker readiness; parent alone dispatches the first workflow through the live UI. Infrastructure alone deploys workers, Sources alone fixes preview and runs one bounded scan, membership chat writes the backend contract only. Independent parent readback is verification, not a second registration, scan, workflow or competing implementation.

09:40 EST deployment readback: another lane has already queued rz41 `oia3atqeaotsp3wntywbmm35` at 14:37 UTC, commit `6dac4983ed18ebf075f1c570b5056fd4dc1b22f5`. It includes Sources repair `b55c6a965` and native `c9788eb19`/`c336157f0`. Coordinator is monitoring that existing deployment, avoiding a competing one. It is still building; no new repair is yet called live-verified. Infrastructure worker registration/dependency commits remain separate.

- Around 08:56 EST, Workbench `/health` returned 200 `ok`; `/api/studio/api/health` returned 200 `ready`, connected to SurrealDB 3.3.4 using SDK 3.0.0-beta.10 and hosted pooled sessions.
- `/api/live/status` showed Studio live on all eight listed `cs_*` tables and catalog live on both listed catalog tables.
- Around 08:58 EST, the live Workbench rendered the nine-card workspace. The first browser load was initially blank; after loading and diagnostic reload it rendered. No app change was made and this is not a claimed performance fix.
- Through visible Sources UI controls, Intake could browse `transcript` and select `mattsalem85`. The selected path was `vault-v1/transcript/mattsalem85`. No scan, Stage or Accept was triggered. The listing selector still says `Superindex catalog, with reassembly`.
- These observations establish the existing app baseline only. They do not verify a Unity-backed source selection, new normalized export, or new Surreal projection.

## Owner correction and live blocker

At approximately 09:03 EST the owner clarified: no package has been discovered or selected to move. The coordinator's earlier word “selected” meant only the highlighted browser folder. No move is selected, scheduled or authorized by that browser action.

The coordinator then clicked **Scan this folder** for `vault-v1/transcript/mattsalem85` in a separate test tab. It failed with `No Superindex prefix configured for root vault-v1/transcript (CS_SUPERINDEX_PREFIXES_JSON)`. The owner independently reproduced the error on `vault-v1/Evidence` while browsing `Call data/SMS Backup & Restore Data`. No successful new discovery is claimed.

The owner requires independent **Folders**, **Archives**, and **Files** checkboxes, all enabled by default, supporting any combination; hidden entries remain a separate control. Files must be previewable directly from the vault before detection or acceptance. Current source defaults to folders only and ignores file clicks. A dedicated repair chat owns these changes; parent owns consolidated deployment and live verification.

At 09:07 EST, coordinator read the actual running container's non-secret configuration: scan roots `{"vault-v1":"/mnt/b2-vault-v1/*"}` and Superindex prefixes `{"vault-v1":"consignatio/vault/v1/"}`. The parent prefix exists; the scan route's exact lookup misses the generated child root IDs. Latest Coolify rz41 deployment is `s0frxmfkxlemhk0lqojizzu3`, commit `3d6003be499d3a2b5c1c75293ba6f7212bedacf1`, finished 10:16 UTC. Repair is not yet deployed.

## Reconciliation in progress

The implementation chat identified existing native DuckDB templates that retain mapping slots; the legacy ChatGPT display parser drops information needed for publication. The existing active-path consumer is to remain intact.

Main commits `19936d04a`, `ca8ef553e`, and `fd0265314` concern PostgreSQL full-text/pgvector retrieval. Unity's planned source-catalog authority is a distinct responsibility and does not justify reverting that retrieval work.

The live-audit chat reports an existing Unity 0.7.0 trial and a registered normalized-message table; its exact storage and compatibility proof are still being recorded. Do not infer that Unity is absent, or that its existence satisfies P0.

Independent coordinator readback at 09:01 EST: Unity at `100.84.202.29:18880` returned `casevault.messaging_trial.normalized_messages` as `EXTERNAL`, format **PARQUET**, not Delta. Its storage is `s3://salem-data/consignatio/casevault/DerivedKnowledge/messaging/exports/unity-trial-20261104/normalized_messages.parquet`; metadata says it derives from an existing normalized-messages CSV. The schema's volumes list is empty. This is service/registration evidence, not the native ChatGPT export or a transactional Delta batch. Relayed to the implementation chat; preserve the existing trial.

## Preflight limits

Current owner direction and build-kit decisions govern this scoped work. Local memory lookup found no directly relevant Unity implementation receipt. Hosted memsearch returned broad historical notes, not a current Unity receipt. Docstore related-updates returned dated and partially truncated matches, with no current Unity decision row; those are not runtime proof. The aggregate history reconciliation adapter was unavailable. CNF history was supplied by the session. No exhaustive history audit is claimed.
