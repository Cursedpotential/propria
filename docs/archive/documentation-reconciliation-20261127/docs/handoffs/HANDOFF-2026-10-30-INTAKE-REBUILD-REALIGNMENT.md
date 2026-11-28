# HANDOFF: Intake rebuild realignment, 2026-10-30

> _Byline: Claude Code · Sonnet 5.5 · 2026-10-30_
> Paired with the plan: `docs/planning/workbench-rebuild-20261018/PLAN-INTAKE-WORKFLOW-20261030.md` (the plan holds requirements, phases and owner decisions; this file holds **state, evidence and how to pick up**). Facts are recorded here once; do not copy them into other docs.
> Status words used below: **source-only** (code exists, not run), **built-not-deployed**, **deployed**, **rejected**, **unresolved**, **UNVERIFIED** (claimed, no independent proof seen).

## 1. Read this first

- The owner's complaint is about the **workflow**, not the components: select/browse → compose a unit → process → **review and edit** → curate → search. The review/edit step was approved on 2026-10-18/24 and has never been built. Codex kept building screens and plumbing around it.
- Codex failure patterns seen in the record (do not repeat):
  1. Built separate surfaces (plain `/workspace`, `/datasets`, runner/atomic-tool pages) instead of mounting in the existing nine-card UI. A plain unit browser replaced the cards; the nine-card UI was restored at `b965602`.
  2. Dispatched agents to "reconcile" the wrong things (a 152-entry donor list, SurrealFS which is a library) instead of the *chosen* donors.
  3. Reported "done" from builds, 2xx responses and validation scopes, not owner-visible results.
  4. Left work uncommitted or on side branches, many cut from a base ~650 commits behind `main`.
  5. Rejected-flow carry-over: blank "name it and create a dataset" step shipped before browse-and-select existed.
- Nothing in this handoff is owner-approved. Section 6 lists what the owner must decide.

## 2. Where things stand (verified 2026-10-30 unless marked)

