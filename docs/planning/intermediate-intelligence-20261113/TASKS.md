# Task register

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._ One row per phase. A state changes only with a receipt. "Built, not checked" is never written as done. The 2026-11-13/14 register is in Git history; its two still-open user issues are carried below.

| Phase | Task | State | Evidence |
|---|---|---|---|
| — | Re-evaluate and rebuild the plan (Matt 2026-11-15 13:56–14:46) | built, awaiting Matt's review | this folder; reviews A–G |
| B0 | Preflight baseline | done 2026-11-15 (`0b83849bb`); results in "B0 baseline" below. Container Studio's broken working tree (GOTCHAS A-11) and SDK pin failures (A-12) are open items | below |
| B1 | Live intake verification | done 2026-11-15 (`e45db2642`); residue in GAPS E16; catalog and store home is open question Q26 | `A2-intake-followup.md` |
| E1 | One engine workflow, with three pauses | signed off by Matt 2026-11-16 00:22. S1 and S2 built and on main, not deployed. S3, S4 and S5 building | `OWNER-ANSWERS-20261116.md` E1 |
| B2 | Vocabulary decision (owner gate) | waiting for Matt | `VOCABULARY.md` |
| B3 | Brain contract changes | not started | — |
| B4 | Package metadata and tri-temporal labels | not started | — |
| B5 | Per-file metadata review backend | not started | — |
| B6 | Model review: segmentation and chunking | not started | — |
| B7 | Episodes and chunks into Brain documents, with preview gate | not started | — |
| B8 | Model reviews: router, NER, extraction, episode pass | not started; existing Jev and decision-test receipts are inputs, not choices | `modules/Probata/probata/docs/receipts/jev-eval/` |
| B9 | Multipass extraction, held | not started | — |
| B10 | Midpoint review backend | not started | — |
| B11 | Work-product views on the Brain | not started | — |
| B12 | Analysis stage | not started; design first | — |
| B13 | Evidence promotion, one path | not started | — |
| F0–F4 | Workbench cards | not started | — |
| on main | Phone detector, Container Studio search, calls-XML route, DuckDB-ELT locator mode (`9962bf9e3`, `92302914d`, `2e926fab4`, `c5824c81d`, `9921c8b84`) | landed; deployment not verified | review G §E–F |
| carried | The sidebar Search entry is disabled while `/search` exists (old T10) | open | Matt's screenshot, 2026-11-14 |
| carried | The ~40-second load of the `chatgpt` container (old T11) | not reproduced; cause open | timings in `LIVE-READBACK-20261114.md` |

## MVP: who does what (proposed 2026-11-15 17:05, nothing dispatched)

_Byline: Claude Code · Opus 5.5 · 2026-11-15._

**The MVP [owner 17:02–17:04].** Three sources run through the one workflow: a messaging file (SMS XML), a Facebook Messenger export and AI chats. Each review is done programmatically: "We will wire shit later as long as I can … do it programmatically." The front end and donors come later.

**[Claude] How the work is split.**
- **One owner per hot file.** The hot files are `profferworker/worker.go`, `packageprocess/*`, `routes.go`, Probata's `pyproject.toml`/`uv.lock`, the Brain fork and Container Studio.
- **Off limits to delegates:** `PY/worker.py` and `deploy/duckdb-elt/server.py`, which hold another session's uncommitted changes.
- **Every delegated task ends in a receipt or a new file,** with one exit command. Each runs in its own devbox lane and worktree, with explicit-path staging.
- **Weaker agents get read-only or data-only tasks.** The workflow, the review API and the Brain change stay with the strongest agent.
- **Capacity:** the Codex bridge is ready on the devbox, running Nemotron 3 Ultra through OpenRouter's free tier; checked 17:05. OpenCode's health was not checked. At most two heavy devbox jobs run at once, because the devbox was saturated on 11-14.

**Starts now (needs no E1 sign-off)**

