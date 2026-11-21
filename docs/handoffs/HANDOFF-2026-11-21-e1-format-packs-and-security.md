# Handoff: E1 process fixes, format packs, and the desktop compromise (2026-11-21 01:05 EST)

> _Byline: Claude Code · Opus 5.5 · 2026-11-21._ Session 874cc2e7, Propria `main`. Written at Matt's request (`/handoff`). Facts and pointers only; rules are in `docs/OWNER-RULES.md` (bottom entries 2026-11-16 to 11-21) and root `AGENTS.md`. Continues `modules/Probata/probata/docs/handoffs/HANDOFF-2026-11-17-container-studio-into-the-go-agent.md`. A copy of this file is in `%TEMP%`; this repo file is the authoritative one.

## THE GOAL
Everything below is plumbing for the intermediate work products in `docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/START_HERE.md` (typed objects, six artifacts, behaviour records, eight living outputs). None has been produced from real data yet.

## DEAD (do not resurrect)
- Superindex app (stopped 2026-11-16; never deploy `f12skzwshwp85b1k4lbgm0pp`).
- Legacy Container Studio Accept move and `remove_moved_version` (deleted source versions): removed in `d86225333`.
- `derive_sms_threads_activity` (wrote `<xml>.derived/` beside originals): unregistered `7795598c8`.
- `promote-local` CLI and the CLI `candidates rescan` subcommand: removed (`04177f507`, `cefd0496e`).
- "SBV DEMOTED 2026-08-02": an agent's commit (`de1ca9f12`), never Matt's words; still present in 7 docs (see Open work 4).
- "drive-comments is its own candidate": invented, removed `49a71b244`; those files are unclassified until Matt decides.

## PIVOTED
- SBV keeps every SMS Backup & Restore attribute (`33ee8a607`); streaming parser 1.4.0 → 1.5.0 (new generation).
- SMS detect and the candidate rescan run as workflow steps with start/status routes (`bf135c00c`), never by hand.
- A provisional Takeout is locked from every other detector, the rescan and the census (Matt 2026-11-18 08:50–08:52; code in `bf135c00c`).
- The only move of case files is Matt's approved workflow switch into the container (Matt 2026-11-18 08:54–08:55); not yet checked in code (Open work 3).
- Format packs (Matt 2026-11-21 00:28): one folder per format (detect, fields, route, normalize, fixture); raw saved before normalize (00:51); every parser checked for complete extraction (00:53).

