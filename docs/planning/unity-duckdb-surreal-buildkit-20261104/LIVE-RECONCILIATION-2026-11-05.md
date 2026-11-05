# Live reconciliation and infrastructure repair — 2026-11-05

Owner superseded this chat's initial read-only assignment: “Fix it on the existing services: use Delta, register the source volume, and get the Temporal workflow routing working. Coordinate with the implementation chat and verify the whole export flow live before calling it done.” No source removal, host power action, new infrastructure, or global catalog cutover is authorized by this bounded repair.

## Session tasks and ownership

TaskCreate/TaskUpdate are not exposed. This is the session task list. Completion requires live readback.

| Task | State | Owner / acceptance |
|---|---|---|
| Reconcile existing live services | Completed for the first native export | This chat; baseline and post-deployment evidence below |
| Delta publication on existing services | Completed for the first native export | `01a1abf5-278a-7c73-bb7a-c1b87d04e88c`; Unity registrations independently read back, pinned Delta data read by implementation chat |
| Register native original source external volume | Completed for the selected ChatGPT export | This chat; Unity metadata and exact original version verified |
| Repair Temporal workflow routing | Completed for the first native export | This chat; direct Temporal history verifies the Workflow and three Activities |
| Verify entire native export journey | Backend and initial Workbench Process action verified; browser exact-original link remains open | Both chats; see the coordination acceptance ledger |
| Convert the legacy messaging trial and register its source volume | Outstanding | Fresh Unity readback still shows external Parquet and no volume in `messaging_trial` |
| Preserve existing services, sources and concurrent edits | Ongoing | No destructive mutation; deploy from main only |
| Generate a catalog-driven single-run placement script | Later placement task; scope is accepted members of selected containers | Owner requested using structure/catalog references; reviewed exact manifest, copy/verify, restartability and continued usability required. No physical move selected here. |

The separate Sources repair chat `01a1ac07-5a99-7310-af8f-577441e35712` owns the missing prefix mapping and viewer/scan fixes. This chat does not edit those files. Implementation owns native normalization/publication/projection and its existing dependency/Dockerfile edits.

Latest owner lifecycle wording: **Discover → Create container → Accept packages → Seal → Move**. The container remains workable throughout. Package acceptance establishes membership, sealing records a stable revision, and placement changes location; processing/review are not gated on seal/move. A source directory is not automatically a container. The requested later single-run move script must derive its exact membership and target layout from catalog references, retain excluded source items, and resume partial work without redoing verified copies.

Owner further corrected the two-layer model: the logical container is not its physical source folder. Moving a selected container carries its accepted packages/members to the destination and updates placement references while preserving logical identity. The original physical folder remains, with excluded items left there. Additional packages may be accepted through membership revisions; existing processing results remain attached to their processed revisions. Owner selected the script scope **accepted members of selected containers**, not the whole vault. A recursive folder move is not an implementation of that operation.

Final folder-cleanup clarification: after the selected move, remove **only confirmed-empty source folders**. Never remove files to empty a folder; excluded, hidden and sidecar files count as remaining contents. Use a non-recursive empty-directory removal that fails if anything appears between the check and removal. This is explicit authority for empty-folder cleanup in the later selected placement operation, not authority for deleting original objects or clearing folders.

Placement-root clarification, explicitly confirmed by the owner (“bingo”): the container-level directory is the top of the placed structure under its new parent home. Preserve the intended paths inside it, but never reproduce source ancestor folders above the container root. A manifest maps selected members from their various original locations into that container-relative layout and resolves collisions before execution. This is separate from the source volume's physical location and does not change container identity.

Owner requires structural evolution as discoveries arise: additional layers, clarifications, membership changes and destination-layout revisions must remain practical. Use stable identities and versioned associations/layout plans; preserve earlier source/membership/generation references. Revising structure does not automatically move bytes, rewrite results or require unrelated reprocessing. Re-plan only affected placement and reprocess only affected selections.

