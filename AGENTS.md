# AGENTS.md

Propria monorepo root contract. One Git repository, modules under `modules/`. Read the selected module's own `AGENTS.md` before editing it.

## Architecture Reference

**Unified API Layer** — Single entry point (REST + GraphQL + MCP + WebSocket) for all surfaces. See [docs/blueprint/architecture.md](docs/blueprint/architecture.md) and [docs/blueprint/features.md](docs/blueprint/features.md).

**Owner Preference**: "My preference is a unified API. Across all the surfaces."

## ⛔ THE GOAL: THE INTERMEDIATE WORK PRODUCTS

Containers, packages, detectors, parsers, the engine and the tables are plumbing. They exist to produce the intermediate work products in Matt's original handoff. Those are the centre of this project. Judge every task by one question: does it move a typed record, tied to its source words, toward them?

- **Typed objects from every conversation** (messages and AI chats): assertion, event candidate, observation, recollection, thought, question, evidence lead.
- **Six intermediate artifacts:** Conversation Analysis Packet, Event Reconciliation Record, Evidence Assessment Card, Issue Analysis Card, Investigation Gap Ticket, Change Impact Record.
- **Behaviour records, good and bad**, with contradictions and changed stories.
- **Eight living outputs they feed:** Evidence and Assertions; Chronology and Events; People and Witnesses; Parenting and Orders; Issues and Proof; Investigation and Discovery; Case Strategy; Litigation and Hearing Package.

The specification is fixed: `docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/` (start with `START_HERE.md`), mapped in `COVERAGE.md`. The code is brought to the specification. The specification is never cut down to fit the code. _Claude Code · Fable 5.2 · 2026-11-17, at Matt's request._

## Required Reading Before Beginning Work

Before starting any work, agents **must** read both:

1. **Blueprint** (synthesized architecture + features): [docs/blueprint/](docs/blueprint/)
   - `architecture.md` — System context, DFDs, service topology, deployment
   - `structure.md` — ERD, component tree, agent topology, design patterns
   - `features.md` — Feature hierarchy, user flows, status matrix, wireframes

2. **Intermediate Intelligence Handoff** (source material): [docs/planning/intermediate-intelligence-20261113/](docs/planning/intermediate-intelligence-20261113/)
   - `LIVE-READBACK-20261114.md` — **Live proof** (225 canonical records, 4 conversations, 217 messages)
   - `PIPELINE.md` — Architecture pipeline, phase ownership, model assignments
   - `RECONCILIATION.md` — Contract/component/lifecycle reconciliation (31 variants)
   - `GAPS.md` — 16 gap closures with acceptance tests (G01-G20)
   - `IMPLEMENTATION.md` — Implementation receipt (225 canonical records, 4 publications)
   - `PHASES.backend.md` / `PHASES.frontend.md` — Integration phases (B0-B6, F0-F8)

The blueprint was synthesized **from** the intermediate intelligence documents. Both are required reading; the blueprint provides the synthesized view, the intermediate documents provide the source evidence and live verification receipts.

## RUN ON THE VPS DEVBOX — NOT THE OWNER'S WORKSTATION

**Owner directive, 2026-11-13: sync or copy the code to the existing VPS devbox and run it there.**
This applies to every module and every command below, including dependency installation,
formatters, lint, type checks, unit/integration tests, builds, application servers, workers,
browser automation and data-processing jobs. A small or browser-free check is still a
devbox task. Do not run project commands on the Windows workstation.

1. Edit and inspect source locally; use Git and transfer/orchestration tools locally.
2. Sync or copy the exact source being checked into an isolated task directory in the
   existing VPS devbox. Include the intended uncommitted edits when testing them; a
   committed archive alone does not test those edits. Preserve the monorepo paths and
   concurrent work; transfer only the task's source/configuration, not secrets, corpus
   files, workstation virtual environments or `node_modules`.
3. Enter that remote directory and run the module's commands **inside the devbox**.
   Confirm the target host, devbox and copied revision/files before execution, and report
   them with the results. If the devbox is unavailable, report the blocker; do not fall
   back to workstation execution or use a production service container as a test sandbox.

Coolify production builds/deployments and live verification also run on the VPS. Passing
devbox checks does not establish deployment or a working user flow. The rule above
supersedes older wording such as "desktop is dev only", "validate in this checkout" or
"browser-free by default" wherever it could imply permission to execute locally.

## CHECK ENGRAM FIRST — COMMIT DECISIONS AND HANDOFFS BACK TO ENGRAM

**Owner directive, 2026-11-13: every agent checks and updates the shared Engram
records so chats can coordinate.** At session start and before a design, scope or
implementation decision, search Engram for the relevant current owner decisions,
corrections, ongoing work and handoffs. For platform development, use
`search(project="Propria", query="<task/module/topic>", limit=10)` and read the full
relevant conversations, including later corrections; a search summary alone is
not enough. Recheck relevant shared work before committing an overlapping change.

Use the existing Engram filing convention and native tool schemas, not a new
chat-specific format: `Propria | YYYY-MM-DD | <topic>` for the conversation title,
`propria` plus module/topic tags, and the actual agent identifier. Reuse the
appropriate existing topic conversation when available. Platform architecture,
code, verification and development handoffs belong to Propria across all modules.
Actual case-material processing/casework follows the existing `custody case`
classification; link mixed work with its source attribution instead of merging
the two. Governing convention: Engram `conv_YpcMrCPvDxf07nbSPrHiy`, including its
2026-10-17 clarification.

At each material decision/correction, completed increment, blocker or handoff,
commit the relevant result through Engram `append_messages` (use
`create_conversation` only when a suitable topic does not exist).

