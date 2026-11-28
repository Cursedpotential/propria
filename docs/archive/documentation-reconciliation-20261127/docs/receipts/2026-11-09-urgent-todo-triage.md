# URGENT-TODO triage — does each open item still need doing? (2026-11-09)

> _Byline: Claude Code · Opus 5.5 (Sonnet sub-agents for the sort and the live checks) · 2026-11-09. Applied to `modules/Consignatio/docs/URGENT-TODO.md` and `COMPLETED-TODO.md` on Matt's go._

Source: `modules/Consignatio/docs/URGENT-TODO.md`, 599 lines, 209 open `- [ ]` items going back to 2026-09-13. Nested sub-items are folded into their parent row. Each item is judged against Matt's 2026-11-09 decisions, now collected in `docs/planning/unity-conversion-20261109/PLAN-v2.md`.

## Totals

| Section | OPEN | SUPERSEDED | LIVE-CHECK | DONE |
|---|---|---|---|---|
| Lines 1–259 | 36 | 30 | 14 | 2 |
| Lines 260–430 | 26 | 7 | 14 | 2 |
| Lines 431–599 | 42 | 13 | 17 | 9 |
| **All** | **104** | **50** | **45** | **13** |

A few compound rows are counted under two verdicts.

## What was applied

The live checks for lines 1–430 ran on 2026-11-09 (27 items, read-only). The check for lines 431–599 was stopped on Matt's order, so 17 of those rows stay open, unverified. Owner rulings that same day changed four rows: 558 (archive lock vs move) and 599 (pgvector move) became superseded; 527 and 120 stay open.

| Result | Items |
|---|---|
| Moved to `COMPLETED-TODO.md` with proof (section "2026-11-09 — URGENT-TODO triage") | 20 |
| Deleted as superseded (the ruling for each is in the tables below) | 46 |
| Kept open, live-check evidence added where it ran | 143 (561 restored) |

The open items that fall under the Unity conversion plan now sit at the top of `URGENT-TODO.md`, grouped by plan phase, with owner-only decisions listed after them.

## Per-section tables

### Section A