Owner's rationale: keep the organization in the catalog before moving, with everything workable at its present locations. Logical revisions avoid pressure to make premature permanent physical changes. Placement applies a chosen catalog revision later and does not freeze the logical model.

Placement should have a separate card/window listing containers with bulk selection, a common destination and per-container overrides in one batch. Show validation of the destination copies before source removal. Owner explicitly rejects quarantine for this product flow and requires a final human click on **Remove verified source copies**. Both copies remain until that click. Only the exact source versions whose destination copies passed validation may be removed; changed/unverified items remain. Empty-folder cleanup follows that authorized removal. This describes a later product operation, not agent authority to delete current sources.

## Observed baseline (before repair)

Probes ran 2026-11-05 around 13:40–14:00 UTC. These observations do not certify the later repaired state.

| Component | Exact observed identity | Readback |
|---|---|---|
| Platform API | `rz41wqhpjfh1rj796ixvjhfs`; `platform-api-rz41wqhpjfh1rj796ixvjhfs-20261105T101309`; image `sha256:c2cf828d2a6d6dcfe13a7d9a5b95947921d148d3f8f62e7722b607f119146a6a` | Coolify deployment `s0frxmfkxlemhk0lqojizzu3`, commit `3d6003be499d3a2b5c1c75293ba6f7212bedacf1`, finished. `http://100.72.169.40:9071/health` 200. |
| Workbench Container Studio | `https://workbench.tilapia-skilift.ts.net/api/studio/api/health` | HTTP 200, ready, kit `0.3.2a1`; hosted SurrealDB `container_studio/workspace`, server `3.3.4`, SDK `3.0.0-beta.10`, connected. |
| Dedicated DuckDB | `6xjiaoeqy5czdag6dkltdixr`, `duckdb-elt-6xjiaoeqy5czdag6dkltdixr-20261104T061218`; `100.91.190.107:9494–9495` | Image/source `8a8d4b1569ad6438a72406fc1e0cd5cab5ba630f`; deployment `k13scmj2nbx8o9xnw1tx96fl`. HTTP :9495 `/health` returns DuckDB `2.0.0`, native templates, caller-owned Surreal destination. |
| Unity Catalog OSS | Service `yyjkxa8vmsdlw1nfeef40ikz` on `ovh-trial-app`, `100.84.202.29:18880`; container `server-yyjkxa8vmsdlw1nfeef40ikz` | Running image `unitycatalog/unitycatalog:v0.7.0`, ID `sha256:cdacdc5e7624795e7b2a18ece0d7357c5a1ec640db17fccb4d0fb208dd0d335b`; catalogs/schema/table/volume GETs return HTTP 200. UI :13000. |
| Existing casevault trial reader | Service `ziqumophzp4bmqjrkxwm7mwn` on ovh-files; `reader-ziqumophzp4bmqjrkxwm7mwn` | Host loopback `127.0.0.1:13992`; process `/tmp/venv/bin/python -B /app/message_trial.py`; config `/data/probata/config/uc-real-message-trial`, source mount `/srv/openlist/b2/salem-data/consignatio/casevault` → `/casevault` read-only. Separate trial Surreal container v3.3.4. |
| Main Surreal | `surreal-case-qkcbapa8ozh4ynda2u69055z-20261028T125409`, `100.91.190.107:8473` | `/version` returns `surrealdb-3.3.4`; Platform Studio also proves a live SDK connection. This is distinct from trial Surreal. |
| Go Temporal worker | `proffer-worker-d24bb9eoo47qtw9eq1xc6u64-20261105T072646` | Deployment `wmbfyzjpuycoroqsdseslhqt`, commit `b25deacf797a7a0a8a821ad2353f5299e2824f1d`; namespace `default`, queue `proffer-desktop-v1`. Workflow and Activity pollers observed through DescribeTaskQueue. |
| Temporal server | `temporal-server-llv5zt8phx1xf4devwqugk3y-065907589988` | Image `temporalio/auto-setup:1.29.7`, `100.91.190.107:7233`. |
| Superindex | `f12skzwshwp85b1k4lbgm0pp`, API/worker containers `20261105T125240/125241` | Both image tags pin `fd02653141a712ee266d07dd63d9fbb94a009192`; API `100.91.190.107:8765`. Worker namespace `default`, queue `superindex`. Activity poller present; no Workflow poller in the baseline sample. |

