# Plan for CHAT-INFRA — AI-chat processing infrastructure (containers → Brain → recollections & events)

> **Spec:** `docs/planning/unity-conversion-20261109/CHAT-CONTEXT.md` (owner rulings), findings in `BRAIN-DEEP-DIVE.md` and `CHAT-CONTEXT-RECON.md` beside it, container model in `CONTAINER-MODEL.md` · **Target branch:** `main` (owner rule: everything deploys from main) · **For executors:** complete steps in order unless a step is marked **parallel**; do not proceed past a step until its **Verify** passes; do not edit files not listed in Affected Code.
>
> _Byline: Claude Code · Opus 5.5 · 2026-11-11_
>
> **Amended 2026-11-11 14:05 (owner rulings 13:38–13:57):** MVP goal set; Steps 15–17 added (OpenAPI + ContextForge agent endpoint, Workbench cards fed by the Brain, analysis stage); Step 11 deferred from the MVP; Step 12 runner choice put to the owner.

## MVP goal (today, 2026-11-11)

**Goal:** one real AI-chat package — in one real container Container Studio created from the owner's ChatGPT export — goes extract (existing decoders) → Chonkie chunks → Brain (`brain-extract` route) → stamped, and every resulting fact reads back with provenance to its turn, chunk, package and container. The owner reviews that output (plan Step 13). **Done when** the owner has seen the pilot conversation's extracted recollections and events with their provenance and approved or adjusted the pack.

**Not in today's MVP:** SurrealFS exposure (6b), the exclusion classifier (11), card wiring (16), ContextForge registration (15), the analysis store (17), the extended `ai_chat` v0.2 pack (the pilot runs on v0.1 and will under-extract events; its output and the v0.2 draft go to the owner together), the 10-conversation sizing run (14).

**Fallback:** if Container Studio's document store (Steps 2–6) and the Brain deploy (Steps 9–10) are not both verified by 18:00 EST, today's result is plan Phase 1 alone (a working Brain proven on a test document) and the pilot moves to the next session.

## What This Changes

After this plan runs, the owner's AI-chat history flows through one durable pipeline. Container Studio finds the AI-chat exports, packages them and catalogs them into AI-chat containers; a batch process then reads each conversation out of its container, skips only coding/programming conversations and ones with no personal or historical content, and sends everything else through the Brain. The Brain extracts every personal recollection and every event, with the date as stated, the people, the place, and a pointer back to the exact place in the conversation, so later comparisons have a complete baseline. Before that, the Brain is made runnable: it stops masking phone numbers and emails, sends model calls through the shared model proxy, gets its own clean database namespace, keeps every candidate it produces, and runs from the main branch under a memory limit. Everything produced is context; nothing becomes evidence until the owner promotes it, and behavior labels are applied on top of the complete set later, never as a filter.

## Execution Status

_This section is owned by `execute`, not `plan-the-work` — `plan-the-work` writes it once, verbatim, as part of the initial skeleton, and never edits it again. Everything below is written for whichever session runs `execute` against this plan._

**Mode:** Subagent-Driven — dispatch a fresh subagent per step (via the Agent tool), reviewed between steps. (Owner, 13:36: "have an agent go and make the correction to the container studio while you have another agent build out the brain"; the two lanes run concurrently because their file sets are disjoint.)

**Progress:** Step 1 of 18 complete. Update this line immediately after each step's Verify passes.

**Out-of-order completions:** Step 8 done and verified (commit `3a9e23c18`; launcher 6/6, fork jest 104/104) ahead of Steps 2–7. **In flight:** Steps 2–6b (studio-docstore agent), Steps 9–10 (brain-build agent). Each is validated by the orchestrating session against live state before Progress advances.

## Open Questions & Blockers

- **Owner veto window:** Brain host, extract route and chunking proceed on the recommended assumptions in the Decision Log unless the owner overrides them before Steps 9 and 12.
- **Blocker for running (not for building):** PLAN-v2 records "Container Studio status: not done and not tested. No real containers are built until it is." Step 7 builds the first real AI-chat containers and therefore waits on the owner's go after Steps 4–6 prove Container Studio on test data.
- **Not this plan:** recollection-to-message matching (message search returns 503), Timesketch view, claims (P6), v4 upgrade, Brain rename.

## Decision Log

