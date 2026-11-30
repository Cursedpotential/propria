# HANDOFF 2026-11-30 — orchestrator session close

> _Byline: Claude Code · Opus 5.5 (Fable 5.2 advisor) · 2026-11-30_
STATUS: PARTIAL
BUILD_STATUS: UNKNOWN. Agents reported devbox test runs per lane, but no full build ran this session. The proffer-worker image build is known to FAIL on one test that still expects the bucket literal `salem-data`.

## UNRESOLVED (mandatory)

- **TASK-21: SMS into the normalized tables.** No SMS rows have been written to Analysis yet.
  - Why: the run is waiting at P1 for owner approval. Two code gaps also block it: no writer for the P1 device record, and no `call` table.
  - Tried: the P1 values were prepared and nothing was submitted.
  - Shortcomings: the SBV viewer in production is still the 11-24 build.
- **TASK-22: the Brain sends 73% of chunks to `_general`.**
  - Why: our embedder scores chunks 0.06–0.46 against a 0.30 threshold.
  - Tried: diagnosis only. The cause is reproduced on 63 real chunks and is not fixed. The fork audit has been handed to Codex.
- **TASK-293: DNS-01 certificate resolver.** It is not applied.
  - Why: it needs a proxy restart, and no tool can perform one safely.
  - Shortcomings: the `int.` certificates can no longer renew through HTTP-01.
- **TASK-298: removal of the dead systems is incomplete.** The n8n engine coupling, the authentik headers and the keycloak prefixes remain, and the Coolify and DNS deletions are pending.
- **TASK-263 item 4: the module-by-module sweep for literals.** The remaining modules are ContainerStudio, Intake, the Probata server, casebible, scripts, vestigia, family-court and tool-runner.
- **TASK-250: the AGENTS.md rewrite.** The ledger is done; the rewrite has not started.
- **Docstore.** Indexing of new text has not been confirmed since the NVIDIA key fix.

Claude Code orchestrator session, 2026-11-29 18:00 to 2026-11-30 01:00 EST. The owner's words are kept verbatim in Engram `conv_0vJmrj0toHs9M5QK5e0ic`. No agents are running.

## DEAD

The following are dead. Code removal is done for most of them; see TASK-298 for the remaining pieces.
- Superindex
- Weaviate
- Neo4j (code removed)
- Agno and AgentOS
- Xplorer
- Walks
- Portkey
- Authentik
- Keycloak
- Infisical
- n8n

## RULINGS (this session)

- **Root `AGENTS.md` HARD RULES.**
- **PRP-002 §1 "one platform, one of each thing":**
  - one API
  - one file handler per format, with SBV the only full parser for SMS
  - every shared or changeable value is a Coolify shared variable
  - version two (WebMCP, MCP App) must not be designed out
- **Holdings:** one deployment, with separate read and read-write tool servers.
- **Exposure:**
  - the root domain is public
  - `mcp.` is public, behind authentication
  - `int.` names are reachable on the tailnet only
- **Packages and containers:**
  - A package is one atomic unit: a file, a directory or a ZIP. Its dependent files and its extractions stay inside it.
  - A ZIP is kept as the hashed, unchanged original.
  - Packages are named in human-readable subfolders; the original files are never renamed.
  - Containers are `Matt_messaging` and `Katrina_messaging`.
- **Phone numbers:**
  - Matt: 810-353-5467 (Boost) and 810-493-2840
  - Katrina: 810-353-3592 (`KK-Android-Boost`) and 810-268-9630 (`KK-Android-TMobile`)
  - 2018–19: 810-292-9303 is Katrina, 810-292-9302 is Matt, and Katrina had an 810-869 number whose last digits are unknown
  - Matt also had about 20–25 burner numbers
- **Tests:** run real files through the real workflows, and clear the test outputs afterwards.

## Done this session (pushed)

- **Holdings collapse** (TASK-265).
- **Simplification items 2–7:** removed the Python worker and Neo4j, unified the queue, made the embedding model and chat models come from the registry and LiteLLM, set up Coolify shared variables with `config/shared-variables.json`, made all Workbench calls in-process, and switched to one NVIDIA secret.
- **TASK-293 sign-in:**
  - the Logto callback allow-list is removed, so dynamic client registration is open
  - RFC 8414 discovery is added
  - the Holdings aliases work
  - all 22 `int.` names are tailnet-only
- **Dead-system removal** (TASK-298). Code and config are done for all five.
- **TASK-22:** the P3 review screen loads in 16 s instead of 457 s. The 5,000 cap is removed. S5 uses the native commit and `pack-mapping.json`.
- **TASK-250:** the five-week reflection ledger (232 errors, 17 patterns) is at `docs/planning/agents-md-rewrite-20261129/ledger.md`.

## BLOCKED ON OWNER

1. **Confirm permanent deletion** of these stopped resources:
   - Coolify apps infisical and keycloak, and the service casebible-n8n
   - the `WORKBENCH_KEYCLOAK_JWT_*` environment variables
   - five DNS records
   - the related volumes (listed in TASK-298)
2. **Proxy restart for DNS-01 certificates** by about 1 Dec. The steps are in `docs/planning/routing-auth-plan-20261129/traefik/PROXY-DNS01-CHANGE.md`. The first `int.` certificate (kasm) expires on Dec 31.
3. **Retry Letta Cloud** sign-in.
4. **TASK-21 (SMS):**
   - Approve the P1 values (in the TASK-21 comments) and say who submits them.
   - Approve the package name `SMS-MS-8103535467-110225`.
   - Whose phone produced `sms-20251021220238.xml`?
   - Approve the fix for the missing writer of the device record.
   - Approve the `call` table DDL.
   - Approve loading aliases into `registry.entity_alias`.
5. **TASK-22:**
   - Choose the Brain admin key.
   - Choose the routing fix: a classifier, a threshold change, or new pack descriptions. Wait for the Codex audit first.
   - The worker image test still expects the old bucket literal.
6. **TASK-298 decisions:**
   - n8n inside the Go engine
   - renaming the `X-authentik-*` headers
   - the `keycloak:` subject prefixes
   - LibreChat
7. **About 45 public DNS names** (coolify, workbench and others) each need a decision.
8. **Go-ahead for the AGENTS.md rewrite** from the ledger (TASK-250).
9. **Search and Case screens:**
   - The Search screen is rejected. Remove the good/bad toggle and add a file tree and real filters; this belongs to the UI redesign, TASK-72.
   - The Case "people and identifiers" screen reads the dead `si.si_comm_events_20260918`. Remove the screen, then confirm dropping the `si.*` tables.

## Handed to Codex

The Brain fork override audit: `docs/handoffs/HANDOFF-2026-11-30-brain-fork-override-audit.md`, with a comment on TASK-22.

## Open Stele tasks created this session

- TASK-250
- TASK-290 to TASK-298

## UNCOMMITTED

The working tree still has files that are not part of this session's commits:
- Two handoffs from earlier sessions are deleted. Restore them with `git checkout -- docs/handoffs/HANDOFF-2026-11-29-{holdings-integration,private-extraction}-closeout.md`.
- Other leftovers belong to other lanes.