### Unity storage reality

GET `/api/2.1/unity-catalog/tables?catalog_name=casevault&schema_name=messaging_trial` returns one `normalized_messages` table: ID `8772902b-7ce5-4d9e-94b3-a17c9cb53b67`, type `EXTERNAL`, format **PARQUET**, not Delta.

- Table location: `s3://salem-data/consignatio/casevault/DerivedKnowledge/messaging/exports/unity-trial-20261104/normalized_messages.parquet`.
- Recorded source: `s3://salem-data/consignatio/casevault/Recovered/_Incoming/d-preservation-20261006/casebible/exports/normalized-messages-full.csv`.
- These are non-overlapping original/derived keys. Metadata registration alone does not prove object-version access or committed Delta semantics.
- GET `/api/2.1/unity-catalog/volumes?catalog_name=casevault&schema_name=messaging_trial` returns `volumes: []`, no next page.
- `message_trial` catalog explicitly marks its older local staging retired and names the casevault table as successor.
- Preserve this existing external Parquet table and bytes while introducing a verified Delta generation; no destructive replacement is necessary.

### Runtime packages and extension distinction

Platform API: DuckDB `2.0.0`, Surreal SDK `3.0.0-beta.10`, Temporal Python `1.35.0`. Superindex worker: Python `3.12.12`, DuckDB `2.0.0`, Surreal SDK `3.0.0-beta.10`, Temporal Python `1.34.0`. Dedicated DuckDB: Python `3.12.12`, DuckDB `2.0.0`. Python `deltalake` and `unitycatalog` distributions were absent in these sampled interpreters; that is not proof that server/API/extension use is unavailable.

Read-only `duckdb_extensions()` on a fresh in-memory connection showed dedicated worker `httpfs` installed (`77392a7207`) and `webbed` installed (`v2.14.0`), with `delta`, `unity_catalog`, `aws` not installed. Superindex worker had none of those four installed. Implementation subsequently reports signed delta/unity extensions in a private probe directory; that is a separate state and will be independently checked.

The trial reader uses `/tmp/venv/bin/python`; its base interpreter package inventory is not its runtime inventory. The generic trial container `/opt/trial/bin/python` also lacked DuckDB. Do not extrapolate either to the reader environment.

### Retrieval migration is independently live

POSTs to `http://100.91.190.107:8765`, query `parenting time`, limit 10:

| Route | Observed response |
|---|---|
| `/chunks/search`, mode keyword | 200, 10 hits, 5.50 s, collection `si.si_chunk_text_20261015` |
| `/messages/search`, mode keyword | 200, 10 hits, 5.95 s, collection `si.si_comm_events_20260918`, `score_basis=postgres_fts_ts_rank_cd` |
| `/search` | 200, 10 hits, 5.87 s, model `nvidia/nemotron-3-embed-1b`, snapshot `postgres:si.si_chunk_text_20261015@20261015T180324.596352Z-1a01ae79` |

This confirms deployed PostgreSQL retrieval routes, not Unity source-authority cutover. Workbench commit `ca8ef553e` source is present locally; the observed Platform deployment revision must be checked for ancestry before claiming that consumer live. Superindex migration commit `19936d04a` and route commit `fd0265314` remain preserved.

## Probe method and limitations

Used Coolify GET-only REST fallback after its hosted tools failed with `meta_data exceeds maximum nesting depth (2)`, authorized SSH `docker ps`/selected `docker inspect` fields, importlib package versions, in-memory DuckDB extension metadata, health/version HTTP GETs, Unity read APIs, and Temporal DescribeTaskQueue through the existing Python worker. No workflow was dispatched during the baseline audit. No corpus scan was performed. No raw Surreal query bypass was used.