**Engram records verbatim, not summaries (owner, 2026-11-16 19:46: "Engram. It's
supposed to record verbatim. It's not. In the summaries are shit.").**
- Every owner message relevant to the record is saved as its own `role: "user"`
  message, copied exactly as Matt sent it (dictation errors, profanity and all),
  prefixed only with `[Matt, YYYY-MM-DD HH:MM TZ, verbatim, via <agent>]`. Never
  paraphrase, trim, merge or "clean up" his words.
- The agent's actual reply or receipt is saved as `role: "assistant"`, verbatim,
  prefixed `[<agent id>, YYYY-MM-DD HH:MM TZ, verbatim]`.
- A summary or interpretation may be added only as a separate assistant message
  labelled `[<agent id> SUMMARY — not verbatim]`, after the verbatim messages. It
  never replaces them.
- Engram's own `chunk_summary` in search results is machine-made; read the full
  conversation with `get_conversation` before relying on any record.
- Readback check: after saving, `get_conversation` and confirm the owner text is
  byte-for-byte what he said (whitespace aside; owner 2026-11-05: losing only
  whitespace "is still verbatim"). Include the date,
responsible chat/agent, scope, evidence/commit or receipt references, verified
status, remaining work and next owner so another chat can act on it. Keep secrets
out of searchable memory. Read the saved conversation back and retain its ID
before reporting Engram publication complete. If recall or saving is unavailable,
report that specific failure and the pending publication; do not imply the other
chats received it. Git commits and local memory files do not replace Engram, and
an Engram save does not establish Docstore or other memory-system publication.

**Before UI, donor or intake work, read** [docs/DONORS.md](docs/DONORS.md) and [ADR-0101](docs/decisions/2026-10-30-adr-0101-containers-packages-conversations.md) (container/package/conversation/party definitions; its §1, §5 and the refusal parts of §3 are superseded by the owner's 2026-11-09 rulings in `docs/OWNER-RULES.md`). Don't re-ask the owner (owner, 2026-10-31).

## Sections

| # | Section |
|---|---|
| 1 | Build, Lint, Test and Coverage |
| 2 | Code Style & Project Conventions |
| 3 | Agent Communication & Behavioral Guidelines |
| 4 | Setup, Troubleshooting and Tips |
| 5 | References |
| 6 | Agent Documentation |

## 1. Build, Lint, Test and Coverage

No root manifest. These are **remote devbox commands**: sync/copy the source first, then
run from the module directory shown inside the VPS devbox. Never execute this table on
the owner's workstation. Coverage: none configured.

### Build

| Command | Purpose |
|---|---|
| `cd modules/Probata/probata/modules/engine && go build ./...` | Build Go engine |
| `cd modules/Probata/probata/modules/workbench/web && npm run build` | Workbench web: `tsc --noEmit && vite build` |
| `cd modules/Consignatio/Intake && npm run build` | Intake UI: `tsc -b && vite build` |
| `cd modules/family-court/workbench && npm run build` | FL-MCP: `vite build && tsc -b` |
| `npm run build-storybook` | Build Storybook (module with Storybook) |

### Test

| Command | Purpose |
|---|---|
| `cd modules/Probata/probata && uv run pytest -q` | Probata Python suite |
| `uv run pytest -q tests/test_<name>.py` | One Probata test file |
| `uv run pytest -m integration` | Probata integration tests |
| `cd modules/Probata/probata/modules/engine && go test ./...` | Engine tests |
| `cd modules/Probata/probata/modules/workbench/api && python -m pytest -q -o addopts="" tests` | Workbench API tests |
| `cd modules/Probata/probata/modules/workbench/web && npm run smoke` | Build + `node --test --test-concurrency=1 smoke/*.test.mjs` |
| `cd modules/Consignatio/Intake && npm run test` | Intake: `vitest run` |
| `cd modules/Consignatio/Intake && npm run backend:test` | Intake backend tests |
| `cd modules/Consignatio/ContainerStudio && pytest -q` | Container Studio (install `.[embedded,ui,test]`; the real-engine tests need `surrealdb[embedded]==3.0.0b10`) |
| `cd modules/Consignatio/ContainerStudio/web && npm run typecheck && npm run build` | Container Studio web UI |
| `cd modules/family-court/workbench && npm test` | `npm run test:sidecar && npm run test:ui` |
| `cd modules/tool-runner && python -m unittest test_app.py test_domains.py test_projection.py test_docstore_operations.py test_operation_routes.py -q` | tool-runner tests |
| `python -m pytest -q modules/Probata/probata/tests/test_knowledge_reconcile_routes.py` | Knowledge reconciler (Python) |
| `node modules/Probata/probata/workers/knowledge-reconciler/src/index.test.mjs` | Knowledge reconciler (Node) |
| `cd modules/Legal-desktop && pytest` | Advocatio tests (`testpaths ["tests"]`, `pythonpath ["api"]`) |

### Lint

| Command | Purpose |
|---|---|
| `cd modules/Probata/probata && uv run ruff check server tests` | Ruff lint |
| `uv run ruff format --check server tests` | Ruff format check |
| `uv run mypy server` | Type check |
| `cd modules/Probata/probata/modules/engine && go vet ./...` | Go vet |
| `cd modules/Probata/probata/modules/workbench/web && npm run lint` | `eslint src .storybook vite.config.ts` |
| `cd modules/family-court/workbench && npm run lint` | FL-MCP eslint |
| `cd modules/Consignatio/Intake && npm run backend:lint` | Intake backend lint |

### CI

| Workflow | File |
|---|---|
| Probata Workbench | `.github/workflows/probata-workbench.yml` |
| Docstore helper acceptance | `.github/workflows/docstore-helper-checks.yml` |
| Domain MCP and human runner | `.github/workflows/domain-mcp-runner-checks.yml` |
| Knowledge reconciler checks | `.github/workflows/knowledge-reconciler-checks.yml` |

- CI: Python 3.12 (workbench API), 3.13 (docstore helper, domain MCP runner, knowledge reconciler). Node 22 (workbench web, knowledge reconciler), Node 26 (docstore helper, domain MCP runner).
- Repo guard scripts: `scripts/check_deploy_drift.py`, `scripts/check_naming.py`, `scripts/ci_integration_gate.py`.

## 2. Code Style & Project Conventions

Stack and module detail: [docs/agents/tech_stack.md](docs/agents/tech_stack.md). Coding rules: [docs/agents/coding_guidelines.md](docs/agents/coding_guidelines.md).

### Tooling and enforcement

| Rule | Enforcement |
|---|---|
| Probata Python: ruff line length 120, mypy 2.1.0 + pydantic plugin | `modules/Probata/probata` ruff/mypy config |
| Advocatio Python: ruff 100, py312 | `modules/Legal-desktop` ruff config |
| Intake backend Python: ruff 100, py311 | `modules/Consignatio/Intake/backend` ruff config |
| Workbench web TypeScript: eslint | `modules/Probata/probata/modules/workbench/web/eslint.config.mjs` |
| FL-MCP TypeScript: eslint | `modules/family-court/workbench/eslint.config.js` |
| Probata whitespace and encoding | `modules/Probata/probata/.editorconfig` |
| Naming | `scripts/check_naming.py` |
| Go: `go vet` | engine `go.mod` (Go 1.26.6) |
| Python packaging: uv with `uv.lock` | Probata/probata, Legal-desktop, Consignatio/Intake/backend |
| Node packaging: npm | workbench/web, Intake, FL-MCP |

### Conventions

- Python >=3.12 (Probata, Legal-desktop), >=3.11 (Intake backend).
- Tests: pytest, `go test` (testify), vitest, `node --test`, unittest. Probata tests carry the `integration` marker.
- Policy: live testing, no mocks (global testing policy).
- Docstring rule (owner, 2026-10-02): every tool, Activity, workflow, API route and MCP tool carries a docstring or doc comment.
  - First line: one-sentence description.
  - Below: inputs, outputs, side effects, when to pick it over its siblings.
  - Registries, tool catalogs, `modules/Probata/probata/docs/reference/WORKFLOW-REGISTRY.md` and plugin skills (such as the `propria-toolbox` catalog) are generated from docstrings, never hand-written beside them.
  - A unit without a docstring is unfinished. Existing code is back-filled later as its own task; the rule applies going forward.
  - Owner, 20:44: "Do that with everything from now on so that we can get some good documentation when we're done." _Claude Code · Opus 5.5 · 2026-10-02_
- Source traceability (owner, 2026-10-04): see section 3.
- Ignore `*.xxh3` checksum files during discovery.

## 3. Agent Communication & Behavioral Guidelines

- Confirm and discuss before changing. Sprint mode is removed (owner; date and wording in the global `~/.claude/AGENTS.md`).
- Run the decision preflight before any design, dispatch or scope decision (below).
- Read the latest owner conversation and its complete scoped handoff before using a search result or old bookmark.

### Working in this repository

Hard rules (Matt confirmed on 2026-11-16 that these four stay "never"):

- Never redact, mask or replace names or identifying details in chats, docs, skills, indexes, tools or commits until Matt says in writing that something is being prepared for court (owner, 2026-11-01, hard rule). Use full names: people share first names, and stripped names lose who it was. In Git, initials that identify the person (kk, ms) are fine; vague stand-ins never are (owner, 2026-11-02).
- Never deploy from any branch but `main` (owner, 2026-11-04: "Everything always gets deployed off Main... Stop deploying from other goddamn branches"). Every session commits to `main` (pull before push); every Coolify app builds from `main`. Retiring worktrees is a separate, later task.
- Never commit, push or quote into a published document anything from `dev-resources/` or `dev-resources/Archives/OTHER_RESOURCES_TO_SORT/` (especially `Secrets/`), the evidence corpora (listed under Routing below) or `modules/Probata/probata_build_crew/.env`.
- Never restore an old snapshot over the shared Live database or erase concurrent Live changes.
- **Pull the index first (owner, 2026-11-16 09:44, hard rule):** "And before working on any function or. Schedule or code or. Feature you pull the … index first." ("Schedule" is likely "schema", by voice.) The index is the Unity catalog `platform_bldr` (schema `code`: `entries`, `calls`, `runs`): modules, functions, workflows and Activities with their queues, routes, MCP tools, plugins, deploy apps and tables, each with `path:line` and its docstring. Pull it with `modules/Consignatio/casebible/tools/platform_bldr_query.py "<topic>"` on ovh-files (command in its docstring; `--callers NAME` for who calls what). Its first line names the indexed commit; when that is older than your code, say so and search the code as well.

Guidance:

- Stage explicit paths only (no `git add -A` or `-am`); other sessions share the index, so check each path's diff is what you mean to commit.
- **Pick up uncommitted work (owner, 2026-11-16).** Work left uncommitted is work the next agent never sees, which is how finished changes keep getting lost. When you find uncommitted or untracked changes in the area you are working in:
  1. Read them. Check whether they are part of the task you are already doing.
  2. Find the session that wrote them (Claude session logs, Codex rollouts) and whether it is still running. Usually it has ended and been archived.
  3. If it is still running, coordinate with it. If it has ended, take the work over: review it, fix what is broken, commit what is sound and move what is not under `to_be_deleted/`.
  4. Tell the owner what you committed and what you set aside.
- Move unwanted work under the owning repository's `to_be_deleted/` instead of resetting, cleaning, stashing, overwriting or deleting it; only Matt deletes from there.
- A programmatic, server-side B2 move (a prefix change), verified before the old copy is removed, is normal cleanup and goes ahead (owner, 2026-11-02). What is not allowed is an agent deleting without Matt knowing.
- Commit to `Cursedpotential/propria` only; the old per-product remotes are archives, and retired child `.git` directories stay retired.
- Parse files under `C:\Users\matts\.secrets` with a regex rather than `source`-ing them.
- Install `memsearch` and `cocoindex-code` from the private forks; the PyPI builds lack the fork's fixes.
- Reach Docstore through its connector; historical `fn::*` names are not connector operation names.
- Keep a task list (owner, 2026-11-04, hard rule for every chat and sub-agent): every task, including ones Matt mentions in passing, goes on the session's task list as soon as it comes up, with current status, and is marked done only after a live check.
- Search with the search tools first (owner, 2026-11-04): propria-search (`semantic_code_search`, `structural_search`, `structural_grep`), Docstore search, memsearch, Context7 for library docs. For text search use ugrep (`ug`) only (owner, 2026-11-16 12:18: "use ugrep"), bounded to a specific folder. Never run `find` or `grep -r` over the whole repo on the workstation: a Git Bash `find` over Propria made the desktop nearly unusable on 2026-11-16. Use `git ls-files` or `git log --all -- <path>` to locate files. Ask for 10 or more results, not 3.

### The current workflow, start to finish

This is how a source gets from Matt's files to evidence today. It replaces the 2026-10-08 "context first, no gate" section and every older hash-first, custody-first or evidence-first description. Where any other document says otherwise, this section and `docs/OWNER-RULES.md` win (newest owner ruling wins). Details and status: `docs/OWNER-RULES.md` and `docs/planning/intermediate-intelligence-20261113/E1-ENGINE-DESIGN.md` (signed off 2026-11-16). This is the design Matt approved; what is deployed is tracked in those files, not here.

**Words used below, one meaning each:**

| Word | Means |
|---|---|
| File system | Every file Matt has, bulk, unsorted and in place (B2, local disks, cloud services), as listed in the Unity index. |
| File | One original file in the file system, tracked in the Unity index. |
| Search module | The platform's search application, built on the Unity index (owner, 2026-11-16: "We still have an index, but it's through Unity"; "a search platform and a search application and a search module"). The Superindex was a different system; it is dead (stopped 2026-11-16) and is not this module. |
| Candidate package | What a detector recommends: one set of dependent files (a file plus the folders and media that depend on it) about one topic, discussion or person. Not yet anything. |
| Candidate container | The larger set a candidate package may belong to (one export, or a collection). Also not yet anything. |
| Container | A working set Matt created. A SurrealDB document with its own folder `propria-containers/<ctr_id>/` in B2. |
| Package | A candidate package Matt adopted into a container. Its files stay whole and together. |
| Intake | The moment Matt adopts packages into a container. Before it: discovery only. After it: processing. |
| Processing | Parsing, splitting, chunking and extracting an adopted package. Only here. |
| Pause | A point in processing where the run waits for Matt's decision on each file. |
| Context, analysis, evidence | The three stages processed material moves through, each move Matt's approval. |
| File system / Platform / Analysis / Evidence search | The search module's four scopes, each a filter over the same Unity index to the files at that stage: every file; packages adopted into containers (context); what Matt approved into analysis; what he promoted to evidence (owner, 2026-11-16). |

1. **Discover (File system search).** Files are found by vector search plus filename and path search over the one shared index (`propria.index`) and the Unity catalog (`casevault.index.files`). Before intake nothing is parsed, normalized, chunked, summarized or full-text indexed; that would mean normalizing terabytes Matt never chose (owner, 2026-11-09, 2026-11-13).
2. **Detect.** A Container Studio detector matches a file-name pattern, a file type and a structural pattern, says what the file is, and suggests a candidate package (one set of dependent files about one topic, discussion or person) and the larger set it may belong to (candidate container). Then it stops. See the hard rule under "Product ownership".
3. **Approve and adopt.** Matt approves the container and the packages he adopts into it in one block-based approval: one block for the container, one block per package with a file preview and checkboxes (owner, 2026-11-16). He reshapes candidates as he likes. A candidate is not a member until he adopts it.
4. **Consolidate (any time after the container exists).** Member packages can move whole into `vault/propria-containers/<ctr_id>/` in B2, verified before the old copy goes. This neither waits for processing nor holds it up (owner, 2026-11-13).
5. **Process.** The Go engine runs `PackageProcessWorkflow` on Temporal for each adopted package; each operation is an Activity on the server. In order:
   - resolve members from the catalog, then detect each file's format from the one format and schema registry;
   - parse: SBV for SMS Backup & Restore and call-log XML, DuckDB reading B2 directly for other text formats; then verify by independent readback;
   - propose labels (times, device holder, named people, parties);
   - **pause 1:** Matt approves or corrects each file's metadata (creation date, time zone, source, device holder, people per identifier, relevance);
   - **messages (SMS/MMS XML) stop here:** after the per-device message index, Matt selects in the SBV preview which conversations go to analysis, and those go whole into the analysis tables, never through the Brain (owner 2026-11-16 13:46, 15:54, 16:33; `docs/OWNER-RULES.md` "Messages go straight into analysis"). The steps below are for AI chats and documents;
   - segment, then chunk with Chonkie (neural chunking for AI chats, owner 2026-11-15);
   - **pause 2:** Matt checks each file's chunk boundaries and the speaker and dates on each chunk;
   - **commit:** until here everything is a draft, readable as it runs; Matt's commit decision on each file publishes it and recovers created works from AI chats; a reject keeps the drafts unpublished and a restart (an agent or Matt may send it) re-runs that stage and pauses again (owner, 2026-11-16 11:13–11:16; built by task gates, not deployed);
   - Brain documents, then multipass extraction, all held;
   - **pause 3:** Matt ticks the held entities, claims, events and behaviour labels; only what he ticks is committed;
   - outputs: data to SurrealDB, derived documents to the container store, created files to the case vault; one PostgreSQL journal row per stage.

   Pauses never time out (a reminder every 24 hours), and nothing commits automatically. Splitting, extraction and normalization happen only here. Messaging from Matt Salem's own devices, messaging from devices that were not his (Katrina Kinzel's) and Matt's AI chats keep their own parser contracts. Something uncertain becomes metadata to review, never a reason to hold a file back. n8n may handle peripheral image or notification work; it is not part of this flow.
6. **Search.** After intake, Platform search, Analysis search and Evidence search are hybrid full-text and semantic over containers, packages, documents, chunks and derived works, each filtered to its stage. Source type (SMS, AI-chat user or assistant, work product…) is a label and a filter, never an exclusion. An AI-chat hit is labelled context and opens in its full conversation at that exact message (owner, 2026-10-31).
7. **Context → analysis → evidence.** Each move is Matt's approval. Relevance is a flag he sets on the review surfaces. Analysis is where agents cross-reference and build the graph and timelines. Evidence is the separate `evidence` namespace, empty until he promotes something. AI chats are context and never evidence. The older evidence code (`evidence.*`, custody H1/H2/H3 hash chains, admission and promotion) is kept for that last step only; processing does not use it.

**Legacy output (owner, 2026-10-29):** the rebuild started fresh under the same case identity. Earlier processing output is reference material only; it is not shown as newly processed context, search results, claims, timeline events or graph results, and historical catalog rows are not bulk-enrolled.

**Desktop first (owner, 2026-10-28):** mobile work is stopped. Tests reuse existing services and stores; no new containers or helper databases for them.

_Byline: Claude Code · Opus 5.5 · 2026-11-16, at Matt's request ("reiterate the overall workflow … and make sure that we don't have anything that states otherwise"); replaces Codex · GPT-6 · 2026-10-08._

### One case identity; independent operating and feature flags (owner, 2026-10-05)

> **Dev mode is removed (owner, 2026-10-31).** There is one operating mode, Live. Delete Dev/Live mode parameters, selectors, guards and blockers; do not add new ones. Errors are never hidden: a missing setting or failed step returns a clear error that names what to fix, at the point of use, and never stops unrelated services.

- One approved matter and court-case identity on every surface. Feature flags are separate, narrowly named controls; they never flip authentication, evidence guards, retention or rollback together. Authentication stays the tailnet/public-proxy contract.
- Preserve and test each gated capability; an off switch is not permission to leave it unbuilt. Durable operation mode is explicit receipt/history metadata, never inferred from a matter ID.
- Current contract: `docs/decisions/2026-10-05-single-case-operating-flags.md`. Full original text, with its bylines: [docs/decisions/2026-11-12-agents-md-history.md](docs/decisions/2026-11-12-agents-md-history.md).

### Source traceability across every surface (owner, 2026-10-04)

- Every fact, source, resource, guide, law and case reference carries a citation chain to its root source and validation evidence.
- Preserve source identity, version/hash and the applicable locator or pinpoint with the supported claim. A reachable URL alone does not establish the claim is true.
- Applies to every module and surface: phone, desktop, workdesk, platform and agent tools.
- Revalidate library updates before propagation. Retain substantive corrections from validated iterations. Record specific failed or incomplete checks instead of adding blanket interface warnings.
- Authority: active Docstore owner decision `note:family_court_convergence_20261004`, revision 1, independently read back 2026-10-04. Records the requirement, not a claim that all content or enforcement is validated or implemented.

_Byline: Codex · GPT-6 · 2026-10-04; owner messages in this session._

### Current handoff and reconciliation (2026-10-11)

- Product and implemented features: [docs/PROPRIA-PRODUCT-AND-ARCHITECTURE.md](docs/PROPRIA-PRODUCT-AND-ARCHITECTURE.md). Operational receipts remain separate.
- Current Docstore operation: [original OVH return handoff](docs/DOCSTORE-ORIGINAL-RETURN-2026-10-11.md) and its final acceptance receipt. Earlier trial-host observations are dated history.
- Before dispatching work, read [the reconciliation handoff](docs/DOCUMENTATION-RECONCILIATION-2026-10-11.md) and [write-ownership ledger](docs/DOCUMENTATION-RECONCILIATION-LEDGER-2026-10-11.md). They route the active Case Vault, remediation, source-placement, custody-analysis, Vestigia/TraceIQ and legal workdesk lanes, and a mobile toolkit lane that is stopped (owner, 2026-10-28).
- Context_Files remains stopped by its owner; documentation tasks do not resume it.
- Case/corpus search excludes Docstore and development material; keep their indexes and results separate (owner clarification, 2026-10-11).
- Owner scope: preserve original sources, lossless package membership and provenance. Context processing and search do not imply formal evidence promotion; promotion remains an explicit owner action.
- Keep as-lived and hindsight views distinct. Never invent discovery times or identifiers.
- Store roles: see the essentials under "Product ownership" below and "Catalog and index" in `docs/OWNER-RULES.md`. Facts kept only here: DuckDB is now a separate server; Chonkie does the chunking (neural for AI chats, owner 2026-11-15; see "The current workflow"). Evidence promotion remains a separate owner-directed step. No new global gate.
- Persist material findings with exact source/version/locator references.
- Accepted designs, source commits, tests, deployment, indexing and live acceptance are separate states.

Byline: Codex · GPT-6 · 2026-10-11; current owner request and linked source-traced handoff.

### Decision preflight (owner rule, 2026-09-14)

- Every decision, in any child project or working directory, starts at the router root and runs the preflight in `E:\AI_Workspace\AGENTS.md`: last week of Codex sessions, `/read-memories`, shared Engram recall, memsearch, CNF, `.remember`, and supported Docstore related-update retrieval. Follow the mandatory Engram read/write and readback rule at the top of this file.
- Discover `docstore_related_updates` through `docstore_capabilities`, then invoke it through `docstore_query` in read mode.
- Historical `fn::*` names are not operation names for this connector and are not permission to bypass it with raw database calls.
- Never stop at the first result. _(added by Claude Code · Fable 5.1 · 2026-09-14)_

### Owner decisions, 2026-09-12

- **CCC / Intake / Docstore:** CCC means project-local CocoIndex Code indexes only. Intake is the multifaceted CocoIndex-based filesystem workstation: SurrealDB holds normalized data and relationships (store roles: see the 2026-10-30 line under Current handoff), multimodal tools (OCR, STT, video transcription/processing, advanced SLM extraction/classification). Docstore is CocoIndex + SurrealDB for project documentation. Keep apps, tracking state, locks, configuration and target ownership isolated; shared technology is not a shared runtime. Defines scope, not proof every feature is implemented. _(Codex, Rev 1, 2026-09-12)_
- **Universal Docstore:** Probata hosts Docstore, but Docstore serves the entire Propria monorepo. All project documentation is progressively registered and indexed there. Every agent and project can use its semantic search, bounded recall, resource retrieval, note/decision, revision, flag and freshness-verification tools.
  - Before updating documentation or recording a note, query Docstore for related current decisions.
  - Write through its governed tools and read back the result.
  - Source documents keep their owning repository and authority.
  - Universal Docstore access does not merge Docstore with CCC or Intake.
- Indexing eligibility, duplicate provenance and the human-agent organizing workflow: [SYSTEM-BOUNDARIES.md](SYSTEM-BOUNDARIES.md).

### Product ownership

> ## ⛔ HARD RULE — DETECT, RECOMMEND, STOP. FILES STAY WHOLE AND STAY WHERE THEY ARE.
>
> _Matt's rule, restated plainly at his request (2026-11-17 06:06). This box goes in every agent file, note and docstring that touches detectors, containers or packages. His original words are in Engram and in `docs/planning/intermediate-intelligence-20261113/OWNER-ANSWERS-20261116.md`. Claude Code · Fable 5.2 · 2026-11-17._
>
> **Three words, one meaning each**
>
> | Word | Meaning |
> |---|---|
> | Candidate | What a detector recommends. It is not a package and not a container. |
> | Container | A working set that Matt created. |
> | Package | A candidate that Matt adopted into a container he created. One set of dependent files, kept whole. |
>
> **The order never changes**
>
> 1. A detector matches a pattern and suggests a candidate. Then it stops.
> 2. Matt looks at the candidate, fixes it if it is wrong, creates the container and puts the package in it.
> 3. Only then can the package be hashed, indexed, processed and moved.
>
> No step runs before the one above it. Only Matt does step 2. Before step 2 the file has not been touched and nothing is recorded about it except the suggestion.
>
> **A detector does exactly this, then stops**
>
> 1. Looks for a file-name pattern, a file type and a structural pattern (for example: this is an SMS Backup & Restore XML).
> 2. When the pattern matches, suggests a candidate package, and the larger candidate container it may belong to.
>
> **A detector never**
>
> - hashes a file;
> - indexes messages or reads through the records;
> - stores message text, parsed text or chunks;
> - splits a file or extracts anything from it;
> - renames, moves, copies or deletes a file;
> - creates a container or a package;
> - records an approval.
>
> **After Matt has created the container and put the package in it**
>
> - The file is hashed.
> - For a messaging or call file, every message and call is indexed by metadata only: who it is from, who it is to, its timestamp, the export's own message ID where it has one, and a hash of the record. Never the message text. This index is how a later backup of the same device is compared against it.
> - The package can be processed, and it can be moved to the container's home when Matt says move.
>
> **A package**
>
> - keeps its files, folders, ZIPs and folder structure together, exactly as they arrived;
> - keeps dependent files together: a file plus the folders that depend on it (an HTML export and its attachments folder, message JSON and its media, a Facebook thread folder and its media);
> - never shares a file with another package, and a file is never cut into several packages.
>
> **A container** holds the packages of one export or one collection.
>
> | Source | Container | Package |
> |---|---|---|
> | SMS Backup & Restore | The backups of one person's device | One whole XML. Never one per thread. |
> | Facebook | The export | Each thread folder with its media |
> | Google Takeout | The parts of one Takeout, stitched (no byte-joining) | Its files and folders, such as a product folder. Nothing is pulled out of a Takeout. |
> | AI chats | One container for every service | One complete export |
>
> **SMS XML packages**
>
> - The only folder that belongs with the XML is `attachments/`, right next to it. Processing creates it when it decodes the MMS attachments. There is no `.derived/` folder.
> - The viewer files (`sms.xsl`, `sms.js`, the CSS) are parse keys. They are not package members.
>
> **Moving and naming**
>
> - Files are never renamed. A template name goes only on the new folder made for a package or container.
> - A file moves only through the program's fixed route, after Matt approves that move. A model or agent never decides to cut, rename or move anything.
> - Until Matt says moves may start, nothing moves at all. Every file stays where it is in the bucket.
>
> **Splitting, extracting and normalizing happen only in processing**, after Matt has adopted the package.

Read `docs/OWNER-RULES.md` before any store, catalog, container, storage or pipeline work. Essentials:

- **Intake boundary (owner clarified 2026-11-13):** before intake, discover source files using vectors plus filename/path search; retain no parsed text, extracted chunks or summaries for that scope. After Matt creates a working container and adopts packages, process those packages into the container's SurrealDB document store and expose originals and results together through SurrealFS. Catalog/index presence or detector candidacy is not container membership or processing. Read the before/after table in [OWNER-RULES.md](docs/OWNER-RULES.md#intake-is-the-boundary-discovery-first-container-document-store-after-intake).
- SurrealDB holds data, vectors, graph and derived works; PostgreSQL holds process journaling only.
- Weaviate is retired for the platform, Neo4j is dead and Agno is retired.
- Unity Catalog `casevault.index.files` is the catalog of files; the Superindex `si` is retired. Unity catalog `platform_bldr` (created and loaded 2026-11-16) indexes the platform's own functions, modules, plugins, workflows, tools and models, never case files.
- Original and derived file content lives in B2; every process streams without server-disk staging. SurrealDB's own database/index files are the documented server-disk exception, backed up to B2. SurrealFS unifies the post-intake container view; it does not imply running database files on an object-storage mount.
- Container Studio is the one container implementation; a container's packages move whole; nothing is locked or sealed.
- **Consolidation starts at container creation (owner, 2026-11-13 14:32):** member packages can move into the new container-vault prefix `vault/propria-containers/<ctr_id>/`, still in B2, to sort and clean storage while the container is assembled. Consolidation and processing are independent; neither waits for the other or for closing.
- Stage order is context → analysis → evidence, with an owner approval at each step; AI chats are never evidence.
- Model calls go through the LiteLLM proxy.
- Shared tools (pandoc and the like) are platform-wide services every module can call, never a feature inside one module (owner, 2026-11-10 20:06: "It's a … tool. It could shared across the entire application.").
- One engine (owner, 2026-11-16 09:32–09:33: "I WANT ONE ENGINE." "Go is supposed to work in concert and wrap the Python processes to keep it memory safe."): the Go Proffer worker registers every workflow and Activity; a Python step runs as a memory-capped child process inside a Go Activity. The platform Python worker is legacy, to be retired.
- The engine is a langchaingo agent that runs the whole process (owner, 2026-11-16 10:34–10:35: "I want that agent to run the whole process"): it loops over containers, packages and files and calls every tool as an Activity; pause decisions still come only from Matt.
- Agents may start flows; container creation, package membership and the final commit to the stores stop at Matt (owner, 2026-11-16 11:13: "Just container creation, package membership and final commit to stores stops at me."), enforced in code.
- One feature per capability (owner, 2026-11-16 10:44: "we don't need to have overlapping functionality"): different tools for different needs stay (the toolbox rule); the same capability is never built twice in our code.
- The search module on the Unity index is platform-wide: "Everybody can call it" (owner, 2026-11-16 09:25).
- The Probata Platform API is the one backend.
- Retired words: unit, accept, seal, kit and mark.

### Reference-only areas

- `Agno-MCP-Platform-agno - alpha/` is a parts bin, not an active build. It is gitignored and absent from some checkouts.
- `dev-resources/` and `modules/Legal-desktop/resources/build-kit/` are references/parts bins. `dev-resources/` is gitignored, not a Git repository, and absent from some checkouts. Port bounded useful material only; never revive an archived iteration wholesale.
- `dev-resources/` and `dev-resources/Archives/OTHER_RESOURCES_TO_SORT/` are each indexed as their **own** ccc collection, separate from this repository's.
  - Owner ruling 2026-09-26: "I would like it indexed so you can find the fucking shit," with the line drawn at publication: "don't push it to GitHub."
  - A ccc index is a local SQLite file under `.cocoindex_code/`, gitignored. `dev-resources/` is not a Git repository.
  - **Nothing from either tree is ever committed, pushed, or quoted into a published document.** `OTHER_RESOURCES_TO_SORT/Secrets/` is findable locally, never published.
  - Supersedes the earlier "never open or ingest" line.
- Historical workspace handoffs and v8.1 guides are seeds, not current product truth.

### Repository rules

1. Run `git rev-parse --show-toplevel` from the target path before staging or committing.
2. Imported product changes commit from this Propria root under their current `modules/` paths. Read the module contract and check the actual Git root; unrelated external tooling repositories keep their own boundaries. Do not recreate retired child `.git` directories.
3. Root governance and migration files commit from this directory with an explicit path allowlist.
4. Create Propria-owned worktrees under `E:\AI_Workspace\Projects\Propria\_worktrees\` (machine-local, ignored). Move an existing linked worktree only with `git worktree move`, after its owner is paused and its branch, dirty state, `.git` pointer, common directory and representative hashes are captured.

- Folder notes live in each folder's `AGENTS.md` (the per-folder `AGENT_MEMORY.md` files were folded in on 2026-11-12). `docs/monorepo-migration-manifest.json` and the routing table below record the shared root boundary. Dated pre-import boundary maps are historical evidence.

### Routing: the monorepo is one repository (2026-09-26)

**Propria is a single Git repository.** Product repositories were imported with `git subtree` on 2026-09-26, full history preserved; child `.git` directories retired to `.review_hold/2026-09-26-retired-child-git/`. One commit boundary: this root. `git rev-parse --show-toplevel` returns `E:/AI_Workspace/Projects/Propria`.

| Product | Path | Local instructions |
|---|---|---|
| Indicia Probata | `modules/Probata/probata/` | its `AGENTS.md` |
| Consignatio / Intake | `modules/Consignatio/` | its `AGENTS.md` |
| Container Studio (scan, reassemble, triage, create, move; desktop Tauri shell and the Workbench version share it) | `modules/Consignatio/ContainerStudio/` | its `README.md`, `UPSTREAM.json`; plan `docs/planning/container-studio-20261104/PLAN.html` |
| Advocatio legal workdesk | `modules/Legal-desktop/` | its `AGENTS.md` |
| Geo Data (Workbench card; formerly Vestigia, old app archived 2026-11-12) | UI/API in Probata workbench and `server/geo`; schema and loaders in `modules/vestigia-geodata_processor/` | its `README.md` |
| Family Court Workbench | `modules/family-court/workbench/` | its `README.md` and `docs/ARCHITECTURE.md` (no module `AGENTS.md`) |
| SBV forensic fork | `modules/Probata/probata/modules/forks/sbv/` | application fork |
| Timesketch fork | `modules/Probata/probata/modules/forks/timesketch/` | application fork |
| Probata custom | `modules/Probata/probata/modules/custom/` | holds `llm_probe`, `llm_probe_ui`, `pilot`, `tool-skills` |
| Xplorer copilot fork | `modules/Consignatio/Intake/xplorer-copilot-buildkit/xplorer-copilot/` | application fork |
| Build crew | `modules/Probata/probata_build_crew/` | source only; its `.env` is never committed |

Other module `AGENTS.md` files: `modules/Probata/probata/modules/engine/AGENTS.md`, `modules/Probata/probata/server/AGENTS.md`, `modules/Consignatio/Intake/AGENTS.md`, `modules/Probata/probata/modules/workbench/web/AGENTS.md`. `modules/tool-runner/` has no `AGENTS.md`.

- **Not in the monorepo, deliberately:** `memsearch`, `claude-context` and `cocoindex-code` (`ccc`) are development tooling, not application forks. They live under `E:/AI_Workspace/plugins/forks/`.
- The `docs/` junctions and source registry remain the Docstore routing surface. `docs/.docstore/` holds private credentials and database state, never publishable source.
- **Kept out of history on purpose** (evidence corpora and personal data stay on disk, ignored): Vestigia location-data folders (`raw_api_responses/`, `TraceIQ_*`, `traaceiq_mess/`, `Timeline.json`), `modules/Consignatio/_intake/`, `vault-sorted.7z`.
- Two Consignatio branches were excluded from the import entirely: `codex/casekit-ab` ("stays local" Case Bible corpus) and `local-archive/pre-private-publication-20260911`. Both survive in the retired Consignatio `.git` and in `.reconciliation/2026-09-26-pre-cutover-bundles/`.
- **Deployment:** Coolify applications build from `Cursedpotential/propria`, each with its module folder as base directory. Watch paths match repository-root paths, so every pattern carries the module prefix. See `docs/MONOREPO-COOLIFY-CUTOVER-PLAN-2026-09-26.md` and `docs/decisions/2026-09-26-monorepo-import.md`.
- `coolify-mcp` builds from `Cursedpotential/propria-plugins` (`plugins/coolify-write`) on purpose, so the coolify-write server has a single source (owner 2026-10-01; Claude Code · Fable 5.1).
- The old per-product GitHub remotes are archives. Do not commit to them.
- **Superseded history:** the 2026-09-12 proposed `projects/` / `resources/` layout, the 2026-09-18 independent-product paths and the 2026-09-20 independent-repository routing are history; do not execute pre-cutover steps as current instructions. Receipts: `docs/MONOREPO-MIGRATION-PLAN-2026-09-12.md`, `docs/decisions/2026-09-26-monorepo-import.md`, `docs/ROOT-SOURCE-RECONCILIATION-2026-09-20.md`; original local guidance is under `.reconciliation/documentation-20261011/`.

### Dispatching agents (added 2026-09-26, Claude Code · Opus 5)

Added after two briefs in one hour pointed an agent at the wrong lane, each written from a dated defect report without checking which lane owns the work now.

- **Establish the lane before writing the brief.** A defect report, receipt, ADR or memory note describes the code as of its own date. It does not establish which orchestrator drives the work, which stage it belongs to, or which store it writes. Before briefing a fix, grep for the nearest thing that already does that job correctly, read it, and **name it in the brief**. If no sibling exists, that absence is the finding: usually a new seam, which is the owner's design decision.
- **Use the right agent for the question.** Map an unfamiliar area first with a read-only explorer (`feature-dev:code-explorer`, `Explore`, `Architect`, `Smart Explore`), then dispatch a builder with what it found. A general-purpose builder handed an architectural question implements confidently in the wrong place.

Every brief carries these, or the agent cannot comply:

| Item | Content |
|---|---|
| Explicit `model` | Never inherit. Cheapest tier that does the job correctly: mechanical passes cheap, reasoning and design strong. A model too weak for the task is not a saving. |
| Verification clause | "Before writing code, confirm this brief against the code. If what you find contradicts it, stop and report instead of proceeding." |
| Own worktree | Under `_worktrees/`, created from `origin/main`, never the shared checkout. Explicit-path staging only; never `git add -A`. |
| Live machine constraints | Read/Write/Edit refuse paths outside allowed working directories; no browser launches on this desktop; long jobs and databases live on the VPSs. |
| Follow-up channel | Corrections arrive by `SendMessage` from the parent session by name. Without that, an agent may treat a mid-task message as untrusted injection. |
| Live validation, concrete | Which existing host and service, what to read back, and that test data is purged afterwards. Use existing infrastructure; create no new databases, containers or helper systems for tests (owner, 2026-10-28). "Insert X, read it back, purge it" is evidence; "verify it works" is a claim. |

## 4. Setup, Troubleshooting and Tips

### Prerequisites

- Python >=3.12 (Probata, Advocatio), >=3.11 (Intake backend); `uv`.
- Go 1.26.6 (engine).
- Node 22 (workbench CI) / 26 (tool-runner CI); npm.
- Rust toolchain for Tauri apps (Intake, FL-MCP).
- Runtime: Docker via Coolify on VPSs `ovh-app` / `ovh-files` over tailnet (`modules/Probata/probata/deploy/*.yaml`, `deploy/service-port-registry.json`). The workstation is for source editing/inspection, Git and remote orchestration; execution belongs in the VPS devbox.
- Env var names: `modules/Probata/probata/example.env` (names only; no root `.env.example`).

### Setup

`scripts/setup/session-start.sh` brings every module's dependencies up to date. Run dependency
setup only in the VPS devbox after syncing/copying source; `bash scripts/setup/session-start.sh`
is a remote command. Older SessionStart-hook descriptions do not authorize workstation
dependency installation. It syncs only what changed since its last run and logs to
`<git-dir>/propria-env/session-start.log`. _Original: Claude Code · Opus 5.5 · 2026-11-04;
execution boundary corrected by Codex · 2026-11-13, owner directive._

- Cloud sessions: paste `scripts/setup/cloud-setup.sh` into the cloud environment's **Setup script** field. It installs the toolchains the cloud image lacks (Go 1.26.6, Python 3.12/3.13); the session-start script installs the project dependencies.
- Use `uv sync --frozen --extra dev --inexact`, not plain `uv sync`. Plain `uv sync` uninstalls the `dev` extra (pytest, ruff) and any package added by hand (verified 2026-11-04).
- The script runs `npm ci` only where `node_modules` is missing. If a lockfile changes later, it reports this instead, because `npm ci` deletes `node_modules` under any session using a shared checkout.
- CI installs workbench web with `npm ci --no-audit --no-fund`.
- `backend:test` and `backend:lint` need the Intake backend venv from `uv sync`.
- `modules/Legal-desktop` has its own `uv.lock`.

### Local paths (desktop)

- Sessions start at the mono root `E:\AI_Workspace\Projects\Propria`. Claude auto-memory: `C:\Users\matts\.claude\projects\E--AI-Workspace-Projects-Propria\memory`. The per-product keys (`…-Propria-Probata`, `…-Propria-Probata-probata`) are junctions into that same folder; all Propria shares one memory store.
- Probata module: `E:\AI_Workspace\Projects\Propria\modules\Probata\probata`. Git root is the Propria root (verified 2026-10-11). Stage explicit reviewed paths only.
- Worktrees: `E:\AI_Workspace\Projects\Propria\_worktrees`.
- TODO and handoffs: choose the task's current scoped handoff and owner from the reconciliation report. Newest dated general Probata TODO found 2026-10-11: `modules/Probata/probata/docs/planning/2026-09-30-TODO.md`. It is a dated backlog, not authority to replace a newer lane handoff.
- Handoffs: `modules\Probata\probata\docs\handoffs\HANDOFF-<date>-<topic>.md`.
- Secrets: `C:\Users\matts\.secrets` (handling: "Working in this repository" above).
- rclone: binary `C:\Users\matts\scoop\shims\rclone.exe`, config `C:\Users\matts\scoop\apps\rclone\current\rclone.conf`.
- **memsearch (shared agent memory):** ONE folder `C:\Users\matts\.memsearch\memory`, ONE Milvus collection `agent_session_memory_nemotron3`, pinned by `C:\Users\matts\.memsearch\.collection`. Claude Code and Codex install ONE plugin, `memsearch@propria-plugins` (source `E:\AI_Workspace\plugins\forks\memsearch\plugins\claude-code`); the `memsearch` CLI is the private fork `E:\AI_Workspace\plugins\forks\memsearch` (`0.4.19+propria8`). Never install from PyPI (drops the fork's NIM fixes). The collection is also served as MCP tools by Coolify app `memsearch-mcp` on ovh-files, federated by ContextForge as virtual server `memsearch`. Wiring, hooks and reinstall steps: the plugin's `UPSTREAM.md` and the fork's `propria/README.md`; the detail block is in [docs/decisions/2026-11-12-agents-md-history.md](docs/decisions/2026-11-12-agents-md-history.md).
- **ccc (local code indexes):** every local patch to `cocoindex-code` lives in the private fork `E:\AI_Workspace\plugins\forks\cocoindex-code`. Never install from PyPI. Reinstall: the fork's `propria/README.md`.

### Remote (VPS, tailnet only)

- `ovh-files` = `100.91.190.107`. `ovh-app` = `100.72.169.40`. Connect: `ssh -i ~/.ssh/ovh root@<ip>`.
- Host roots: `/data/probata/volumes`, `/data/probata/config`, `/data/probata/secrets`, `/data/probata/tsnet`.
- **probata-db** (PostgreSQL 18, `100.91.190.107:5432`, tailnet only; process and metadata journaling only, owner 2026-10-30): each client has its own login in `~/.secrets/probata-db.env` and Infisical `/desktop/probata-db`. Schema changes, test databases and new logins use `platform_dba` (sessions run as `platform_migrator`, owner of platform objects). `ai` is the bootstrap superuser; refuses password logins since 2026-10-02; works only inside the database container. _(Claude Code · Opus 5.5 · 2026-10-02)_
- Service URLs: `https://<name>.tilapia-skilift.ts.net`, served by each host's tailscaled as a Tailscale Service. Three steps: register, `tailscale serve --service`, approve the host.

### Troubleshooting

| Symptom | Check |
|---|---|
| Relative bind of a repo file becomes an empty directory on VPS | Coolify render dir `/data/coolify/applications/<uuid>/` holds only `docker-compose.yaml` and `.env`, no checkout. Mount config from absolute host paths under `/data/probata/config/<app>/`. |
| `\t` or `\r` appears in a Windows path inside Python/JSON | Bash tool collapses `\\` to `\` before bash runs, even in a quoted heredoc (verified 2026-09-26). Use forward slashes (`E:/AI_Workspace/...`), build backslashes with `chr(92)`, or write via Write/Edit. |
| `ssh`/`docker` mangles `/unix/paths` | Prefix with `MSYS_NO_PATHCONV=1`. |
| "Path is outside the workspace folders allowed by your administrator" | `allowedWorkspaceFolders` in `%LOCALAPPDATA%\Claude-3p\configLibrary\<appliedId>.json`. Since 2026-09-26 covers `E:\AI_Workspace`, all of `D:\` and `F:\`, `E:\backup`, `~\.claude`, `%LOCALAPPDATA%\Temp\claude`, and the Codex, OpenCode, memsearch and Case Bible folders. Adding a folder to a session does not lift the block; the owner edits the file and fully quits and reopens the app. _(Claude Code · Opus 5.5 · 2026-09-26)_ |

## 5. References

| Doc | Purpose |
|---|---|
| [README.md](README.md) | Repository overview |
| [SYSTEM-BOUNDARIES.md](SYSTEM-BOUNDARIES.md) | CCC / Intake / Docstore boundaries, indexing eligibility, duplicate provenance |
| [Workbench frontend instructions](modules/Probata/probata/modules/workbench/web/AGENTS.md#active-workbench-design-authority) | Current Workbench redesign references and visual acceptance |
| [SURFACE-DESIGN-CONTRACT.md](SURFACE-DESIGN-CONTRACT.md) | Shared surface history and guidance for its other consumers |
| [docs/PROPRIA-PRODUCT-AND-ARCHITECTURE.md](docs/PROPRIA-PRODUCT-AND-ARCHITECTURE.md) | What Propria is, implemented features |
| [docs/DOCSTORE-ORIGINAL-RETURN-2026-10-11.md](docs/DOCSTORE-ORIGINAL-RETURN-2026-10-11.md) | Current Docstore operation |
| [docs/DOCUMENTATION-RECONCILIATION-2026-10-11.md](docs/DOCUMENTATION-RECONCILIATION-2026-10-11.md) | Active lane routing |
| [docs/DOCUMENTATION-RECONCILIATION-LEDGER-2026-10-11.md](docs/DOCUMENTATION-RECONCILIATION-LEDGER-2026-10-11.md) | Write-ownership ledger |
| [docs/decisions/2026-10-05-single-case-operating-flags.md](docs/decisions/2026-10-05-single-case-operating-flags.md) | Dev / Live and feature-flag contract |
| [docs/decisions/2026-09-26-monorepo-import.md](docs/decisions/2026-09-26-monorepo-import.md) | Monorepo import decision |
| [docs/MONOREPO-COOLIFY-CUTOVER-PLAN-2026-09-26.md](docs/MONOREPO-COOLIFY-CUTOVER-PLAN-2026-09-26.md) | Coolify cutover plan |
| [docs/MONOREPO-MIGRATION-PLAN-2026-09-12.md](docs/MONOREPO-MIGRATION-PLAN-2026-09-12.md) | Historical migration plan |
| [docs/ROOT-SOURCE-RECONCILIATION-2026-09-20.md](docs/ROOT-SOURCE-RECONCILIATION-2026-09-20.md) | Historical root source note (superseded) |
| [docs/planning/workbench-rebuild-20261018/dispatch/OWNER-CORRECTIONS-20261021.md](docs/planning/workbench-rebuild-20261018/dispatch/OWNER-CORRECTIONS-20261021.md) | Chunking owner correction (2026-10-21; AI-chat chunking is now neural, owner 2026-11-15) |
| [docs/planning/workbench-rebuild-20261018/dispatch/OWNER-CORRECTIONS-20261028-DESKTOP-SIMPLIFICATION.md](docs/planning/workbench-rebuild-20261018/dispatch/OWNER-CORRECTIONS-20261028-DESKTOP-SIMPLIFICATION.md) | Desktop first, mobile stopped, no new test infrastructure (2026-10-28) |
| [docs/planning/workbench-rebuild-20261018/dispatch/OWNER-CORRECTION-20261029-FRESH-ACTIVE-CATALOG.md](docs/planning/workbench-rebuild-20261018/dispatch/OWNER-CORRECTION-20261029-FRESH-ACTIVE-CATALOG.md) | Fresh start, active scope, legacy output reference only (2026-10-29) |
| `docs/monorepo-migration-manifest.json` | Authoritative transition state |
| `modules/Probata/probata/docs/reference/WORKFLOW-REGISTRY.md` | Generated workflow registry |
| `E:\AI_Workspace\AGENTS.md` | Router: decision preflight, Git boundary |

## 6. Agent Documentation

| File | Content |
|---|---|
| [docs/agents/project_overview.md](docs/agents/project_overview.md) | What Propria is, modules, purpose |
| [docs/agents/architecture.md](docs/agents/architecture.md) | System architecture and component roles |
| [docs/agents/tech_stack.md](docs/agents/tech_stack.md) | Languages, frameworks, versions, tooling |
| [docs/agents/coding_guidelines.md](docs/agents/coding_guidelines.md) | Coding conventions and rules |
| [docs/agents/api_contracts.md](docs/agents/api_contracts.md) | API routes and contracts |
| [docs/agents/data_model.md](docs/agents/data_model.md) | Stores, schemas, data model |
| [docs/agents/dependencies.md](docs/agents/dependencies.md) | Dependencies and package managers |
| [docs/agents/domain_rules.md](docs/agents/domain_rules.md) | Domain and business rules |
| [docs/DONORS.md](docs/DONORS.md) | Donor decision per Workbench surface; anti-knockoff rule (mandatory before UI work) |
| [docs/references/README.md](docs/references/README.md) | Outside projects and files Matt points at (leads, not decisions) |

_End of AGENTS.md_
