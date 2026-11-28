# Handoff — E1 deployed, first live run waiting at P1 (2026-11-16 22:25 EST)

> _Byline: Claude Code · Opus 5.5 · 2026-11-16._ Written at Matt's request ("yess!", 22:23) to start the next stretch in a fresh session. Facts only; owner rules are in `docs/OWNER-RULES.md` and root `AGENTS.md`, not repeated here.

## Read first (owner rules set today, all recorded)
- Nothing moves yet (11:22). Files are never renamed; the template names only the new package folder and container (11:24). Containers/packages exist to stop agents ripping files apart.
- One engine: Go Proffer worker; Python and other languages run as memory-capped child steps (09:32–09:36). The engine is a langchaingo agent that runs the whole process (10:34–10:35). One feature per capability (10:44).
- Agents may start flows; container creation, package membership and final commit stop at Matt (11:13). Everything viewable as it processes; rejects restartable (11:15–11:16).
- No throwaway tests: prove live on real data (11:17). Surreal DDL reviewed first (16:45). Pull the `platform_bldr` index first (09:44).
- Her messages: detect, record dates provisionally, STOP — another chat owns the rest (22:20). AI chats: file date = provenance only; per-conversation/message dates count; the date talked about ≠ the event date (22:15–22:16).
- Never read data/records into context; use DuckDB/ugrep/SurrealQL aggregates that return only the answer (22:21–22:22). Questions: AskUserQuestion; several → one answer artifact (16:58). Matt's short answers often reply to an earlier question (16:48).

## Live now
| App | Commit / state |
|---|---|
| proffer-worker `d24bb9eoo47qtw9eq1xc6u64` | `6daec2304`; step runner 27 steps, 4 GB budget; schema setup once (ledger `schema_migrations` 4 rows, `schema_catalog` 41 tables, `package_chunk_plan` SCHEMAFULL) |
| propria-platform-api `rz41wqhpjfh1rj796ixvjhfs` | main after `6daec2304`: gates (agent-token start `/api/intake/packages/{pkg}/process`, held drafts, per-file commit pause, `restart_stage`), Superindex reads removed from Container Studio, Studio naming/pins/rescan flags/resources, P2 read routes, search `/v1/search` with scopes + `scope=code`, Codex F1/F2A/F2B cards |
| brain `gqvp41flx6eri9ltcvdbu32o` | `c37833128` + migrations 0175/0176; ingest off (503). **0177 not deployed** (on main, `c025d7932`/`dd2699004`) |
| superindex `f12skzwshwp85b1k4lbgm0pp` | STOPPED (dead; never redeploy) |
| probata-db `platform` | `intake.package_review_decision` + commit-pause CHECKs applied |
| container_studio/workspace | `name_key` unique indexes + 2-row backfill done |

## First live E1 run (waiting on Matt)
- `package-process-2137f48560d364450e16f532916eebb00259420b4727d42265a5c93102402421`, chatgpt `pkg_b0acbecdf0d6dcf6ec5f3edd`, started by the agent's own Keycloak token.
- File `chatgpt/_TO_SORT/export_2025-12-20_hash.zip`, file_key `fd4a30eb8d612a81ff6c74d1d`: verified, 225 records (217 messages, 212 dated; newest 2025-12-19), generation `875974539a31…`, `output_state: draft`, waiting at **P1 revision 1**.
- Known defects in this run: P1 proposes file_created_at/discovered_at = 2026-11-13 (the B2 copy) instead of content dates; message text is mojibake (UTF-8 read as cp1252). Both are being fixed by builder `datesfix` (code only); after deploy, restart the stage or re-run.
- Codex has the run ID (A2A) for its cards.

## In flight
- **datesfix** builder: P1 content dates per conversation/message (file date kept as provenance), encoding fix at parse, Matt's three-clocks words into OWNER-RULES/E1. Narrowed at 22:20: detection + provisional dates only. Not deployed.
- **Codex** (A2A agent-pid11196, `http://127.0.0.1:5821`): front-end fixes from `docs/reviews/2026-11-16-codex-frontend-review.md` (F1 fix, F2A small fix, F2B redo screen). Codex owns front end; Claude owns backend + all deploys.

## Waiting on Matt
- Apply the detector rescan (dry run done, receipt `docs/receipts/2026-11-16-detector-rescan-dry-run.md`; 0 triage picks lost). He said yes (22:17) then stopped work at 22:20 — **ask again before running `--apply`**.
- SMS container `SMS-K_KINZEL` / package folder `SMS-KK-8102689630-021825` proposal (adopt only) — after the rescan.
- P1 review of the chatgpt run (better after datesfix deploys).
- Security gap: `TAILNET_AUTH_BYPASS_ENABLED=true` and `CS_OWNER_SUBJECTS` unset on platform-api → every desktop browser counts as Matt; fixing risks lockout — ask first.
- Open questions (unanswered): screenshot record model (G6), lock vs editable revisions (G7), legal-bundle name (G9). Geo (G3) answered: stays where it is.
- Micah's stage-1 request answered (Engram `conv_ijQJ3txhfp5dMcu3t5Sov`); M1–M5 folded (`53c5e4685`, `e98a354cb`).

## Not done / next
- `propria/staging` database (approved name; design in the Surreal review) — not built; drafts currently live in `propria/platform` gated by the commit check.
- Brain 0177 deploy; repair tools are registered steps with writes off (`REPAIR_STEP_WRITES_ENABLED` unset).
- Repair-overlap consolidation (XML sanitizer port) — see `docs/planning/intermediate-intelligence-20261113/REPAIR-TOOLS-INVENTORY.md`.
- langchaingo agent itself — not built (E1 design updated).
- Geo raw-ingest rework on the step runner (branch `wip/georaw-20261114`).
- Devbox redeploy for Matt's KasmVNC login (`KASM_EXTRA_USER/PW` set in Coolify; image fix `7bc562c00`) — not done.

## Pointers
- Engram: `conv_X-QQmtKiywxvEYoU5v0vB` (E1 build), `conv_ijQJ3txhfp5dMcu3t5Sov` (donor/front end, Micah).
- Coolify write client used: scratchpad `cw.py` (ContextForge virtual server); plugin `coolify-write`.
- Builder rules: scratchpad `builder-common.txt` (copy into new briefs).