Router/root/module guidance, kit decisions/P0/source map and current parent chat were read. Supported Docstore related-update retrieval returned partial/truncated older matches, not a live Unity integration decision. Multi-store recall queried Codex/Claude/CNF/remember/memsearch; CNF/remember had zero matching hits. CCC semantic search stopped at its existing safety fault; no fault record was modified. No exhaustive transcript audit is claimed.

An early environment-output filter omitted the suffix `PASS` from its exclusions and exposed credential-valued fields in tool output. Subsequent probes use explicit value allowlists and names-only credential reporting. No such values are included here, and no credential rotation was performed under this task.

## Repair and acceptance record

### Source volume registration

Created on the existing Unity service and independently GET-read back:

- Schema `casevault.ai_chat_intake`, ID `53552ac3-9733-4eba-a88e-31b73b58e273`.
- Volume `casevault.ai_chat_intake.original_mattsalem85`, ID `4369aa3e-2b64-4ef1-ba8d-7f158841d071`, type `EXTERNAL`.
- Location `s3://salem-data/consignatio/vault/v1/transcript/mattsalem85`.
- Intended derived root `s3://salem-data/consignatio/casevault/DerivedKnowledge/ai-chat/native-exports`, disjoint from that original volume.
- Idempotent creation checked exact name/location/type; no previous volume or data was replaced. Name is a source-path label, not an account-identity assertion.

The actual Superindex Activity worker successfully read its B2 config file and GET-requested Unity `catalogs/casevault` (200). B2 native authorization metadata establishes that the existing key is bucket-bound to `salem-data` with `readFiles`, `writeFiles`, `listFiles`, `listBuckets`, `deleteFiles`, and no name-prefix restriction. The credential file is mounted read-only; the credential itself is not read-only. Publication must enforce original/derived prefix boundaries and expose no delete operation. Do not claim server-enforced prefix restrictions that do not exist. No credential was widened or newly minted.

### Routing correction

Fresh live Platform readback confirms `TEMPORAL_ADDRESS=100.91.190.107:7233`, `TEMPORAL_NAMESPACE=default`, `TEMPORAL_TASK_QUEUE=superindex`, and `PROPRIA_WORKSPACE_WORKFLOW_QUEUE=proffer-desktop-v1`. Thus the existing split is intentional and configured correctly at runtime. The baseline absence of Workflow pollers on the Python Activity queue is **not a defect**. Native export still needs its new Go workflow registration and three Python Activity registrations, which are under implementation. Explicit compose defaults will preserve the live split on rebuild.

The actual Python poller is `casebible_index.temporal_worker` from the Superindex image. Probata's `deploy/docker/temporal-worker/Dockerfile` builds a different legacy runtime; changing it alone cannot deploy native Activities to `superindex`.

Independently verified sealed Delta canary `casevault.messaging_trial.propria_delta_p0_20261105_a`, table ID `16cba3fc-15ad-476a-b089-7302dfff16d1`: Unity GET reports DELTA, and `delta_scan(registered_location, version=>1)` reads one row from B2. Probe used the existing Platform container and retained canary extensions: delta `9dcfb65b99`, httpfs `77392a7207`, unity_catalog `cc59382f52`.

Direct attached Unity SQL has a specific remaining compatibility limitation: `/temporary-table-credentials` returns HTTP 400 `FAILED_PRECONDITION`, `S3 bucket configuration not found.` Setting the required AWS_REGION does not cure it. This is distinct from the direct B2 conditional log PUT's HTTP 501 `If-None-Match`. The external-Delta application route resolves the authoritative registered location through Unity and uses an explicitly scoped local B2 secret to read a pinned Delta version. No credential-vending compatibility is claimed. Existing Parquet trial stays intact.

A one-byte pinned source-version probe from the current Superindex worker stopped before network access because `boto3` is not installed. The implementation image change adds this dependency; repeat this check after its deployment. Reading the credential file or reaching Unity is not proof of B2 client readiness.

