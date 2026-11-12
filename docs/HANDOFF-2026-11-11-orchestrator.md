# Handoff: Propria orchestrator session, 2026-11-11 (cut at 23:58 EST)

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 23:58 EST. Operational checkpoint for the next session. No secrets are written here: only variable names and file paths._

## 1. CURRENT OBJECTIVE

**Original goal** (owner, morning of 11-11): a functional MVP. One real AI-chat package goes Container Studio container → decoders → Chonkie → Brain (`brain-extract`) → stamp. Every fact reads back to its turn, chunk, package and container, and Matt reviews it.

**What the day became:** fixing the infrastructure under that goal. In flight or approved:

- **Container Studio:**
  - no auto-creation of containers or packages;
  - the detectors suggest, Matt selects;
  - detection runs only when Matt starts it;
  - agents propose create/adopt, and Matt approves.
- **The platform store** in `propria.platform`, per `docs/planning/unity-conversion-20261109/PLATFORM-STORE-SPEC.md`.
- **The bucket layout:** `vault/` (done) and `archive/` (planned); system folders are left alone.
- **The Keycloak cutover** (Keycloak replaces Authentik).
- **LiteLLM** with all decision, free, low-cost, NIM and Ollama models, added live through the admin API.
- **The decision-model test** for a split, tiered extraction design.
- **Brain quality:** purge the test rows; move `brain-extract` to a stronger model.
- **The SurrealDB daily backup fix.**
- **The master task list:** `modules/Consignatio/docs/URGENT-TODO.md`, "Master list, 2026-11-11 23:45".

**The pilot is blocked.** It needs a container Matt created or approved and a package he adopted; 0 containers have been created so far. Pilot runner Gate A has passed. Gates B and C have not run.

## 2. NON-NEGOTIABLE REQUIREMENTS

The owner's rulings are in `docs/planning/unity-conversion-20261109/CHAT-CONTEXT.md` (16:29–23:17).