| # | Task | Agent | Owns | Exit |
|---|---|---|---|---|
| D1 | Member resolution baseline: find one adopted package each for SMS XML, Facebook Messenger and `chatgpt`. For each, record the container and package IDs and the pinned B2 version, and show that the engine can list its members (read-only) or give the exact error. Explain why `chatgpt` has no container or package row in `propria.platform` | Codex | a receipt in `docs/receipts/` | a receipt with IDs and the resolve output for all three |
| D2 | Facebook parse dry run: run the DuckDB `facebook_messenger_json`/`_html` template and the SBV adapter on D1's pinned export, read-only. Compare counts per conversation, participants, time range and timezone handling, and attachments | Codex (after D1) | receipt | a side-by-side count table |
| D3 | SMS XML streaming check: SBV on the 2 GB file, read-only, with the peak memory measured. Record message and call counts against the file | Codex (after D1) | receipt | counts plus peak memory |
| D4 | Track `uv.lock` for Probata | OpenCode | `modules/Probata/probata/uv.lock` | `uv sync --frozen --extra dev --inexact` passes on a clean devbox copy |
| D5 | Node 24.9+ for the Brain tests, in the devbox user space only | Codex | nothing in the repo | Brain `pnpm test:unit` rerun; counts in a receipt |
| D6 | Brain prerequisites inventory for B3: the ingest switch, the `indexer:write` key, the paused workers, the 10/min throttle, and 8473 against 8479. Read-only: where each setting lives and what it is now | Codex | receipt | one row per setting |
| D7 | Format registry v0 as data: `modules/Probata/probata/registry/formats.yaml`, built from `routes.go`, SBV `parseonly` and the committed Container Studio detectors (`git show HEAD:`), with aliases | Codex | that file | every format ID from the three sources appears exactly once |

**Waits for Matt's E1 sign-off**

