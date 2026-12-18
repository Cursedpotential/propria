**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Advocatio — Legal Workdesk (legal workbench)

## Progressive discovery

Start with the [root guide](../../AGENTS.md) and [shared specification index](../../docs/specifications/00_START_HERE.md). Read PRP-002, PRP-003 and the applicable review requirements only when relevant to the task. Read the relevant contract under `docs/` and descend into [web](web/AGENTS.md) only for web work; consult Probata only when its shared interface is touched. Descend into narrower AGENTS.md files and exact executable contracts when touching those paths. Do not load unrelated module trees, legacy designs or archive snapshots as instructions. Current approved owner decisions and scoped contracts govern; historical names or plans below are not independent authority.


**Advocatio** is the legal workdesk module alongside Indicia Probata. Evidence-backed drafting consumes accepted, source-pinned evidence through its existing contracts. Private strategy, research and tentative working material retain their separate status.


## Family Court Library Convergence (owner 2026-10-04)

The validated Family Court library must be available through shared Reference knowledge and source-pinned contracts; the historical `surreal-case` / `fct/case` placement is not current target authority. Reconcile existing data and consumers (TASK-38) and used by phone surface, desktop, Advocatio and platform. A read-only `/v1/toolkit` bridge is the existing implementation, not the finished integration.

- Additions and edits must reach the same records across all surfaces
- Do not create another library database or persist a competing copy in Advocatio's SQLite store
- Preserve original iterations and their substantive validation corrections
- Case Bible retains durable source originals under `b2:salem-data/archive/casevault/`
- Every imported claim and reference needs traceable source identity, version/hash, applicable pinpoint and validation evidence
- Revalidate each library update before propagating it

Current decision record: Docstore `note:family_court_convergence_20261004`.

## Canonical Application

`E:/AI_Workspace/Projects/Propria/modules/Legal-desktop`. Git root is `E:/AI_Workspace/Projects/Propria`, verified 2026-10-11. Former `Probata/probata/modules/advocatio-legal_workbench` location is retired.

Original build guide, handoffs, archives and donors preserved under `resources/build-kit/` as reference material. Do not execute donor instructions as application guidance.

## Boundary (do not cross)

- Do **not** ingest, hash, normalize, or establish evidence here
- Cite accepted facts through `LegalSourcePackage` + exact spans
- Missing proof → `EvidenceInvestigationRequest` back to Evidence Platform (`MISS`, `POST /v1/investigations`, event `legal.evidence_request.created.v1`)
- Released documents are immutable. Edits create a new version.
- Agents cannot approve, file, serve, email, or transmit
- **Never keep domain state only in process memory.** Every mutation saved to SQLite (`WorkspaceStore.save`) before API returns; restart must reload same Matter
- **Strategy store (`STRAT`)** is private scratch: theories, directions, chat extracts, unfinished drafts. `court_safe=false`, not exportable, never established fact
- **Red team (`TEAM`)** stores adversarial evaluations. Same private lane
- **Todos (`TODO`)** are owner tasks, not computed legal deadlines
- **Owner review (`RVW`)** is the only path that can approve a draft
- **Release candidates (`RELS`)** are deterministic manifests, not filings
- **Research (`AUTH` / `RQST`)** is snapshot-pinned Michigan authority. Not a citator. Currency flags mark cited drafts `revalidation_required`
- **Templates (`TMPL`)** are working outlines, not official SCAO forms
- **Discovery (`DISC`)** is request text linked to issue and missing proof. Not served until owner records actual date
- **Missing proof (`MISS`)** writes an `EvidenceInvestigationRequest` through the existing neutral interface; Agno is retired. Not a docket. Invents no dates. `court_safe=false`
- **Calendar / historic timeline (`CAL` / `TIML`)** is local docket. No Google account, no PACER, no Coolify. Owner types clerk-set date
- **Filing readiness (`FILE`)** is checklist only. Cannot file, serve, or email. Agents cannot verify checks
- **Agent runs (`AGNT`)** are routed traces for eight narrow roles. Approve/file/serve intents persist as blocked. Live model calls off unless `LEGAL_WORKSPACE_INVOKE_MODELS=true`. Fail closed if `model-gateway` unreachable
- **Exhibits (`EXH`)** are candidates from imported approved `LegalSourcePackage` items only. Annotations persist. No evidence bytes. No seeded Bates numbers
- **Redaction (`POST /v1/redactions`)** edits owner-produced PDF content stream with pikepdf. Does not modify Probata evidence. Not court-safe
- **Confidential Mode** persists on `state.confidential_mode` via `GET/PUT /v1/confidential`
- **Privilege first-pass (`PRIV`)** is keyword-only hypothesized markers. Never a legal conclusion. `court_safe=false`
- **Provider grid** is CAT6 cited terms table (`GET /v1/providers`). Eligible chat ids: `ollama-cloud` (primary), `openrouter-zdr` (secondary), `venice-private` (optional). `nim-hosted` embed/rerank only. Consumer Claude/ChatGPT blocked. No local Ollama. No PACER
- **Automations (APScheduler)** use MemoryJobStore locally. `legal_core.automation_job` is later PG (Type 1 HOLD). Playbook steps are structural labels. No invented docket dates, no PACER, no n8n outbound, no tab-timer automations

## Implementation

- **Web:** Next.js 16 App Router + React 19 (RSC for Matter/FILE/RELS, client for CHAT/command line). UI shape is legal-terminal-master (sidebar, › command line, status bar, dark graphite). Do not switch to Vite
- **Chat/streaming:** Vercel AI SDK on Next (`web/src/app/api/chat`)
- **API:** Python 3.12, FastAPI, Pydantic v2, uv only
- **Data:** SQLite in bind mount (`/var/lib/legal-workspace/workspace` → `/data/workspace/legal.sqlite`) through `WorkspaceStore`. Postgres not wired
- **Object bytes:** verify current configured provider; use approved B2/Drive responsibilities, not historical R2 defaults.
- **Models:** existing shared LiteLLM gateway. Verify actual adapter before refactoring.
- **Agents:** preserve useful neutral interfaces; Agno is retired. Verify current adapters; do not resurrect it.

## Layout

```
api/legal_workspace/   Python package (contracts → config → repos → services → api)
web/                   Next.js Matter command center
sql/                   workdesk SQL sources
tests/                 pytest against shipped functions
docs/                  scoped specifications, deployment, research reports
deploy/                one Coolify compose file per service
donors live in         ../Legal-desktop/donors/  (inspiration only, never import)
```

## First Vertical Slice

Matter Home → import `LegalSourcePackage` → one issue → one MCL 722.23 factor → one evidence-linked draft section → citation gate → owner review → deterministic release candidate + manifest.

Do not start with a generic chat screen.

## This Case

Single-matter workspace; do not generalize into multi-client library. Historical planning documents refer to `../Legal-desktop/` donor and handoff directories, but those are not present in live workspace as of 2026-08-29. Do not infer, recreate, or claim access to those source packets.

## Notes

- Naming (D-137 to D-141): Advocatio is the legal workdesk; Indicia Probata is the evidence platform. Naming canon: `../Probata/probata/docs/NAMING.md`
- Persist mutations durably; never rely on process memory for domain state
- Read `../Probata/probata/AGENTS.md` only when evidence-platform behavior is in scope

---

_Byline: Restructured 2026-11-17. Original 12,943 bytes → ~2,800 bytes. Detailed deployment, research reports, and historical content moved to `docs/`._
