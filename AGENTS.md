# AGENTS.md

Propria monorepo root contract. One Git repository, modules under `modules/`. Read the selected module's own `AGENTS.md` before editing it.

**Before UI, donor or intake work, read** [docs/DONORS.md](docs/DONORS.md) and [ADR-0101](docs/decisions/2026-10-30-adr-0101-containers-packages-conversations.md) (container/package/conversation/party definitions; its §1, §5 and the refusal parts of §3 are superseded by the owner's 2026-11-09 rulings under Product ownership). Don't re-ask the owner (owner, 2026-10-31).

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

No root manifest. Run every command from the module directory shown. Coverage: none configured.

### Build

| Command | Purpose |
|---|---|
| `cd modules/Probata/probata/modules/engine && go build ./...` | Build Go engine |
| `cd modules/Probata/probata/modules/workbench/web && npm run build` | Workbench web: `tsc --noEmit && vite build` |
| `cd modules/Consignatio/Intake && npm run build` | Intake UI: `tsc -b && vite build` |
| `cd modules/FL-MCP && npm run build` | FL-MCP: `vite build && tsc -b` |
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
| `cd modules/FL-MCP && npm test` | `npm run test:sidecar && npm run test:ui` |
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
| `cd modules/FL-MCP && npm run lint` | FL-MCP eslint |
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
| FL-MCP TypeScript: eslint | `modules/FL-MCP/eslint.config.js` |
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

- Confirm and discuss before changing. Sprint mode was removed by owner order on 2026-08-25.
- Run the decision preflight before any design, dispatch or scope decision (below).
- Read the latest owner conversation and its complete scoped handoff before using a search result or old bookmark.

### Never in this repository

- Never stage broadly (`git add -A`, `-am`). Stage explicit paths only; other sessions share the index. Other sessions' changes in the index are not authorization to stage them.
- Never reset, clean, stash, overwrite or hard-delete concurrent work. Quarantine under the owning repository's `to_be_deleted/`; only the owner deletes from quarantine.
- A programmatic, server-side B2 move (a prefix change), verified before the old copy is removed, is not an agent delete; it's the owner's cleanup and goes ahead (owner, 2026-11-02). The forbidden thing is an agent deleting without the owner knowing.
- Never run current ingestion through `evidence.*`, custody H1/H2/H3, evidence admission/promotion or a hash-mandatory context table (owner, 2026-10-08).
- Never select, mint or restore a placeholder or alternate case because Dev or an authentication flag is enabled (owner, 2026-10-05).
- Never restore an old snapshot over the shared Live database or erase concurrent Live changes.
- Never commit, push or quote into a published document anything from `dev-resources/` or `dev-resources/Archives/OTHER_RESOURCES_TO_SORT/` (especially `Secrets/`).
- Never commit to the old per-product GitHub remotes (archives). Never recreate retired child `.git` directories.
- Never commit evidence corpora (listed under Routing below). `modules/Probata/probata_build_crew/.env` is never committed.
- Never redact, mask or replace names or identifying details in chats, docs, skills, indexes, tools or commits until Matt says in writing that something is being prepared for court (owner, 2026-11-01, hard rule). Use full names: people share first names, and stripped names lose who it was. In Git, initials that identify the person (kk, ms) are fine; vague stand-ins never are (owner, 2026-11-02).
- Never `source` files under `C:\Users\matts\.secrets`. Parse with a regex.
- Never install `memsearch` or `cocoindex-code` from PyPI. Use the private forks.
- Never use raw SurrealDB calls to bypass the Docstore connector. Historical `fn::*` names are not connector operation names.
- Never recreate `the-platform-workspace` or use external `Projects/_worktrees` for Propria worktrees.
- Never deploy from any branch but `main` (owner, 2026-11-04: "Everything always gets deployed off Main... Stop deploying from other goddamn branches"). Every session commits to `main` (pull before push); every Coolify app builds from `main`. No feature-branch deploys. Retiring worktrees is a separate, later task.
- Never work without a task list (owner, 2026-11-04, hard rule for every chat and sub-agent): put every task, including ones the owner mentions in passing, on the session's task list (TaskCreate/TaskUpdate) as soon as it comes up. Keep its status current. Mark it done only after a live check.
- Never search with grep when a search tool can answer (owner, 2026-11-04). Use the semantic and structural search tools first: propria-search (`semantic_code_search`, `structural_search`, `structural_grep`), Docstore search, memsearch, Superindex search, Context7 for library docs. Fall back to the Grep tool only when no search tool covers the question. Never cap results at 3; ask for 10 or more.

### Context-first ingestion is the current operating rule (owner, 2026-10-08)

**Every source enters context first, without an admission, approval, custody, evidence-promotion, or hashing gate.** Context is usable and searchable before optional review or deeper analysis.

- Keep three distinct source types and parser contracts: first-party human messaging, second-party human messaging, and the owner's conversations with AI.
- Preserve each complete conversation or export package and navigable source locators. Extract created works and topic chunks from AI chats as additional searchable records.
- Search has no source-type barrier (owner correction, 2026-10-31; supersedes the 2026-10-08 wording that kept individual AI messages out of search results). Every record is searchable by any query: human messages, individual AI messages, whole chats, created works, chunks, documents. Source type (SMS, AI chat assistant/user, work product, etc.) is a label and a filter on results, never an exclusion. AI-chat hits are labelled as context, not evidence; each hit opens in its full conversation at that exact message and links to its exact original locator. Applies both before intake (SuperIndex discovery over the vault) and after intake (parsed context).
- All three types can feed context analysis. Only qualifying real messages, documents, media or other primary material may later enter a **separate, owner-directed evidence-promotion process**. AI chats remain context and are never evidence.
- Do not run current ingestion through `evidence.*`, custody H1/H2/H3, evidence admission/promotion, or a hash-mandatory context table merely to reuse an older workflow.
- Uncertainty becomes context metadata for later work, not a reason to withhold the source from context/search.
- Keep the older evidence code intact for the later phase; do not invoke it during context ingestion.
- The Go engine owns ingestion orchestration through Temporal; each processing operation is an Activity on the server.
- Current AI-chat sequence: scan and tag, then split, then chunk using Chonkie. Neural chunking is task-specific where justified, not the general default (owner correction independently verified 2026-10-21; see `docs/planning/workbench-rebuild-20261018/dispatch/OWNER-CORRECTIONS-20261021.md`).
- n8n may coordinate peripheral image or notification work. It is not the ingestion authority or a prerequisite.
- Supersedes older hash-first, custody-first, evidence-first and approval-before-context instructions throughout this repository. Records the owner's rule, not a claim the runtime is corrected or deployed.
- Fresh-start correction (owner, 2026-10-29): the rebuild starts fresh, with the same case identity and the active scope `intake-probata-rebuild-20261029`. Legacy processing output is reference material only and must not appear as newly processed context, completed intake, active units, search results, claims, timeline events or graph results. Do not bulk-enroll historical catalog rows or silently backfill processing states. Newly derived works belong in SurrealDB, viewable through SurrealFS; original package bytes remain in B2; no new infrastructure containers. Source: `docs/planning/workbench-rebuild-20261018/dispatch/OWNER-CORRECTION-20261029-FRESH-ACTIVE-CATALOG.md`. The SurrealFS pivot is in flight, not deployed; the SurrealDB layout is under Product ownership.
- Desktop simplification (owner, 2026-10-28): desktop first; mobile/phone work is stopped and is the lowest priority. Create no new containers or helper databases just to run tests; reuse existing services and stores. Source: `docs/planning/workbench-rebuild-20261018/dispatch/OWNER-CORRECTIONS-20261028-DESKTOP-SIMPLIFICATION.md`.
- Intake detail: `modules/Consignatio/Intake/AGENTS.md` (2026-10-28) supersedes older Weaviate-first wording inside Intake only.

_Byline: Codex · GPT-6 · 2026-10-08; direct owner correction in this chat._

### One case identity; independent operating and feature flags (owner, 2026-10-05)

> **Superseded in part (owner, 2026-10-31): Dev mode is removed.** There is one operating mode, Live. Delete Dev/Live mode parameters, selectors, guards and blockers; do not add new ones. The single case identity below still holds. Errors are never hidden: a missing setting or failed step returns a clear error that names what to fix, at the point of use, and never stops unrelated services.

**Live is the normal operating mode. Dev is an explicit operating policy, not a different case, dataset identity, person or source identity.** Every surface uses the same approved matter and court-case identifiers in both modes. Use **Dev / Live** and **Case page** in current product guidance.

- Feature flags are separate, narrowly named controls. Operating mode must not silently flip authentication, evidence guards, retention, rollback or unrelated features together.
- Preserve and test each gated capability; an off switch is not permission to leave the capability unbuilt.
- Authentication remains the existing tailnet/public-proxy contract and is not changed by a case-mode repair.
- Dev data isolation is separate work: the owner proposed a frozen/disposable view of current Live data whose changes are absent after leaving Dev. Do not claim this exists before its lifecycle is implemented and verified.
- Until isolation exists, Dev canonical mutations must fail before persistence or dispatch, with the blocker stated explicitly. Live retains its existing gates.
- Supersedes the identity-switching and pre-launch reset instructions in historical D-126 and any inherited TEST/REAL case-selection contract. Historical records stay preserved as history.
- Temporary request/environment aliases and legacy SQL storage values may exist only at explicit compatibility boundaries; they must normalize to DEV/LIVE and must never select different identifiers.
- Durable operation mode is explicit receipt/history metadata, never inferred from a matter ID. Unknown old bindings cannot be guessed into an operating mode.
- Current contract: `docs/decisions/2026-10-05-single-case-operating-flags.md`. Records the owner decision, not a claim of completed deployment.

_Byline: Codex, orchestrator, 2026-10-05; owner corrections and core-fix authorization._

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
- Store roles (owner, 2026-10-30; catalog and vectors updated 2026-11-08/09; newest wins): PostgreSQL holds process and metadata journaling; actual and normalized data, and the platform's vectors (owner, 2026-11-09 10:47), go into SurrealDB. The catalogs and indexes are being unified into Unity Catalog (owner, 2026-11-08; not started, see "Catalog and index" under Product ownership); until that conversion the Superindex catalog stays in PostgreSQL `casebible` on `casebible-pg` (`si_` tables). Weaviate is retired for the platform. DuckDB is now a separate server. Chonkie remains in play for chunking (neural chunking task-specific, not default, per 2026-10-21). Neo4j is sidelined and not part of the current flow. Evidence promotion remains a separate owner-directed step. No new global gate.
- Persist material findings with exact source/version/locator references.
- Accepted designs, source commits, tests, deployment, indexing and live acceptance are separate states.

Byline: Codex · GPT-6 · 2026-10-11; current owner request and linked source-traced handoff.

### Decision preflight (owner rule, 2026-09-14)

- Every decision, in any child project or working directory, starts at the router root and runs the preflight in `E:\AI_Workspace\AGENTS.md`: last week of Codex sessions, `/read-memories`, memsearch, CNF, `.remember`, and supported Docstore related-update retrieval.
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

- **Containers and packages (owner, 2026-11-09 12:48-12:50; supersedes ADR-0101 §1 "one export as arrived"):** a container holds all of its packages (container → packages → files). It is often one export, but it can be a collection, such as surveillance videos or phone-call audio. Packages exist to keep dependent files together (an HTML export and its attachments folder, message JSON and its media), to label and classify files, to sort out what is relevant, and to reassemble packages that were torn apart in the past.
- **Move to the case vault (owner, 2026-10-31; 2026-11-09 12:44-12:47):** the owner can select a package or container and move it to its home in the case vault. Each file is copied, the copy is verified, and only then is the old copy deleted; a failed verify stops the move and keeps the old copy, with a visible error. Packages move as whole packages and containers as whole containers, never a lone file split off from its package. Nothing is permanently locked: a container is workable from creation, and the move only cleans up and consolidates storage; it is not a lock, a seal, an approval gate or a processing prerequisite. Originals selected as canonical may be set read-only as a plain storage setting, with no hard-coded code that refuses moves. This supersedes ADR-0101 §5 (immutable archives) and the refusal parts of §3.
- **Retired terms (owner, 2026-11-09 12:15, 12:43):** "unit", "accept", "seal", "kit" and "mark" are no longer used. The thing called "kit" is Container Studio (`propria_containerkit` is only its Python package name). Code identifiers that use these words (`IntakeUnitWorkflow`, `ContainerAcceptWorkflow`, `context_unit_catalog`, `si_intake_mark`, `unit_id`) keep their names for now. The owner has not named replacement terms.
- **Stores (owner, 2026-10-31; vectors 2026-11-09):** Weaviate is retired for the platform and Neo4j is dead; don't route new work to them. The vector home is SurrealDB (owner, 2026-11-09 10:47: "let's go with surreal"; native HNSW, no 2,000-dimension cap), so vectors, graph, full-text and derived works live in one store; vectors do not go to PostgreSQL. One shared SurrealDB index serves discovery and containers (owner, 2026-11-09 12:40), so vectors need no move or copy when a container enters the platform. The Superindex's stores (PostgreSQL `si_*`, Parquet `si_datasets`, Weaviate collections) are now SurrealDB; its CocoIndex pipeline has to change and its :8765 service is rebuilt (owner, 2026-11-09 12:13). Embeddings are being redone (owner, 2026-11-10 04:29-04:37: "so we reembed"; latest ruling: on Google Colab with "whatever open model we want or free model", an Ollama model — the model is not chosen, and whether the 447,730 existing Nemotron vectors are kept is not stated). This supersedes, for that work, the 2026-11-09 13:04 reuse rule; outside it, still never pay to re-embed what a kept index already covers. Evidence is SurrealDB-only and currently empty. Only if Surreal can't run an advanced graph algorithm, Kuzu may be added alongside to compute it, with results written back to Surreal. That is a possibility, not a plan.
- **SurrealDB layout (owner, 2026-11-09 14:49-14:54; supersedes the 2026-10-26 "exactly two namespaces, `intake` and `analysis`"):** one namespace for the platform, `propria`, and a separate `evidence` namespace that stays empty until the owner flags something. Inside `propria`: database `index` holds only the search vectors and locators for all files (the list of every file is in Unity, not SurrealDB), so platform data never mixes with files that are not part of the platform; database `platform` holds containers, packages, membership, working data and derived works; the Brain keeps its own system and tenant databases in a clean namespace of its own, `brain` (owner 2026-11-11 11:07; placeholder name until the Brain is renamed; its old `analysis.brain_*` databases held only migration bookkeeping and are dropped once `brain` is up); it takes its namespace, system database and tenant prefix from settings. Geo data stays in `analysis.geo` as a holding spot until it is verified and tagged with its container and package, then moves into `propria` once. `fct` was deployed incorrectly; it is archived at `b2:salem-data/db_backups/surrealdb/fct-archive-20261109/`, was dropped from the live database on 2026-11-09 18:15 with the owner's approval, and is set aside for later. How the two were tied together: on 2026-10-02 the Go engine's SurrealDB writer was built to put the engine's own conversation tables (`conv_*`) inside the Family Court Toolkit's case database, with `fct` and `case` as its hard-coded defaults (`modules/Probata/probata/modules/engine/surrealsink/client.go:36-41`), and the deploy files set the engine's analysis store to `fct` as well (`deploy/proffer-worker.yaml:139,222-223`, `deploy/proffer-starter.yaml:50`). The owner did not know of this and says the two should have nothing to do with each other (2026-11-09 19:15). **fct cleanup completed 2026-11-10 (owner: "Fct fucking period" / "this is how drift happens"):** the `fct` ROOT LOGIN was removed from surreal-case live (401 verified; clean admin `propria_admin`, password at ovh-files `/root/.secrets/surreal-case-propria-admin.pass`); the surreal-case Coolify app's bootstrap `SURREAL_USER`/`SURREAL_PASS` env now says `propria_admin`; the engine's `surrealsink` defaults and both proffer deploy files point at `propria.platform`, and the `analysis_projection` database login exists there (signin verified). The recreated `fct` namespace shell (44 tables, 15 rows of Proffer boot artifacts) was exported to `.../fct-archive-20261109/fct-case-shell-20261110.surql` and removed; `fct` no longer exists on surreal-case (receipt `docs/receipts/2026-11-10-surreal-case-fct-and-junk-cleanup.md`). Remaining Proffer work is the refactor (owner, 2026-11-09 21:50); note `/data/probata/secrets/surreal-case/{user,password}` on ovh-files are empty DIRECTORIES since Oct 4 (Coolify missing-file bind), so the worker's case sink was never configured. Docstore (`probata.docs`) and agent memory stay outside the platform namespace. The database names are Claude's proposal. Nothing has been moved yet; the live inventory is `docs/receipts/2026-11-09-surrealdb-layout.md`. The rest of the design is reconciled against this layout, and then against the Brain code, before anything is built (owner, 14:54).
- **Catalog and index: Unity Catalog (owner, 2026-11-08/09; supersedes the 2026-11-04 catalog lines; Engram decision records of 2026-11-09).** All existing catalogs and searching move to Unity ("That's the whole fucking point. Consolidation."). Unity is the layer on top (catalog, directing, lineage); the stores underneath stay independent. Unity is infrastructure, with no placement inside, under or outside the platform.
  - **Authority (owner, 2026-11-09 12:40):** Unity governs registration and placement; Container Studio governs membership decisions and revisions; SurrealDB/SurrealFS holds linked working and derived data.
  - **One implementation (owner, 2026-11-09 11:49, 12:40):** Container Studio is the original and the one implementation of container creation, assembly, membership and lifecycle, with modular detectors. The existing Go/Temporal workflows become its execution and orchestration engine, not a second Intake process. Extraction stays with `PackageProcessWorkflow`. Container Studio assigns one stable ID to each container at creation; check that the existing `ctr_` scheme is deterministic and stable across rescans before adopting it.
  - **Search is a function** over the single index: one chunk-and-vector store, no fan-out to several stores, no separate index per search need (2026-11-09 10:47). This resolves the Superindex / Case Bible text index overlap.
  - **Two search scopes over the one index (owner, 2026-11-09 12:58-13:02):** pre-intake discovery is vector search plus filename/path search over all B2 and local files, with no full-text search, and it leaves out derived works. The reason: nothing is normalized before intake, because that would mean normalizing a couple of terabytes of data (owner, 2026-11-09 11:14, 19:24). Normalizing happens only on what is in a container. Platform search after intake is hybrid: full-text plus semantic, and whatever other search features are ultimately available (owner, 2026-11-09 19:23), over containers, packages, files and derived works; it is also how a container is found to act on. Derived works are always indexed.
  - **The Superindex is the index of everything Matt has** (B2 and local files, including existing records), and intake search searches it, so files can be found to build containers and add packages (2026-11-09 11:02). Today it does not meet that: about 0.3% coverage, a frozen 2026-10-15 snapshot, no local files.
  - **Standardize first, then Unity:** the current index (PostgreSQL plus Parquet, "basically hacked together") moves to one standardized store, SurrealDB per the vector-home decision, then into Unity (2026-11-09 10:51). Unity tables are Delta Lake; the one existing Parquet table stays an external table (10:52). The index table shape (D-U2) is open.
  - **Volumes (2026-11-09 10:55-11:04):** the external volume is the whole B2 drive; more external volumes for local files and cloud services are an option. Creating a container creates its folder `propria-containers/<ctr_id>/` inside the one external containers volume (no managed volumes; see Status below), holding its manifest, metadata, sidecars and derived data from the start; the container view shows everything in it from the beginning. Member files stay where they are while it is assembled and move into the container's folder when Matt closes and consolidates it (sooner if needed). Closing does not seal it; things can still be added or removed. Derived works stored in SurrealDB/SurrealFS belong to the container's volume. Only usable, relevant data from the old B2 vault is consolidated, not the whole vault.
  - **Status, 2026-11-09 17:55: Unity is deployed; the conversion of the index is not started.** Unity Catalog OSS 0.7.0 runs on ovh-files as Coolify app `unity-catalog` (`qf6nxovmoarcrxaytbxykhk5`, built from `main`, state bind-mounted under `/data/unity-catalog`), API `http://100.91.190.107:8078/api/2.1/unity-catalog`, tailnet only. **No managed storage; everything is external (owner, 2026-11-09 15:06-15:10, restated 17:54).** Catalog `casevault` has no storage root. **Three volumes (owner, 2026-11-09 18:06-18:12), all in schema `casevault.placement`:** (1) `containers` at `s3://salem-data/propria-containers`: all containers, each its own folder `propria-containers/<ctr_id>/` with `.propria/` inside, told apart by that folder and Container Studio's records, not by a Unity volume of its own; (2) `vault` at `s3://salem-data/propria-vault`: the case vault's folder structure with its helper files and indexes, copied from `consignatio/casevault` without the data; (3) everything else in the bucket. Unity refuses a volume on the bucket root ("must include a non-empty path prefix"), so this third volume is eight registrations, one per existing root folder (`b2_consignatio`, `b2_superindex`, `b2_db_backups`, `b2_propria`, `b2_cleanup_archive`, `b2_server_archives`, `b2_server_staging`, `b2_validation`), treated as one (owner, 18:12: "do the eight if you have to"). The two new prefixes are the new intake prefixes. Delta on B2: B2 rejects the conditional write that most current Delta clients use (501 on `If-None-Match`), but Delta tables do work there with **one writer per table**. Tested on 2026-11-09 (`docs/receipts/2026-11-09-delta-on-b2-test.md`): **Delta Kernel Java 4.4.1** (the Delta project's current library; default engine over Hadoop S3A with `S3SingleDriverLogStore`) created a table, appended to it and read it back, committing with a plain PUT and no conditional header; this deployment registered it as an external Delta table and it read back through the location Unity returned. Two writers at once silently lose a commit, so each table has exactly one writer. **Delta Spark 4.4.1 on Spark 4.2.0** in local mode also writes, appends and reads back on B2 through the same log store, and is the route with the least custom code (a DataFrame write); Spark is acceptable as a dependency (owner, 2026-11-09 20:27). The `sql-delta-import` connector the owner pointed to (a wrapper over a JDBC read and a Delta write, present on the 3.x and 4.0 release branches, absent from `master`, no published jar) was not built or run; its write path is the one that passed, and the same load written directly in Spark is the simpler route. The older route, Python `deltalake` pinned at 0.22.3 with unsafe rename, also works; newer `deltalake` releases cannot write to B2. Other limits: authorization is off, so the tailnet is the only access control. The old trial install is not a source for anything. Until the index is converted, it lives in PostgreSQL `si` (`casebible`) and the Surreal intake database, and search goes through the Superindex. Open ruling: the index table shape.
- **Storage is B2; servers hold nothing; everything streams (owner, 2026-11-11 11:26-11:31).** Primary storage is B2 and is mounted on the servers as object storage; nothing stays on a server's own disk. Container Studio keeps container data in B2, and derived works stored through SurrealDB/SurrealFS share that same B2 storage space. Every process streams: no staging copies in `/tmp` or on local disks (an export staged in tmpfs filled ovh-files `/tmp` on 2026-11-11); where a tool cannot stream, add a streaming processor rather than a local copy. Containers are document stores in SurrealDB with nested packages, exposed through both the database and SurrealFS (owner, 11:24): one store, each container a top-level document, packages their own records read back nested through it (shape C, owner 13:11), everything created or extracted stored in the store directly and linked to its package and container, SurrealFS overlaying the containers as `/containers/<ctr_id>/<package>/…`, file bytes in B2 under `propria-containers/<ctr_id>/` (confirmed 13:32), and Unity indexing the B2 volumes. The old vault and `consignatio/casevault` are source material containers are built from, not homes. Container Studio discovers, packages and catalogs; processing looks in containers for packages to work (11:16, 11:22). The live SurrealDB database files cannot run on the FUSE mount; they stay on server disk and are backed up to B2, while all file content lives in B2. ovh-files data disk cleanup done 2026-11-11 (88% → 58%; `docs/receipts/2026-11-11-ovh-files-cleanup.md`): moved folders are symlinks into `/mnt/b2/cleanup-20261111/`. _Claude Code · Opus 5.5 · 2026-11-11_
- **Data boundary (owner, 2026-11-04; catalog and vectors updated 2026-11-08/09):**
  - **SurrealDB** holds the actual data (native records, normalized messages, attachments, chunks, vectors, corrections, extracted results) and the derived works (SurrealFS). Every data record carries its container, package, source version and processing generation IDs so it traces to its catalog record.
  - **PostgreSQL** holds process journaling only: processing runs, status, and move and verification receipts.
  - **Parquet** is a published copy, never the catalog: each container's `.propria/inventory.parquet` and dated catalog snapshots in B2 for DuckDB and rebuilds. Today's existing Parquet files are reference until the catalog cleanup sorts them.
  - **The Superindex** (`si`, PostgreSQL `casebible`) tracks every copy, including after intake, until it is converted to Unity.
  - Originals stay in B2 with their manifests in the container's `.propria/` folder. Plan: `docs/planning/container-studio-20261104/PLAN.html`.
- **Stage order (owner, 2026-10-31; approval steps 2026-11-11 13:47):** three stages, each step an owner approval. Ingest puts everything into **context** with no gate. The owner approves items into **analysis**, where agents cross-reference, the knowledge graph is built, and timelines and all analysis work happen. The owner approves again to promote into **evidence**, a separate database that is empty until then. AI chats are never evidence. The Brain is the extraction engine for this pipeline (owner 2026-11-11 13:17: it replaces the hand-rolled parsers and knowledge-ingest); its output fills Claims & Knowledge, the Context and Knowledge workbenches, the Timeline and the Graph tab, and its processing and Container Studio's are exposed as OpenAPI-described agent endpoints registered in ContextForge.
- **Model calls (owner, 2026-10-31):** Agno is retired. The Workbench's model features (copilot, classification, sentiment, repairs, tools) call models through the LiteLLM proxy on the server (OpenAI-compatible); the web chat uses the Vercel AI SDK against the same proxy. DuckDB is 2.0 everywhere.
- **One Probata backend (owner, 2026-10-31):** the Workbench is Probata. The Probata Platform API (`modules/Probata/probata/server/`) is the one backend: the Workbench API routes and the Intake (superindex) routes fold into it, giving one Python app and one URL behind the Workbench screen. No relay layer, no service token between them. This supersedes the 2026-09-12 isolation line above for Intake, the Workbench and Probata. Python Activities may still run in a separate worker process from the same codebase.

- Module-local contracts govern product responsibilities. One Git repository does not merge runtime, credential, storage or evidence authority.
- The evidence platform owns accepted evidence.
- Advocatio consumes versioned `LegalSourcePackage` references and retains private strategies and working drafts under its existing contracts.
- Neither a search result nor a draft is an evidence-promotion decision.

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
4. Other sessions' changes in the shared index are not authorization to stage or commit those paths.
5. Never reset, clean, stash, overwrite, or hard-delete concurrent work. Quarantine files under the owning repository's `to_be_deleted/`; only the owner deletes from quarantine.
6. Create Propria-owned worktrees under `E:\AI_Workspace\Projects\Propria\_worktrees\` (machine-local, ignored). Move an existing linked worktree only with `git worktree move`, after its owner is paused and its branch, dirty state, `.git` pointer, common directory and representative hashes are captured.

- `AGENT_MEMORY.md`: progressive routing. `docs/monorepo-migration-manifest.json` and the routing table below record the shared root boundary. Dated pre-import boundary maps are historical evidence.

### Routing: the monorepo is one repository (2026-09-26)

**Propria is a single Git repository.** Product repositories were imported with `git subtree` on 2026-09-26, full history preserved; child `.git` directories retired to `.review_hold/2026-09-26-retired-child-git/`. One commit boundary: this root. `git rev-parse --show-toplevel` returns `E:/AI_Workspace/Projects/Propria`.

| Product | Path | Local instructions |
|---|---|---|
| Indicia Probata | `modules/Probata/probata/` | its `AGENTS.md` |
| Consignatio / Intake | `modules/Consignatio/` | its `AGENTS.md` |
| Container Studio (scan, reassemble, triage, create, move; desktop Tauri shell and the Workbench version share it) | `modules/Consignatio/ContainerStudio/` | its `README.md`, `UPSTREAM.json`; plan `docs/planning/container-studio-20261104/PLAN.html` |
| Advocatio legal workdesk | `modules/Legal-desktop/` | its `AGENTS.md` |
| Vestigia | `modules/vestigia-geodata_processor/` | its `AGENTS.md` |
| Vestigia app (formerly TraceIQ Rebuild) | `modules/vestigia-geodata_processor/vestigia/` | its `AGENTS.md` |
| Family Court Workbench | `modules/FL-MCP/` | its `README.md` and `docs/ARCHITECTURE.md` (no module `AGENTS.md`) |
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
- **Superseded history:** the 2026-09-12 proposed `projects/` / `resources/` layout, the 2026-09-18 independent-product paths and the 2026-09-20 independent-repository routing. Preserve receipts in `docs/MONOREPO-MIGRATION-PLAN-2026-09-12.md`, `docs/decisions/2026-09-26-monorepo-import.md` and `docs/ROOT-SOURCE-RECONCILIATION-2026-09-20.md` (described a copy, not the import). Do not execute pre-cutover steps as current instructions. Original local guidance is retained under `.reconciliation/documentation-20261011/`.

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
- Runtime: Docker via Coolify on VPSs `ovh-app` / `ovh-files` over tailnet (`modules/Probata/probata/deploy/*.yaml`, `deploy/service-port-registry.json`). Desktop is dev only.
- Env var names: `modules/Probata/probata/example.env` (names only; no root `.env.example`).

### Setup

`scripts/setup/session-start.sh` brings every module's dependencies up to date. It runs as a SessionStart hook in local and cloud sessions; run it by hand with `bash scripts/setup/session-start.sh`. It syncs only what changed since its last run and logs to `<git-dir>/propria-env/session-start.log`. _Claude Code · Opus 5.5 · 2026-11-04_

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
- Secrets: `C:\Users\matts\.secrets`. Parse with a regex; never `source`.
- rclone: binary `C:\Users\matts\scoop\shims\rclone.exe`, config `C:\Users\matts\scoop\apps\rclone\current\rclone.conf`.
- **memsearch (shared agent memory):** ONE folder `C:\Users\matts\.memsearch\memory`, ONE Milvus collection `agent_session_memory_nemotron3`, pinned by `C:\Users\matts\.memsearch\.collection`.
  - Claude Code and Codex install ONE plugin, `memsearch@propria-plugins` (source `E:\AI_Workspace\plugins\forks\memsearch\plugins\claude-code`): same hook scripts, journal and skills; each note heading names its agent (`### HH:MM · Codex`).
  - Claude gets `MEMSEARCH_DIR` from `~\.claude\settings.json`. Codex gets it from `shell_environment_policy.set` in `~\.codex\config.toml` and runs hooks through the plugin's `scripts/codex_hook.py`. Wiring: the plugin's `UPSTREAM.md`.
  - Codex's own memory store is imported under `memory\codex\<project>\` (indexed).
  - The `memsearch` CLI is the private fork `E:\AI_Workspace\plugins\forks\memsearch` (uv tool, `0.4.19+propria8` since 2026-10-02). Never install from PyPI (drops the fork's NIM fixes). Reinstall: the fork's `propria/README.md`.
  - The same collection is served as MCP tools (`memsearch-search`, `-expand`, `-recall`, `-status`) by Coolify app `memsearch-mcp` on ovh-files, federated by ContextForge as virtual server `memsearch`; both apps reach it there (plugin `UPSTREAM.md`, "Hosted MCP server"). _(Claude Code · Opus 5.5 · 2026-09-26, one plugin and hosted MCP 2026-10-02)_
- **ccc (local code indexes):** every local patch to `cocoindex-code` lives in the private fork `E:\AI_Workspace\plugins\forks\cocoindex-code` (2026-09-28): streaming writes, memory safety guard, `respect_gitignore`, embedder input guards. Never install from PyPI. Reinstall: the fork's `propria/README.md`. _(Claude Code · Opus 5.5 · 2026-09-28)_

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
| [AGENT_MEMORY.md](AGENT_MEMORY.md) | Progressive routing |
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
| [docs/planning/workbench-rebuild-20261018/dispatch/OWNER-CORRECTIONS-20261021.md](docs/planning/workbench-rebuild-20261018/dispatch/OWNER-CORRECTIONS-20261021.md) | Chunking owner correction |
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

_End of AGENTS.md_