| # | Task | Agent | Owns |
|---|---|---|---|
| S1 | Rebuild `PackageProcessWorkflow` in place: per-file state, three Updates, the 24-hour reminder loop, `pending_reviews`, `PLATFORM_STORE` | Claude (strong) | **Built, on main** (`8eeb35a5a`, `dcdae93e5`). The P1/P2 exit test and the SBV beside-source sink test pass on the devbox. **Do not deploy until four things hold:** `PLATFORM_STORE` and `PLATFORM_API_URL` are set; the Python `package_chunk_plan_activity` is served (S6); and the §2e replay gate has run. Open: continue-as-new; the sink's streaming fix in the SBV fork (`// STUB:`); the Surreal sink keeps parts in scratch forever (defect); the cancelled state in the receipt CHECK (DBA); the Intake follow-up (I1) |
| S2 | Review decision API | Claude (strong) | **Built, on main** (`3717dcc8e`, `427ef0feb`, `291d3b99e`, `e302bd63d`); 52 tests pass on the devbox. Keycloak client `propria-review-test` created. Not deployed. Waiting on: Coolify settings, a platform-api redeploy, and the DBA applying `sql/bootstrap/package_review_decision_20261116.sql` |
| S6 | Python `package_chunk_plan_activity` (Chonkie neural, D8); built on `evidence-pipeline`, since task pymove a capped child-process step of the Go worker (`engine/steprunner`, 1536 MiB data cap; measured 916 MiB data / 842 MiB RSS on `chatgpt`, 2026-11-16). Review the orphaned Codex `intermediate_chunk_activities.py` and its `worker.py` hook: reuse or drop | Claude (strong) | **Built, on main, not deployed.** The orphan was dropped to `modules/Probata/probata/to_be_deleted/intermediate-chunk-activities-20261116/` (WHY.txt). 6 tests pass on the devbox with the worker image's exact versions. A read-only run over the published `chatgpt` generation found the 225-row digest matching and 153 text turns in 4 conversations, cut into 63 chunks (4,019 to 15,750 characters). Peak RSS was 590 MB with the model loaded, 882 MB after the longest conversation (207,895 characters, 44 s) and 902 MB for the whole file. **Before deploy:** set `PLATFORM_API_URL` and `PROPRIA_PLATFORM_SURREAL_URL`/`_USER`/`_PASSWORD` (or `_FILE`) on proffer-worker. Not checked: the plan write to the live platform store (no live writes), and a real Temporal run |
| S5 / S5b | Detectors only detect, candidates follow dependency boundaries; stale candidate paths (C3, C5) | Claude (strong) | **Built, on main** (S5 `73337904b`, `b390cebde`, `d51e7f2c0`; S5b `5496d3ab2`, `43fd308fc`, `f32a21fc0`, `00e032c09`). Container Studio pytest: 3 failed / 371 passed (the same 3 known failures). Candidates follow the two hard rules: never split a file; never rip apart a dependent file structure. Facebook: one package per thread folder. Snapchat: one per file or folder, and `chat_history.json` stays one. Takeout: one candidate container per Takeout, one package per ZIP part (products as metadata), or one per product folder when extracted. SMS: XML + `.derived/` + `attachments/`; several XMLs sharing `attachments/` are one package. An archive and its extracted copy are linked `SAME_EXPORT_FORM`, not bound. S4's approval check is narrowed to `attachments/`, `.derived/` and stem folders, and the page mirrors it. Candidate locations come from the scan root (`locations.py`). **Not run live:** platform-api and mount-app redeploys, then `candidates check-sources` and `candidates rescan` (Facebook, Snapchat and Takeout candidate IDs change, so their triage selections drop). Open: AI-chat wording in `documents_api.py:67` and `package_turns.py:55` ("one member per conversation") contradicts the 2026-11-13 rule |
| S4 | Container Studio approvals in Temporal, block-based (C1, owner 02:05 reshaping) | Claude (strong) | **Built, on main** (`0c5f36858`, `db824e9db`, `0755c7cc5`), not deployed, and the page has not been viewed in a browser. `ContainerStudioProposalWorkflow` (Go, Update `proposal_decision`); its two Activities are Go on the proffer worker (moved off the retired Intake `superindex` worker by task s4move, 2026-11-16); private `/v1/studio/proposals/.../execute`. Blocks: one container block plus package blocks; at approval Matt can rename, exclude files, and compose new packages (split, merge, whole, higher folder). `file_split` and `dependent_files_split` are refused on the page and the server. End-to-end on a throwaway Temporal 1.32.2 (with the earlier Python Activities and the real kit): propose, agent 403, stale 409 with rollback, approve with typed names `SMS-K_KINZEL` / `SMS-KK-8102689630-021825`, reject. The Go Activities (s4move, `950738cba`) ran end-to-end on a throwaway dev server against a stand-in Platform API only (reminder, 409 then approve, reject), not yet against the real routes. Deploy order: Go proffer worker, then Platform API. Not checked: Update support on live Temporal 1.29.7; the browser render; SurrealFS and `.propria/packages/<id>/` still use package IDs, not typed names |
| S1b | MMS attachments: one shared `attachments/` per package folder, each file stored once (owner 02:02, 02:08) | Claude | **Built, on main** (`0d2730065`). The wire entry carries `relative_path` and `version_id`; Intake verifies against the stored version. Not checked: live B2, the wider suite. **Open (S1c):** identical bytes saved under two different names by two XMLs are still stored twice. Matt: "Do not want to be duplicating". Fix: keep a content index (sha256 to name) for the attachments folder |
| gates | Agents start flows; container creation, membership and the final commit stop at Matt (owner 2026-11-16 11:13–11:16) | Claude (strong) | **Built, devbox-checked, not deployed.** Per-file commit pause (`commit_decision`, `POST /api/review/runs/{id}/commit-decision`) reached by every parse-verified file; children hold drafts; publish (S2e) and created works (S2f) run only on Matt's stored commit, and the Python publish step refuses without it; reject on P1/P2/commit; `restart_stage` (`POST /api/review/runs/{id}/restart`, agent or Matt). Start and progress take only a verified identity (agent Keycloak token or Matt's session); unit registration, the native ChatGPT run and placement start are Matt-only. **Before deploy:** DBA applies `sql/bootstrap/package_review_decision_commit_20261116.sql`; deploy order Go proffer-worker, then platform-api. Open: P3 whole-batch reject; parse restart; the tailnet bypass makes any tailnet browser Matt while `TAILNET_AUTH_BYPASS_ENABLED=true` and `CS_OWNER_SUBJECTS` is unset; `set_relative_path` can rename a file (studio builder) |
| S8 | Message index table at intake (owner 02:14: per-message date/time, sender, receivers, export id, record hash, device; later backups extract only messages not yet in it) and cumulative SMS backups. Design input: `S8-SURREAL-MESSAGE-INDEX-ADVICE.md` (tables `msg_index` keyed [device, record_sha256], `msg_occurrence`, `conv_message` keyed [device, match_key], `same_message` edge, `msg_supersession`). Claude's defaults on its D1-D5, with no question to Matt (table design is ours): D1 re-key `conv_message`; D2 keep occurrence rows as provenance; D3 move attachments beside the newer XML before the old one moves; D4 presence counts; D5 set after a real-file sample. First step: measure byte identity on two real backups (§A). Its conflicts to fix: `messaging-elt-20261113/DEDUPLICATION.md` (one message across both phones, superseded by Matt's per-side rule); `canonical_message.v1` lacks hash, export id and device fields; old package deletion goes through a proposal to Matt (owner 02:08, OWNER-RULES "Cumulative SMS backups"): keep only the most complete original per device. Supersede an older XML only when every one of its record hashes (original record bytes, Matt 02:11) is in a newer one from the same device, add the newer file's extra messages to the normalized table, and remove the superseded binary by verified move. Needs parsed messages, so it comes after S1 processing runs | — | queued, not started |
| I1 | Intake accepts B2 beside-source attachment locators (`attachments.py` `verify_reference`, `sbv_context.py`, the parser_version pin), per S1's report | Claude | **Built, on main** (`db5817513`); 10 new tests pass on the devbox. Not run: the rest of the Intake suite, live B2, and lint (26 E501). Open: the Go sink does not yet emit `relative_path` or a version ID on the attachment wire entry, so Intake pins by HEAD-then-GET. Add both to the Go locator before switching the live Activity |
| — | duckdb-elt byte-source mode removal (owner rule: servers hold nothing). An orphaned docstring claimed it was already gone; dropped to `to_be_deleted/duckdb-elt-docstring-20261116/` | — | not started |
| S3 | B3 Brain changes: hold-for-review, spans, `objectMeta` on submit, corrections survive a reindex | Claude (strong) | **Built, on main** (`95956fc9e`), not deployed. Env `CANDIDATE_HOLD_FOR_REVIEW` is forced on by the Propria launcher. Routes: `POST /v1/documents/:id/review` (brain:admin), `GET /v1/documents/:id/held`, `GET /v1/review/held`. Direct fact/mention/link writes and admin derive answer 409 under the hold. **Pre-deploy fix (s3fix, 2026-11-16) done:** the reviewed commit writes the `candidate_review` rows before any graph write (one transaction is not possible: the write runs the entity ladder and per-fact `fn::resolve_fact` calls), then marks statuses, then in one transaction sets overlays and `appliedAt` (new migration `0176_review_applied.surql`). A failure in between leaves rows recorded but not applied; a retry with the same `decisionId` resumes instead of answering `replayed`. Checked on a throwaway in-memory SurrealDB 4.0.1 in the devbox: migrations 0001–0174, seed data, then 0175 and 0176 on top; a second run applies nothing; a forced re-run of 0175 and 0176 changes neither schema nor rows; hold, held list, queue, sweeper, reconcile, reviewed commit with an injected write failure and retry, objectMeta, and `deleteDocumentIdentityRows` all pass; the entity-forget cascade was checked by running its two statements, not `EntityForgetService` itself. Failures at the status marks and the finish step were checked only in unit tests (in-memory fake). A second run did the real graph write (`CommitWriterService`, `FactResolverService`, `fn::resolve_fact`; only the entity ladder and the embedder were stubbed): the fact keeps `source.objectMeta` and the span on `source.evidence`, the candidates end `committed` (none `resolver_rejected`), and the decision is applied. Unit suite: 7 failing suites, all in D5's baseline 12 (none new; `openapi-doc` now passes); typecheck 0; eslint 0 and prettier clean on touched files. `docs/openapi.json` regenerated (adds S3's `objectMeta` and the older `temporal` fields). **Still not checked:** a deploy, and the live tenants' migration level (below 0174, the deploy applies more than 0175 and 0176). The three review routes are not in `scripts/build-openapi.ts`, so they're absent from `openapi.json`. `lint:ci` fails on 13 errors in 6 files neither change touches. Not gated: compaction, insight composer, dreams and the window deriver (they run only with the job workers, which are paused) |
| D8 | Chonkie `neural` extra on the Python worker, with a memory check on `chatgpt` | done inside S6 | The stack was already in the worker image. S6 pinned `requirements-chunking.txt` and the `pyproject.toml` `neural` extra to what ships (transformers 4.57.6; a later discovery install had been downgrading the old pins) and moved the Dockerfile check after the last install. Lockfile of record stays `requirements.txt` (E3) |
| D9 | Labels Activity (B4): three clocks, holder, named people, parties | Codex (after S1 sets the interface) | the new Activity file |
| S4 | Container Studio approvals as a Temporal workflow (E1 §2j, owner 23:58): propose, wait for Matt with no timeout, then run the same command as an Activity | Claude (strong) | Container Studio proposal routes, worker registration |
| D10 | Removals per REEVALUATION §5d: copy each removal into `docs/archive/ARCHIVED-CODE-SNIPPETS.md`, then delete. Done last, after the three sources pass | one Codex agent | `worker.go` registrations, the removed files |