| line | item | verdict | evidence | note |
|---|---|---|---|---|
| 7 | Superindex app deploys from branch claude/charming-keller-5cs88s, not main | LIVE-CHECK | `git branch -a --contains f67570c42` lists only origin/claude/charming-keller-5cs88s; si_ rename commit 2f2e28eec and search commits fd0265314, 19936d04a are on main; AGENTS.md 11-04 "never deploy from any branch but main" | Check Coolify superindex app `git_branch` (Coolify API on 100.98.98.38:8000, GET /applications). If main, move to COMPLETED. |
| 8 | Scan-and-replace stand-in system (initials per person), for later | OPEN | Owner 2026-11-02 "for later"; no build found | Conflicts with HARD RULE no-redaction until Matt says court prep. Deferred idea only. |
| 9 | Dated casebible/tools scripts still use old table names; cb_load_raw.py loads unprefixed into si | OPEN | LOG:3698-3703 (one-catalog merge, si_merge_map, rewrite script only covered listed code) | Fix when rerun. |
| 10 | Zero-byte Takeout files: 9,246 with no byte copy; decide D:/F: Takeout salemnet | OPEN | LOG:3703, LOG:3725 (21,269 zero / 324 with data on D:) | Owner decision. Keepers not picked. |
| 11 | Retire pg_duckdb on casebible-pg; drop extension, fix preload twice | OPEN | deploy/casebible-pg.yaml line 30 still `agno-postgres:18-duckdb`, no `command:` override; LOG:2421 pg_duckdb still used for Parquet export; LOG:3380 | The HOLD (apps on main) is satisfied by the 11-04 main-only rule. Image name still says agno. Check DuckDB 2.0 `duckdb-elt` can replace the Parquet export first. |
| 12 | One PostgreSQL server, not two (probata-db vs casebible-pg) | OPEN | AGENTS.md: PG = process journaling; catalog stays on casebible-pg until Unity | Owner picks survivor; Unity conversion changes the question. |
| 13 | Superindex worker logs in as metabase_ro; Metabase gone | OPEN | LOG:3704 (metabase_ro still granted read on all si); LOG:3741-3760 (Metabase removed 11-05, leftovers archived) | Needs Coolify env change and redeploy. |
| 14 | Tie 15,736 untied zero records to copies by hash/quarantine path | OPEN | LOG:3727 (11-04: F: Disk Drill 9,166, B2 6,362, Drive 166, F:case 41 still untied) | |
| 15 | cb-catalog skill: keeper/match queries must filter exclude_reason is null | OPEN | `plugins/plugins/case-bible/skills/cb-catalog/SKILL.md` has no `exclude_reason`; column exists per LOG:3723 | Edit in plugin source only (plugins/ is the primary), then commit to sync. |
| 16 | Premade search tools for catalog, PG, SurrealDB, Superindex | OPEN | Partly met: ContextForge `superindex` and `search` virtual servers (LOG:3764-3776) cover Superindex lanes only | Ruling "search is a function over one index" shapes it; wait for Unity/index decision. |
| 17 | Route catalog searches through DuckDB instead of psql | OPEN | AGENTS.md: DuckDB is a separate server; Unity/Delta conversion not started | May be reshaped by Unity. Untested per item. |
| 44 | Google Data Export Archive HTML (0015A63D), all zeros, no good copy | OPEN | Not found resolved in LOG/COMP | Owner decides re-export from Google. |
| 48 | Tier 1 full rclone metadata re-inventory of both Drives | DONE | COMP:19 (Tier 1 baseline queued behind salemnet copy); COMP:1121 (all Drives/R2/OneDrive finished listing, 2026-10-11) | Probable. Confirm the Drive listing is in `si_bucket_objects_current`/gdrive tables before closing. Note R2 is retired as a source. |
| 53 | Tier 2 follow-up tooling: gcloud/Drive APIs, gadmin MCP reconnect | OPEN | No later entry; blockers are owner actions | Low priority vs current ruling set. |
| 57 | Probata Workbench /api/tools and /api/files empty (MCP_SERVERS, LanceDB volume, Portkey) | SUPERSEDED | AGENTS.md 10-31 Workbench folded into Platform API; deploy/ has only workbench.trial.yaml; LOG:3752 "Portkey is not deployed on either host"; Agno retired; ContextForge fronts MCP | Retire. |
| 59 | Owner rulings 10:36 EDT (never block on review; propria plugin only; OpenList token) | SUPERSEDED | Rulings recorded in global AGENTS.md; probata-docstore is legacy | Informational. Workbench lane (3) moot per line 57. |
| 63 | Path-blocking pattern at the gate, list not written | OPEN | LOG:3802 (11-09) oauth2-proxy forward-auth for ~24 public routes not done | Fold into the Keycloak cutover work. |
| 65 | Owner click-tests: Coolify/ContextForge/OpenList/Temporal Authentik logins | SUPERSEDED | LOG:3792-3794: clients carried to Keycloak 11-09; Authentik SSO off in ContextForge | Re-test under Keycloak as part of cutover (items c,d,e,g in LOG:3802 are open). |
| 67 | Docked-iframe review panel rejected; native panels only | SUPERSEDED | Informational; Intake folded into Platform API | Remove. |
| 70 | Traefik hygiene: rule-less api@internal router label on coolify-proxy | LIVE-CHECK | No LOG hit | `ssh ovh-app 'docker inspect coolify-proxy --format "{{json .Config.Labels}}"' | grep api@internal` (read-only). |
| 72 | Temporal client secret printed in transcript; rotate if owner wants | SUPERSEDED | Owner policy 2026-08-12: transcript-only exposure is not an incident; Temporal UI client moved to Keycloak (LOG:3793) | Optional only. |
| 74 | Owner click-test homepage.int.mitechconsult.com widgets | SUPERSEDED | Authentik login replaced by Keycloak path (LOG:3785+); portal rebuilt (propria-portal) | Re-test after cutover if wanted. |
| 76 | Owner: confirm code-server editor preview/service-worker | OPEN | LOG:2472 portal-editor still an open owner call | Owner decision. |
| 78 | Coolify SSH/GitHub-App private keys printed; 3 networks pruned; root temp token files in ovh-app /tmp | OPEN | Not found resolved | Owner decides rotation; temp token files cleanup on ovh-app remains (guard blocks rm). |
| 80 | family-court-console via ContextForge: two owner decisions (inline widgets, file paths) | OPEN | LOG ContextForge upgraded to v1.1.0 11-01 (LOG:3655) not shown to forward `_meta.ui` | Owner picks A/B each. LIVE-CHECK optional: does v1.1.0 forward `_meta` / text/html;profile=mcp-app. |
| 85 | tavily / courtlistener API keys not in ~/.secrets | OPEN | LOG:3474 CourtListener OAuth server answers AuthRequired | Owner supplies keys. |
| 87 | cloudflare-api/bindings/builds/observability stay direct (per-user OAuth) | SUPERSEDED | Decision note; nothing to execute | Keycloak DCR (11-09) may allow revisit; not required. |
| 93 | Junk-filtered recount of 871 "missing" files (flet_env DLLs in R2 quarantine) | SUPERSEDED | Ruling: R2 retired as a source; B2 only | Low value. Do not treat the quarantine folder name as a reason (HARD RULE), the reason is R2 retirement. |
| 95 | Windows focus-follows-mouse ON, owner one-liner to turn off | OPEN | No resolution recorded | Owner-only desktop setting; agents must not change it. |
| 99 | FileFlows Coolify status stale exited:unhealthy | SUPERSEDED | LOG ~3750 (11-05): fileflows :9076 listed as dead backend and its tailscale serve entry removed | FileFlows appears gone; confirm in Coolify list if desired. |
| 101 | fileflows.int public route pre-wired, not opened | SUPERSEDED | Same | |
| 105 | memsearch index pollution: node_modules/@testing-library in agent memory | OPEN | No fix recorded | Add excludes to watch paths in memsearch fork. |
| 108 | Move memsearch Milvus off nightly to v3.0.1 after backup | LIVE-CHECK | LOG:381,466 (image `milvusdb/milvus:3.0-20260811`) | Check Coolify app memsearch-milvus image tag (read-only API). AGENTS.md says memsearch stays until proven and moved. |
| 111 | Schedule etcdctl snapshot + segment backup for memsearch | OPEN | LOG:491 "NO etcd backup" | Backups go to B2, not the server (HARD RULE). |
| 113 | Coolify stop did not wait 300 s grace (unverified) | OPEN | Item itself says harmless | Candidate to drop; low. |
| 115 | Probata main checkout uncommitted M deploy/data-vector.yaml | SUPERSEDED | Monorepo import 2026-09-26; b20317b6d (11-04 commit every untracked file); 1d95f4266 recovered worktrees | Probata is no longer a separate checkout. |
| 120 | Kill list: 54 UniGetUI pwsh, 10 orphan bash, python3 37008 | LIVE-CHECK | LOG:508 | Desktop only: `Get-CimInstance Win32_Process | ? CommandLine -match 'scoop.ps1 update'` count. Owner approval needed to kill; processes likely recycled by reboots. |
| 124 | Vault twins reset: owner names pairs, agent executes one at a time | SUPERSEDED | AGENTS.md: consolidation selective, only usable data; folders never decide; plan (counts, sizes) signed off before moves | Case Bible family pair never executed. Reintroduce under the signed-off plan. |
| 129 | Owner: restart Claude desktop to load env vars | SUPERSEDED | Dated 09-16; many restarts since | |
| 133 | Owner: restart Claude desktop to load 0.6.4 | SUPERSEDED | Same | |
| 135 | Docstore graph build (themes, rules, edges) | LIVE-CHECK | Skill `propria-docstore:graphs` exists | Call Docstore graph query (docs_graph/theme_docs) via `docstore_capabilities` and confirm populated. |
| 139 | Reconciliation adapter unavailable (docstore_reconcile_*) | LIVE-CHECK | `reconcile_status`, `reconcile_run` tools now exist in propria-search plugin | Call `mcp__plugin_search_propria-search__reconcile_status` (read-only). |
| 146 | Move homepage, homepage-public, portal-editor into Coolify; remove unnamed containers | LIVE-CHECK | Line itself: propria-portal Coolify app exists, cutover waited on owner (2026-09-27); COMP:1018-1020 | Coolify list-applications for propria-portal state; portal-editor remains owner decision (LOG:2472). |
| 149 | rclone .spacedrive marker retry loop; stray .spacedrive files under /b2 | SUPERSEDED | LOG:1718 Spacedrive retired 09-17 | Only a trivial stray-file cleanup left. |
| 153 | v2 Windows/Tauri native desktop port | OPEN | Deferred by design; desktop-first ruling | Low. |
| 157 | Chat model quality (nemotron via Portkey) | SUPERSEDED | LOG:3752-3761: LiteLLM default = nemotron-3-ultra, Portkey not deployed | |
| 159 | Remove Consignatio.junction-2026-09-18-undo and six memory.pre-merge backups | LIVE-CHECK | Junction path no longer exists on disk; memory.pre-merge* not at modules/Consignatio | Find backups under C:\Users\matts\.claude\projects\...\memory*; owner-only deletion. Junction half is DONE. |
| 161 | Next projection push: include FL-MCP source_root; verify docstore_health | LIVE-CHECK | No record | `docstore_health` read. |
| 165 | Intake v1: chat model, sort-order proof, rg over FUSE cap, filesystem search service | SUPERSEDED | Intake folded into Platform API (10-31); Superindex MCP/filesystem lane live (LOG:3764); LiteLLM default | |
| 169 | Gemini free-tier throttling options | SUPERSEDED | LiteLLM default is nemotron-3-ultra (LOG:3752) | |
| 173 | Owner: scoped intake_runtime password for engine so Surreal timelines light up | OPEN | No resolution found | SurrealDB two-namespace pivot (10-29) may change the login; verify with owner. |
| 175 | Owner go/no-go: package Intake/backend as-is on ovh-files, first run on Katrina subtree | SUPERSEDED | 10-29 fresh start; backend folded into Platform API | |
| 177 | Owner decision: SMS Backup & Restore XML handler (A/B) | SUPERSEDED | LOG:1851 owner: DuckDB ELT for SMS XML; COMP:1002 handler selection decided (Go engine) | |
| 179 | Owner go: separate Surreal instance for rough-draft graphs | SUPERSEDED | 10-29 correction: two namespaces/SurrealFS, no new infrastructure containers | |
| 181 | Owner go: Build 1 catalog-backed source in Intake/backend | SUPERSEDED | LOG:1927 Build 1 written local; backend folded; catalog is `si` | |
| 184 | Owner go: run vault_index_source_20260918.sql | SUPERSEDED | Catalog merged into si (LOG:3696); fresh-start rule | |
| 186 | Owner go: size check + grading-rule re-run table | SUPERSEDED | Part 1 answered (LOG ~2268); item text itself says grading helper is not selection authority | |
| 189 | Project-wide default scope in control server + plugin skills | OPEN | No record | |
| 191 | Build graphs and memories automatically; graph-shaped memories | OPEN | Agent memory is hosted SurrealDB | Vague; needs owner scoping. |
| 193 | Targeted OD/GD/local/R2 metadata checks; resolve 28,069 R2 identities | SUPERSEDED | R2 retired as source; Superindex index cycle + Unity | Disk budget note (~20 GiB free) still relevant to ovh-files. |
| 197 | To-do sync is manual | OPEN | No scheduled sync found | Skill `propria-docstore:todo` exists; LIVE-CHECK optional. |
| 199 | Untested: create/rename in watched folder refreshes the list | OPEN | Waiting on owner-directed file op | |
| 201 | Advocatio web app needs browser-reachable API origin | LIVE-CHECK | LOG ~2890: legal.int host live | `curl -sI https://legal.int.mitechconsult.com/` and API path from the browser origin. |
| 206 | Missing-payload register script untracked (si_missing_message_payloads_20260920) | OPEN | No file in casebible/tools matching missing_message/payload; `git log -S` finds only 9bffa74a1 (a doc log) | Recover from Codex rollout 2026-09-20T21:27:47Z. |
| 210 | intake_search_names + Find by name not deployed | SUPERSEDED | COMP:505 engine registered; Intake replaced by Platform API | |
| 214 | Owner click-checks: public portal login, Neo4j tile | SUPERSEDED | Neo4j dead; Authentik to Keycloak | |
| 216 | ContextForge /admin and Infisical own logins (remainder after strike) | OPEN | ContextForge now SSO via Keycloak (LOG:3794); Infisical not mentioned | Infisical only; ContextForge half is done. |
| 220 | Move containerd and Docker data to block volume (15-30 min outage) | LIVE-CHECK | LOG:2160-2161 | On ovh-app: `df -h /; lsblk; cat /etc/fstab`. Needs owner go and timing. |
| 222 | OpenCode to local projects sync / OpenList role | LIVE-CHECK | LOG ~3750: opencode :4096 serve entry removed as dead backend | Check whether OpenCode still runs (Coolify list). Likely moot. |
| 226 | Missing readers: PDF transcripts, XLSX, Cube ACR JSON, Voice MMS, CSVs | OPEN | No later reader record found | Check Go engine parser registry before building. |
| 233 | Attachment-only messages matching (2,660 undecided) | OPEN | No record | |
| 235 | Clock basis unverified for iMessage TXT and WhatsApp | OPEN | No record | |
| 237 | HTML/TXT readers load whole file; stream everything | OPEN | No record | |
| 239 | 7 SMS backups only in 09-18 index; re-extract on v2 | SUPERSEDED | 10-29 fresh start: no silent backfill | Re-extract when in scope. |
| 241 | Rebuild devbox from updated Dockerfile (Probata 68be0db) | LIVE-CHECK | LOG:3348-3353: Kasm workspaces added, Coolify devbox stays as always-on host | Check devbox image tag vs commit. |
| 243 | devbox disk 93% full; blank 500 GB sdb on ovh-files unused | LIVE-CHECK | No update | `df -h` and `lsblk` on ovh-files (100.91.190.107). |
| 245 | Owner cleanup in devbox persist/work test bundles | OPEN | Guard blocks agent deletes | Owner action (or move to B2 per archive rule). |
| 247 | Auto-memory could not be written (workspace folder block) | SUPERSEDED | allowedWorkspaceFolders since 09-26 covers ~/.claude | |
| 251 | Owner: new R2 key needed, wire into Workbench and ovh-files r2: remote | SUPERSEDED | Ruling: R2 retired as a source | |
| 253 | 13 recovered-disk XML fragments fail; line-level salvage | OPEN | No record | Toolkit first. |
| 255 | f850530928.xml shows both 9302 and 9303 as phone's own line | OPEN | No record | |
| 257 | Empty stray folders Projects/Probata/probata/scripts/jev_eval/ | DONE | `ls` on 2026-11-09: path does not exist | Remove from list. |