| Question | Gap Type | Answer |
| --- | --- | --- |
| Package unit for an AI-chat export: conversation = package (record range) vs export file = package? | Scope boundary | Owner, 11:22: "Packages are discovered and put into containers in the Studio; processing looks in containers for packages to work." The unit is Container Studio's call, not processing's. Processing works whatever packages Studio puts in containers; today Studio's `ai_chat` detector makes one package per conversation. |
| Brain host: ovh-files vs ovh-app? | Missing prerequisite | Not answered; proceeding with the recommended assumption (ovh-files: ~13 GiB available, 8 cores, same host as surreal-case). Owner may veto before Step 9. |
| Extract route: document vs mention? | Approach | Not answered; proceeding with the recommended assumption (document route, `mode:'sync'`, turn headers). Owner may veto before Step 12. |
| Chunking for the first batch: Brain chunks vs Chonkie topic chunks? | Approach | Owner, 13:53: parsing follows the ELT process with the Go/Python extractors (DuckDB for text, the other extractors for everything else), and Chonkie chunks before the Brain. Step 12 renders Chonkie chunks (sized under the Brain's 12K-char chunk, package/container identity in `meta`) and posts them; the Brain does not chunk whole conversations. |
| (Owner statement, 11:24) Container storage shape | Data / migration | "Containers will be doc stores in surreal with nested packages exposed both through the db and surrealfs." SurrealFS projection is now in scope (Step 6b). Nesting shape ruled C by the owner at 13:11 ("Go: ovh-files, C"): package records, read back nested through the container (and exposed nested in SurrealFS); Steps 2–6 follow it. |
| Brain host (confirmed) | Missing prerequisite | Owner, 13:11: ovh-files, as its own Coolify app. |
| Batch runner for today's pilot (Step 12): pilot runner today vs Temporal first? | Sequencing / rollout | Owner, 14:22: pilot runner today — the five activity-shaped units (select, read, chunk, extract, stamp) run detached on ovh-files, streaming; the Go Temporal wrap is the next step. |
| First real container (Step 7): one AI-chat container from `consignatio/vault/v1/transcript/mattsalem85/conversations.json` (1.41 MB) once the document store is verified? | Missing prerequisite | Owner, 14:22: yes, that one export; catalog only, nothing moves. |
| Drop the Brain's old `analysis.brain_*` databases and analysis-namespace Brain users once `brain` is verified? | Data / migration | Owner, 14:22: yes. |
| Brain model route while Nemotron Ultra returns garbage through LiteLLM (probed 2026-11-11 ~13:55) | Approach | Owner, 13:57: option B — a dedicated LiteLLM route `brain-extract`, on nemotron-fast (Nemotron 3.5 Lightning 30B; correct strict JSON in ~1 s) now, moved back to Ultra when healthy, without touching `default` or other callers. Launcher accepts `default` and `brain-extract` only. Extraction quality on the smaller model is checked in the Step 13 pilot. |

## Goal

The Brain (fork `modules/Probata/probata/modules/forks/inite-brain`, launcher in `deploy/docker/tool-runtime/`) runs from `main` in a clean `brain` namespace on surreal-case with redaction off, LiteLLM `default` as its model route, candidate retention disabled, and the `ai_chat` pack extended (v0.2.0) to extract recollections, dated events, actors, places and episode-level behavior hypotheses. Container Studio writes AI-chat containers and packages into the document model (`container`, `package`, `tag`/`tagged` in `container_studio.workspace`), each package tagged and carrying `extract_scope` and `brain_processed_at`. A Go Temporal workflow registered on the proffer worker selects unstamped in-scope AI-chat packages, renders each conversation with per-turn headers, posts it to the Brain's document route synchronously with container/package identity in `meta`, and stamps the package. Spec: `docs/planning/unity-conversion-20261109/CHAT-CONTEXT.md`.

## Requirement Summary

| | |
| --- | --- |
| **Business goal** | A complete, source-linked record of the owner's personal recollections and events from his AI chats, as the baseline for the conflict/behavior timeline and later corroboration against the message corpus. |
| **In scope** | Commit in-flight work and the backup receipt; Container Studio document model (Doc-2..Doc-5) with tags; AI-chat discovery/packaging/cataloging into containers; Brain made runnable and deployed from main; `ai_chat` pack extension; conversation-level exclusion; Temporal batch with per-package stamp; one-conversation pilot and a 10-conversation sizing run, reviewed by the owner. |
| **Out of scope** | Recollection-to-message matching, Timesketch view, claims, evidence promotion, v4 upgrade, Doc-6 (retire old rows), Brain/Docstore renames, LangChain ingest. (Doc-7, the SurrealFS projection, moved in scope by the owner's 11:24 ruling — Step 6b.) |
| **Assumptions** | (1) Testing follows the repo's LIVE ONLY policy (`~/.claude/AGENTS.md`, `modules/Probata/probata/AGENTS.md`): each step's proof is a live read-back on the real service with test data purged; existing unit suites are run as regression only, and no planning-phase red test files or stubs are written (the owner stopped execution and asked for a plan). (2) Model calls go through LiteLLM `default` (owner rule 2026-10-31) — not a question. (3) Redaction is turned off (owner hard rule 2026-11-01) — not a question. (4) Entity types gain `person`, `organization`, `event`, `document`, `account` (needed for "all recollections and events"; deep-dive O2 default). (5) Candidates commit in the same call, no review gate (context-first rule, no approval gate). (6) The behavior labels use SD-064's 20-row table as the operational spec and SD-065's restrictions, with `MERGED_behavior_seed.md` as vocabulary. (7) The Temporal workflow lives in the Go engine and registers on the proffer worker, because the Go engine owns ingestion orchestration (root `AGENTS.md`) and no Python Temporal worker runs. (8) The Brain namespace is named `brain` until the owner renames the Brain. (9) dev-resources donors (Context_Analysis_Suite/Chat_Parser_App, _project_dirs_loose/pasted_content) are consulted for prompt and schema ideas only; nothing from dev-resources is committed or quoted into repo files. |

## Approach

**Container Studio is the only door in.** The owner ruled that Container Studio discovers, packages and catalogs, and that context is pulled from containers. The pipeline therefore never lists buckets or reads exports on its own; it reads conversations through Container Studio's packages and reader, so every extracted record carries container and package identity from the start.

**Finish the document model before feeding the Brain.** The batch selects and stamps package documents, so packages must be documents (Doc-2 copies existing rows; Doc-3 makes detection write documents; Doc-4 switches reads; Doc-5 pins membership history). Tags (owner ruling B) are attached at creation as graph edges so the Brain and the graph share record identities.

**Make the Brain safe and runnable before installing anything.** It currently masks identifiers, calls a hard-coded provider, hard-codes its namespace, deletes candidates after 30 days, and is deployed from a branch. Each is a small, separate change on `main`, proven by its own read-back, then one deploy under a memory limit on the host with headroom.

**Extract everything, label later.** The exclusion is conversation-level and conservative: only coding/programming and no-personal-content conversations are skipped, mixed or uncertain ones are extracted. Behavior hypotheses are predicates on episodes from the same pass, never filters and never person-level labels, applied with the same definitions to every party, and cooperation/repair are extracted too.

**One durable workflow, atomic steps.** Select, read, render, extract and stamp are separate activities so each retries alone; the stamp is written only after the Brain returns a document ID, so a crash re-posts and the Brain's content-hash dedupe makes it a no-op. Batch state is the per-package stamp (owner ruling), never a cursor or changefeed.

Rejected: LangChain ingest (no container identity, no Temporal durability, bypasses the Brain); the Brain's background queue (triage leaves events unread, runs outside Temporal); reviving the dead Python `entity_event_activities` lane (dead worker, retired model).

## Affected Code

### `propria` (single repo, root `E:/AI_Workspace/Projects/Propria`)

| File | Change | Summary |
| --- | --- | --- |
| `modules/Consignatio/ContainerStudio/src/propria_containerkit/workspace.py` | Modify | Tag DDL (done, uncommitted); `migrate_rows()` (Doc-2); package fields `kind`, `extract_scope`, `brain_processed_at`, `brain_document_ids` |
| `modules/Consignatio/ContainerStudio/src/propria_containerkit/catalog.py`, `storage.py`, `engine.py` | Modify | Doc-3/Doc-4: detection writes and reads documents; tags created at container creation |
| `modules/Consignatio/ContainerStudio/src/propria_containerkit/membership.py` | Modify | Doc-5: membership revisions link to package documents |
| `modules/Consignatio/ContainerStudio/src/propria_containerkit/surrealfs_projection.py` | New | Step 6b: write SurrealFS `file` rows exposing each container and its nested packages |
| `modules/Consignatio/ContainerStudio/src/propria_containerkit/detectors/ai_chat.py`, `providers/ai_chat/` | Modify | Package unit per Decision Q1; emit platform/ai-chat/context tags |
| `modules/Probata/probata/server/analysis/lane_classifier.py` | Modify | Conversation-level roll-up function for the exclusion rule (reuse its platform/personal_history lanes) |
| `modules/Probata/probata/modules/forks/inite-brain/src/ingest/ingest-utils.ts` | Modify | `PII_REDACTION_ENABLED` setting, default off → pass-through |
| `modules/Probata/probata/modules/forks/inite-brain/src/common/env-validation.ts` | Modify | Validate the redaction setting; allow `CANDIDATE_RETENTION_DAYS=0` meaning never delete |
| `modules/Probata/probata/modules/forks/inite-brain/src/documents/candidate-sweeper.service.ts` | Modify | Skip deletion when retention is 0 |
| `modules/Probata/probata/modules/forks/inite-brain/src/ai/extractor-internals/types.ts` | Modify | Entity types + `person`, `organization`, `event`, `document`, `account` |
| `modules/Probata/probata/modules/forks/inite-brain/src/db/migrations/<next>_entity_types.surql` | New | Redefine the `knowledge_entity.type` ASSERT to the widened list |
| `modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json` | Modify | v0.2.0: recollection, event, actor, place, date-as-stated, behavior-hypothesis predicates, few-shot fixtures |
| `modules/Probata/probata/deploy/docker/tool-runtime/brain_start.py` | Modify | Namespace from env (drop the `analysis` check, :44-45); LiteLLM base URL + key file + `default` model (:55-71); `CHAT_ROUTE_NLI_ENABLED=false` |
| `modules/Probata/probata/deploy/docker/tool-runtime/test_brain_runtime.py` | Modify | Cover the new launcher checks |
| `modules/Probata/probata/scripts/brain_runtime_bootstrap.py` | Modify | Namespace parameter instead of hard-coded `analysis` (:46-70) |
| `modules/Probata/probata/deploy/tool-runtime.yaml` (or a new Brain compose per Decision Q2) | Modify / New | Memory limit; `BRAIN_SURREALDB_NAMESPACE=brain`; LiteLLM env; host per Q2 |
| `modules/Probata/probata/modules/engine/aichatbatch/` (workflow, activities) | New | `AIChatBrainBatchWorkflow`: select → read → render → extract → stamp |
| `modules/Probata/probata/modules/engine/profferworker/ai_chat_batch.go` | New | Register the workflow and activities on the proffer worker |
| `modules/Probata/probata/deploy/proffer-worker.yaml` | Modify | Env for the Brain endpoint and Container Studio read endpoint |
| `docs/receipts/2026-11-11-surreal-case-full-export.md` | New | Backup receipt |
| `docs/planning/unity-conversion-20261109/{CHAT-CONTEXT.md, CHAT-CONTEXT-RECON.md}` | Modify / New | Rulings and recon (uncommitted today) |

**Indirect impact:** Container Studio web UI and the Workbench assembly pane read containers (Doc-4 switches their reads); the tool-runtime container also serves 58 other tools, so a Brain memory problem there affects them (mitigated by Q2); `server/tools/brain.py` wrapper callers (`brain.remember`) see the new namespace; Find-5 search is unaffected.

## Codebase Gaps

- No conversation-level exclusion exists; `lane_classifier.py` classifies chunks only.
- The `package` document has no `kind`, `extract_scope`, `brain_processed_at` or `brain_document_ids` fields.
- The Brain has no field for container/package except `source_document.meta`, and search cannot filter on it (accepted; identity rides in `meta`).
- The Brain has no person/event/document entity types and no behavior-hypothesis vocabulary in `ai_chat`.
- No Temporal workflow reads from Container Studio; no HTTP read endpoint for a package's record range is confirmed deployed (Step 10 verifies or adds one).
- Retry behavior of `/v1/ingest/document` after a mid-request failure is unread (deep-dive §7.1); Step 12 tests it.
- The deployed tool-runtime runs branch commit `323387f67`, not `main`.

## Risks

| Risk | Severity | Mitigation | Residual severity |
| --- | --- | --- | --- |
| Brain exhausts host memory again (turned off 11-05 for this) | High | Memory limit in compose; host with headroom (Q2); idle and one-extraction memory recorded in Step 9 | Med |
| Assistant turns attributed to the owner | High | Turn headers carry role; pilot check "no assistant turn attributed to the owner" in Step 13 | Med |
| Exclusion drops personal history | High | Conservative rule (exclude only coding-dominant with zero personal signal; uncertain → include); excluded list with reasons shown to owner in Step 11 | Low |
| Container Studio untested; real containers built too early | Med | Steps 4–6 prove on test data; Step 7 waits for owner go | Low |
| Extraction cost/time on long conversations (≈3 model calls per 12K chunk) | Med | 10-conversation sizing run before the full batch; per-run size cap set from measurements | Med |
| LiteLLM `default` does not honour strict JSON schema | Med | Strict-JSON probe in Step 9 before any real run | Low |
| Behavior labels read as diagnoses | Med | SD-065 restrictions written into pack guidance; predicates are episode-level hypotheses; symmetric | Low |
| Doc-3/Doc-4 break the live Container Studio UI | Med | Counts-equal proof (Doc-2) and UI read-back before old rows are touched; Doc-6 out of scope | Low |

**Overall risk (before mitigations):** High
**Overall risk (after mitigations):** High — four rows keep a Medium residual.

Deployment order: Container Studio (Doc steps) → Brain launcher/fork changes → Brain deploy → proffer worker with the new workflow. Rollback: Brain — set `BRAIN_RUNTIME_ENABLED=false` and redeploy (state is in its own `brain` namespace, droppable); Container Studio — old `cs_*` tables stay untouched through this plan; workflow — unregistered by redeploying the previous worker commit. The full backup taken 2026-11-11 (`b2:salem-data/db_backups/surrealdb/surreal-case-full-20261111/`) covers every database.

### Phasing alternative

Phase 1 alone (Steps 1–3 and 8–9): commit the in-flight work and make the Brain runnable and proven on a test document, with no containers built and no batch. This lowers risk to Medium and gives the owner a working Brain to inspect before Container Studio and the batch are touched.

## Pre-flight

- [ ] On `main`, pulled (`git pull --ff-only`)
- [ ] Engine builds: `cd modules/Probata/probata/modules/engine && go build ./... && go vet ./...`
- [ ] Container Studio suite baseline recorded: `cd modules/Consignatio/ContainerStudio && pytest -q` (known env drift: desktop surrealdb 3.0.0b8 vs pin 3.0.0b10 gives 2 failures + 27 errors — record, do not chase)
- [ ] Brain fork unit suite baseline: `cd modules/Probata/probata/modules/forks/inite-brain && pnpm install --frozen-lockfile && pnpm test` (run where the fork's toolchain is available; record the baseline)
- [ ] Backup verified: done 2026-11-11 (11 databases, 15,264,885,965 bytes, each byte-matched in B2)
- [ ] Owner veto window passed for Brain host, extract route, chunking (Decision Log)

## Steps

### Step 1 — Commit in-flight work and the backup receipt

- **Files:** `modules/Consignatio/ContainerStudio/src/propria_containerkit/workspace.py`, `docs/planning/unity-conversion-20261109/CHAT-CONTEXT.md`, `docs/planning/unity-conversion-20261109/CHAT-CONTEXT-RECON.md`, `docs/receipts/2026-11-11-surreal-case-full-export.md`, `make-it-work/CHAT-INFRA-plan.md`
- **Depends on:** none
- **Can run in parallel with:** none

**What to do:** Re-run the tag probe adding one case that the 11:05 run conflated: `RELATE container:x->tagged->tag:y SET source='t', sneaky=1` must be refused for the undeclared field. Write the backup receipt (per-database bytes from `/home/ubuntu/surreal_export_20261111.log` on ovh-files, B2 path, streaming method, DONE line), then remove the server-side log and script after the receipt holds their content. Commit the five paths by explicit path and push.

**Verify:** `git status` clean for those paths; the extra-field probe prints REFUSED; receipt lists 11 databases summing to 15,264,885,965 bytes.

**Tests:** Exempt — documentation and an already-verified DDL; the live probe is the check.

### Step 2 — Doc-2: copy existing container/package rows into documents

- **Files:** `modules/Consignatio/ContainerStudio/src/propria_containerkit/workspace.py`
- **Depends on:** Step 1
- **Can run in parallel with:** Step 8

**What to do:** Add `migrate_rows()` per `CONTAINER-MODEL.md` §6: copy every `cs_container` row to `container` and every `cs_package` row to `package` with stable record IDs derived from the existing IDs, `where_it_is` and `members` mapped as §1 describes; idempotent (re-run writes nothing new); old tables untouched. Add the package fields `kind` (string), `extract_scope` (option<object> FLEXIBLE: decision, reason, at), `brain_processed_at` (option<datetime>), `brain_document_ids` (array<string> DEFAULT []) to `DOCUMENT_DDL`.

**Verify:** live on `container_studio.workspace`: `count(container) = count(cs_container)` (58 today) and `count(package) = count(cs_package)` (1,312 today); second run changes neither; `cs_*` counts unchanged.

**Tests:** `modules/Consignatio/ContainerStudio/tests/` regression baseline via `pytest -q` (record pre-existing env failures); live counts read-back is the progression proof.

### Step 3 — Doc-3 and Doc-4: detection writes documents, reads switch, tags at creation

- **Files:** `catalog.py`, `storage.py`, `engine.py`, `workspace.py` (Container Studio)
- **Depends on:** Step 2
- **Can run in parallel with:** Step 8

**What to do:** `save_report()` writes `container`/`package` documents (plus the `cs_*` rows it writes today, until Doc-6). Container creation creates `tag:<slug>` nodes and `tagged` edges with `source='creation'` for the container's kind and platform. `container_view`, `list_packages` and the roster read documents.

**Verify:** a detect run on a throwaway test folder lands documents with tags (`SELECT ->tagged->tag.label FROM container:<id>`), the Container Studio UI lists them, test rows purged.

**Tests:** Container Studio `pytest -q` regression; live detect read-back.

### Step 4 — Doc-5: membership revisions point at package documents

- **Files:** `membership.py` (Container Studio)
- **Depends on:** Step 3

**What to do:** Membership commit records reference `package` documents; revisions/placement logic otherwise untouched.

**Verify:** one membership commit on test data reads back with a `package:` record link; test rows purged.

**Tests:** `tests/test_membership*.py` regression; live read-back.

### Step 5 — AI-chat packages land in containers with tags and kind

- **Files:** `detectors/ai_chat.py`, `providers/ai_chat/` (Container Studio)
- **Depends on:** Step 3

**What to do:** Keep Container Studio's existing package unit (owner 11:22: Studio discovers packages and puts them in containers; processing does not decide the unit). Every AI-chat package written as a document gets `kind='ai_conversation'`, `identity.context_only=true`, and `tagged` edges to `ai-chat`, `<platform>`, `context`. The conversation's record range stays the locator (`json:/[i]`, `zip:/<member>#json:/[i]`, `lines:a-b`).

**Verify:** on a copy of one small ChatGPT export in a test location, the detector produces the expected package count with tags and locators; purge.

**Tests:** `tests/test_ai_chat_detector.py` regression + extended for kind/tags.

### Step 6 — Container Studio reads one conversation by package

- **Files:** `reader.py` / `api.py` (Container Studio)
- **Depends on:** Step 5

**What to do:** Confirm or add one read route: given a `package` ID, return the conversation's turns (`role`, `at`, `text`, ordinal) by resolving its record range through the SourceReader. Read-only, bounded.

**Verify:** the route returns the turns of one test package; turn count equals the source's message count for that conversation.

**Tests:** live route call; Container Studio `pytest -q` regression.

### Step 6b — SurrealFS exposure of containers and nested packages

- **Files:** `modules/Consignatio/ContainerStudio/src/propria_containerkit/workspace.py` (projection), Container Studio SurrealFS writer (new module beside `publisher.py`)
- **Depends on:** Steps 2–6 and the nesting-shape ruling

**What to do:** Per the owner's 11:24 ruling, every container is browsable in SurrealFS as a directory `/containers/<ctr_id>/` with one entry per nested package (`/containers/<ctr_id>/<package_id>/`) and the package's manifest/members; the same container and packages are readable through the database. SurrealFS is one `file` table with a `parent` record link and a computed `path` (it does not project arbitrary tables), so exposure writes `file` rows that reference the container/package record IDs and are rewritten when packages change. Read-only for processing.

**Verify:** `ls /containers/<test_ctr>/` through SurrealFS lists the same packages a database read of that container returns, with matching IDs; test rows purged.

**Tests:** live read-back through SurrealFS and SurrealQL; Container Studio `pytest -q` regression.

### Step 7 — Build the real AI-chat containers (owner go required)

- **Files:** none (operation)
- **Depends on:** Steps 4–6 verified, owner go

**What to do:** Run Container Studio discovery over the owner's AI-chat exports; it packages and catalogs them into `containers/ai-chats/<platform>/`. Report counts and bytes per platform to the owner before any move or consolidation.

**Verify:** container and package counts per platform read back; Unity registration read back; nothing moved.

**Tests:** Exempt — operation; counts read-back is the check.

### Step 8 — Brain code fixes on main (no deploy)

- **Files:** `ingest-utils.ts`, `env-validation.ts`, `candidate-sweeper.service.ts`, `types.ts`, new migration, `brain_start.py`, `test_brain_runtime.py`, `brain_runtime_bootstrap.py`
- **Depends on:** Step 1
- **Can run in parallel with:** Steps 2–7

**What to do:** (a) `PII_REDACTION_ENABLED` (default `false`) — `redactPiiWithReport` returns input unchanged with an empty report when off. (b) `CANDIDATE_RETENTION_DAYS=0` accepted, sweeper skips deletion. (c) Entity types widened; new migration redefines the `knowledge_entity.type` ASSERT. (d) Launcher: namespace from `SURREALDB_NAMESPACE` with no hard-coded value; model route `OPENAI_BASE_URL=http://100.72.169.40:4110/v1`, key from a mounted secret file, model `default`; `CHAT_ROUTE_NLI_ENABLED=false`. (e) Bootstrap takes the namespace as a parameter.

**Verify:** fork unit suite and `test_brain_runtime.py` pass at or above the Pre-flight baseline; diff committed to `main` and pushed.

**Tests:** `pnpm test` (fork, regression + new cases for the redaction switch and retention 0); `python -m pytest -q deploy/docker/tool-runtime/test_brain_runtime.py`.

### Step 9 — Deploy the Brain from main under a memory limit

- **Files:** compose per Q2 (`deploy/tool-runtime.yaml` or a Brain compose), Coolify env
- **Depends on:** Step 8

**What to do:** Create namespace `brain` with `brain_deployer`/`brain_caller` via the bootstrap script; set env (`BRAIN_SURREALDB_NAMESPACE=brain`, LiteLLM settings, `PII_REDACTION_ENABLED=false`, `CANDIDATE_RETENTION_DAYS=0`, `BRAIN_RUNTIME_ENABLED=true`); memory limit in compose; push, then deploy from `main` (deploy checks out at queue time — push first).

**Verify:** running container's `SOURCE_COMMIT` equals `main` HEAD; `/brain/ready` returns ready; a test document with a phone number and email reads back unmasked; one strict-JSON extraction through LiteLLM succeeds; idle and one-extraction memory recorded under the limit; test rows purged.

**Tests:** Exempt from unit tests — deployment; the live read-backs above are the checks.

### Step 10 — Extend and install the AI-chat pack (owner reviews the spec first)

- **Files:** `packs/ai-chat.pack.json`
- **Depends on:** Step 9

**What to do:** v0.2.0 adds predicates and guidance for: personal recollection (speaker's own account), event (what happened, date or range as stated, temporal precision, actors, place), relation between people, and episode-level behavior hypotheses taken from SD-064's table (including DARVO-like, reality destabilization, commitment/withdrawal cycles, child-contact interference, communication restriction, cooperation, repair) with SD-065's restrictions written into the guidance (no person labels, no intent or diagnosis inference, symmetric). Few-shot fixtures from synthetic text. Owner reviews the predicate list before install; then `POST /v1/admin/packs` and `POST /v1/admin/packs/ai_chat/eval`.

**Verify:** `domain_pack` row reads back with version 0.2.0 and checksum; eval fixtures pass.

**Tests:** pack eval (`/v1/admin/packs/ai_chat/eval`); fork `pnpm test` regression.

### Step 11 — Conversation-level exclusion (deferred from the MVP: the pilot uses owner-selected packages)

- **Files:** `modules/Probata/probata/server/analysis/lane_classifier.py`, Container Studio `workspace.py` (field writes)
- **Depends on:** Step 7

**What to do:** Add a conversation roll-up over the existing lanes: exclude only when the platform (coding) lane dominates and the personal_history lane has zero signal, or when there is no personal or historical content at all; anything mixed or uncertain is `include`. Write `extract_scope {decision, reason, at}` on each AI-chat package.

**Verify:** run over the real AI-chat packages; owner reviews the excluded list (titles + reasons) before the batch runs.

**Tests:** existing lane-classifier tests as regression; live run output is the check.

### Step 12 — Temporal batch workflow

- **Files:** `modules/engine/aichatbatch/` (new), `modules/engine/profferworker/ai_chat_batch.go` (new), `deploy/proffer-worker.yaml`
- **Depends on:** Steps 6, 9, 10, 11

**What to do:** `AIChatBrainBatchWorkflow(limit)` with activities: `SelectUnprocessed` (looks in containers for packages to work, per the owner's 11:22 ruling: packages inside AI-chat containers with `kind='ai_conversation'`, `extract_scope.decision='include'`, `brain_processed_at` NONE); `ReadConversation` (Step 6 route, existing decoders); `ChunkConversation` (Chonkie via the registry tools `chunking.chonkie-*`, owner 13:53: each chunk under the Brain's 12,000-character chunk, a header per turn `[#n · date · role]` inside the text, thinking omitted, chunk ordinal kept); `BrainIngestDocument` (`mode:'sync'`, `meta {container_id, package_id, source_version, generation_id}`, heartbeat on a timer, timeout sized from Step 13); `StampProcessed` (only after a document ID returns). Concurrency at or below the Brain's 8-call semaphore. Every activity carries a docstring (repo rule).

**Verify:** `go build ./... && go vet ./...`; worker deploys from `main`; a run over 1 test package stamps it, a second run posts nothing, a forced re-post deduplicates; a mid-request failure retry outcome recorded.

**Tests:** `go test ./aichatbatch/... ./profferworker/...` (Temporal test environment for workflow ordering, real Brain for the live run).

### Step 13 — Pilot: one conversation, owner review

- **Files:** none (operation)
- **Depends on:** Step 12

**What to do:** Run the workflow on one real personal conversation. Read back every fact with `GET /v1/facts/:id/provenance` to its turns.

**Verify:** no assistant turn attributed to the owner; recollections and events carry dates as stated and source turns; owner reviews the output and approves or adjusts the pack.

**Tests:** Exempt — operation; owner review is the check.

### Step 14 — Sizing run: 10 conversations, then set the batch cap

- **Files:** `deploy/proffer-worker.yaml` (cap setting)
- **Depends on:** Step 13 approved

**What to do:** Run 10 conversations of mixed size; record model calls, wall time, failures, memory, dropped-fact counts; set the per-run size cap and activity timeout from those numbers. The full batch is a separate owner go.

**Verify:** the 10 are stamped; numbers recorded in a receipt `docs/receipts/2026-11-<dd>-ai-chat-batch-sizing.md`.

**Tests:** Exempt — operation.

### Step 15 — Agent endpoint: OpenAPI specs registered in ContextForge as MCP

- **Files:** ContextForge gateway registration (no repo file unless its config is tracked — locate first); `modules/Probata/probata/server/studio/` (`/v1/studio/openapi.json`, built in Steps 3–6 by the studio-docstore agent)
- **Depends on:** Steps 6, 9

**What to do:** Register the Brain's OpenAPI spec (live route reported by the brain-build agent) and Container Studio's tailnet spec (`/v1/studio/openapi.json`) in ContextForge so agents call them as MCP tools (owner 13:38). Read-only Studio routes go first; agent **writes** (approve, start processing) wait on the owner's auth decision (URGENT-TODO item "Agent write access").

**Verify:** a ContextForge MCP call lists and invokes one read tool from each spec (e.g. Brain search, Studio package read) end to end from the tailnet.

**Tests:** Exempt — gateway registration; the live MCP call is the check.

### Step 16 — Workbench cards fed by the Brain

- **Files:** `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/` (the cards the brain-build agent's mapping report names), Workbench API client
- **Depends on:** Steps 9, 10, 13

**What to do:** Per the owner (13:40–13:46): the Brain stores, the cards read. Wire Claims & Knowledge, the Context workbench, the Knowledge workbench, the Timeline (time-scale display; the context → analysis approval step is its one interaction) and the Graph tab to the Brain endpoints named in the brain-build agent's card-mapping report; each domain pack may fill its own card. Interactions call the Brain. No fabricated data; empty cards say so. Use the donors `docs/DONORS.md` assigns (anti-knockoff rule: PART with an `UPSTREAM.json` pin, never a reduced imitation): Timeline = Timesketch fork Option B (React vis-timeline over SurrealDB, analyzers as Activities); Claims & Knowledge = INITE Brain whole; chunk viewing in the Context workbench = the RAGFlow panels already in `workbench/web/src/app/datasets`.

**Verify:** each card renders real Brain data for the pilot package, checked on a VPS/CI headless browser (never the owner's desktop); approve from the Timeline changes the item's stage through the Brain.

**Tests:** `cd modules/Probata/probata/modules/workbench/web && npm run lint && npm run build && npm run smoke`.

### Step 17 — Analysis stage (after the MVP)

- **Files:** to be designed
- **Depends on:** Step 13

**What to do:** Build the owner's three-stage model (13:47–13:57): ingest → context (all); owner approval → analysis, a separate filtered store receiving copies — chunks may move, each carrying package/container links — where the full graph, cross-referencing and agent work happen (agents may be hand-rolled, not the Brain; the donor register assigns investigation to **Synapse**, PART as Activities, and **Taro**, PART as an Investigate action — the natural analysis-stage agents); second approval → evidence, which always receives the whole package traced to its container and original file. Design points to settle with the owner first: analysis store's own stable schema, identity map across copies, bulk approval by package selection, analysis backed up as precious.

**Verify:** defined with the design.

**Tests:** defined with the design.

## Test Plan

| Scenario | Type | File / command |
| --- | --- | --- |
| Tag edge refuses undeclared field (Step 1) | Live | tag probe on `container_studio.workspace` |
| Doc-2 counts equal and idempotent (Step 2) | Live | count read-back |
| Detect writes tagged documents (Step 3) | Live + pytest regression | `pytest -q` (ContainerStudio) |
| AI-chat detector kind/tags/locators (Step 5) | Unit + live | `pytest -q tests/test_ai_chat_detector.py` |
| Package read route returns turns (Step 6) | Live | route call on a test package |
| Redaction off, retention 0, widened types (Step 8) | Unit | `pnpm test` (fork); `pytest -q deploy/docker/tool-runtime/test_brain_runtime.py` |
| Brain ready, unmasked, LiteLLM strict JSON (Step 9) | Live | `/brain/ready`, document read-back, extraction call |
| Pack eval passes (Step 10) | Live | `/v1/admin/packs/ai_chat/eval` |
| Exclusion conservative (Step 11) | Live | excluded list reviewed by owner |
| Workflow stamp, skip, dedupe, retry (Step 12) | Go test + live | `go test ./aichatbatch/...`; live run |
| No assistant turn attributed to owner (Step 13) | Live | provenance read-back |

**AC traceability:**

| Acceptance criterion | Test scenario |
| --- | --- |
| Context pulled from containers; Container Studio discovers/packages/catalogs | Steps 3, 5, 6, 7 |
| Every personal recollection and event extracted | Steps 10, 13 |
| Only coding/non-personal conversations excluded | Step 11 |
| Permanent stores; per-row stamp | Steps 2, 12 |
| Temporal-wrapped | Step 12 |
| Context until promotion | Steps 5, 10 (context_only, no evidence path) |
| No redaction; full names | Step 9 |

## Definition of Done

- [ ] All ACs mapped to implementation + tests
- [ ] Test suite passes at or above the recorded baselines (no new failures)
- [ ] Type-check / build / lint pass (`go vet`, fork lint, ruff on touched Python)
- [ ] All **Verify** checkpoints green
- [ ] Every step's **Tests:** field resolved
- [ ] Decision Log complete (package unit ruled; host, route, chunking confirmed or overridden)
- [ ] Logging and error handling at the activity layer (each activity returns a clear error naming what to fix)
- [ ] Security reviewed: secrets via mounted files only, never in env values printed or committed
- [ ] Backward compatibility: `cs_*` tables untouched; `brain.remember` callers point at the new namespace
- [ ] DB migration documented (Doc-2, Brain entity-type migration, `brain` namespace)
- [ ] Rollback approach documented (Risks section)
- [ ] Deployment order followed: Container Studio → Brain → proffer worker