**Later:** front-end wiring and the donors for the review surfaces **[owner 17:04]**.

**Letta [owner 17:03, 17:30]:** "we can use letta actually"; "letta can drive cosdex and nim". Letta is the orchestrator that drives Codex and NIM-model agents. Not set up in this lane yet. Wave 1 (dispatched 17:30) goes straight through the remote Codex bridge on the devbox.

**Wave 1 lane:** `/home/kasm-user/work/mvp-wave1-20261115/` on the devbox. The source is a `git archive` of `origin/main` in `src/`, with the commit in `SOURCE_REV`. Each task writes only to its own `D<n>/` folder. Receipts are copied back and committed from here. Source is `b53ea2a86`.

- **Codex bridge, 17:32: all five failed.** D1 `3745d6a0`, D4 `3aaf671c`, D5 `ff51a619`, D6 `779dd051` and D7 `84c9a806` each stopped within 5 seconds with `exceeded retry limit, last status: 429 Too Many Requests`. The bridge runs OpenRouter's free tier and has no model setting. Its three 2026-11-14 write tasks had failed too.
- **Rerun, 18:35:** the same five briefs went to Claude subagents (Sonnet 5.5). They run every command on the devbox over SSH and write only to their own `D<n>/` folders. States change when the receipts land.
- **D4 lock built 18:38, not tracked.** A lock resolves (340 packages, pypi.org only), and `uv sync --frozen --extra dev --inexact` exits 0 with it. Test collection still has 2 errors: `cocoindex` and `propria_containerkit` are imported by tests but not declared. Receipt: `docs/receipts/2026-11-15-mvp-wave1-D4.md`.
  - **Not tracked because** Probata's `.gitignore` ignores `uv.lock` on purpose: "requirements.txt is the lockfile of record" (Codex, 2026-08-16). The image installs from `requirements.txt` with `uv pip sync`.
  - **Conflict:** root `AGENTS.md` says to use `uv sync --frozen`. Which lockfile wins is Matt's call. The built lock is on disk, ignored.
