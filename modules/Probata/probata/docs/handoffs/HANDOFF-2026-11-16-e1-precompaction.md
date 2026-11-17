# PRE-COMPACTION HANDOFF — E1 engine build and first live run (2026-11-16, ~22:30 EST)

> _Byline: Claude Code · Opus 5.5 · 2026-11-16._ Session 874cc2e7 ("App planning handoff"), Propria monorepo `E:\AI_Workspace\Projects\Propria`, branch `main`. Supersedes, as the continuation entry point, the shorter `HANDOFF-2026-11-16-e1-deploy-first-run.md` (same folder, commit `e4da09cbe`; still accurate, less detail). Coverage: this conversation since the last compaction (~08:30–22:30 EST) plus the compacted summary of 2026-11-15/16 night work; earlier detail exists only in that summary and in the session transcript `C:\Users\matts\.claude\projects\E--AI-Workspace-Projects-Propria\874cc2e7-7754-4393-a2a3-90f328e1f9f3.jsonl`.

## A. START HERE — continuation brief

- **Project:** Propria — Matt Salem's platform for his custody case (Salem v. Kinzel). Turns his files (SMS backups, AI chats, Facebook, Takeout, GPS) into reviewed context, then analysis, then evidence. Today's work: E1 — one Go/Temporal engine (proffer-worker) processing adopted packages with Matt's review pauses.
- **What Matt needs now:** processing real data with him approving each step; nothing moved or renamed; agents start flows but container creation, package membership and the final commit are his.
- **Stage:** E1 is deployed live. First live run on the `chatgpt` package is waiting at **P1** (metadata review). One defect in that run (P1 dates from the B2 copy) is being fixed by builder `datesfix` (running, code only). The suspected text mojibake was a false alarm: a read-only probe of all 225 records found correct UTF-8 (0 mojibake fields, 156 proper U+2014/U+2019); the garbling was the Windows console decoding curl output (22:30).
- **Latest user request:** a pre-compaction handoff (this file) saved to the doc stores and Engram, verified. A prior Engram write was interrupted by Matt (22:26) and its landing is unverified.
- **In progress:** builder `datesfix` (agent id `a293872e87da2de49`, background); Codex (separate app, A2A `agent-pid11196`, `http://127.0.0.1:5821`) fixing front-end cards per a quality review.
- **Most important settled decisions:** one Go engine with child-process steps; engine = langchaingo agent that runs the whole process; nothing moves yet; files never renamed; detectors only detect; Superindex is dead; search is one Unity-based module; Surreal DDL reviewed before commit; prove live on real data, no throwaway.
- **Highest-risk gotchas:** never redeploy `superindex` (`f12skzwshwp85b1k4lbgm0pp`); never kill `codex.exe`/ChatGPT processes; SurrealDB 4.0.1 rejects datetimes from SDK 3.0.0b10 (stamp server-side); never read records/data into your own context (use aggregates); ask before `--apply` (rescan) — approval was given then work was stopped.
- **Immediate next action:** verify whether the interrupted Engram append landed in `conv_X-QQmtKiywxvEYoU5v0vB`; then wait for `datesfix`, deploy it, restart the chatgpt P1 stage, send Codex the refreshed run, ask Matt about the rescan apply.
- **Do not:** move/copy/rename files; apply the rescan or submit the SMS proposal without asking again; start new builders without need; reopen the one-engine / naming / staging decisions.

## B. Purpose, scope, success criteria

