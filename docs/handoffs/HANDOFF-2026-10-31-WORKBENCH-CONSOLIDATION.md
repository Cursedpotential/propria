# Handoff — Workbench consolidation / simplify (2026-10-31 → 11-01)

Branch `claude/charming-keller-5cs88s`, PR Cursedpotential/propria#49 (open). Read this, root `AGENTS.md`, `docs/DONORS.md`, ADR-0101 first. Spec: `docs/planning/intake-to-view-20261031/SIMPLIFY-CUT-SHEET.html`.

## Goal (owner)
Working intake → process → read → move, as simple as possible, deployed and testable now. Order: finish the simplify agents → merge → all suites → push → deploy 5 apps → live run (mark → process → read → purge). Then fold into one Probata backend (catalog to PostgreSQL), then move-to-vault + live classification list, then queued phases.

## Owner corrections, newest first (the owner's words where they matter)
1. Crash safety: "Do now: derive SurrealDB record IDs from unit, source version, generation and record position, and write the PostgreSQL receipt in the workflow's final Activity. Queue for later: on permanent failure record failed … show the partial generation as incomplete. Then run the live crash test."
2. Data boundary: PostgreSQL = records about the work (units/containers/packages, members, marks, pinned B2 versions, runs, status, receipts incl. move/verify). SurrealDB = actual data. Originals in B2 with manifests. Never copy catalog/receipt tables into SurrealDB. (Replaces SurrealDB-side catalogs/receipts in Intake.)
3. Stage order: context → analysis → owner-flagged evidence. "AI chats are never evidence."
4. Stores: Weaviate and Neo4j dead; evidence SurrealDB-only and empty; Superindex search Weaviate left alone ("don't kill it, I deal with it later"); Kuzu only if needed. Want hybrid search.
5. Queue NER/claims/timelines/entities/events, Brain, SurrealDB features.
6. One Probata backend: "The workbench is supposed to be Probata." Workbench API + Intake routes fold into `modules/Probata/probata/server/`. Replaces the 2026-09-12 isolation rule for these three.
7. Move to vault: copy → verify → delete old; whole package/container only; catalog checked first. Live classification list during processing. "Keep it as simple as possible."
8. Dev mode removed; errors surface clearly, never hidden, never stop unrelated services. (Replaces 2026-10-05 Dev/Live mode.)
9. Agno dead → LiteLLM proxy on the server; web chat via Vercel AI SDK. DuckDB 2.0 everywhere.
10. "Why is there a service token? … Get rid of it." No internal tokens; private tailnet trusted. SBV has no token/password.
11. Simplify everything; remove unnecessary gates/guardrails.
12. "I'm not rotating anything." Use scoped B2 key file `/data/probata/secrets/casebible-b2.json` only. Never use or repeat the master key the owner pasted.

## State (kept separate)
| Item | Designed | Committed | Pushed | Merged to main | Deployed | Live-verified |
|---|---|---|---|---|---|---|
| Cut sheet / plan / AGENTS.md owner lines / ADR-0101 move amendment | ✓ | ✓ | ✓ | – | n/a | n/a |
| Platform API simplify (3f02e9b7, 39180a06, 7f57f150, 0768b4eb) | ✓ | ✓ | ✓ | – | – | – |
| Go engine simplify (`simplify/go-engine`) | ✓ | partial (3 commits) | – | – | – | – |
| Intake simplify (`simplify/intake`) | ✓ | partial (1 commit) | – | – | – | – |
| Workbench API+web simplify (`simplify/workbench`) | ✓ | partial (3 commits) | – | – | – | – |
| Fold / move / classification list / crash-later | designed only | – | – | – | – | – |

## Git
- Main checkout HEAD `0768b4eb` = origin, clean. Commits on top of earlier PR head: 3f02e9b7 Agno retire, 39180a06 Platform API simplify, 7f57f150 ruff format, 0768b4eb AGENTS.md stale-path fix.
- Agent branches (local only, not pushed; base 7f57f150-era):
  - `simplify/go-engine` @ 89961a76 (df27819f dead code, 966b31cf Go Weaviate writers removed, 89961a76 boot never dies) — worktree `.claude/worktrees/agent-a4c1aa47431edec37`
  - `simplify/intake` @ a1446200 (Neo4j adapter removed) — worktree `.claude/worktrees/agent-a2ce964e503bd30d3`
  - `simplify/workbench` @ 3d2dc206 (ecbf214a LiteLLM, 7eefe3bc Dev mode/token/caps, 3d2dc206 Weaviate readers) — worktree `.claude/worktrees/agent-af7c215a209304120`
  - `simplify/platform-api` @ 5ef6c8c0 — already cherry-picked (checked).