- **D6 done 18:42** (read-only, no Brain or SurrealDB credential on the devbox, so the authenticated checks were not run). Receipt: `docs/receipts/2026-11-15-mvp-wave1-D6.md`.
  - **Ingest:** `DOCUMENT_INGEST_ENABLED` is on by default and unset on the deployed Brain. The "off" is the paused workers: the launcher hard-codes `WORKER_LOOP_ENABLED=0` and `JOB_WORKER_POOL_SIZE=0`.
  - **Risk today:** a `mode:"sync"` ingest commits to the graph inside the HTTP request, with no review. The `/v1/ingest/fact|mention|link` routes skip candidates entirely.
  - **B3 hold point:** `CandidateCommitService.commitLocked`, which every commit path goes through.
  - **Keys:** no `indexer:write` key exists by code. Adding one needs a launcher entry.
  - **Throttle:** the 10/min is a literal in the code.
  - **Port:** Brain uses 8473, an alias of 8479 on the same server; the docs disagree.
  - **Deployed version:** the Brain runs commit `8ead7d188`, not `b53ea2a86`.
- **D1 partly done 19:15.** Receipt: `docs/receipts/2026-11-15-mvp-wave1-D1.md`.
  - **Adoption:** only the chatgpt package is adopted (`ctr_b13dad3e…` / `pkg_b0acbecd…`). No SMS XML or Facebook Messenger package is adopted. The 1,618 packages are detector candidates (1 adopted). Resolve on a candidate returns 404 `Package is not adopted into a current working container`.
  - **Matt's step:** create a working container and adopt one SMS XML package and one Facebook Messenger package. Until he does, the MVP can run end to end on chatgpt only.
  - **How resolve works:** it reads the Platform route `/v1/studio/packages/{id}/processing-input`, not SurrealDB.
  - **chatgpt:** it has no container or package row in `propria.platform` because Container Studio keeps membership in `container_studio.workspace`. Only the retired accept path ever wrote those rows.
  - **Not run:** the SurrealDB SELECTs (no credential on the devbox) and the real resolve code (no Python deps on the devbox).
- **D5 done 19:18.** On Node 24.22.3 (installed in devbox user space only), 12 of 577 Brain suites fail, down from 401 on Node 22. Tests: 6,894 passed, 19 failed. Receipt: `docs/receipts/2026-11-15-mvp-wave1-D5.md`.
  - **Remaining failures:** two PII-redaction tests, generated artifacts that weren't regenerated (`openapi.json`, migrations 0129 and 0135, the alloy config, six industry packs), `mcp-tools` key drift and dead exports.
  - **Also:** `brain-hook.sh` is tracked as non-executable (`100644`).
  - **Host:** a contaminated first run filled the host's swap.