- **Problem:** Matt has terabytes of case material; agents previously split files, built parallel systems, and lost his decisions. He needs one engine that keeps files whole, processes only what he adopts, and stops at his approvals.
- **Explicit requirements (Matt's words, 2026-11-16):** "I WANT ONE ENGINE" (09:32); "Go is supposed to work in concert and wrap the Python processes to keep it memory safe" (09:33); "I want that agent to run the whole process" (10:35); "You should be able to start a flow. Just container creation, package membership and final commit to stores stops at me" (11:13); "Everything is viewable as it processes" (11:15); "reject should be restartable if its conditions are corrected" (11:16); "No throwaway … If it's right then it's two birds one stone. Wrong, we try again" (11:17); "NOTHING SHOULD BE MOVED YET" (11:22); "You don't rename the files. You make the folder you are creating for the package" (11:24); "The packaging and container is to prevent agents from ripping apart my files" (11:24).
- **Her messages scope (22:20):** "just get things detected. Get the information recorded as far as dates and stuff so that it's provisionally ready, and just stop the workflow there." Another chat owns message analysis.
- **Out of scope here:** message analysis/indexes/relevance (other chat, Micah/Letta coordinates); Geo rebuild ("it is where it stays", 19:23 — taken as the answer to the Geo intake question).
- **Done means:** live run on real data, read back, Matt's approval at pauses; "built, not checked" is never "done".

## C. User preferences and working relationship

- ADHD: answer first, bullets/tables, short sentences, no prose walls. Concise style.
- End every substantive turn with "Not your words (veto any)" listing my own additions.
- Questions: use AskUserQuestion; several questions without it → one artifact page with selectable answers (16:58). His short answers ("No", "go", "yes") often answer an EARLIER question (16:48) — say which question you took it to answer.
- Don't ask him code/table-design questions; decide technical defaults and flag them. Architecture/product choices go to him with a recommended default.
- Never read data into context; he called out ~250k tokens burned reading records (22:22): "DuckDB, ugrep — hundreds of tools you have. And you read it." Use schema-first then filtered aggregates (`INFO FOR TABLE`, field names, `count/min/max`, `ug -c/-l`, DuckDB without sample rows).
- Search first, don't make him repeat: Engram, OWNER-RULES, plan docs. He is exhausted by repetition ("Haven't gone to work in three weeks cause I have to keep repeating myself", 09:39).
- He decides: container creation, membership, final commit, any move, anything security-lockout-risky. Agents may decide: technical defaults, starting flows, code structure (flag them).
- Full names, no redaction (Katrina Kinzel).

## D. Current state and work inventory

| Workstream | Status | Completed | Remaining | Evidence | Next action |
|---|---|---|---|---|---|
| proffer-worker (Go engine) | Verified complete (live) | Deployed `6daec2304`; step runner `steps=27`, `budget_mb=4096`; schema setup passed on 4.0.1 | datesfix deploy | logs `step setup done at worker start`; `schema_migrations` 4 rows read back | Deploy after datesfix |
| Platform API | Verified complete (live, routes) | Deployed main after `6daec2304`; `/health`, `/api/review/pending`, `/api/studio/api/containers`, `/v1/search/status` = 200 | Visual check of cards not done by me | curl 200s | Deploy after datesfix |
| Gates (agent start, drafts, commit pause, restart) | Deployed; agent start verified live | Agent token start → 202; run shows `output_state: draft` | Commit/restart/agent-403 paths not exercised live | run `package-process-2137f48…` | Exercise on P1 decision |
| First E1 run (chatgpt) | In progress — waiting on Matt at P1 | 225 records verified, draft | P1 → P2 → commit by Matt | progress/pending JSON | Restart P1 after datesfix |
| datesfix builder | In progress (running) | Encoding verified fine (no change) | content dates per conversation; OWNER-RULES words | agent `a293872e87da2de49` | Await report, deploy |
| Codex front end | In progress (Codex) | F1/F2A/F2B on main and deployed | Fix per review `docs/reviews/2026-11-16-codex-frontend-review.md` | A2A | Await Codex receipt |
| Rescan apply | Blocked on Matt (re-ask) | Dry run receipt `docs/receipts/2026-11-16-detector-rescan-dry-run.md`; second dry run started 22:17 and was interrupted (read-only) | `--apply` | — | Ask Matt |
| SMS container SMS-K_KINZEL | Not started (proposal) | Names/template decided | Proposal → Matt approves | — | After rescan |
| Brain | Live `c37833128` + 0175/0176 | 0177 on main | Deploy 0177 | — | Deploy with next batch |
| Superindex | Superseded (stopped) | Stopped 09:19 | Removal is a later to-do | — | Never redeploy |
| Devbox KasmVNC login | Drafted, not deployed | Image fix `7bc562c00`; env set | Redeploy devbox (guarded) | — | When no builder uses devbox |
| propria/staging DB | Not started | Name + design approved | Build | Surreal review | Later |
| langchaingo agent | Not started | Design updated (`28ba0ab1d`) | Build | E1-ENGINE-DESIGN | Later |
| Repair overlap consolidation | Not started | Inventory + reconciliation (`bd2c3780c`) | Port XML sanitizer rules | REPAIR-TOOLS-INVENTORY.md | Later |
| Geo raw-ingest rework | Blocked (later) | Parked on `wip/georaw-20261114` | Rework on step runner | geo HANDOFF | Later |

## E. Decision log

| ID | Decision | Who | Status | Why / consequence |
|---|---|---|---|---|
| D1 | Superindex app is dead; stopped | Matt 09:18–09:19 | Approved | Its databases are gone; never redeploy |
| D2 | One search module on Unity, shared; scopes File system/Platform/Analysis/Evidence; `/v1/search`; `scope=code` over `platform_bldr` | Matt 09:24–09:43; built in place | Approved | "One built and one shared" (09:40) |
| D3 | One engine: Go Proffer worker; non-Go code runs as memory-capped child steps; parallel children under a memory budget | Matt 09:32–09:36 | Approved | Built `engine/steprunner` |
| D4 | Engine = langchaingo agent running the whole process (loops containers/packages/files; calls every tool) | Matt 10:34–10:35 | Approved | "Loops … That was your rule" — Claude's old "no loops" removed |
| D5 | One feature per capability; tools stay as engines of a feature | Matt 10:44–10:45; reconciliation by Claude | Approved (reconciliation vetoable) | Repair overlaps consolidated |
| D6 | Agents start flows; container/membership/final commit stop at Matt; enforced in code | Matt 11:13–11:14 | Approved | Gates built: per-file commit pause `commit_decision`, `restart_stage` |
| D7 | No throwaway tests; prove live on real data | Matt 11:17 | Approved | Builders skip dev servers |
| D8 | Nothing moves yet; files never renamed; template names only new package folder/container | Matt 11:22–11:24 | Approved | Rename guard on `set_relative_path` |
| D9 | Rescan never blocks; unresolved sources become flags; moved files re-found in Unity by hash+size | Matt 11:18 | Approved | Built (studio r2) |
| D10 | SMS viewer files (`sms.js`, `*.css`, `*.xsl`) are resources = parse/extract keys, never package members, home undecided | Matt 11:20–11:22 | Approved; `propria/resources/` is Claude's suggestion only | — |
| D11 | Names `schema_migrations`, `schema_catalog`, `staging` | Matt 16:48 | Approved | Built except staging |
| D12 | Surreal DDL reviewed by the Surreal adviser before commit | Matt 16:45 | Approved | Rule in builder brief |
| D13 | Template naming: container `<SOURCE>-<first initial>_<LAST>`; package folder `<SOURCE>-<initials>-<account/device>-<MMDDYY>`; `.` → `_`; chatgpt → `CHATGPT-M_SALEM` / `CHATGPT-MS-matt_salemnet-122025` | Matt (examples) 10:27–10:29 | Approved | Rename via S4 proposal only |
| D14 | Pull the `platform_bldr` index before code | Matt 09:44 | Approved | Index at `platform_bldr.code.entries` (86,595 rows) |
| D15 | S4 approvals: option B — Go calls Container Studio directly as child steps | Matt 10:32 | Approved, built `8adf32014` | — |
| D16 | Geo stays where it is | Matt 19:23 (inferred answer to G3) | Approved (interpretation flagged) | — |
| D17 | AI chats: file date = provenance; per-conversation/message dates count; talked-about date ≠ event date | Matt 22:15–22:16 | Approved | datesfix |
| D18 | Her messages: detect + provisional dates, then stop | Matt 22:20 | Approved | — |

## F. Discoveries, gotchas, failed approaches

1. **Redeploying superindex revived a dead platform** (09:18). Avoid: check an app is live and wanted before any deploy.
2. **SurrealDB 4.0.1 refuses Python SDK 3.0.0b10 datetimes** ("CBOR tag 0 … send tag 12"). Found at first live worker start. Fix `6daec2304`: `time::now()` in SurrealQL. Any new code must not send Python datetimes as variables; send ISO strings and cast, or stamp server-side.
3. **ContextStore._query swallowed DB errors** ("Invalid context database response"); fixed to pass the message through (`6daec2304`).
4. **4.0.1: a record cannot be updated in the same transaction that defined its index.** Run backfills separately (done for `name_key`).
5. **Header-asserted identity is blocked by the permission classifier** (and is wrong). Use the agent Keycloak token (`~/.secrets/keycloak-agents.env`, client credentials) on `/api/intake/packages/{pkg}/process`.
6. **Killing "orphaned" Codex daemons** coincided with Codex dropping 38→2 processes (Matt also archived 43 chats); his Codex review may have been interrupted. Never kill `codex.exe`.
7. **Desktop load:** many MCP helpers; a repo-wide `find` from another session; `CrossDeviceService` 3.5 GB. Safe to kill: orphaned `npx @googlemaps/code-assist-mcp` cmd trees and orphaned PowerShell watchers.
8. **Reading records into context** wasted ~250k tokens. Mandatory: aggregate-only checks.
9. **`/api/studio/containers` is not a route**; Studio routes are `/api/studio/api/*` (my 404 false alarm).
10. **`coolify-write-restart-application` rebuilds from main HEAD** (deployer finding).
11. **Mount-app redeploy leaves Platform API with a dead `/srv/openlist` mount** until Platform API restarts (deployer). Unfixed.
12. **This session's MCP tools for Coolify are read-only**; write tools reached via ContextForge directly with scratchpad `cw.py` (bearer `CF_MCP_CLIENT_TOKEN` env); `coolify-write-*` tool names.
13. **First-run data issues:** P1 proposed `file_created_at`/`discovered_at` = `2026-11-13T21:12:46Z` (B2 copy); 5 of 217 messages undated (system messages). datesfix addresses dates. NOT a defect: stored text is correct UTF-8; any "â€" seen in a terminal is the Windows console decoding (never change the parse for it — it would change record digests and raise context_record_conflict).
14. **A2A:** this session is `agent-pid8492` at `http://127.0.0.1:1992` only after the restart; Codex is `agent-pid11196` (ports 5821/4654/6678/6809). Micah (Letta) posts via A2A with an empty sender — reply through Engram `conv_ijQJ3txhfp5dMcu3t5Sov`.
15. **Surreal review findings** applied (`c025d7932`, `dd2699004`): `schema_migrations` typed, `schema_catalog`, typed `package_chunk_plan` with stored revision, Brain 0177 unique index (retryable 409 `decision_in_progress`), Container Studio `name_key` unique indexes; `STORE_SCHEMA_VERSION 1.1.0` (SCHEMA_VERSION stays 1.0.0).
16. **Security gap (gates finding):** `TAILNET_AUTH_BYPASS_ENABLED=true`, `CS_OWNER_SUBJECTS` unset → any desktop browser passes "Matt only" checks. Unfixed; lockout risk; ask Matt.
17. **Staging not built:** drafts live in `propria/platform`, gated by the commit check + journal; the Surreal review's separate-login gate is not in place.

## G. Subagent and delegation ledger

| Agent | Assignment | Status | Key output | Integrated? |
|---|---|---|---|---|
| s3fix | Brain approver-row order, 0176 | Done | `e5eef9bff` | Deployed (Brain) |
| deployer | Platform API, mount app, rescan dry run, Brain | Done | Receipt `docs/receipts/2026-11-16-detector-rescan-dry-run.md` (0 picks lost; SMS 320→2) | Yes |
| s4move | S4 Activities to Go | Done | `950738cba` | Superseded by D15 build |
| pymove | Generic step runner, Python steps, placement | Done | `756804fa4…23ff8dcaa` | Deployed |
| unitysearch | Fix the existing search in place | Done | `69b5a3934`, `7d5cf8dbd` | Deployed |
| bldrindex | platform_bldr code index | Done | `6f08494fe`, `a89079f67`; 86,595 rows | Deployed |
| fe-handoffs | Codex front-end handoffs | Done | `ba29f8402`, `69ba27479` | Codex used them |
| studio2 (r2) | Naming, guard, pins, rescan flags, resources, rename guard | Done | `d01b8f495`, `a9a7d9c86` | Deployed |
| steps3 (r2) | Schema once, S4 direct, repair steps | Done | `d23238c9d`, `8adf32014`, `205508341`, `a0c17c7db` | Deployed |
| gates2 (r2) | Agent start, drafts, commit pause, restart | Done | `da8026f51`, `5e78dd93c`, `10a1f102d`; SQL applied | Deployed |
| p2read | Chunk-plan + decision read routes | Done | `2ab3408f6` (+ login `13c26e6bb`) | Deployed |
| nosi | Remove Superindex reads from Container Studio | Done | `de042c3c9`, `9794f2cdf` | Deployed |
| surrealreview | Review today's Surreal DDL | Done | Advisory (see F15) | Applied by surrealfix |
| surrealfix | Implement review | Done | `c025d7932`, `dd2699004` | Deployed (Brain 0177 not yet) |
| micahplan | Fold M1–M5, check G1–G9 | Done | `53c5e4685`, `e98a354cb` | Reply posted to Micah in Engram |
| datesfix | P1 content dates (encoding checked: fine) | **Running** (`a293872e87da2de49`) | — | No |
| Explore agents | Repair inventory; PackageProcess deps | Done | `REPAIR-TOOLS-INVENTORY.md` (`4bb500146`, `bd2c3780c`) | Yes |
| Codex (external) | Front-end wiring | In progress | F1 `c295d041b`, F2A `305347b78`, F2B `3fd8edbe5`; review says fix first/redo F2B | Deployed; fixes pending |

Stopped/limit-hit agents were resumed and finished; old worktrees `_worktrees/*-20261116` may remain (gates-r2, studio-r2, surrealfix-r2, nosi-r2, studioproc, gates).

## H. Artifact map

| Artifact | Location | Authority |
|---|---|---|
| This handoff | `modules/Probata/probata/docs/handoffs/HANDOFF-2026-11-16-e1-precompaction.md` | Authoritative continuation |
| Short handoff | same folder `HANDOFF-2026-11-16-e1-deploy-first-run.md` (`e4da09cbe`); Docstore `document:hlx39p1vtsatsmbvqt64` | Accurate, less detail |
| E1 design | `docs/planning/intermediate-intelligence-20261113/E1-ENGINE-DESIGN.md` | Current design |
| Owner rules | `docs/OWNER-RULES.md`; root `AGENTS.md` | Controlling |
| Tasks | `docs/planning/intermediate-intelligence-20261113/TASKS.md` | Current |
| Codex review | `docs/planning/workspace-code-donor-review-20261116/` (HANDOFF.md) + `docs/reviews/2026-11-16-codex-frontend-review.md` | Current |
| Rescan dry run | `docs/receipts/2026-11-16-detector-rescan-dry-run.md` | Current |
| Repair inventory | `docs/planning/intermediate-intelligence-20261113/REPAIR-TOOLS-INVENTORY.md` | Current |
| Engram | `conv_X-QQmtKiywxvEYoU5v0vB` (E1 build), `conv_ijQJ3txhfp5dMcu3t5Sov` (donor/front end, Micah) | Coordination |
| Builder rules | scratchpad `builder-common.txt` | Copy into new briefs |
| Coolify write client | scratchpad `cw.py` | Tool |
| Memory | `~/.claude/projects/E--AI-Workspace-Projects-Propria/memory/` (new today: superindex-dead, one-engine, pull-index, nothing-moves/resources, no-throwaway, matts-answers-lag/question tool, detect-record-dates) | Current |

## I. Open tasks

| P | Task | Blocker | Owner | Done when |
|---|---|---|---|---|
| 1 | Verify/complete Engram continuity record | interrupted write | Claude | read back in conv_X-QQ… |
| 1 | Deploy datesfix (proffer-worker, then Platform API) | datesfix running | Claude | P1 proposal shows content dates |
| 1 | Restart chatgpt P1 (`POST /api/review/runs/{wf}/restart`) or new run; send Codex | after deploy | Claude | pending shows new revision |
| 2 | Rescan `--apply` | Matt re-approval | Matt | candidates re-detected, flags set |
| 2 | SMS-K_KINZEL proposal (adopt only) | after rescan + Matt | Matt approves | membership recorded |
| 2 | Desktop bypass security gap | Matt | Matt | owner checks strict |
| 3 | Brain 0177 deploy | — | Claude | migration applied |
| 3 | staging DB, langchaingo agent, repair consolidation, geo rework, devbox redeploy | later | — | — |
| Deferred | Dawarich | parked by Matt 12:47 | — | — |

Must not run in parallel: two builders on the same files; deploys while a builder uses the devbox for a devbox redeploy.

## J. Open questions

- Matt: G6 screenshot record model; G7 lock vs editable revisions; G9 legal-bundle name (unanswered, AskUserQuestion got a message instead).
- Matt: security bypass; rescan apply; SMS proposal.
- Inspection: whether the 22:26 Engram append landed.
- Assumption: Matt's 19:23 message answered G3 (Geo) — flagged to him.
- Conflict: "agents never delete" (Micah) vs verified-move rule → reconciled as "Matt approves each removal, then verified move" (labelled as Claude's reconciliation in OWNER-RULES).

## K. Verification state

- Verified live: proffer-worker startup + schema setup; ledger/catalog read back; Platform API routes 200; agent-token start 202; run reaches P1 with draft output; commit-pause SQL constraints; name_key backfill.
- Not verified live: P1/P2/commit decisions, restart, agent-403 on decisions, Container Studio rename proposal, rescan apply, repair steps (writes off), approvals execute via child step, front-end cards visually (by me).
- Known defects: P1 dates (datesfix); mount-app redeploy dead mount; security bypass.

## L. Resumption point

- Last completed: short handoff committed (`e4da09cbe`) and Docstore `document:hlx39p1vtsatsmbvqt64` written (verified_readback true); Engram append interrupted.
- Next: (1) `get_conversation conv_X-QQmtKiywxvEYoU5v0vB` last messages → if the 22:26 continuity record is absent, append it; read back. (2) Await datesfix report; review its commits. (3) Deploy proffer-worker then Platform API (`cw.py coolify-write-deploy-application`), check logs/routes. (4) Restart chatgpt P1 with the agent token; read pending (aggregates only). (5) A2A Codex the refreshed run. (6) Ask Matt (AskUserQuestion): rescan apply → SMS proposal.
- Stop and ask Matt before: any move, rescan apply, proposal submit, security change, deleting anything.
- Do not redo: builds listed in G; Surreal review; Micah fold.

## M. Critical context

- The chatgpt container already had a 2026-11-13 placement; its file record was unpinned (file:///mnt/b2-vault-v1/...); studio r2 adds a read-only location-repair dry run (`GET /api/studio/api/containers/{id}/location-repair`); no apply exists by design.
- SMS XML `sms-20250218025955.xml` belongs to Katrina Kinzel's phone (+18102689630); container `ctr_beb06b3c0421b5bc9d82a265`; after rescan it becomes `pkg_ec51206df1809215234a6deb` (whole XML, 1,775,320,597 bytes) + `pkg_c8d784c3c6e0734cd4612154` (calls XML) — IDs from the dry run, not yet applied.
- For her device backups, the file's receipt date is the discovery date ("what I knew when"), the opposite of AI chats; discovery was progressive over ~9 months — the full hindsight horizon is resolved later, not now.

### Do not lose these
1. Never redeploy superindex; never kill codex.exe.
2. Nothing moves; files never renamed; ask before rescan apply / proposals.
3. One Go engine; langchaingo agent runs everything; Matt's three stops.
4. SDK datetimes → 4.0.1 refuse; stamp server-side.
5. Never read data into context — aggregates only.
6. First run `package-process-2137f48560d364450e16f532916eebb00259420b4727d42265a5c93102402421` waits at P1; datesfix pending.

### Coverage limits
Detail before the last compaction is from the compacted summary only. Codex's internal state and Micah's discussion (`ANALYSIS-DISCUSSION.md`) were not re-read here. The 22:26 Engram write status is unknown.
