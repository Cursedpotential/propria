# HANDOFF 2026-11-30 — orchestrator day session (03:00–15:46 EST)

> _Byline: Claude Code · Opus 5.5 · 2026-11-30_
STATUS: PARTIAL
BUILD_STATUS: UNKNOWN. Agents ran targeted devbox tests: the Go packageprocess/profferworker tests pass and test_review_decisions has 58 passing. No full build ran.

Continues `HANDOFF-2026-11-30-orchestrator-session.md`. Owner words are in Engram `conv_0vJmrj0toHs9M5QK5e0ic`.

## DEAD (new today)

- **The old Propria portal:** the Coolify app propria-portal, its routes, homepage.int, homepage and progress.int DNS, and the Logto app "Propria Portal".
- **oauth2-proxy and OAuth on `int.`:** the app was deleted. The `int.` names are tailnet-only with no OAuth.
- **Cognee:** evaluated and not adopted.
- **kasm.int:** a duplicate of the devbox. Its deletion is in progress.

Earlier dead systems: see `docs/DEAD-PIVOTED.md`.

## PIVOTED

- **The Brain fork → a modular extraction pipeline:**
  - convert: Docling
  - detect: spaCy + Presidio, detection only
  - decide: d1.2
  - extract: LangExtract
  - model: Muse Ember
  - store: Surreal
  - Temporal runs it, with an owner review hold.

  The design is `docs/planning/extraction-bakeoff-brief-20261130.md`. The Brain is not deleted until the owner accepts the new output.
- **Container Studio stays as it is** (sort and prepare). Later it gets wrapped as langchaingo agent tools (TASK-296).
- **Upstreams:** raw IPs and UUID container names → MagicDNS names and shared variables. Logto is now reached as `logto:3001`.

## RULINGS (owner, today)

- **Expand existing frameworks first:** LangChain, LangGraph and Dify are "the 3 heavy industry hitters". Licences don't matter: "personal single person project".
- **"No bake offs.** If it works it works, if it doesn't I have a list."
- **"Keep it modular and interchangeable."** The tool for each stage is set by a shared variable.
- **Presidio is detection only.** The anonymizer runs only at brief prep, for court-ready documents.
- **The decide stage:**
  - neutral is allowed
  - more examples
  - never a single message
  - "needs more context" widens the stretch, sends it to a reasoning model, then to the owner