**Containers and candidates**
- **"The detectors suggest. THEM I select them."** (22:52–22:55)
  - "WE. HAVE. NO. FUCKING. CONTAINERS YET."
  - Candidates are always called candidates, never containers.
  - Candidates live only in the candidate tables (`candidate_container` and `candidate_package`, in Container Studio's database).
  - The platform `container` and `package` tables hold only containers Matt created or approved and packages Matt adopted. The database refuses any other row.
  - Candidates don't come along into the store until they are adopted.
- **Detection only when Matt starts it** (22:59): "Studio shouldn't be detecting until I point it at a root to detect. Or send it on a search for a particular pattern."
- **An agent route with a human in the loop** (23:31):
  - An agent proposes create or adopt.
  - Matt approves after reading the containers, packages and contents, with a fingerprint of exactly what he reviewed.
  - The record is `approved_by='matt'`.
- **Only adopted packages in created containers are processed** (16:36). A container doesn't have to be sealed, consolidated or moved first.
- **A one-off file goes into a container first** (16:37).
- **Consolidate button** (18:39–18:40):
  - it lives in the container view and can be used at any time;
  - it moves every adopted package's files into the container's home;
  - it NEVER recreates parent folders above a package's root;
  - each file is verified before its old copy is removed;
  - a source tree is removed only if the move emptied it completely ("If anything is remaining, it stays").
- **Unapproved compression or repackaging must be found and stopped** (16:41).

**Bucket and storage**
- **Three areas: vault, archive, system** (18:30–21:42).
  - `vault/` = `propria-vault/` (with `landing/` for uploads) + `propria-containers/`.
  - `archive/` = everything else, as is: `consignatio/` (casevault stays unorganized: "Leave that where the fuck it's at") and `propria/`.
  - **System folders stay where they are, along with their Unity registrations and everything that depends on them:** `server-staging`, `db_backups`, `server-archives`, `cleanup-archive`, `superindex`, `validation` ("leave them the fuck alone").
  - Two working Unity volumes, both external: `vault` and `archive`.
  - The archive is cataloged and searchable. Studio searches the archive and creates containers in the vault.
- **Uploads go to `vault/propria-vault/landing/`** (21:11–21:15). Today's three exports reach `propria-vault` by consolidation (18:36).
- **B2 `salem-data` keeps every version** (no lifecycle rule). A delete leaves a hidden version, so nothing needs copying to another bucket first (21:16). Matt clears hidden versions himself. Never delete by versionId.
- **Studio reaches the whole bucket.** No per-prefix mount apps (17:34–18:27; 11-09: "the external should really just be the whole fucking B-2 drive").
- **Moves go through OpenList or rclone,** whichever is better. Look services up in Coolify, not with docker commands.
- **The Superindex is retired** (22:11). The catalog is Unity `casevault.index.files` (Delta, at `propria/unity/files`).

**Auth, models, design**
- **Keycloak replaces Authentik** (11-09 plan; confirmed 23:17). Agent writes go through a Keycloak service-account token (23:08 "IDC" → option A).
- **Embedders** (23:38–23:41): "We use the Nemo models."
  - Primary text: `nvidia/nemotron-3.5-embed-1b`.
  - Primary multimodal: `nvidia/llama-nemotron-embed-vl-1b-v2:free`.
  - Voyage and Jina are alternatives (Matt has credits on both).
  - "Don't use mistral."
- **LiteLLM** (22:35–23:10): add every decision, free and low-cost model, every usable NIM model and every Ollama Cloud model, live through the admin API, with no redeploy. Prune dead routes. The never-glm rule covers glm-5.1 only.
- **Decision models**: lean into them.
  - Matt's picks: Clef, Span-02, Span-01 (free), Solar Decide, Morph Reflex, Parallel Decisions Fast (free), Perplexity Decider V1.2.
  - "DROP TEV".
  - Clairic is interesting for extraction.
- **Split extraction system** (22:18):
  - created works from AI chats (legal drafts, letters, emails, documents);
  - legal strategy;
  - relationship and personal history;
  - events and recollections;
  - sentiment, timelines, graphs;
  - code left behind;
  - messaging leans heavily on decision models to keep 8½ years affordable.

  Brain option (a) ("probably a"). The router starts zero-shot and Matt corrects it. Reuse the earlier attempts.
- **The graph:** the analysis stage is a full graph in its own database. The context stage is the Brain's own knowledge graph (23:56 clarification).

**Standing rules**
- **"You need to confirm things before you start fucking doing things."** (21:41) Say what you're about to do and wait for a yes, doc edits included, unless it's already approved.
- **Nothing runs on the desktop,** above all no corpus processing.
- **No mutating docker commands;** a hook blocks them, and you never route around it.
- **Push before deploy;** deploy from `main` only.
- **Explicit-path staging only;** never stash, reset or `add -A`.
- **Never print secrets.** Regex-parse `~/.secrets`; never `source` it.
- **Byline every file.**
- **Commit trailer:** `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Doc drift:** remove superseded text outright; no strikethrough.
- **Retired words:** unit, accept, seal, kit, mark.
- **No redaction;** full names.
- **Count and size first** before any data move.
- **Context, never evidence.**

## 3. CURRENT STATE

### COMPLETED AND VERIFIED

- **vault/ move.**
  - 138 objects moved server-side (`propria-vault` 136, `propria-containers` 2). The SHA-1 manifests match; 0 remain at the old paths.
  - `vault/propria-vault/landing/.keep` created.
  - Unity: the old `containers` and `vault` registrations replaced by `casevault.placement.vault` at `s3://salem-data/vault` (id `991183b2-1582-424a-b405-5fbe363fcd69`).
  - Code re-pointed in `192f0b51f`.
  - Tests: Studio 301 passed; Brain launcher 11/11; 8 Intake failures, all a pre-existing `mem://` engine problem.
  - Platform API and Brain redeployed on `192f0b51f`; constants and `/ready` checked live.
- **casevault mount and scan root** (`edb2c23b1`, `d2eea3ced`).
  - Read-write, with the VFS write cache.
  - Inside platform-api: casevault 15 entries, vault-v1 1,336.
  - Write and delete through the mount tested.
- **Three exports uploaded to `b2:salem-data/consignatio/casevault/`,** sha256 verified on read-back. They are NOT containers: creation was blocked by the Authentik check.
  - Claude export: `data-cf793237-…-batch-0000.zip`, 23,762,634 B, `8fd4fa4e…cd6c`, intact, `conversations.json` 103.6 MB.
  - `TikTok_Data_1784290577.zip`: 6,636 B, real data.
  - Perplexity-like `user_data_export_2026-08-06…/`: JSON 16,572,178 B + ZIP 7,336 B.
- **Bucket inventory:** 1,541,919 objects, 2,694.8 GB.
  - Listing at `b2:salem-data/server-staging/ovh-files/inventory-20261111/salem-data-listing.tsv.gz`.
  - Receipt `docs/receipts/2026-11-11-b2-bucket-inventory.md` (`a5fc15cff`).
  - The `archive/` move would be 839,115 objects, 2,510.9 GB.
- **Brain deployed.**
  - `/ready` true.
  - Old databases dropped and backed up to `b2:…/db_backups/surrealdb/brain-old-drop-20261111/`.
  - Base `http://100.91.190.107:8096`; Coolify `gqvp41flx6eri9ltcvdbu32o`; tenant `context`; ns `brain`.
  - Keys in `/data/probata/secrets/brain-runtime/credentials.json` (use the admin key).
  - Evals 10/22 on Lightning.
- **0173 gate allowlisted** (`db9602f9e`).
- **Pilot runner Gate A** (`6b6a2e33c`, `89cf066ee`; 24 tests pass).
- **LiteLLM:**
  - `99b9b301d`: 6 decision routes;
  - `fd18c941e`: 46 routes added live, plus `sync_from_live.py` and `db_models.json`, verified free of keys.
- **New OpenRouter key** saved in `~/.secrets/probata.env` `OPENROUTER_API_KEY` (length 73, sha prefix `63db694d`). The old one is kept as `OPENROUTER_API_KEY_PREVIOUS`.
- **Model probes** (`max_tokens` 6000):
  - Super 3.5 VL gave correct SurrealQL in about 10 s;
  - Ultra and Lightning gave wrong SurrealQL;
  - Super 3 and Nano 3 return 404 on our account.

  LiteLLM itself is fine.
- **Docs:**
  - CHAT-CONTEXT rulings, last `238b957df`;
  - SPLIT-EXTRACTION-DESIGN `ebf0668db`;
  - PLATFORM-STORE-SPEC `94c6b98cf`;
  - ANALYSIS-STAGE-GRAPH-DESIGN `f7900d677`;
  - URGENT-TODO master list `b98e6269a`.
- **Restored from git:** `vestigia/ops/load_geo_enrichment.py` and `workbench/api/app/service/proffer_admission_repair.py`. The other 13 deletions were judged not needed and left uncommitted.

### IMPLEMENTED BUT NOT VERIFIED (agent reports only)
- LiteLLM `4d7e204be`: 53 dead NIM routes pruned, 22 Ollama routes added, 798 routes, `OLLAMA_API_KEY` set, one restart.
- The Studio stage-marker work (`30612b7d4`, `68945157c`); studio-fix supersedes it.

### IN PROGRESS (background agents; continue with SendMessage by name)

| Agent | Task |
|---|---|
| **backup-fix** | Fix `surreal-intake-backup` (Coolify `uxi5cmgxztxwq3gfbse4drgv`): the credential file, retention by run-folder name, streaming. Run once and write receipt `docs/receipts/2026-11-11-surreal-backup-fix.md`. The 11-11 run failed with `no_namespaces`; the last good run is `20261110T071555Z`. |
| **studio-fix** | Candidates only, with no `migrate_rows` / `_mirror_*` from detectors. No automatic detection. Retire legacy Accept. Retired words out of the screens. Propose/approve routes. Redeploy platform-api. |
| **store-build** | M1–M3: probe in a cancelled transaction; `modules/Consignatio/ContainerStudio/schema/platform_store.surql` applied to `propria.platform`; logins; a `proposal` table with `approved_by='matt'`. Receipt `docs/receipts/2026-11-11-platform-store-m1-m3.md`. |
| **litellm-load** | The new OpenRouter key into service `rikoni2ph5wcyv4zfedj0yve` with one restart. Embedder routes and labels (primary text and multimodal; Voyage and Jina). No Mistral embedders. Sync and commit. |
| **keycloak-cutover** | oauth2-proxy forward auth. `workbench/api/app/runtime/auth.py` accepts Keycloak. The agent service-account client. Apps moved. A click-test list. STOP before removing Authentik. |
| **decision-test** | On the devbox: the AI-chat router on about 150 turns with Opus reference labels; Solar Decide whole-day on the six disputed stretches; the Span-02/Clef gate and the self-insult trap. Matt's picks plus baselines, no Tev, stop above $10. Scorecard HTML in `docs/receipts/jev-eval/`. |
| **brain-build** | Purge the test rows. Move `brain-extract` live to Super 3.5 VL or Ultra with a large `max_tokens`. Rerun the evals. |

### PLANNED (approved 23:32 "the rest is approved"; full detail in the URGENT-TODO master list)
- Doc drift: AGENTS.md (volumes, Superindex retired, Keycloak), CONTAINER-MODEL, Studio README/UNIT_API, ADR-0101 markers, CHAT-INFRA progress. Do it after studio-fix and store-build.
- Whole-bucket Studio access through the rclone volume plugin on ovh-app. Its config `/var/lib/docker-plugins/rclone/config/rclone.conf` has only `[r2]`; add `[b2]`. Then retire `vault-v1-mount-ovh-app` (`bw29n3jnopmtwosz7iqcduzm`).
- Consolidation rewrite, plus the Consolidate button.
- A Unity reader replacing `SuperindexCatalog`.
- Retire duplicate flows H3–H5. Move `CaseVaultStore` out of Intake first.
- Store migration M5–M10.
- The `archive/` move plan for sign-off, then the move, then the Unity `archive` volume.
- Test Clairic on `/api/alpha/extractions`.
- A decisions-endpoint path in LiteLLM (D-P/D-F routes 400 on chat/completions).
- Three timed-out NIM routes (gpt-oss-20b, glm-5.3-flash, nemoguard-8b).
- The split-extraction build, after Matt marks up the design.
- The pilot.

### NEEDS MATT
- Keycloak click-tests, then a yes to remove Authentik.
- Mark up `SPLIT-EXTRACTION-DESIGN.md`.
- Store `thinking` text or not.
- Analysis namespace: `analysis.graph` or `propria.analysis`.
- The pilot needs a container and an adopted package.
- Front-door LangChain agent (design section 7): 7a + 7b, or 7c. Not answered.

## 4. REFERENCES

**Repo:** `E:/AI_Workspace/Projects/Propria`, `main`, `Cursedpotential/propria`.

**Docs**
- `docs/planning/unity-conversion-20261109/{CHAT-CONTEXT, PLATFORM-STORE-SPEC, SPLIT-EXTRACTION-DESIGN, ANALYSIS-STAGE-GRAPH-DESIGN, CONTAINER-MODEL}.md`
- `make-it-work/CHAT-INFRA-plan.md`
- `docs/planning/2026-11-09-keycloak-replaces-authentik.md`

**Decision-model history:** `modules/Probata/probata/docs/receipts/jev-eval/RUNLOG.md`.
- On 10-26: Clef 43/63, Mercury 43, Span-02 39, d1-ultra 39, Opus 40.
- All catch overt hostility; all miss subtle tension.
- Harness: `scripts/jev_eval/` (`litellm_decisions.py`, `phase1_reviewed_sweep.py`, `block_review_llm.py`). Devbox: `/data/probata/volumes/devbox/home/jev-eval`.
- Also: `HANDOFF-2026-09-23-jev-tier1-eval.md`; `G17-AI-WORK-PRODUCT-ADOPTION.md`; `server/analysis/ai_content.py`.

**Hosts**
- **surreal-case:** `100.91.190.107:8473` (v3.3.4). Admin `propria_admin`; password only at ovh-files `/root/.secrets/surreal-case-propria-admin.pass`. Reach it with ssh `ovh-files-ts` and `sudo python3`.
- **ovh-app:** `ssh -i ~/.ssh/ovh root@100.72.169.40`.
- **Platform API:** Coolify `rz41wqhpjfh1rj796ixvjhfs`, `:8000/health`, about 2 minutes to start.
- **LiteLLM:** `100.72.169.40:4110`.
  - `store_model_in_db` true; `DATABASE_URL` set.
  - Admin API `/model/new|update|delete|info`.
  - `LITELLM_MASTER_KEY` comes from the container env, held in memory only.
  - Tracked files: `modules/Probata/probata/deploy/litellm-model-gateway/{config.json, db_models.json, render_compose.py, sync_from_live.py}`.
  - Client key: ovh-app `/data/probata/secrets/search/litellm-key`.
- **Unity:** `100.91.190.107:8078/api/2.1/unity-catalog`.
- **OpenList:** ovh-files `:5244`; root's rclone remote `openlist:b2/salem-data/`. On ovh-files, the `ubuntu` user's rclone has a `b2:` remote.
- **Desktop rclone:** `C:/Users/matts/scoop/shims/rclone.exe`, config `C:/Users/matts/scoop/apps/rclone/current/rclone.conf`.
- **Coolify CLI:** `C:/Users/matts/.local/bin/coolify.exe`, context `propria`.

**Candidates:** `container_studio.workspace`. Studio's DDL is in `src/propria_containerkit/workspace.py` DOCUMENT_DDL. `propria.platform` is being built.

**ChatGPT candidates**
- `ctr_ce405002f085564dda10ea90` (mattsalem85, 23 conversations)
- `ctr_62bb02978920cfe7e6a83ae3` (salenma)
- `ctr_b87840501c5a3685d6b48770` (`export_2025-12-20_hash.zip`)

## 5. DECISIONS (approved unless noted otherwise)

- **The store:** per PLATFORM-STORE-SPEC section 0, items D1–D12.
- **Bucket layout:** as in section 2.
- **Agent access:** Keycloak token; agents propose, Matt approves.
- **Decision models:** they are the Tier-1 gate and router; subtle calls go to a reasoning model or Matt.
- **Rejected:**
  - per-prefix mount apps, including a casevault app of its own (Matt: "I did not approve this");
  - Superindex discovery;
  - Mistral embeddings;
  - Tev.
- **NOT ruled:** the LangChain front door.

## 6. DO-NOT-REPEAT

- **Never call candidates "containers".** The Doc-2 `migrate_rows` copy caused the auto-creation.
- **Redeploying the mount app killed live FUSE mounts** ("transport endpoint is not connected"). platform-api needs a restart after a remount. The fix is the whole-bucket volume plugin.
- **No corpus decoding on the desktop.**
- **Probe models with enough `max_tokens`.** The 1,500-token cap faked failures.
- **Use LiteLLM's admin API, not redeploys.**
- **Confirm before acting;** several tool calls were interrupted for this.
- **Authentik is being replaced by Keycloak.**
- **The backup was broken,** with retention deleting the previous run.
- **The TikTok ZIP is real data,** not a stub.
- **A fork session claimed an approval Matt never gave.** Verify such claims.
- **Owner history:** Jev over-reads tension; Lightning can't do block review; single-message labels destroy context; a 30-minute silence rule breaks conversations.
- **Known defects:**
  - D-P/D-F routes fail on chat/completions;
  - OpenRouter Mistral embedders return 402 (Matt is checking OpenRouter);
  - 3 NIM routes time out;
  - the casevault VFS write cache stages locally (not ruled on).

## 7. TECHNICAL DETAILS (studio-reconcile, code at `192f0b51f`)

- `workspace.py:1521-1525`: legacy Accept refuses created containers and uses `selection=='keep'`.
- `placement.py`:
  - `:54-55` refuses sources outside `consignatio/`;
  - `:46-52` requires a pinned b2/s3 source;
  - `:56-59` destination = home + full path, so it rebuilds parent chains;
  - it only copies.
- Intake `container_move.py:227-237` deletes by `versionId`.
- `container_placement_activities.py:75-78` posts to `/api/studio` without identity and gets 403.
- `server/studio/accept.py:279-285` takes a self-asserted subject.
- `catalog.py:200-299` holds `SuperindexCatalog`.
- `CS_SUPERINDEX_PREFIXES_JSON` feeds previews and turns: rename it, don't drop it.
- Go `superindex/container_placement.go:99-103` forces the `superindex` queue.
- Workbench auth is in `modules/Probata/probata/modules/workbench/api/app/runtime/auth.py:118-215`.

**Store findings**
- One outlier package: `pkg_a9ae9f59cb35225c3e2b8eee`, 53,547 members.
- Member lists disagree: 72,485 vs 72,005.
- System users bypass PERMISSIONS.
- Record links can't cross databases (inferred). The analysis stage therefore copies what it needs.

**Pilot details:** Brain at `100.91.190.107:8096`, admin key, tenant `context`. The Studio route shape will change after studio-fix and store-build.

**Re-packaging evidence:** `consignatio/vault/v1/transcript/mattsalem85/conversations.json` (1,410,610 B) and `conversations.zip` (577,939 B) carry the same mtime, 2026-04-14 20:36:53. The same pattern appears in `salenma`.

## 8. OPEN QUESTIONS

- **Front door:** a LangChain agent as the front door, with Temporal running the batches?
- **`thinking` text:** store it or not?
- **Analysis namespace.**
- **The VFS write cache:** an allowed exception?
- **Package folder name** in the container's home.
- **Triage Keep/Exclude:** does it survive?
- **Pruning:** do sidecar files count as "files left"?
- **Unity `casevault.index.files`:** does it have a version column? Unknown.
- **The re-zipped `conversations.zip`:** who made it? Unknown.

## 9. RESUMPTION PLAN

1. **Wait for the agent notifications; don't poll.** Verify each one against git and live state before ticking URGENT-TODO.
   - **backup-fix:** a new B2 run with `failed=0`, ≥31 databases, sha256 recorded, and the 11-10 run kept.
   - **studio-fix:**
     - `/v1/studio/documents/containers` returns 0;
     - candidate routes return 58;
     - the Accept routes return 404;
     - nothing detects on startup;
     - `SOURCE_COMMIT` matches.
   - **store-build:** the refusals quoted; `INFO FOR DB` matches the `.surql` file; logins work; the `proposal` table exists.
   - **litellm-load:** key sha prefix `63db694d`; the OpenRouter and D-P routes answer; the embedder labels and dimensions; no Mistral embed routes; `sync --check` passes.
   - **keycloak-cutover:** relay the click-test list to Matt. No Authentik removal without his yes.
   - **decision-test:** present the scorecard.
   - **brain-build:** purge counts, evals, and the model chosen.
2. **Then, telling Matt before each:** M5–M7, the volume plugin, consolidation, the Unity reader, retiring the duplicate flows.
3. **Doc drift.**
4. **The `archive/` move plan,** for sign-off.
5. **The pilot.** Matt creates or approves a container and adopts a package; Gate B on his go; then Gate C on his go.

## 10. LAST REQUESTS

- "Save that fucking handoff." This file answers it.
- Before that: "ready for compact"; "ok" after the graph clarification (23:56); "yes"; "go resend both" (done); the to-do list (done, `b98e6269a`); the embedder rulings (relayed); the OpenRouter key (saved and relayed).

## 11. RESUME HERE

- **Objective:** land the approved infrastructure, then run the AI-chat pilot on a package Matt adopts.
- **Most important constraint:** confirm before acting on anything not already approved. Candidates are never containers. Nothing processes on the desktop. No mutating docker commands. No secrets printed.
- **Next action:** verify each background agent's report as it arrives, then update URGENT-TODO.
- **Mistake to avoid:** acting first or mislabeling. Don't redeploy shared services when an API exists. Don't touch the system folders or Authentik without Matt's yes.