Populate remaining acceptance only from actual source commits, deployed revisions, workflow/run IDs and exact source-version checks. A passing health endpoint or successful registration is not end-to-end acceptance.

### Source validation and deployment started

- From the existing Platform environment, GET of the registered volume followed by B2 `GetObject` with the pinned VersionId and `Range: bytes=0-0` returned HTTP 206, one byte, `ContentRange=bytes 0-0/1410610`. Source version: `4_z114e88e7f165bde198f00913_f106ef4758d9f9ac2_d20260916_m025821_c004_v0402012_t0026_u01789527501264`.
- YAML parse and routing/storage assertions passed for Platform, Superindex and DuckDB compose files.
- Focused Go checks passed: `GOMAXPROCS=2 go test -p 1 ./profferworker -run 'TestAssemblyCompleteRegistry|TestRegisterAllRegistersCanonicalStagesAndReplayAliasesExactlyOnce' -count=1`. Complete `superindex/profferworker` run was not green: two existing SBV tests reported context backend unavailable; PortableTransport configuration test failed. The new workflow-count expectation was corrected from 48 to 49 before focused validation. No passing full-suite claim.
- Infrastructure source commit `8a34435d3be978322b111dc4d8a5073599014ed6`, main push and remote ref independently matched. Includes native Go workflow/registration, explicit queue defaults, native worker source/derived bindings, signed DuckDB extension installation and this receipt.
- Existing-resource deployments queued: Go proffer-worker `iyajtlh4bg7a8lxjdp7uj9xp`; Superindex `1sqjlnoiwpt4hugdeasg5feh`; DuckDB `plmvtkjhaq15ayrdya8dp5cs`. All three build from main. These queue receipts are not deployment or live acceptance.

### Independent live completion readback

- All three deployments finished on `8a34435d3be978322b111dc4d8a5073599014ed6`: Go at 14:47:53 UTC, DuckDB at 14:49:04 UTC and Superindex at 14:52:12 UTC. The replacements ran with zero restarts in the post-deployment sample; the Superindex API and DuckDB reported healthy.
- Direct production Temporal history shows `native-chatgpt-7699a2fe1b80a8a31572146581f35108c0aefd45801e3e71c7888a8bc9eca58e`, run `01a1ac3c-1a6b-7da9-be9a-2dcaff9cc89a`, **COMPLETED** on `proffer-desktop-v1`. `stage_native_chatgpt_delta`, `register_native_chatgpt_delta` and `project_native_chatgpt_delta` each completed on `superindex` (scheduled events 5, 11 and 17). Fresh queue readback showed a Go Workflow poller and an Activity-only Superindex worker.
- The result was 23 conversations, 658 mapping nodes and 635 message parts, projection receipt `ab822db396849a65b74a05a29d8f356e078c206ed6bcaa30203b9e7100fb4dba`. Unity independently returned four external Delta registrations under `casevault.ai_chat_intake`: batch manifest `0538c722-51fd-4d8a-9906-38c69a3d2ffc`, conversations `47f26add-2e37-4766-bcfd-8e079fb859fb`, mapping nodes `ffd0b12e-0fe2-4881-a74a-0a709a7b0fed`, message parts `f09f1aa5-6791-4eda-ab5e-7e687cddfdf5`. The implementation chat reopened all four at Delta snapshot 1. The coordinator compared all 23 retained conversation envelopes to the exact original version.
- The Workbench Process action initiated this single run. The browser original-message link produced an error tab, while follow-up exact-source API requests returned the correct version and JSON pointer. [Coordination acceptance](COORDINATION-ACCEPTANCE-2026-11-05.md) records the separate browser gate.
- The latest Unity GET confirms `casevault.messaging_trial.normalized_messages` is still external Parquet, ID `8772902b-7ce5-4d9e-94b3-a17c9cb53b67`, and the trial schema still has zero volumes. The live Delta and source-volume proof applies to the native ChatGPT export.