- Other old worktrees (earlier lanes, already merged into this branch or superseded): fix/workbench-api-structure, fix/tool-runner-tests, p0/step1-containers (holds Intake venv), retire/standalone-datasets, fix/go-engine-tests, feat/unit-process-web, fix/probata-python-ci, feat/unit-process-backend. Don't delete; quarantine rule applies.
- Merge order: cherry-pick go-engine → intake → workbench onto this branch, rewrite trailers to `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` + `Claude-Session: https://claude.ai/code/session_01Y32DFrrZ2sH9njyd2GoCwz`.

## Agents
All three hit the 5-hour rate limit 2026-10-31 (~14:15 UTC) and were resumed by SendMessage on 2026-11-01 ~05:25 UTC. Collect results from their task notifications; if one stops again, SendMessage its ID to continue (never spawn duplicates).
| ID | Branch | Scope | Must not touch | Last status |
|---|---|---|---|---|
| a4c1aa47431edec37 | simplify/go-engine | engine: boot never dies on optional lanes; token/Dev mode/caps out; DuckDB 2.x; 10-min heartbeat; 429 retry; 16 slots; ScheduleToStart; dead code; Weaviate out except Superindex; PostgreSQL receipt in final Activity (`package_process_receipt_activity`) + unapplied migration | Superindex | was at "drop obsolete query-mode cases" |
| a2ce964e503bd30d3 | simplify/intake | Intake backend: token, Dev mode, file lock, schema-once, caps, verify-as-status, actor pin, duplicates, unit_process deleted, DuckDB 2.0; deterministic SurrealDB IDs (unit_id, version_id, generation_id, ordinal); no catalog/receipt tables in SurrealDB | keep `/messages/search` + propria-search plugin routes working | was at isort/long-line lint fixes |
| af7c215a209304120 | simplify/workbench | Workbench API+web: Agno→LiteLLM, Dev mode out incl. 77ebfd81 mode args, exception handler, CIDR parsing, reader/screen cuts, old intake screen deleted, DuckDB 2.0, Weaviate out except Superindex | `intake_containers.py`, `intake_packages.py`, `intake_connection.py` | was at "proceed with the removal script" |
| ab924da85476a8244 | simplify/platform-api | finished, merged, checked | – | done |

## Next steps (in order)
1. Collect the three agents' reports; review diffs; cherry-pick in merge order.
2. Run suites: Go `go build/vet/test ./...`; Intake via `/home/user/propria/.claude/worktrees/agent-a72f233267b27b681/modules/Consignatio/Intake/backend/.venv/bin/python -m pytest`; BFF via `/tmp/bffvenv` (may be gone after restart — recreate from workbench/api requirements); web `npm run lint && npm run build && npm run smoke`; Probata via agent-ab924 venv (`.claude/worktrees/agent-ab924da85476a8244/modules/Probata/probata/.venv`).
3. Push; wait for PR #49 CI.
4. Deploy the five apps via Coolify, `git_commit_sha` pinned to HEAD: workbench, superindex (+its worker), starter, proffer-worker, duckdb-elt. Coolify MCP is signed in (owner, 2026-11-01).
5. Live run: mark → process → read → purge test data; check `/messages/search` returns real results.
6. **Next deploy: six apps → three (owner, 2026-11-01).** (a) Probata = workbench (`xjbuo6drbwjfby75lalk8bk7`) + propria-platform-api (`rz41wqhpjfh1rj796ixvjhfs`) + superindex (`f12skzwshwp85b1k4lbgm0pp`) as one app/URL, Python Activity worker as a second process from the same codebase, `/messages/search` kept working. (b) Go worker = proffer-worker (`d24bb9eoo47qtw9eq1xc6u64`) absorbing proffer-starter (`r1084s1lsm80fsv4ol9ocij0`) — starter code not yet read; confirm. (c) duckdb-elt (`6xjiaoeqy5czdag6dkltdixr`) stays separate. (d) Retire the `proffer-v1` worker copy in service `f6kiic6d1upammgioqqz2q3h` once nothing still starts work there. No new containers.
7. Fold into one Probata backend (catalog → PostgreSQL; delete `POST /v1/ingest` + BFF promote/runs callers; drop Workbench reads of removed Weaviate data — schema view, health).
8. Move-to-vault + live classification list.
9. Queued: failure receipt + incomplete-generation display; live crash test (kill worker mid-package); normalized messages with named parties; NER/claims/events/timeline (Brain, Synapse, SurrealDB); Superindex migration (owner); hybrid search.