- **SurrealDB stays:** case data, agent memory (temporal) and the catalog. Foundry and MindsDB are later federation options.
- **No UUID URLs or raw IPs anywhere;** use stable names.
- **The review guard is loosened.** An agent may submit decisions for Matt, recorded with `acted_by`.
- **Aliases:**
  - **Every named contact is a person** (especially Katrina's contacts). The name is the identity; dedup is by number.
  - **Never merge on a first name** (about 5 Mikes and 3 Brandis). A different area code means a different person.
  - **The raw tables get nothing.** Name fields go only on the normalized tables ("just add a field").
  - **One alias table:** `C:\Users\matts\OneDrive\Case Bible\alias-table.csv` is the single editable source, reloaded with `identity_registry_to_surreal.py --alias-csv ... --apply`.
- **Numbers:**
  - 810-292-9302 is Matt's and 810-292-9303 is Katrina's. The registry's 295 numbers were wrong and are retired.
  - 810-268-9630 is Katrina's, used until 2024-11.
  - Matt's other real numbers: 810-336-4855, 810-268-2739, 810-252-2779, 810-275-1930.
- **Test data:** "If it lands correctly they stay. If we rerun they go."
- **No password rotation** ("no rotate").
- **Never restore deleted files.** Recover what is needed from Stele (task lists) and Engram (owner words), or from git history.

## Verified-live state

| Thing | State |
|---|---|
| Repo | main at `8e43b13fb`; clean apart from `.a2a-bridge/` (leave it) |
| DNS-01 | Saved in Coolify (API: PUT/POST `/servers/fmuao9enq3nxk8qw5hqjzzce/proxy/...`). Wildcard `*.int` cert valid to 2027-02-28; old per-host certs removed (`2df80eb83`) |
| Coolify | Internal at `coolify.int` (tailnet). Coolify runs on ion-control |
| Routes | `int.` names are tailnet-only with no OAuth. 32 shortnames point at the tailnet IP. login. 200, mcp. 401 |
| SMS (TASK-21) | 4,011 messages (158 SMS, 3,853 MMS) in analysis/main for +18103533592, with names and America/New_York time zone; device:8103535467 → Matthew S. Salem |
| Aliases | 388 persons, 1,404 identifiers (472 system), 896 identifies, 6 merge candidates. Files: alias-table.csv, alias-unsure.csv |
| Down apps (502) | attu, databasement, edit, family-court, fileflows, librechat, llmprobe, metabase: not running |

## Running at handoff

> _Correction 2026-11-30 16:32 (Claude Code · Opus 5.5):_ the cleanup agent finished (`aa57c68f1`, TASK-298 comment `49691259`): run 01a22d9f, the 9630 review_decision, the /tmp debug files and kasm.int are all deleted. The extraction lane belongs to **Codex**; my extraction agent was stopped with no changes made. Owner answers: d1.2 is on OpenRouter, so refresh the LiteLLM list; P2 approval goes through the loosened guard; the held-candidate DDL is not yet approved (owner checking). The lines below are superseded.

- **Cleanup agent.** Deletes:
  - failed run 01a22d9f and its 9630 decision
  - debug files in /tmp on ovh-files
  - the kasm.int route and its DNS record
- **Extraction pipeline agent (Opus, TASK-22), first slice.** It:
  - adds d1.2 and Muse Ember to LiteLLM
  - builds the stage interfaces as Temporal activities
  - runs `pkg_b0acbecdf0d6dcf6ec5f3edd` (63 chunks) up to the review hold

  It must not approve anything or delete the Brain.

## UNRESOLVED

- **legal.int returns 401.** The app still expects the old oauth2-proxy session and needs a code change.
- **Eight apps are down.** The owner must say which to restart and which to delete.
- **Three Coolify shared variables need deleting in the UI:** LOGTO_ISSUER_URL, OAUTH2_PROXY_CLIENT_ID, OAUTH2_PROXY_CLIENT_SECRET.
- **The owner deleted many Coolify config items by hand.** Nothing live has been checked against what he removed.
- **REVIEW_AGENT_PRINCIPALS is not set.** P1 went through the tailnet-owner path instead.
- **Two contact exports are not in the master sheet:** `Documents\contacts.vcf` and `Documents\matt salem contacts.csv`. They look like copies of the 2019 files.
- **The agent-workers route is broken.** It points at `contextforge@docker`, which no longer exists.
- **ContextForge `/servers/<uuid>` aliases:** 24 of them, recorded in a TASK-293 comment. The fix is a deterministic UUIDv5 per alias (TASK-294).

## Pending owner decisions

- **Analysis and extraction:** the owner wants the whole path finished in one front end: ingest → containers and sorting → extraction and review → work products → display, edit, print, email, transfer to Advocatio. Discussion was opened. Next question: start from the output end or from the analysis end?
- **TASK-72 UI plan:** paste the prompt into Codex. The handoff is `docs/handoffs/HANDOFF-2026-11-30-task72-ui-plan-for-codex.md` (`e03fe54b3`).
- **The 8 down apps:** restart or delete each.

## Next steps

1. Read both agents' reports. Verify them, then relay to the owner.
2. Continue the analysis and extraction discussion with the owner. Discuss; don't implement.
3. Clear the UNRESOLVED items as the owner directs.

## Owner working-style contract

- Orchestrate, check and discuss. Agents implement, using cheap models where possible.
- Make measured tool calls.
- Look up recorded rulings (Stele and Engram) before asking.
- Commit only work that is settled.