### Host: ovh-app (100.72.169.40), checked read-only ~19:40
- Up 17 days. Disk **91%** (43G of 50G, 4.4G free). RAM 7.7G total, ~1.9G available. Load had spiked to 15.7, now ~1.3.
- Big consumers: `/data/probata/volumes/tool-gateway/seal` 14G (purpose not identified; untouched); `config/workbench-migration-checks/sms-preview-20261011` 5.9G; `to_be_deleted/stopped-containers-20261023` 5G (owner-only deletion); metabase 0.8G; portal-editor 1.1G.
- Running (healthy): workbench (…20261030T192102), tool-runtime e1mshujml6bv8ldtoe8n7je0 (Brain/tool-runtime, up ~43 min at check, **so the Coolify STOP request did not take effect**), tool-runner, homepage, contextforge, litellm, superindex-canary, coolify-mcp, legal-*, authentik-*, metabase, filestash and others.
- 20:22 fix: swap was 4091/4095 MB. `dmesg` shows a global OOM kill at 19:09 of a 4.2 GB process (identity not proven; likely Brain). Stopped only the `brain` supervisor program inside tool-runtime; SBV and tools-facade stay up, container healthy, Workbench 200. Afterward: 2.7 GB RAM available, swap 3.08 GB. **Brain is not callable now, and any restart or redeploy of tool-runtime will start it again.** Docker build cache was cleared (6.1 GB by Docker's count), but free disk stayed at 4.4 GB; disk remains an owner decision.
- Cause of the outage is **inferred** (memory pressure from Brain worker loops during redeploys), not proven.
- Do not deploy the Brain launcher fix (`4fb333e48`, branch `codex/brain-runtime-20261030`) until the owner has dealt with disk and memory.

### Live product
- Workbench app `xjbuo6drbwjfby75lalk8bk7`, `https://workbench.tilapia-skilift.ts.net/workspace`: nine-card dark workspace restored, deployed source `b965602`. Codex's own authenticated browser check passed; proof exists only on the devbox and a local `.local/` screenshot, **not committed**. Not on `main`.
- DuckDB 2.0 server deployed (app `6xjiaoeqy5czdag6dkltdixr`, 11 templates); Workbench wiring pending.
- SurrealFS 0.2.0 deployed in Superindex containers; write/read-back pass; OpenList WebDAV `/SurrealFS` verified; not wired to parser output.
- RAGFlow chunk-reader card opens, `/api/datasets` 200, **no populated chunks verified**; `/api/context/categories` returned 404 at one check.
- Synapse backend projection deployed (two grounded assertions; no model extraction).
- Not deployed / not working: SurrealDB Studio portal (blocked, no official image), Dremio (never inspected), Timesketch, Neo4j explorer, Chonkie Activity, SBV streaming parser, review/edit stage, Brain wiring.

### `main` and the uncommitted working tree
- `main` HEAD `eb1aed59e` (10-30 13:11). Tree: 261 status entries (37 modified, 15 deleted, ~209 untracked). Branch list in section 4.
- **Keep (clear, small):** the 13 deleted `modules/Probata/probata/server/agents/*.py` Agno files. They are copied to `to_be_deleted/retired-agno-20261030/`, the retained `agents/tools/` wrappers still exist, and the owner said on 10-30 "Agno is dead." Also `modules/tool-runner/compose.yaml` + `domain_registry.json` + `PROCESSING-MCP.md` (adds `/processing/mcp`).
- **Unverified rebuild code (untracked, no tests in most dirs):** Intake `casebible_index/datasets` (18 files, 4223 lines), `investigation` (18 files, 2803), `projections/surrealfs_*.py`; Go `engine/datasets` (4 files, 772 lines), `engine/unitcontainers` (3, 551); Workbench `app/datasets`, `app/unit-workspace`, `components/context`, `components/units`, API `runtime/datasets.py`, `unit_catalog.py` (38 lines, thin), `context_reader.py`. No STUB/TODO/mock markers found, which is not proof of completeness.
- **Suspect edits:** `router.tsx` adds a separate `/workspace` route outside the desktop shell (the regression class the owner objected to); `test_gap008_graphiti_retirement.py` rewritten by 74 lines (check it was not loosened to pass); the `server/api/main.py` and `agents/__init__.py` edits are docstring-only.
- **Junk to quarantine (not delete):** `.pnpm-store/` (143 MB), `.local/` only after review (1.9 GB; **holds the owner's Oct 27 build kit at `.local/owner-buildkit-20261028/` and the restore screenshot, so do not move it wholesale**), `.opencode/`, `.agents/`, `skills-lock.json`, `twelvelabs-search/`, `video-sweep/`, empty file named `{{.Destination}}{{println}}{{end}}'`, ~150 `SUPERVISION-CHECKPOINT/OBSERVATION` files and `revisions/` snapshots under `docs/planning/workbench-rebuild-20261018/`.
- Git rule reminders: explicit-path staging only; never `git add -A`; quarantine under the owning repo's `to_be_deleted/`; only the owner deletes from quarantine.

## 3. Evidence stores: where the owner's words live

Search these, newest owner statement wins; Codex and Claude history count equally.

| Store | What it holds | Notes |
|---|---|---|
| Engram (MCP) | Owner/assistant text. Key convs: `conv_vzAuzfkBnPvVdpp7dG7i4` (10-28→30, 66 msgs), `conv_1NThjqJ8u8oYTRn1Dok2F` (donors, Dremio #27), `conv_JpvFMxKUh2_pA0GJW-ivq` (blueprint, midpoint workspace #11-20), `conv_Kuz6W8ttKIsulxOK5tqDN` = `conv_alj-12vRojaLm484pg_-M` (10-16 rejection), `conv_MSQ0E5siCjVJ9-5q_a6e1` (dashboard image), `conv_2eDhMiJt6nFhRbkdjki10`, `conv_HljLZnxEWHtmul7iLtqIu`, `conv_bSmhb4z1n_2rXMHNaEiU3` | Several owner lines are stored as third-person summaries, not verbatim |
| Codex `sessions/2026/10/<dd>/rollout-*.jsonl` | Owner prompts as `input_text`. Key sessions: `6e2994a4`, `6afbe6a4`, `4344ea1d`, `03b7c6c4`, `d43177b6`, `e4216629`, `57831689` | Skip sub-agents (`parent_thread_id`) |
| `~/.codex/thread_history_1.sqlite` + `state_5.sqlite` | Text for 19 top-level Oct 9-30 threads that have **no** rollout file (e.g. 10-11 G-series planning threads, 10-20 donor threads `802e12da`, 10-29 OIDC thread `b670b9a2`) | Most likely what the owner calls "Codex conversation history 2" |
| `~/.codex/archived_sessions/*.zst` | 64 rollout files for Oct 9-30 (5 sub-agents skipped), 498 owner messages, read 2026-10-30 with `zstandard` in a scratch venv | Almost no Intake/UI content. Mostly Claude-Code sessions imported into Codex (timestamps are import times: 10-15/16/17/19), memory-summarizer prompts, and terminal/plugin chores. Useful finds: 10-15 owner: Surreal "the last consumer… the analysis engine", data flows PG→Surreal, never Surreal→PG (since superseded by the 10-30 storage roles); 10-16 owner: wants a workflow "that won't eat up all of my usage" to scan dumps of transcripts and extract timelines and entities from his AI conversations. The 10-16 UI rejection is **not** here (it came from a ChatGPT project, see Engram `conv_Kuz6W8…`) |
| `~/.codex/.chatgpt-projects/` (32,464 files, 24 projects) and `memories*/` | ChatGPT project exports; Codex-derived summaries | **Not mined** |
| `~/.codex/history.jsonl` | Owner prompts | Ends 2026-09-09; no use for October |
| memsearch `~/.memsearch/memory/` | Daily notes, e.g. `2026-10-28.md`, handoffs | Collection `agent_session_memory_nemotron3` |
| Docstore | Governed notes/decisions | Not re-queried in full this session; one hosted record: flags on context-first, single case identity |
| Claude logs (`~/.claude/projects/*/*.jsonl`) | Prior Claude sessions | The DuckDB query used here failed (`~*` unsupported); use `regexp_matches()` |

## 4. Branch and worktree inventory (git, 2026-10-30)

"Ahead/behind" is against `main` `eb1aed59e`. Nothing below is merged except the three empty leftovers.

**Empty leftovers (ahead 0, safe to remove with `git worktree remove` after owner OK):** `superindex-repair-7d4c2c`, `consolidate-20261026`, `wb-activity-results-20261026`.

**Close to current main (behind ≤ 12):**
- `codex/logical-units-20261030` (38 ahead): Surreal logical-unit catalog + browser, Go Temporal registration; 61 files. Latest pick-up in worktree `logical-units-20261030` (`POST /context/unit-catalog/commands/register`, workflow `IntakeUnitWorkflow`).
- `codex/pivot-surrealfs-runtime-20261028` (38): SurrealFS runtime, WebDAV, merges synapse-backend; 88 files.
- `codex/propria-pivot-h04-takeover-20261027` (6), `codex/propria-surrealfs-unit-projection-20261027` (4): accepted units → SurrealFS.
- `codex/duckdb-callers-r4-20261030` (9, behind 664): SBV publication/attachment validation; latest `14de95b46`.
- `codex/duckdb-upstream-integration-20261030` (8): LiteLLM routing of jev scripts.
- `codex/homepage-services-20261029` (12), `integration/intake-probata-baseline-20261026` (9, docs), `fix/intake-superindex-boundary-20261027` (2), `codex/surreal-upgrade-20261028` (14, docs), `codex/engram-memsearch-sync-20261028` (1), `codex/duckdb-service-operations-20261030` (7, donor-reconciliation docs).

**Cut from an old base (behind 650+, high merge cost):** `placement-home-picker` (26 ahead, native dataset workflow), `wb-sbv-messaging` (20, SBV reader + Surreal/Neo4j investigation readers), `wb-unit-workspace-20261028` (25; folder name ≠ branch `codex/wb-surrealfs-desktop-20261028`), `wb-native-metadata-release` (18, 199 files / +161,850), `wb-contact-mapping` (2), `contextforge-access` (1), `mcp-short-routes` (3).

**Branches without a worktree (names only, contents not diffed):** `origin/codex/unified-intake-backend-20261030` (41 ahead), `datasets-backend(-r4)-20261030` (40), `synapse-backend-20261030` (39), `unified-intake-workbench-20261030` (30; deployed commits `872ed1a`, `b965602`), `datasets-workbench-r4-20261030` (26), `workspace-dashboard-20261029` (24), `wb-message-reader-20261028` (21), `wb-unit-workspace-20261028` (19), `retire-agno-20261030` (12), `portkey-hosted-prep-20261026` (11), `librechat-litellm-cutover-20261028` (8), `brain-runtime-20261030` (8), `processing-mcp-20261030` (5), `datasets-worker(-r4)-20261030`, `intake-ragflow-checkpoint-20261030` (3, latest commit `9fc68a9f`), `synapse-worker-20261030`, `surreal-kv-prepared-20261030`. The untracked datasets/unit code on `main` likely came from the `datasets-*`/`unified-intake-*`/`synapse-*` families; confirm by diff before trusting.

## 5. Donor register (chosen donors only; full table in the plan)

Source of truth for disposition: `docs/planning/donor-reconciliation-20261029/CHOSEN-DONORS-20261030.md` and `INVENTORY.json` (155 entries). `DONOR-OWNERSHIP.csv` (127 rows) still reads "not newly integrated" on 122 rows. SBV appears twice in older lists (legacy-102 + later-SBV); treat as one donor.

- RAGFlow (retained pin `bcbfc676…`): chunk/dataset UI components adapted; backend not adopted.
- SBV fork: viewer for all message platforms; streaming SMS parse + SurrealFS attachment sink not done.
- Timesketch (core fork; owner 2026-10-18, 10-24): source only.
- Neo4j explorer (U16): source only; conflicts with newest storage-role decision.
- Dremio: owner-selected for Spaces/virtual datasets; never inspected.
- Chonkie: selected 2026-10-21; proposed only.
- Retab/Extend: unaudited.
- INITE Brain (pin `5ee96b15…`), Taro (pin `5dbe31de`), Synapse (`e0be1ca5`), SurrealFS (`0b031af1`), DuckDB 2.0.
- Chunk-viewer app: **name appears nowhere** in the repo; owner said it is for *viewing* chunks only.

## 6. Open conflicts and owner decisions

Lettered options with defaults are in the plan, section 7 (D1-D10). Conflicts found in the record:

1. RAGFlow "manages datasets" (handoff line 7) vs "not a second source/unit authority; datasets code not the approved path" (handoff line 51; `RECONCILED-DONOR-ROUTES`).
2. Graph: resolved by the owner 2026-10-30 (plan D5). All data, including graph and vectors, in SurrealDB; test it first; a Kuzu edge projection is possible later. The 10-24 corrections and U16 brief are stale on this point.
3. PostgreSQL: resolved by the owner 2026-10-30 (plan D6). Unit membership and ownership live in the index and catalog; anything that comes from the contents (identities, claims, contacts, entities, extractions and their corrections) is data and lives in SurrealDB; receipts and status stay in PostgreSQL. The donor README's "tentatively reopened" wording and `RECONCILED-DONOR-ROUTES` are stale on this point and still need conforming.
4. Brain described as a deployed service vs "do not import now; separate service/store."
5. SurrealFS: audit says selective transplant; owner says install as supplied.
6. Studio: Docker portal wanted, then Kasm package accepted; two stances.
7. Chonkie default vs `neural_distilbert` config still defaulted as of 10-21.
8. `Synapse` AI MVP wants model extraction; deployed projection is not that.
9. The three donor counts (127 / 155 / "157") do not reconcile.

## 7. Proof gaps (do not repeat these claims as true)

- Nine-card restore: proof lives on the devbox and in `.local/`, not in the repo.
- Dremio decision: no verbatim owner text in the repo; Engram `conv_1NThjq…` #27 only.
- Fresh hosted chunks: zero verified; `freshHostedChunksVerified` is false in the chunks release note.
- Served reader test used a validation actor on a retained validation scope, not owner-case enrollment.
- Unified workspace browser journey, whole-unit placement, canonical processing, canonical chunks and RAGFlow parity: **UNVERIFIED**.
- `source_placement_unit_containers.sql` is a draft, "do not apply."
- Docstore indexing of six donor-reconciliation sources failed (`WorkerExitedBeforeReceipt`); published ≠ searchable.
- Two Python tests in the unified-intake handoff were not run.

## 8. First actions for the next session

1. **Owner decisions needed before building:** disk/memory (what is `tool-gateway/seal`?), then D1, D2, D3, D4, D9 from the plan.
2. **Finish the research gaps:** mine `.chatgpt-projects` (the Oct 16 UI rejection and original donor discussion came from there) and `memories*` for the unresolved chunk-viewer name; script for reading `.zst` archives is in the session scratchpad (`zst_owner.py`, uses `zstandard`); re-run the Claude-log search with `regexp_matches()`; read the unread donor-reconciliation files (DEVBOX-ACCESS, FREE-PLACEMENT-REPORT, WORKTREE-RECONCILIATION, DONOR-BASELINE-152).
3. **Triage the tree** with the owner: commit keepers by explicit path, quarantine junk, decide branch consolidation (plan D9).
4. **Then restructure the pipeline (plan Phase 1) before anything else** (owner 2026-10-30). The current pipeline writes normalized data to PostgreSQL, against the D6 boundary. Phase 3 (review + edit) is the point of Intake, but it depends on this; do not start UI or donor work before Phase 1 has owner-accepted live proof.
5. Docstore: record this handoff and the plan through the governed tools after the owner approves them; re-index only through the supported source-plan/apply workflow.

## 9. Do-not list

- Do not start a new page, app or container for any capability; mount in the nine cards.
- Do not "reconcile" libraries or the 152-entry baseline; reconcile the chosen donors only.
- Do not use hashing/custody/approval gates in ingestion; do not promote anything to evidence.
- Do not restore old data into the fresh scope; do not back-fill.
- Do not deploy the Brain or restart heavy services while ovh-app disk/memory are tight.
- Do not stage broadly, reset, clean, stash or delete concurrent work.
- Do not claim done without a read-back the owner can repeat.