- **D2 done 19:34.** Receipt: `docs/receipts/2026-11-15-mvp-wave1-D2.md`.
  - **Test files:** 4 Facebook message files (0.4 MB, read-only): one Steffon Gordon thread as JSON, HTML 2024 and HTML 2025, plus D1's one-message thread.
  - **DuckDB route:** parses all of them. JSON and HTML 2024 agree to the second, with HTML read as America/Detroit.
  - **SBV:** emits 0 records with no error for the 2025 HTML layout (`section._a6-g`). Its timestamps are null on all 219 HTML 2024 rows. It rejects body-less messages, and its JSON needs an artifact sink.
  - **Both routes:** both repair the JSON mojibake (76 rows).
  - **DuckDB gaps:** it drops stickers and keeps reactions only in raw metadata.
  - **Drift:** the `templates.json` HTML template has drifted from the engine's embedded `.sql` and doubles attachment paths.
  - **Stale paths:** candidate `source_uri`s point at paths that no longer exist (`consignatio/vault/v1`, `/mnt/b2-vault-v1`). The files now sit under `salem-data/archive/vault/v1/`.
- **D3 done 19:36.** Receipt: `docs/receipts/2026-11-15-mvp-wave1-D3.md`.
  - **SMS file:** the largest candidate is `sms-20250218025955.xml`, 1.65 GiB, streamed read-only.
  - **Counts:** SBV `parseonly` emits 28,179 records, matching the file's 15,549 `<sms` + 12,630 `<mms` and its root `count=`. 941 MMS attachments decode with 0 failures. The calls file gives 2,272 of 2,272.
  - **Cost:** peak memory for the whole pipeline is 111 MB. Wall time is 235 s.
  - **Needs:** plain `Parse` fails at the first MMS without an artifact sink, so the engine must use `NewAllWithArtifactSink`.
  - **Not run:** the engine adapter and the Temporal route.
  - **Registry fix:** the `callsbackuprestore_xml` note is corrected. The engine adapter aliases it, and only `parseonly` lacks it.
- **Wave 1 complete 19:37.** All seven receipts are committed.

**SMS container (owner 2026-11-15 23:52: "create a SMS container … Adopt that one XML … Try and identify the device")**
- **Device:** Katrina Kinzel's phone, +18102689630. It's the sender on all 4,090 sent MMS and the recipient on 8,539 received MMS. A read-only stream of `sms-20250218025955.xml` on the devbox (`DEV/devid.out`) found this. It matches the device-holder rule (`…/8102689630/` = Katrina) and `container-studio-20261104/SMS-DEVICE-GROUPING-PROPOSAL-2026-11-05.md:39`.
- **Backup:** `backup_set 6ab6da0e-8f68-49d0-96b4-b57d24ba1b82`, made 2025-02-18. It holds 28,179 records from 2023-12-21 to 2025-01-10.
- **Container proposal:** filed through Container Studio as the `propria-agents` client. Proposal `prop_ed842deb60491d993bf88cec1adba523`, label "SMS - Katrina Kinzel phone +18102689630 (backup 2025-02-18)", **pending Matt's approval**.
- **Adoption proposal:** filed after the container exists. It covers the file's 300 thread candidates (candidate container `ctr_beb06b3c…`), each pinned to its saved fingerprint. The 301st candidate with that file name is a different copy inside a Takeout ZIP (`pkg_166f7aa0…`) and is left out.
- **Processing:** left pending (owner 23:54). Adoption only.
- **Container proposal rejected** by Matt at 00:0x: it was create-only, with no files to preview. Replaced by C1 below.

**After Matt's answers (2026-11-16 00:22; verbatim in `OWNER-ANSWERS-20261116.md`)**