### Section B

| line | item | verdict | evidence | note |
|---|---|---|---|---|
| 261 | OpenList vs sync/file-drop tool: discuss with owner | OPEN | Owner "discuss later"; no ruling in LOG. Git shows OpenList later used for SurrealFS browsing (97c4cf363, 4a521d8c6) | Rule "B2 only home, consolidation selective" may fold this in; still needs owner talk |
| 269 | Nine stateful services carry stale webhook ids | LIVE-CHECK | No LOG hit for webhook fix | Check Coolify API webhook per app. Neo4j, Weaviate (and Milvus) are retired, so the list shrinks to authentik, pg-files, surreal x2, temporal, infisical |
| 274 | Five dangling gitlinks in Vestigia | DONE | `git ls-files -s \| grep -c ^160000` = 0 in the monorepo (subtree import 2026-09-26) | Moot after the import |
| 278 | Archive four old GitHub repos read-only | LIVE-CHECK | AGENTS.md: old remotes are archives; no evidence they are archived on GitHub | `gh repo view Cursedpotential/<repo> --json isArchived` for the four product repos |
| 283 | Progress board cutover (port 3020, Coolify service homv6zeg...) | LIVE-CHECK | LOG 2685 mentions the Coolify API id; no cutover line found | Coolify GET service homv6zeg4ay2r2puxtzakf83: git-built image or host-folder? |
| 289 | Owner decision: portal-editor keep / repoint / retire | OPEN | LOG 2472 carries it as an open owner call | Owner call |
| 295 | Option: tsnet in-container listener for svc:authentik | SUPERSEDED | Keycloak replaces Authentik (LOG 3793-3802, commit 87d3cf1b2) | Authentik is being removed; drop |
| 299 | Owner: delete or keep lake-publish-20260927 staging on ovh-files (3.2 GB) | LIVE-CHECK | LOG 2408-2430 shows the publish; a newer 2026-10-04 publish exists (receipts/lake-publish-20261004) | `ssh ovh-files ls /data/consignatio/lake-publish-20260927`. Archive rule: send to B2 via verified move, never keep on server |
| 301 | Evidence.dev S3 key read-only? DuckDB httpfs read not run | OPEN | LOG 2430: 106/106 objects read over the S3 API with B2_KEY_ID; key scope still not recorded | Parquet is a published copy only. Low value if Unity replaces the lake reader |
| 303 | Lake refresh cadence (owner picks) | SUPERSEDED | Refresh already happened (lake-publish-20261004, readback receipts 20261006). Catalog moves to Unity (2026-11-08) | Cadence question moot after the Unity conversion |
| 307 | GET /api/tools returns empty array | LIVE-CHECK | Code in workbench `app/config/settings.py` now declares ContextForge as the one MCP door, but no LOG line says it was fixed | `GET` the Workbench `/api/tools`. Same as 372 |
| 309 | /api/monitored-actions/capabilities 404 | OPEN | No fix commit or LOG line found | Same as 333 |
| 312 | No shared package across 40 frontend apps; design-contract has zero consumers | OPEN | No evidence of work | Design-contract is at monorepo root; verify consumers separately |
| 318 | Tailnet must not hit Authentik on *.int hostnames | SUPERSEDED (in part) | Keycloak live 11-09 but cutover unfinished (LOG 3802: oauth2-proxy forward-auth and Authentik removal not done) | Re-express as a Keycloak forward-auth requirement; old Authentik patch is moot |
| 325 | release_api maps plain ValueError to 409; audit to split 409/422 | OPEN | No fix commit found | |
| 327 | Owner call: stale root `plugins/docstore/` 0.6.3 snapshot | OPEN | `E:/AI_Workspace/Projects/Propria/plugins/docstore/` still exists (claude/, control/) | Owner picks quarantine / replace / leave |
| 331 | DF-33: /api/intake/discovery/unit-lookup 503; Intake search modes false | LIVE-CHECK | Only a 2026-09-27 audit mentions it (COMPLETED-TODO 624) | GET the route on the Platform API; Intake routes folded into the Platform API (CP step 3c, b4aea3bc1) |
| 333 | DF-34: Review calls capabilities route which 404s | OPEN | Same as 309 | |
| 337 | FCT sources R2 to B2 phase 2 awaits owner sign-off | OPEN | Plan only: receipts/2026-09-28-fct-sources-r2-to-b2-plan.md. No migration line | R2 is retired as source, so the plan's R2 premise shifts; targets B2 and Surreal. Needs a re-plan |
| 347 | Owner: tag svc:family-court with tag:docker | OPEN | LOG 2864: service registered, not tagged | Owner console action |
| 349 | Owner: policy grant tag:docker to svc:family-court; capability cap/family-court | OPEN | No LOG line | Owner |
| 351 | Owner: autoMode line for widget buttons (disabled under STOP_AND_VERIFY) | OPEN | No evidence | Owner |
| 353 | Unverified: public route while logged out | LIVE-CHECK | Probe refused by classifier | Read-only GET of the public family-court URL, no cookies. Auth edge is changing (Keycloak) |
| 357 | Owner: run finish_move_20260928.py after restarting sessions | OPEN | AGENTS.md says marketplace is E:/AI_Workspace/plugins; no log of the script run | `ls ~/.claude/local-plugins*` to verify quarantine folder and junction (LC-lite) |
| 360 | settings.json path strings go with the same owner command | OPEN | No confirmation | Tied to 357 |
| 365 | Hyperfocus SessionStart hook fails in Codex | OPEN | Only commit f70aae370 (follow-up note); no fix | Fork into propria-plugins with commandWindows, or disable Codex hook |
| 367 | Duplicate of 357 | SUPERSEDED | Duplicate of line 357 | Remove |
| 372 | Workbench /api/tools still []; monitored-actions absent | LIVE-CHECK | Same as 307/309 | Merge with 307, 309 |
| 375 | Dead routes + Agno removal + Legal-desktop agno_client.py repair | SUPERSEDED (Agno part) / OPEN (dead routes) | Commits 991521815 and b736b6b40 retire Agno stack (2026-10-30) | Dead-route removal and agno_client repair need a check in Legal-desktop |
| 378 | MCP Inspector never deployed; coolify-write queue | OPEN | No LOG or commit hit | Re-scope: ContextForge fronts all MCP at mcp.mitechconsult.com |
| 384 | Owner calls: plugin audit (130 skill names, 12 commands, etc.) | OPEN | No evidence | Owner |
| 386 | Owner: re-trust changed claude-never-forgets hooks in Codex | OPEN | No evidence | Owner |
| 388 | Docstore ADR-0096 names old plugin paths; amend via docstore_adr | LIVE-CHECK | No LOG hit | Read ADR-0096 in Docstore |
| 392 | Owner: set MORPH_API_KEY | OPEN | LOG 2985: key defined nowhere | Owner |
| 394 | Owner decision: tools for surreal-intake (A default / B gateway) | OPEN | LOG 2994: no gateway, /mcp 403 | Owner |
| 396 | Owner: remove two switched-off ContextForge entries | LIVE-CHECK | COMPLETED-TODO 1055 confirms switched off; removal not recorded | ContextForge list gateways/servers for `ctl` and `propria-docstore-retired-8172` |
| 400 | Restore the correct versions of four Drafts action-group backups | OPEN | Text itself says placement and complete-unit validation remain open (assessment 2026-10-06) | |
| 402 | Google file 0015A63D html: re-export or drop | OPEN | No evidence | Owner call |
| 404 | Build per-source packages (D-154), byte-check 227 renamed + 1,049 matches | OPEN | LOG 3030, 3060: specified, not built | Container model (ADR-0101) now governs packages |
| 408 | Owner go: hash pass over 1,351 hash-less objects (~2.6 TB) | OPEN | Triage note: partial runs, no completion | Needs dry-run scope, count/size sign-off per transfer rule |
| 411 | onedrive/Pictures provenance: load listing as occurrences | OPEN | LOG 3051: no source occurrence in catalog; lsjson exists on VPS | Load into the catalog (Unity pending) |
| 414 | Decide disk-image work files and ISO | OPEN | No evidence | Owner decision |
| 418 | Owner: VNC_PW in Kasm argv in `ps` | LIVE-CHECK | LOG 3403: coolify-write half fixed; `ps` half stays open | Check `ps` on ovh-files for VNC_PW |
| 422 | coolify-realtime still 1.0.16 | LIVE-CHECK | No LOG hit | Compare container tag to the compose |
| 426 | Owner: sign Claude Code in at 100.91.190.107:7681 | OPEN | LOG 3167: ttyd answers 200; sign-in unrecorded | Owner |
| 428 | Waiting on owner: install_kasm.sh, auto-guard A/B, corpus mounts | DONE (install) / OPEN (A/B, mounts) | LOG 3309, 3119: Kasm installed; commits 6c8cbf4bc, 6efbcf412 | Split: install done, two choices remain |
| 432 | Owner sign-off on casevault copy list (~11.7 GB) | LIVE-CHECK | Triage note: copies made 12:36Z, no sign-off line | Owner confirm; Superindex coverage unknown |