## RULINGS recorded this stretch (verbatim in `docs/OWNER-RULES.md`)
`3c35b2b5e` (packages whole, nothing moves, container then package, SBV, originals), `0c7cd9c3d` (no detectors in a Takeout), `1eafea682` (provisional Takeout lock), `fbc4962d4` + `16005197d` (the one move = approved workflow switch; approval page can be the switch), `c56d650df` (normalization flow after conversation selection, 2026-11-20 14:10), `a0485c1ee` (raw before normalize), `dbc997499` (every parser checked). Also in Engram `conv_X-QQmtKiywxvEYoU5v0vB` (Matt's 2026-11-16..18 messages verbatim, saved 2026-11-20 13:55).

## Live state (checked)
| Thing | State | Evidence |
|---|---|---|
| proffer-worker `d24bb9eoo47qtw9eq1xc6u64` | `bf135c00c`, healthy, steps=29, schema setup once | start log 2026-11-20 21:19Z |
| propria-platform-api `rz41wqhpjfh1rj796ixvjhfs` | `bf135c00c` (`SOURCE_COMMIT`), 0 tracebacks; `/health`, review, studio, search, `/api/studio/api/sms/sets/jobs/*`, `/api/studio/api/candidates/rescan/*` all 200 | `modules/Probata/probata/scripts/ops/check_platform_routes.py` run 2026-11-21 00:22 |
| chatgpt run `package-process-2137f485…` | waiting at P1 (old dates); needs Matt's reject before new dates show | same check |
| ovh-app / ovh-files | apt upgraded 2026-11-20 16:47 (7 / 94 pkgs; Docker 29.10.0, Tailscale 1.104.7); 4 pkgs left on ovh-files; **reboot required on both, not approved** | `/var/log/apt-upgrade-20261120.log` |
| On main, NOT deployed | goagent `69b67af88` and processing queue `8e83a7251` (other session "XML exports and AI chats clarification", local_4e673314…); `2837517a0` (route-check script); docs commits | git log |
| surreal-analysis `container_studio/workspace` | other session applied 8 `processing_*` fields + index `package_processing_queue` on `package` (its report, 2026-11-21 00:26) | not re-checked here |

## In flight
- **Builder `sbvroutes`** (branch `sbvroutes-20261121`, worktree `_worktrees/sbvroutes-20261121`): make the SBV extract path format-generic (registered format, `parseonly.New(format)`), one parser identity `sbv_streaming:<format_id>:1.5.0` from one Go function used by `packageprocess/workflow.go`, `superindex/sbv_context.go`, `engine/agent/tools.go`, and Intake `investigation/sbv_context.py`; Intake accepts per-format positions; Go+Python parity tests. **A format is routed to SBV only if its independent completeness test passes** (fixture read independently, every source field must reach the stored raw record). Not merged. Corrections sent at 01:05-01:06: detection must recognise structure, not only the file name (Matt 01:05), and **byte-level sniffing belongs in Container Studio, recorded in the package/member metadata and passed to the parser** (Matt 01:06); the builder was told to revert any detection edits in `packageprocess/detect.go` / SBV `parseonly.DetectFormat`, take the format from the adopted member's metadata as Extract/Verify input, and report where Container Studio would write that field (path:line) without building it. Next piece of work after this branch: the Container Studio side (detector writes the sniffed format into member metadata). **Re-run its tests yourself before merging** (Matt: "I don't trust you anymore").
- Other session's work (queue, agent): its own lane; it messages here by SendMessage.

## Open work (order)
1. Review/merge `sbvroutes` after re-verifying; send the merge hash to the other session; deploy proffer-worker + Platform API together on Matt's go (Intake code ships inside both images; parser identity must match).
2. Normalization flow: design at `docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/07-normalization-flow.md` (`335ffefba`), advice only; Matt has not chosen view vs written table (adviser recommends written `message` table). Then build it as a workflow step.
3. Check the placement path does exactly Matt's 08:54 move (whole package, own subfolder in the container root, `.propria` folder, no renames, only on approval).
4. Remove the false "SBV demoted" lines: `docs/OWNER-STATEMENTS.md:772`, `scripts/owner_statements/candidates.tsv:1453`, `modules/Probata/probata/docs/DECISION_LOG.md:258`, `modules/Probata/probata/docs/reference/sms-backup-restore-xml-fields.md` (lines 6-7, 72-75), `docs/COORDINATION.md`, `docs/planning/reingest-etl-pipeline.md:276`, `COMPACT-SUMMARY-2026-08-24.md`; rebuild that reference from `docs/references/files/sms-backup-restore/synctech-xml-fields.md`.
5. Save Matt's pasted `sms.xsl` and SyncTech page under `docs/references/files/sms-backup-restore/` (he asked; not done).
6. Candidates in their own tables (they share `cs_container`/`cs_package` with real ones): Surreal adviser first, then Matt.
7. Legacy `ProfferWorkflow` still routes SMS XML to the unregistered derive Activity; retiring it is Matt's call.
8. **One format ID and one schema end to end (Matt 2026-11-21 01:09 "YES!")**: the registry format pack is the single source; Container Studio detection writes the registry ID into member metadata (with byte-level sniffing, Matt 01:06); SBV importer IDs (`smsbackuprestore-xml`, `chatgpt-official-json`, ...) and Container Studio provider/fingerprint names map to it, then the `aliases` in `registry/formats.yaml` are removed; parser raw records, extraction and normalization read the same ID and schema.
   Naming (Matt 01:10-01:14, OWNER-RULES): exports `<platform>_<export>_<format>` (`smsbackuprestore_sms_xml`, `smsbackuprestore_calls_xml`); standalone documents `document_<type>`; loose email `email_<type>`; single AI-chat files `chat_<service>_<format>` (`chat_chatgpt_md`, `chat_gemini_md`; Matt 01:16). Lowercase (Matt 01:14).
   **Package format decides the parser (Matt 01:17-01:19):** never the container; a package (one file, a ZIP, a folder) gets a package format in its metadata that selects a multi-step parse plan, whose steps parse each member by its own member format.
9. Format packs steps 2–3: move existing formats into one-folder packs; new packs only as real files arrive.

## SECURITY INCIDENT (2026-11-20) — read before using any credential
- Desktop `cursed-ws-1` (`100.65.61.2`) was compromised since **2026-11-02 08:00 EST**: NetSupport RAT (`C:\ProgramData\Prodclear\...\client32.exe`, C2 `167.148.201.93:481`) + Lumma Stealer (hidden `node.exe` from `C:\ProgramData\NodeView` / `WebPackage_*` / `DesktopUI`) + a reinstaller (12 fake tasks, encoded PowerShell from `kefnart.com`). Entry: ad-redirect `sulphurises.motorcycles` 07:59. Attacker used Matt's logged-in browser 2026-11-20 14:29–16:16 (both Gmails, Walmart, PayPal, `mycvv.ru`); Amazon taken over twice the week before; fake "Windows Update" screens.
- Report (with hashes, IOCs, timeline): `E:\AI_Workspace\Security-Incident-2026-11-20\INCIDENT-REPORT-2026-11-20.md`; decoded dropper: `...\dropper-task-decoded.txt`. Sent to Matt.
- Removed (verified): RAT file + process, its 2 tasks + 2 more, 12 dropper tasks (admin, Matt ran it), `NodeView` HKLM Run entry, malware folders and random zips, Snipaste, Screenshot HD, WhatsApp (Matt's request). Still present: task `\desktop-ui` (its folder is gone; admin removal command given to Matt), `\Desktop Commander Remote` (Matt's own tool from 2026-10-30; his call). ESET and Defender scans run by Matt.
- **Treat every credential on that desktop as stolen**: everything under `C:\Users\matts\.secrets`, `~/.ssh/ovh`, the Keycloak agent client, Coolify/ContextForge tokens, B2 keys, Tailscale. Rotation not started (Matt asked "make new SSL certs"; he has not said whether he means web certificates or SSH keys). Do not create or store new secrets on that desktop until it is reinstalled.
- VPS side checked clean from outside: SSH blocked publicly on both; all SSH logins in 14 days from tailnet addresses (but many from `100.65.61.2`, the compromised desktop); no foreign tailnet device; 144 stale offline `codex-environment-*` nodes to delete in the Tailscale admin.

## BLOCKED ON OWNER
Reboot both VPSs; SSL certs vs SSH keys; account lockdown from his phone (Google ×2, Amazon, Walmart, PayPal, bank, WhatsApp linked devices); Windows reinstall; normalization view vs table; plugins folder now `E:\AI_Workspace\__FUCKYOUplugins\` (docs still say `E:\AI_Workspace\plugins`): update docs or temporary?; P1 reject on the chatgpt run; which SMS XML goes in `SMS-K_KINZEL` (dry-run candidate is the 1.78 GB Feb 2025 backup; he expects ~2.6 GB); drive-comments files; retire `ProfferWorkflow`; Lansweeper (installed 2026-11-20, scanner) keep or remove; Desktop Commander Remote keep or remove; delete the 3 `cf-oauth-metadata-proof-*` stopped containers (ovh-app) and `sandbox-certs-*` (ovh-files).

## UNCOMMITTED
`docs/agents-md-restructure/FOLDER-STANDARD-PROPOSAL.md` (not this session's; untouched). Everything of this session is committed and pushed.

## Mistakes this stretch (do not repeat)
- Hand-ran the rescan with `docker exec` (2026-11-17). Use the workflow routes.
- Deleted every Claude session's Temp scratch folder (2026-11-20 13:40) after saying only old ones would go; lost the `cw.py` Coolify client (use the `coolify-write` MCP tools instead).
- Told Matt the code was "never checked"; it had been reviewed repeatedly, the reviews missed workflow-level paths.
- Dumped private browser history into a tool result; use domain-only, filtered queries.

## Suggested skills for the next session
- `karpathy-guidelines`, `hyperfocus:hyperfocus` (standing directives).
- `surrealdb:surrealdb` (+ `surreal-graph-adviser` agent) before any DDL (normalization table, candidate tables).
- `duckdb-skills:read-memories` and Engram `search(project="Propria")` before stating any rule.
- `tackle:verifying-before-claiming` when merging `sbvroutes`.
- `ops:ops-ssh` / `ops:ops-tailscale` for key rotation and tailnet cleanup once Matt has a clean machine.