| Item | State |
|---|---|
| C3 HARD RULE: detectors only detect, packages stay whole | Written into root `AGENTS.md`, `docs/OWNER-RULES.md`, the global `~/.claude/AGENTS.md` and memory (`fc895c39d`). The sweep through module docs and docstrings is not done. |
| C2 orphaned Container Studio diff (OpenCode session `ses_e24f3b395ffd…`, 11-14/15) | Review done: keep only the `package_count` fix (set A, semantic hunks), drop the rest. Base is 3 failed / 327 passed; patched is 4 / 326. Not yet applied. The diff is saved for `to_be_deleted/`. |
| C1 block-based create-and-adopt approval | Goes into S4. Waits on the C2 cleanup. |
| C4 names | Container `SMS-K_KINZEL`; package and folder `SMS-KK-8102689630-021825`. |
| C5 rescan with the new root | Not started. Note: the 300 per-thread SMS rows are stale saved candidates. HEAD's SMS detector has made one package per file since `158384b1e`. HEAD's Facebook, Snapchat, Takeout and phone detectors still split, and SMS still parses records at detection (review §rule); all break C3. |
| E1 sign-off | Given. S1 (workflow), S2 (review API) and S3 (Brain B3) dispatched 00:40 to Opus builders, each in its own worktree. |
| S2 review decision API (Claude Code · Opus 5.5 · 2026-11-16) | Built; not deployed. Routes: `POST /api/review/runs/{workflow_id}/metadata-decision`, `.../chunk-decision` and `.../candidate-decision`; the retry `POST /api/review/decisions/{id}/send`; `GET /api/review/pending`; and the workflow's lookup `GET /v1/reviews/decisions/{id}`. Code in `modules/Probata/probata/server/review/`. 42 devbox tests pass. They check the routes, the identity rules, store-then-send, failures and resends against an in-process journal, and the Temporal client against a real Temporal dev server (Update with validator, Update-ID dedupe, query). **Built, not checked:** the PostgreSQL journal (`journal.py`, its three SQL statements), the table DDL `sql/bootstrap/package_review_decision_20261116.sql` (not applied; a DBA applies it), and the `pending_all` listing. **Keycloak test client (E5) created 2026-11-16:** `propria-review-test`, realm `propria`. It is confidential, client-credentials only, with the audience mapper `propria-platform-api`, full scope off, 15-minute tokens, and no MCP scope. The secret is at ovh-app `/data/probata/secrets/keycloak/propria-review-test.client-secret` (root 0600) and in `~/.secrets/keycloak-review-test.env`. Checked by reading a token back: `azp propria-review-test`, `aud propria-platform-api`, `sub a86e22cf-fe57-4594-943f-5a099b448a44`, no realm roles. **Open:** (1) **Parent session's three steps.** Add `propria-review-test` to `KEYCLOAK_JWT_ALLOWED_CLIENTS`. Set `REVIEW_TEST_CLIENT_ID=propria-review-test`, and set `REVIEW_TEST_WORKFLOW_IDS` to the parity run's workflow ID, passing both through `deploy/exec.yaml` platform-api. Then redeploy platform-api. Until then no agent can send a test decision. (2) `CS_OWNER_SUBJECTS` is not passed in `deploy/exec.yaml`, so the reused owner check `is_owner` still accepts the tailnet-owner bypass and subjects without a prefix. Set it to Matt's two subjects to make "only Matt" strict. (3) The live Update path is unproven until S1 is deployed. |
| E4 Brain ingest off | `deploy/brain.yaml` `DOCUMENT_INGEST_ENABLED: "0"` (`7b6cddf4f`). **Not deployed:** the coolify-write tool needs Matt's `/mcp` sign-in. |
| A1 Codex bridge on NIM | **Done 00:58.**
  - **Model:** the bridge's default `ultra` is now NIM's `nvidia/nemotron-3-ultra-550b-a55b`. It's set in the devbox's root-only worker `/root/.local/libexec/propria-worker` and its proxy allow-list `propria-model-proxy.py`, with backups `*.bak-20261116`. The free OpenRouter copy stays as `ultra-free`.
  - **Proof:** a live bridge task returned `NIM-OK` in 11 s. Health reports the NIM model; the host bridge `/opt/remote-codex-mcp/devbox_runtime.py` was relabelled and restarted.
  - **Sign-in:** the devbox Codex is signed in with Matt's ChatGPT account (`codex login status`: Logged in using ChatGPT; user kasm-user). The bridge's root worker doesn't use it.
  - **Open:** the bridge and worker scripts aren't in Git (host `/opt/remote-codex-mcp`, devbox `/root/.local/libexec`). Account and key rotation is a later task (owner). |