## Open items
| Item | Status |
|---|---|
| Search survives the merge (`/messages/search`, `PROPRIA_SUPERINDEX_URL`) | in progress — plan amended (eecdba79), Intake agent told; not verified |
| Dev mode removed incl. 77ebfd81 behavior | in progress — Platform API done (39180a06); Workbench 7eefe3bc partial; Intake/Go pending |
| One worker per queue | checked in Coolify only: proffer-worker app `d24bb9eoo47qtw9eq1xc6u64` polls `proffer-desktop-v1`; service `f6kiic6d1upammgioqqz2q3h` (proffer-evidence container) polls `proffer-v1`. Different queues, no double polling. No DescribeTaskQueue check; unknown whether anything still starts work on `proffer-v1` |
| Data boundary | recorded (9a29ebb1, AGENTS.md); implementation in the fold; not started |
| Crash safety now | in progress (Go + Intake agents) |
| Crash safety later | not started |
| Platform API fold items | not started |
| Move design | designed only; locked-archive behavior undecided |
| Device-holder conflict (ADR-0101 §9 defaults unconfirmed numbers to owner vs §8 never guess) | not raised with owner; flag, don't resolve |

## Evidence
- PR #49 CI on 7f57f150: Probata Python — ruff pass, format pass ("426 files already formatted"), mypy pass ("Success: no issues found in 233 source files"); failed only on doc-path: `[AGENTS.md] cited path not found: server/agents/`, `server/agents/AGENTS.md`, `server/core/settings.py`. Fixed in 0768b4eb; CI result pending.
- Local mypy (agent-ab924 venv) shows 10 errors in unchanged `server/context_chunks/source.py` 107–155 and `server/analysis/semantica_candidates.py` 228/254; CI does not — environment difference.
- Pre-existing main failures (already commented on #49 once): "81 failed, 2579 passed, 166 skipped, 9 deselected, 34 warnings, 82 errors"; `KeyError: 'AI_CONTENT_TEST_ROOT'`; `dataclasses.FrozenInstanceError: cannot assign to field 'fn'`.
- Nothing deployed or live-verified in this session.

## Dead ends
- Running Probata tools from a venv in the main checkout — use the agent-ab924 venv.
- Keeping a relay layer / service token between Workbench and Intake — owner rejected.
- Agno model adapters — retired.

## Traps
- `scripts/validate.sh` stops at the first failure; local mypy fails first, so doc-path is never reached locally — grep citations by hand.
- An empty `coolify-write-update-application` call was made once by mistake on d24bb9eoo47qtw9eq1xc6u64; the classifier denied it, nothing changed. Always pass explicit fields.
- CodeRabbit skips this PR (over 280 files); Codex is out of credits. Ignore those notifications.
- Agents share the 5-hour limit with this session; resume with SendMessage, never re-spawn.

## Live system (no values)
| Coolify resource | UUID | Due change | Rollback |
|---|---|---|---|
| proffer-worker app | d24bb9eoo47qtw9eq1xc6u64 | redeploy at HEAD; env `INTAKE_CONTEXT_BACKEND_URL=http://100.91.190.107:8765`; drop `TOKEN_FILE` use | redeploy previous deployment from Coolify history |
| temporal-workers-consolidated service | f6kiic6d1upammgioqqz2q3h | none (queue `proffer-v1`); possible removal = owner decision | – |
| workbench | xjbuo6drbwjfby75lalk8bk7 (ovh-app, running:healthy) | redeploy pinned to branch HEAD | previous deployment |
| superindex | f12skzwshwp85b1k4lbgm0pp (running:unknown) | redeploy pinned to HEAD | previous deployment |
| proffer-starter | r1084s1lsm80fsv4ol9ocij0 (running:healthy) | redeploy pinned to HEAD | previous deployment |
| duckdb-elt | 6xjiaoeqy5czdag6dkltdixr (running:healthy) | redeploy pinned to HEAD | previous deployment |
| propria-platform-api | rz41wqhpjfh1rj796ixvjhfs (ovh-app :8000, running:unknown) | redeploy pinned to HEAD (Agno retired, simplify) | previous deployment |
All apps track `git_branch: main`; deploying this branch before merge means setting `git_commit_sha` per app (checked 2026-11-01).
Secrets by path only: `/data/probata/secrets/casebible-b2.json` (scoped B2 key, `INTAKE_MANIFEST_WRITE_CREDENTIALS` → `/run/secrets/casebible-b2.json`), `/run/secrets/proffer-service-token` (being removed), `~/.secrets/probata-db.env` (PostgreSQL logins).

## Open questions for owner
| Question | Default | Blocks |
|---|---|---|
| Device-holder conflict §9 vs §8 | treat as unresolved; don't guess | party attribution on unconfirmed numbers |
| Drop the `proffer-v1` worker copy in f6kiic6d1upammgioqqz2q3h? | check what still starts work there first | worker consolidation |
| Locked archives in a move | refuse with a visible error | move feature |
| `case_management` evidence-item 503s: one error or keep? | return one clear error | fold cleanup |

## Update 2026-11-01 06:25 UTC — merged, deployed, smoke-verified (owner live test pending)
- **Merged** onto `claude/charming-keller-5cs88s` @ `4d8b65acbed0deb25266cc5c25e75c20153ea6ba`: Intake (c2641c21), Go engine (531778e8), Workbench API+web (4d8b65ac), Platform API (earlier). Agents all finished.
- **Suites on merged tree:** Go build/vet/test 74 ok; Intake 7 failed (all pre-existing: publish_spill, temporal_worker, 5 windows_credentials); BFF 1113 passed/12 skipped; web lint 0 errors, build ok, smoke 303/303; Probata CI 59 failed / 2055 passed, every failure also fails on main (diffed by name).
- **Migration applied** to probata-db `platform` as platform_migrator: `intake.package_process_receipt` (owner platform_migrator; platform_runtime has SELECT/INSERT/UPDATE; 0 rows). The worker logs in as platform_runtime.
- **Deployed from 4d8b65ac** (git_branch switched main → claude/charming-keller-5cs88s; platform-api also pinned git_commit_sha from ceb77940 to 4d8b65ac). Rollback: set git_branch back to main (platform-api: re-pin ceb77940), redeploy.
  - duckdb-elt 6xjiaoeqy5czdag6dkltdixr: healthy, 2.0.0, no caps.
  - superindex f12skzwshwp85b1k4lbgm0pp: healthy; /messages/search, /search, /chunks/search, /images/search, /filesystem/search present.
  - platform-api rz41wqhpjfh1rj796ixvjhfs: /health 200.
  - workbench xjbuo6drbwjfby75lalk8bk7: healthy; via https://workbench.tilapia-skilift.ts.net: / 200, /api/intake/roots 200 (b2-vault, catalog), /api/intake/containers 200 (empty), /api/intake/tree?root=b2-vault 200 (10 folders, 1 file).
  - proffer-worker d24bb9eoo47qtw9eq1xc6u64: started, 16 slots; one boot warning (surreal-case not configured → send-to-surreal disabled).
  - proffer-starter r1084s1lsm80fsv4ol9ocij0: /healthz 200.
- **One worker per queue — DONE (DescribeTaskQueue 06:17 UTC):** proffer-desktop-v1 → only the new proffer-worker (1@3a1fcdf7c0a6); proffer-v1 → only the f6kiic6d1upammgioqqz2q3h copy (9@a082db0ff338); superindex activities → one Python worker; universal-import-v1 → none.
- **Superindex search data:** every message/intake Weaviate collection on :8082 has 0 objects (MsgEvents20260918, ProfferMsgEvents20261002, IntakeCorpus, …); Weaviate container up 2 weeks, no delete lines in 14 days of logs, data dir 91.6M. Empty since the 2026-10-15 replacement (old data quarantined per Coolify description). Not caused by this deploy. Owner handles Superindex later.
- **LiteLLM:** no proxy exists and none is configured (LITELLM_BASE_URL unset; Portkey app already exited). Model features (chat, classification, sentiment) return an error naming LITELLM_BASE_URL. Standing one up = new container → owner decision.
- **Behaviour changes the owner will see:** previously marked containers/packages must be re-marked (catalog re-keyed without actor); OpenList WebDAV credential now derives from PROPRIA_WORKSPACE_PASSWORD_FILE; verify mismatches finish `completed_with_issues` with a visible message; upload-receipt HMAC now uses the preview cursor key file (owner may want a separate secret).
- **Not yet done:** owner live run (mark → process → read → purge); kill-the-worker crash test; fold; move; classification list.