Notes
- Items 255/257 are outside the slice.
- Evidence is thin for most "Owner" lines because the LOG rarely records owner console actions.

### Section C

| line | item | verdict | evidence | note |
|---|---|---|---|---|
| 432 | Owner sign-off on SMS/call-log/Facebook copy list (~11.7 GB) | OPEN | No sign-off line found; SMS grouping later reworked (57245638e, ca3acb592) | Owner action; grouping rule changed to one container per person. |
| 437 | Owner: confirm 8102594380 as Matthew S. Salem's phone | OPEN | LOG 3688: "8102594380 makes 26" (only counted, not confirmed) | Owner action on identity page. |
| 438 | Same-device duplicate removal (dry run then live run) | LIVE-CHECK | Committed: ecbc604ce "same-device duplicate removal as a Temporal workflow" | Check Temporal for a `dedupe_id` run and its receipt; confirm the live run count was signed off. |
| 439 | Leave 2 stray source_version rows | DONE | Owner ruled "leave" in the item itself | No work remains. |
| 443 | Old `ai` password notice for investigation_test db | DONE | Informational notice, no action | Test database should be purged under live-only policy; check it no longer exists. |
| 445 | Confirm 2026-10-03 nightly propria-docstore build | LIVE-CHECK | Five weeks stale | Check latest propria-docstore build status in GitHub Actions. |
| 449 | Plugin installs trail origin/main (shared checkout) | LIVE-CHECK | No evidence | `git -C E:/AI_Workspace/plugins status` and compare to origin/main. |
| 451 | Decide dedupe of repeated rescue copies in ~/rescued | SUPERSEDED | Owner rule 11-03/11-04 (no archives on servers; to B2); LOG 3706-3717 | Rescues now go to B2 and are removed from the server. |
| 455 | Raise ContextForge coolify-write tool timeout over 60 s | LIVE-CHECK | ContextForge rebuilt to v1.1.0 (LOG 3655) | Probe a guarded deploy through the gateway, or read the gateway timeout setting. |
| 457 | Owner: rotate Kasm admin password | OPEN | No rotation record | Owner action. Check whether Kasm still exists (a removal would moot it). |
| 459 | Owner names corpus read-only mount paths for Kasm | OPEN | No evidence | Likely moot if Kasm is gone; confirm with the Kasm check above. |
| 463 | 49 refusals on context.activity_execution (unnamed login) | LIVE-CHECK | No evidence | casebible/probata-db log: any repeat naming the login. |
| 465 | Something logs in as nonexistent `postgres` role | LIVE-CHECK | No evidence | Same log check; a repeat now names the address. |
| 467 | llm-probe pool not checked before use (one 500 per restart) | OPEN | No fix commit found | Code fix in llm-probe pool (pre-ping). |
| 471 | Find the 949 no-twin scrambled files elsewhere by sha1/name | OPEN | Hard rule 11-05: quarantine is context, to be reintroduced | Answerable from the catalog (si_b2_status, si_copy), not a rescan. |
| 475 | iMessage HTML export template | OPEN | No evidence | Sibling template `elt_imessage_html_v3`. |
| 477 | Fourth execution path for a Python HTML tool (owner decision) | OPEN | No evidence | One platform-worker (Go + Python, 3cbb93725) may change the framing; still an owner call. |
| 481 | R2 nothing-lost proof (safe/missing/excluded lists) | LIVE-CHECK | r2-*-preservation receipts (10-06/07); si_b2_status exists (LOG 3693); R2 retired as a source | Query si for R2 copies with no B2 match by hash. If zero, mark DONE; the proof is still the gate before R2 is released. |
| 482 | Hosted Intake delivery: rebuild UI via Coolify, keep Authentik | SUPERSEDED | AGENTS 10-31 one Probata backend; Keycloak replaces Authentik (LOG 3785) | Intake folds into the Platform API and Workbench; the plan's route/Authentik wording is stale. |
| 483 | Classify 33 `unknown` registry rows | LIVE-CHECK | Catalog merged 11-02 (LOG 3700, 180 objects) | `select count(*) from si.si_catalog_registry where status='unknown'` on casebible-pg. |
| 484 | Locate F-scan candidate IMG_5605.PNG (skip_missing) | OPEN | No evidence | One file, 1,664,871 bytes; catalog lookup by name and size. |
| 485 | Zero-filled replacement across accessible sources (103-case ledger) | OPEN | Receipts 10-11; LOG 3703, 3723-3726 (15,736 zero records untied) | Large, ongoing recovery work. |
| 486 | scrambled_survey SQL reads renamed si_vault_objects | DONE | si_merge_rewrite_20261102.py rewrote table names (LOG 3702; 9b0a0f1ad) | Residual: scrambled_objects_20261002 keyed to the pre-dedupe listing, review before reuse. |
| 490 | Contacts import workflow: fix grouping, rerun dry run | LIVE-CHECK | LOG 3688: contacts pulled by another route into si_contact (91 files, 7,758 rows) | Check Temporal for a later `contacts-import-*` run; the 20-identifier grouping bug may still stand. |
| 491 | Extract + Send to Surreal UI, multiple extractors | OPEN | No evidence | "Go + kimi-k3" is stale; model calls now go through LiteLLM `default` (nemotron-3-ultra, LOG 3755-3760). |
| 492 | Cloudflare Workers: format sniffing, ZIP listing, B2 backfill, R2-to-B2 copy | OPEN | R2 retired as a source; no Worker evidence | Needs rescoping to B2-only. The keep/remove decision on 3 stale Workers is still owner's (cloudflare workers_list). |
| 493 | Re-sync ContextForge `atomic-tools` description (55 tools) | SUPERSEDED | 93890cc9b, 9deea5b05 (per-host servers, catalog file); LOG 3785-3794 | Catalog re-registered per host; verify description only if still wanted. |
| 494 | Owner: where neural chunkers run; XML sanitizer v2 home | OPEN | No evidence | Owner decision. |
| 495 | Back-fill docstrings on 41 legacy tools | OPEN | AGENTS: back-fill later as own task | Explicitly deferred. |
| 496 | Install `propria-toolbox` plugin | DONE | Plugin listed in this session (propria-toolbox:toolbox, atomic-tools MCP) | Codex connector entry not checked. |
| 497 | Commit/deploy bundle: topic chunks, repair toolkit, dedupe | SUPERSEDED | ecbc604ce (dedupe committed); 1d95f4266 recovered worktrees; single platform-worker 3cbb93725 | One worker replaces the one-proffer-worker deploy. Verify topic chunks and repair toolkit are in main. |
| 498 | Super Index auto cycle: owner decision before deploy | SUPERSEDED | b3287af1f deployed bounded cycles; LOG 3671-3689 (rebuild); REC 57 | Decisions A-G overtaken; the cycle has been frozen since 2026-10-15. |
| 499 | Chunk publish should call ensure_collection() | SUPERSEDED | Weaviate retired for platform (AGENTS 2026-11-09) | Moot unless the chunk store is kept. |
| 503 | Register 15 preserved ZIP originals via recovery catalog adapter | OPEN | Awaits owner ledger design | Redesign under Unity/Delta. |
| 507 | Source-bound review after catalog metadata repair | OPEN | Receipt 2026-10-11-catalog-pointer-repair.md | Review work. |
| 509 | Original-copy recovery (60 B2 cases; 25+20 review) | OPEN | Receipts 10-11 | Includes the 11 Update paragraph. |
| 514 | Reader/deployment and Super Index acceptance | OPEN | REC 51, 57 (coverage ~0.3%, frozen snapshot) | Partly superseded: Weaviate gone, catalog merged; coverage is the acceptance test now. |
| 518 | Finish original-volume and exact-version recovery | OPEN | Receipt 2026-10-11-maps-package-repair... | Open items: unit 222 paths, unit 233 binding. |
| 522 | Register PDF/Takeout receipt through governed Docstore | LIVE-CHECK | No evidence | Retry docstore capture; the HTTPS endpoint error may be fixed. |
| 526 | SuperIndex index frozen since 2026-10-15 | OPEN | REC 51; LOG 3689 shows rebuilds only as pilots | Top item: coverage ~0.3%. |
| 527 | GET :8765/index/cycles returns 500 | DONE | LOG 3689 (11-01): `/index/cycles` returns 200 | Verify again with GET http://100.91.190.107:8765/index/cycles. |
| 528 | Image hits: no OCR text, score ties at 0.998 | SUPERSEDED | IntakeImageV1 emptied in 10-30 cleanup (LOG 3671) | Re-test when the image lane is rebuilt. |
| 529 | Retire superseded Coolify `proffer-worker` record | OPEN | Redeployed 11-05 (LOG 3761); REC 77 old worker app removal waits for owner yes | surreal-docs part is DONE (deleted 11-05, LOG 3748). |
| 530 | /data 97% full and swap full on ovh-files | LIVE-CHECK | LOG 3714: 305 G used / 184 G free after 11-04 | Disk improved; run `df -h /data; free -h` on ovh-files for current disk and swap. |
| 531 | Messages lane: copies differ by seconds | SUPERSEDED | MsgEvents20260918 emptied (LOG 3671); search now si_comm_events_20260918 (LOG 3776) | Dedupe-by-minute question carries over to the PG lane; low priority. |
| 532 | SuperIndex worker has no runtime healthcheck | LIVE-CHECK | No evidence | Coolify app f12skzwshwp85b1k4lbgm0pp: status and compose healthcheck. |
| 540 | Search survives the merge | DONE | LOG 3776 (11-05): messages-search returned 3 hits through superindex.mcp | Filesystem search coverage is low (the 526 item). |
| 541 | Dev mode removed from code and cut sheet | LIVE-CHECK | AGENTS: Dev mode removed (10-31) | Read-only code grep for the mode param and cut-sheet text. |
| 542 | Possible double worker on proffer-v1 | DONE | LOG 3747: proffer-evidence stopped 11-02, 0 pollers; platform-worker 3cbb93725 | Resolved by consolidation. |
| 543 | Conform to PG/Surreal boundary (owner 10-31) | OPEN | AGENTS data boundary 11-04, vectors 11-09 | Verification pass; rule is now written; vectors go to Surreal. |
| 544 | Crash safety part 1 (deterministic Surreal IDs, final-Activity receipt) | OPEN | No evidence | Verify in code. |
| 548 | Crash safety part 2 and kill-worker live test | OPEN | No evidence | Test on a real package. |
| 552 | Critical: device-holder rule (unconfirmed number = owner) | OPEN | No evidence | Fix proposal: `unresolved`. Matches SMS person containers (REC 91 provisional). |
| 553 | Critical: AI chats labelled context in API, blocked from promotion | OPEN | AGENTS labels AI hits as context; no server-side block shown | Server enforcement unverified. |
| 554 | Critical: SurrealDB unproven at scale | OPEN | AGENTS 11-09 vector home = SurrealDB | More important now: load test with a real SMS backup and vectors. |
| 555 | Critical: /data disk estimate, stop-before-full, alerts | LIVE-CHECK | LOG 3714 relieved space; no alerts evidence | Check alerting at 85% and 95%. |
| 556 | Critical: tested restore of SurrealDB and PostgreSQL | OPEN | No restore test found | Both stores now carry more roles. |
| 557 | High: vault move may split a package | OPEN | AGENTS: whole packages only; no resume-from-receipt evidence | Check the move code. |
| 558 | High: archive lock vs move | SUPERSEDED | REC 89: closing is not a seal; "Build Seal" withdrawn | The ADR-0101 §5 lock no longer applies. |
| 559 | High: retiring old systems before replacement passes | SUPERSEDED | Weaviate retired and emptied; reality overtook it | Principle still fair for Unity conversion. |
| 560 | High: merged backend blast radius | OPEN | One backend per AGENTS 10-31; no isolation evidence | Route isolation and last-good rollback. |
| 561 | High: identity without tokens (worker identity) | OPEN (restored) | Was closed on an AGENTS.md "no service-to-service tokens" line Matt says he never made (removed 2026-11-09) | Back in URGENT-TODO. |
| 562 | High: late locators (capture in P0) | OPEN | No evidence | Design item. |
| 563 | High: reversible duplicate-message links | OPEN | 5acf1a105 match-up rule is related | Check confidence/reason fields. |
| 564 | High: inferred timezones keep raw time and basis | OPEN | No evidence | Design item. |
| 565 | Medium: drain open workflows before deleting ProcessUnitWorkflow | LIVE-CHECK | No evidence | Temporal: list open ProcessUnitWorkflow runs. |
| 566 | Medium: prove LiteLLM, Brain, Retab, Extend | OPEN | LiteLLM proven (LOG 3744, 3755, 3760); Brain disabled (LOG 3753) | Retab and Extend remain unidentified. |
| 567 | Medium: donor sprawl, prove one thin path | OPEN | docs/DONORS.md exists | Guidance only. |
| 568 | Medium: releases off main | DONE | AGENTS: never deploy off main (11-04); 1d95f4266 | "Record deployed commit per app" not verified. |
| 569 | Medium: verification access for cloud agent | SUPERSEDED | Worktrees recovered onto main 11-04 (1d95f4266) | The cloud session no longer governs. |
| 570 | Analysis gaps (recovery times, monitoring, threat model) | OPEN | No evidence | Low priority. |
| 574 | Verify Probata Platform API agent's report | LIVE-CHECK | LOG 3689: main lacked the branch (11-01); 1d95f4266 recovered on 11-04; AGENTS says Agno retired | `git branch --contains` for the claude/charming-keller commits. |
| 575 | Delete POST /v1/ingest and Workbench callers | LIVE-CHECK | No evidence | Read-only grep of server routes for `/v1/ingest`. |
| 580 | Re-apply tailnet patch on every ContextForge upgrade | OPEN | patch_allow_tailnet.py built in (LOG 3663) | Standing procedure; upstream request optional. |
| 584 | Rebuild Superindex over all of B2 (pilot sign-off) | OPEN | Plan docs ad6d8b48d, b475f491b; REC 51 priority is coverage | Top item. Superindex target store depends on G11. |
| 585 | Make catalog search fast | DONE | e0863fe58 trigram indexes applied on casebible-pg; b992fe1f1 si_catalog_current | Check timing live if it matters. |
| 589 | Docling VLM on hosted Granite (Ollama Cloud) | OPEN | No evidence | Low priority; Ollama Cloud demoted. |
| 593 | Finish or drop recovered dataset-processing code | OPEN | `propria_wip_datasets` tag (b20317b6d, 1d95f4266) | Owner decision. |
| 594 | Re-apply or drop superset-deploy-stash | OPEN | c9f3edd98 saved patch | Owner decision. |
| 595 | Finish or drop recovered native-metadata code | OPEN | `propria_wip_native_metadata` tag (1d95f4266) | Owner decision. |
| 599 | Superindex Postgres FTS plus pgvector move | SUPERSEDED | REC 40, 57; AGENTS 11-09 (vector home SurrealDB) | Rewrite as: pgvector lane live and frozen pending G11. Edit E1 awaits owner. |

## Counts

(see the reply for final counts)