| A3 swap | `surreal-analysis` (production SurrealDB 4.0.1) holds 4.96 GB of swap; the Brain 0.56 GB. A restart clears it; that's Matt's call. |
| Devbox browser login | KasmVNC user `msalem85` added to `~/.kasmpasswd` (backup `.kasmpasswd.bak-20261116`). It takes effect after the devbox restarts; `kasm_user` with `VNC_PW` works now. |
| Codex front-end handoffs (Matt 08:38 "Start writing handoffs for Codex to start wiring up the front end") | Written, not dispatched: `codex-frontend/` (README, F0 preflight, F1 Metadata P1, F2 stages + Chunks P2, F3 Claims & Knowledge P3, F4 work-product views). Order by backend readiness. Backend gaps G1–G10 in its README (chunk-plan reader, decision read-back, OpenAPI bodies, `CS_OWNER_SUBJECTS`, Brain proxy, conflicts reader, B11 views, People card, nothing deployed, no E1 run on `chatgpt`). Supersedes PHASES.frontend / PROMPTS.frontend F-lines. _Claude Code · Opus 5.5 · 2026-11-16_ |
- **D7 done 18:49:** `modules/Probata/probata/registry/formats.yaml` (30 formats, 15 aliases, 16 unplaced detector IDs). `registry/check_formats.sh` passes on the devbox. Receipt: `docs/receipts/2026-11-15-mvp-wave1-D7.md`, which lists the parent session's edits.

D2 and D3 start once D1 reports.

## B0 baseline (2026-11-15)

Run on the VPS devbox `devbox-pd3xc78ahqkfswq12bpfqgy1-20261112T152913` (host ovh-files 100.91.190.107), lane `/home/kasm-user/work/b0-baseline-20261115`, source = `git archive` of `modules/Probata/probata` at commit `f752c03f7` (no Probata changes in `53d97026c`). Failures are listed as found; nothing was fixed. Go 1.27.4, Node 22.23.5. _Byline: Claude Code · Sonnet 5.5 · 2026-11-15_

| Check | Result | First failure |
|---|---|---|
| engine `go build ./...` | pass | — |
| engine `go test ./...` | 2 packages FAIL, rest ok | `engine/postgres` `TestToolkitRecoveryMigrationContract`: `open ../../../../../Consignatio/casebible/catalog_reconcile/toolkit_recovery_catalog_20261004.sql: no such file` (a sibling module outside the copied subtree, so a copy artifact, not proven a repo defect); `engine/profferworker` `TestToolkitValidationDeploymentContract`: "platform worker supervisor no longer runs the Go worker and the Python worker" |
| sbv `go test -tags fts5 ./...` | pass | — |
| `uv sync --frozen --extra dev --inexact` | fail (exit 1) | `Unable to find lockfile at uv.lock` (no `uv.lock` is tracked in `modules/Probata/probata`) |
| `uv run pytest -q` as briefed | fail (exit 2) | `Failed to spawn: pytest` (dev extra not installed because the sync failed) |
| `uv run ruff check server tests` as briefed | fail (exit 2) | `Failed to spawn: ruff` |
| extra: `uv run --extra dev pytest -q --continue-on-collection-errors` | 2155 passed, 92 failed, 108 errors, 173 skipped | collection error `tests/release/test_cocoindex_completion.py`; failures include `test_public_surface.py::test_five_tools_discovery_read_and_explicit_write`, `test_release.py::test_embed_safe_defuses_every_data_uri_and_never_sends_blank` |
| extra: `uv run --extra dev ruff check server tests` | 21 errors | 10 E701, 8 E702, 3 E402 |
| Brain (`inite-brain`) `pnpm install --frozen-lockfile` | pass | — |
| Brain `pnpm test:unit` | 401 of 577 suites failed; 2093 tests passed, 11 failed | 390 or more suites: `Must use import to load ES Module` for `@nestjs/common@12.3.2` (jest wants Node 24.9+ for require(esm); devbox Node is 22.23.5). Real test failures (11): 0135_flexible_reconcile (2), alloy replica scrape, `docs/openapi.json` artifact match, hooks script executable, six industry-pack JSON artifact matches |
| Workbench web `npm ci --no-audit --no-fund` | pass | — |
| Workbench web `npm run build` | pass | chunk-size warning only |

Notes: the briefed Python commands cannot pass on current main (no lockfile), so the extra rows are the usable baseline. The Brain suite needs a Node version the devbox does not have; its 401-suite failure is an environment mismatch until Node 24.9+ is available there.

SurrealDB address drift: `forks/inite-brain/propria/RUNTIME.md` now says surreal-analysis, `ws://100.91.190.107:8479/rpc`, 4.0.1. The cutover receipt says 8471-8473 still answer on surreal-analysis, and the Brain's deployed env still points at 8473, so 8479 is the documented address, not a changed setting. Dated "verified on 3.3.4" statements in `docs/planning/unity-conversion-20261109/*` (e.g. BRAIN-DEEP-DIVE lines 74, 442, 488) were left as dated observations and need an owner call.
