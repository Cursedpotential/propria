# Historical Content from Original Bloated AGENTS.md Files

This content was moved from the original 49KB global, 59KB Propria, 35KB Probata, and 13KB Legal-desktop AGENTS.md files during the 2026-11-17 restructure.

## From Global AGENTS.md (original 49KB)

### Environment Setup (Windows / Git-Bash)

- `codex update` from Git Bash fails at unpacking ("tar (child): Cannot connect to C: resolve failed"): the installer calls `tar`, and Git Bash's GNU tar reads `C:` as a remote host. Run `PATH="/c/Windows/System32:$PATH" codex update` so Windows' own tar is used (verified 2026-10-02, 0.149.1 → 0.160.0). The old CLI rejected the configured `gpt-6.1-sol` model for a ChatGPT account; 0.160.0 accepts it.
- Use Windows-style paths for DuckDB and Morph invocations on this machine; POSIX paths can fail to resolve under Git-Bash for these tools.
- No `sshpass` on Windows/Git-Bash. Use Python `paramiko` for non-interactive password SSH (including driving forced password-change prompts via `invoke_shell()`).
- `python3` on this machine is the uv-managed shim (`~/.local/bin/python3.exe`) — plain `pip install` refuses (PEP 668 externally-managed). Install with `uv pip install --python "C:\Users\matts\.local\bin\python3.exe" --break-system-packages <pkg>`. Note `uv pip install --system` targets the python.org 3.13 at `AppData\Local\Programs\Python\Python313` instead — a different interpreter.
- This desktop has NO Docker CLI (both Git-Bash and PowerShell, 2026-08-12). Validate compose changes with `python3 -c "import yaml; yaml.safe_load(...)"` + live HTTP probes of the endpoints involved, and clearly report the result as probe-verified-not-boot-verified; the actual boot check happens on the VPS where the stack runs.
- The Bash tool collapses `\\` to `\` before bash parses anything, so it happens inside a quoted heredoc too (verified 2026-09-26: JSON and Python string escapes broke). Write content that needs doubled backslashes with the Write or Edit tool, or build backslashes with `chr(92)`.
- Claude app file-tool block ("Path is outside the workspace folders allowed by your administrator") = `allowedWorkspaceFolders` in the app's local profile `%LOCALAPPDATA%\Claude-3p\configLibrary\<appliedId>.json`. Since 2026-09-26 it covers `E:\AI_Workspace`, `D:\`, `F:\`, `E:\backup`, `~\.claude`, the session scratch folders and the Codex, OpenCode, memsearch and Case Bible folders. To change it the owner edits that file and fully quits and reopens the app.
- The PowerShell tool is refused by the desktop sandbox policy; run `powershell.exe -NoProfile -Command "..."` from Bash instead. Python `pathlib.write_text()` writes CRLF on Windows — use `write_bytes()` to keep a file's line endings. Opening a hidden file (e.g. Syncthing `.stignore`) with `open(path, "w")` fails with PermissionError; append or use `"r+"`.

### Common Errors to Avoid

- Remove a git worktree as soon as its branch merges. 13 stale worktrees accumulated on one repo (2026-08-02) and hid an unmerged security fix + real feature work; the sweep needed a merged/dirty audit per tree. `git worktree remove` refuses on dirty trees, so a periodic sweep is safe — quarantine untracked remnants first, never lose them.
- Claude Code hook output is schema-validated PER EVENT, and `hookSpecificOutput.additionalContext` exists only for UserPromptSubmit / PostToolUse / PostToolBatch / Stop / SubagentStop / SessionStart. PreCompact has no `additionalContext`: emitting it there fails validation and discards the hook's ENTIRE output (verified live 2026-07-31). What PreCompact does take is plain text on stdout with exit 0: Claude Code appends it to the compaction prompt as the instructions for the summary, up to 10,000 characters per hook.
- SQLAlchemy 2.x: `Connection.execution_options()` mutates the connection in place — scope `stream_results` to the statement (`text(q).execution_options(stream_results=True)`), or every later statement on that connection (e.g. INSERTs) breaks via server-side cursors.
- Coolify renders env-var VALUES as literals into the materialized docker-compose.yaml at deploy — changing an env var in Coolify does NOT reach running containers (even on restart) until a redeploy, or a manual edit of the rendered compose + targeted `docker compose up -d --no-deps <svc>`.
- After restarting a container, read logs with `--since $(docker inspect --format '{{.State.StartedAt}}' <c>)` — `--since Nm` windows catch pre-restart lines and fake success/failure.
- Milvus insert error `float vector field ... got nil` means the upstream embedder returned NO vector (dead provider key / 402 out-of-credits / silent gateway failure) — chase the embedding provider, not the collection schema.
- GitHub repos containing Windows-invalid filenames (`:memory:`, trailing dots/spaces, `?*<>|`) fail `git clone`/checkout on Windows ("invalid path" / "unable to checkout working tree") — install from the repo ZIP instead, or fetch just the needed files via the GitHub contents API (`gh api repos/<r>/contents/<path> --jq .content | base64 -d`).
- Multi-chat / shared-worktree git discipline: when 2+ chats share ONE working dir + `.git`, stage only your own files by explicit path — NEVER `git add -A`/`-am` (you'll commit a teammate's in-flight work). On `.git/index.lock`: if a git process is running, wait and retry; if none is running, the lock is stale (a crashed git), so remove it and commit. Read/append the coordination ledger (e.g. `COORDINATION.md`) before editing shared files.
- Background agents the user killed cannot be resumed — SendMessage refuses ("stopped by the user, won't be resumed"); relaunch a fresh agent with full context, and run must-complete dives synchronously (`run_in_background: false`) so they can't be accidentally stopped.
- Contradiction sweeps (docs/config/code disagree): arbitrate from session logs — the NEWEST owner-approved statement wins (owner corrections > newer docs/ADRs > older docs > code comments); resolve mechanically-clear cases autonomously citing the winning source, escalate only log-silent conflicts.
- An AskUserQuestion that times out / goes unanswered may never have been seen — the owner reported "Have not been prompted with any questions" after a 300s timeout (2026-08-12). Don't treat silence as an answer and don't drop the questions; re-ask when the owner is back, and if they say a prompt never landed, re-ask immediately.
- Coolify: `coolify-proxy` owns host port 8080 on EVERY node, so a Coolify app whose container listens on 8080 gets its published host port bumped (e.g. Weaviate `data-weaviate-native-v1` publishes `100.91.190.107:8082->8080`, gRPC `50052`, reachable as `https://weaviate.tilapia-skilift.ts.net`). Reach it cross-host via the tailnet IP + the PUBLISHED port, never 8080. The shared `agno` docker network is a LOCAL bridge, not a cross-host overlay — cross-host is tailnet-only, not by-service-name.

### Testing & Deployment Policy — LIVE ONLY

- **All testing is live testing.** Verify against the real deployed service, real data, real endpoints. A proxy signal is not verification.
- **No out-of-band testing.** No mocks, stubs, or synthetic fixtures standing in for a real dependency. A green unit test is not evidence the thing works.
- **No stubs. Write the whole function.** If it is a function, implement it fully. A stub is permitted ONLY when the real data or upstream service genuinely does not exist yet.
- **Any stub that must exist is marked LOUDLY and tracked.** Inline `# STUB:` / `// STUB:` at the site, plus an entry in `docs/URGENT-TODO.md`. A silent stub is a defect.
- **Ship and watch.** If it works, it stays up. If it breaks, fix it and put it back up. Breakage is the feedback loop, not a reason to stage.
- **On success, purge the test data.** Clear every row and artifact the live run created, then move on. Test data must never become canonical.
- **On failure, adjust in place and retry live.** Fix the real thing and run it again — never retreat to a mock, a staging copy, or a parallel instance to "prove" it.
- **No parallel stacks.** One live instance per service. No shadow deploys, no staging copies, no side-by-side `v2` beside `v1` — replace in place.
- **Fix forward.** Roll back only to restore service, never as a substitute for fixing the cause.
- **Mid-task feedback is QUEUED, not switched to.** If input arrives that is not about the task in flight, append it to `docs/URGENT-TODO.md` and keep going. Finish the current task; address the queued item at the point that work was already scheduled. Do not context-switch mid-task.

## From Propria Root AGENTS.md (original 59KB)

### Build, Lint, Test and Coverage

| Command | Purpose |
|---------|---------|
| `cd modules/Probata/probata/modules/engine && go build ./...` | Build Go engine |
| `cd modules/Probata/probata/modules/workbench/web && npm run build` | Workbench web: `tsc --noEmit && vite build` |
| `cd modules/Consignatio/Intake && npm run build` | Intake UI: `tsc -b && vite build` |
| `cd modules/family-court/workbench && npm run build` | FL-MCP: `vite build && tsc -b` |
| `npm run build-storybook` | Build Storybook (module with Storybook) |

| Command | Purpose |
|---------|---------|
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

| Command | Purpose |
|---------|---------|
| `cd modules/Probata/probata && uv run ruff check server tests` | Ruff lint |
| `uv run ruff format --check server tests` | Ruff format check |
| `uv run mypy server` | Type check |
| `cd modules/Probata/probata/modules/engine && go vet ./...` | Go vet |
| `cd modules/Probata/probata/modules/workbench/web && npm run lint` | `eslint src .storybook vite.config.ts` |
| `cd modules/family-court/workbench && npm run lint` | FL-MCP eslint |
| `cd modules/Consignatio/Intake && npm run backend:lint` | Intake backend lint |

### CI

| Workflow | File |
|----------|------|
| Probata Workbench | `.github/workflows/probata-workbench.yml` |
| Docstore helper acceptance | `.github/workflows/docstore-helper-checks.yml` |
| Domain MCP and human runner | `.github/workflows/domain-mcp-runner-checks.yml` |
| Knowledge reconciler checks | `.github/workflows/knowledge-reconciler-checks.yml` |

- CI: Python 3.12 (workbench API), 3.13 (docstore helper, domain MCP runner, knowledge reconciler). Node 22 (workbench web, knowledge reconciler), Node 26 (docstore helper, domain MCP runner).
- Repo guard scripts: `scripts/check_deploy_drift.py`, `scripts/check_naming.py`, `scripts/ci_integration_gate.py`.

### Code Style & Project Conventions

| Rule | Enforcement |
|------|-------------|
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
- Docstring rule (owner, 2026-10-02): every tool, Activity, workflow, API route and MCP tool carries a docstring or doc comment. First line: one-sentence description. Below: inputs, outputs, side effects, when to pick it over its siblings. Registries, tool catalogs, `modules/Probata/probata/docs/reference/WORKFLOW-REGISTRY.md` and plugin skills (such as the `propria-toolbox` catalog) are generated from docstrings, never hand-written beside them. A unit without a docstring is unfinished. Existing code is back-filled later as its own task; the rule applies going forward.

### Agent Communication & Behavioral Guidelines

- Owner directive, 2026-09-24 (corrected 07:20, "a bit strong for what I said"): don't throw away work we'd have to do again. Carry usable work products from one task into the next and look ahead to what later stages need. Ad-hoc SQL over the catalog is often exactly that work (extraction, normalization, sender/direction fixes, dedup, chunking, labels): build it into the catalog and fill the platform tables from there later. Record the target beside each staged result.
- Owner directive: lead with the result, use labeled sections and plain English; use an HTML, diagram or table when complex relationships benefit.
- Owner directive: finish one functional vertical slice before adding another feature; never substitute an unapproved surface or disconnected stub without explicit disclosure.
- Owner directive: persist material findings, decisions, implementation and verification in project documentation; chat-only results are not a handoff.
- Owner directive: preserve concurrent work, use bounded ownership, never hard-delete.
- Owner directive (2026-11-13): edit source here, sync/copy it to the existing VPS devbox and validate there; commit and push reviewed source. Coolify builds and deploys on the VPS. No workstation execution or duplicate local infrastructure stack.

### Setup, Troubleshooting and Tips

#### Prerequisites

- Python >=3.12 (Probata, Advocatio), >=3.11 (Intake backend); `uv`.
- Go 1.26.6 (engine).
- Node 22 (workbench CI) / 26 (tool-runner CI); npm.
- Rust toolchain for Tauri apps (Intake, FL-MCP).
- Runtime: Docker via Coolify on VPSs `ovh-app` / `ovh-files` over tailnet (`modules/Probata/probata/deploy/*.yaml`, `deploy/service-port-registry.json`). The workstation is for source editing/inspection, Git and remote orchestration; execution belongs in the VPS devbox.
- Env var names: `modules/Probata/probata/example.env` (names only; no root `.env.example`).

#### Setup

`scripts/setup/session-start.sh` brings every module's dependencies up to date. Run dependency setup only in the VPS devbox after syncing/copying source; `bash scripts/setup/session-start.sh` is a remote command. Older SessionStart-hook descriptions do not authorize workstation dependency installation. It syncs only what changed since its last run and logs to `<git-dir>/propria-env/session-start.log`.

- Cloud sessions: paste `scripts/setup/cloud-setup.sh` into the cloud environment's **Setup script** field. It installs the toolchains the cloud image lacks (Go 1.26.6, Python 3.12/3.13); the session-start script installs the project dependencies.
- Use `uv sync --frozen --extra dev --inexact`, not plain `uv sync`. Plain `uv sync` uninstalls the `dev` extra (pytest, ruff) and any package added by hand (verified 2026-11-04).
- The script runs `npm ci` only where `node_modules` is missing. If a lockfile changes later, it reports this instead, because `npm ci` deletes `node_modules` under any session using a shared checkout.
- CI installs workbench web with `npm ci --no-audit --no-fund`.
- `backend:test` and `backend:lint` need the Intake backend venv from `uv sync`.
- `modules/Legal-desktop` has its own `uv.lock`.

#### Local paths (desktop)

- Sessions start at the mono root `E:\AI_Workspace\Projects\Propria`. Claude auto-memory: `C:\Users\matts\.claude\projects\E--AI-Workspace-Projects-Propria\memory`. The per-product keys (`…-Propria-Probata`, `…-Propria-Probata-probata`) are junctions into that same folder; all Propria shares one memory store.
- Probata module: `E:\AI_Workspace\Projects\Propria\modules\Probata\probata`. Git root is the Propria root (verified 2026-10-11). Stage explicit module paths from the owning checkout. Linked worktrees normally belong under Propria `_worktrees/`; existing Codex-managed worktrees retain their tool-managed location. Before a new builder worktree, inspect current refs and active ownership; a dated local-main divergence is not today's branch status.
- Worktrees: `E:\AI_Workspace\Projects\Propria\_worktrees`.
- TODO and handoffs: choose the task's current scoped handoff and owner from the reconciliation report. Newest dated general Probata TODO found 2026-10-11: `modules/Probata/probata/docs/planning/2026-09-30-TODO.md`. It is a dated backlog, not authority to replace a newer lane handoff.
- Handoffs: `modules\Probata\probata\docs\handoffs\HANDOFF-<date>-<topic>.md`.
- Secrets: `C:\Users\matts\.secrets` (handling: "Working in this repository" above).
- rclone: binary `C:\Users\matts\scoop\shims\rclone.exe`, config `C:\Users\matts\scoop\apps\rclone\current\rclone.conf`.
- **memsearch (shared agent memory):** ONE folder `C:\Users\matts\.memsearch\memory`, ONE Milvus collection `agent_session_memory_nemotron3`, pinned by `C:\Users\matts\.memsearch\.collection`. Claude Code and Codex install ONE plugin, `memsearch@propria-plugins` (source `E:\AI_Workspace\plugins\forks\memsearch\plugins\claude-code`); the `memsearch` CLI is the private fork `E:\AI_Workspace\plugins\forks\memsearch` (`0.4.19+propria8`). Never install from PyPI (drops the fork's NIM fixes). The collection is also served as MCP tools by Coolify app `memsearch-mcp` on ovh-files, federated by ContextForge as virtual server `memsearch`. Wiring, hooks and reinstall steps: the plugin's `UPSTREAM.md` and the fork's `propria/README.md`.
- **ccc (local code indexes):** every local patch to `cocoindex-code` lives in the private fork `E:\AI_Workspace\plugins\forks\cocoindex-code`. Never install from PyPI. Reinstall: the fork's `propria/README.md`.

#### Remote (VPS, tailnet only)

- `ovh-files` = `100.91.190.107`. `ovh-app` = `100.72.169.40`. Connect: `ssh -i ~/.ssh/ovh root@<ip>`.
- Host roots: `/data/probata/volumes`, `/data/probata/config`, `/data/probata/secrets`, `/data/probata/tsnet`.
- **probata-db** (PostgreSQL 18, `100.91.190.107:5432`, tailnet only; process and metadata journaling only, owner 2026-10-30): each client has its own login in `~/.secrets/probata-db.env` and Infisical `/desktop/probata-db`. Schema changes, test databases and new logins use `platform_dba` (sessions run as `platform_migrator`, owner of platform objects). `ai` is the bootstrap superuser; refuses password logins since 2026-10-02; works only inside the database container.
- Service URLs: `https://<name>.tilapia-skilift.ts.net`, served by each host's tailscaled as a Tailscale Service. Three steps: register, `tailscale serve --service`, approve the host.

#### Troubleshooting

| Symptom | Check |
|---------|-------|
| Relative bind of a repo file becomes an empty directory on VPS | Coolify render dir `/data/coolify/applications/<uuid>/` holds only `docker-compose.yaml` and `.env`, no checkout. Mount config from absolute host paths under `/data/probata/config/<app>/`. |
| `\t` or `\r` appears in a Windows path inside Python/JSON | Bash tool collapses `\\` to `\` before bash runs, even in a quoted heredoc (verified 2026-09-26). Use forward slashes (`E:/AI_Workspace/...`), build backslashes with `chr(92)`, or write via Write/Edit. |
| `ssh`/`docker` mangles `/unix/paths` | Prefix with `MSYS_NO_PATHCONV=1`. |
| "Path is outside the workspace folders allowed by your administrator" | `allowedWorkspaceFolders` in `%LOCALAPPDATA%\Claude-3p\configLibrary\<appliedId>.json`. Since 2026-09-26 covers `E:\AI_Workspace`, all of `D:\` and `F:\`, `E:\backup`, `~\.claude`, `%LOCALAPPDATA%\Temp\claude`, and the Codex, OpenCode, memsearch and Case Bible folders. Adding a folder to a session does not lift the block; the owner edits the file and fully quits and reopens the app. |

### References

| Doc | Purpose |
|-----|---------|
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

### Agent Documentation

| File | Content |
|------|---------|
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

### Dispatching agents

- **Establish the lane before writing the brief.** A defect report, receipt, ADR or memory note describes the code as of its own date. It does not establish which orchestrator drives the work, which stage it belongs to, or which store it writes. Before briefing a fix, grep for the nearest thing that already does that job correctly, read it, and **name it in the brief**. If no sibling exists, that absence is the finding: usually a new seam, which is the owner's design decision.
- **Use the right agent for the question.** Map an unfamiliar area first with a read-only explorer (`feature-dev:code-explorer`, `Explore`, `Architect`, `Smart Explore`), then dispatch a builder with what it found. A general-purpose builder handed an architectural question implements confidently in the wrong place.

Every brief carries these, or the agent cannot comply:

| Item | Content |
|------|---------|
| Explicit `model` | Never inherit. Cheapest tier that does the job correctly: mechanical passes cheap, reasoning and design strong. A model too weak for the task is not a saving. |
| Verification clause | "Before writing code, confirm this brief against the code. If what you find contradicts it, stop and report instead of proceeding." |
| Own worktree | Under `_worktrees/`, created from `origin/main`, never the shared checkout. Explicit-path staging only; never `git add -A`. |
| Live machine constraints | Read/Write/Edit refuse paths outside allowed working directories; no browser launches on this desktop; long jobs and databases live on the VPSs. |
| Follow-up channel | Corrections arrive by `SendMessage` from the parent session by name. Without that, an agent may treat a mid-task message as untrusted injection. |
| Live validation, concrete | Which existing host and service, what to read back, and that test data is purged afterwards. Use existing infrastructure; create no new databases, containers or helper systems for tests (owner, 2026-10-28). "Insert X, read it back, purge it" is evidence; "verify it works" is a claim. |

## From Probata Module AGENTS.md (original 35KB)

### Deployment and custody learnings

#### Environment Setup
- Current host and database routing is in the Propria root `AGENTS.md` under Paths. Historical host moves do not establish the current address of a service.
- Tailnet services bind their configured `${BIND_IP}`. On-box probes and SSH tunnels must use the intended service's bind address; a loopback target does not reach a service bound only to its tailnet address.

#### Deploy & Data-Tier Gotchas
- Coolify apps WITHOUT watch_paths redeploy on EVERY push to their branch — the whole data tier (pg/neo4j/graphiti/surreal/vector) bounced on every main merge until watch paths were scoped per-app (2026-07-21/22). New app = set watch_paths at creation, always.
- Milvus standalone boot "etcdserver: leader changed" panic loop (exit 134). **Corrected 2026-09-17 (log-proven):** with EMBEDDED etcd, Milvus's first metadata read goes out ~20 ms after etcd starts, before etcd has elected itself leader, and fails "leader changed" once it does — a startup race on every restart of a store with data (the "7 corruptions"). Fix in place: etcd runs as its own `memsearch-etcd` service and Milvus starts only when it is healthy. Never go back to `ETCD_USE_EMBED=true`.
- memsearch-milvus on the 3.0 nightly with `storageType: local`: JSON shredding stats load via a remote-style `files/` path -> "invalid local path" (segcore 2011) and the collection sticks at Loading. Keep `common.enabledJSONShredding: false` until on a release that fixes it.
- **memsearch-milvus is deployed by Coolify FROM GIT** (app renamed from `data-vector` 2026-09-17, compose `deploy/memsearch-milvus.yaml`). Never edit the rendered compose under `/data/coolify/applications/<uuid>/` on the host: a 2026-09-10 host-only edit was silently reverted by the next Coolify deploy, which mounted a dead volume (2026-09-17 outage). Commit + push, then deploy.
- Historical Agno workflow gotcha: `Step.on_error` defaulted to skip. This is relevant only when inspecting retained adapter code; D-107 retired Agno as platform orchestration.
- H3 construction history (owner-verified 2026-08-01): the SBV Go chain starts with an empty value and folds `sha256(previous + "<LF>" + H2)`; the Case Bible chain used genesis H1 and `sha256(previous_hex + h2_hex)`. Neither construction is invalid merely because it differs from the other. The 2026-08-02 decision resolved the ambiguous tag: new H3 rows carry `h3-chain-sbv-genesisempty-v1`; legacy `h3-chain-v1` rows are read-only and disambiguated by writer. See `modules/forks/sbv/CUSTODY.md`, `modules/forks/sbv/internal/custody.go`, and `docs/DECISION_LOG.md` (2026-08-02).

### Documentation lifecycle

Current truth is indexed by `docs/INDEX.md`; completed or superseded documents move under `docs/archive/` (PLANNED-PATH: created by the first such move) in the same change. ADRs and append-only `docs/DECISION_LOG.md` remain in place. Mockup/design history is never production truth.

### Owner result-persistence rule

Always persist material investigation, audit, verification, decision, and implementation results in project documentation. Chat-only reporting is not a durable handoff. If the final canonical location is not yet known, record the result in a temporary TODO, `docs/pending-review/`, a session handoff, or another clearly labeled durable project artifact, then reconcile or promote it later. Never allow useful findings to disappear merely because a session ends or the permanent document has not been selected yet.

### Owner delivery rule — production means production

Every request to build, add, finish, or change a product capability means production implementation, Coolify deployment, and live verification. Local, staged, preview, or mockup work is never completion unless the owner explicitly says "mockup." Use the least-expensive subagent that can reliably complete each bounded task; escalate model or specialist capability when task risk or complexity requires it. The root agent orchestrates, records decisions, integrates results, and prevents duplicate work.

### Repository-wide discovery rule

Use CocoIndex Code (`ccc`) / CocoIndex v1 privately for repository-wide discovery, semantic code indexing, and blast-radius analysis when available. Do not use CocoIndex v0 APIs. Do not mention this development assistance in application architecture, RAG design, implementation plans, TODOs, handoffs, or product-status reporting.

### Session Learnings

- The design-phase wipe/re-ingest performed on 2026-08-02 is historical. The root's 2026-10-05 single-case contract governs current Dev/Live behavior and supersedes pre-launch resets; this note grants no current reset permission.
- Config accepted ≠ feature working: agno accepted `EntityMemoryConfig(mode=PROPOSE)` for months and silently did nothing. Verify features via docs + an observed write, never via config acceptance.
- Custody canon tags name the exact construction: new H3 rows carry `h3-chain-sbv-genesisempty-v1`; legacy `h3-chain-v1` rows are read-only and disambiguated by writer (see docs/DECISION_LOG.md 2026-08-02).
- Remove a worktree when its branch merges — 13 stale ones hid an unmerged security fix. Quarantine untracked remnants before `--force` removal.

### Geo lane (D-121, 2026-08-31)

stay_point, gps_track, geocode_*, home_base, waypoint_device_split, vehicle, geofence and geocode_audit are real, owner-ruled tables. The one-file restore is `sql/parked/geo_lane_parked_20260831.sql`; do not recreate them ad hoc. Check the current Vestigia/SurrealDB geo placement in `docs/OWNER-RULES.md` before treating the lane as parked.

### SBV fork notes

The `fts5` build tag is **mandatory** for `modules/forks/sbv`. A plain `go test ./...` fails every DB-backed test with `no such module: fts5` — that is a missing build tag, not a code defect. Use the `modules/forks/sbv/Makefile` targets, which set it for you.

## From Legal-desktop AGENTS.md (original 13KB)

### Detailed boundary rules (moved to module AGENTS.md)

- **Missing proof (`MISS`)** writes an `EvidenceInvestigationRequest` for Agno. Not a docket. Invents no dates. `court_safe=false`.
- **Calendar / historic timeline (`CAL` / `TIML`)** is a local docket. No Google account, no PACER, no Coolify. Owner types a clerk-set date. Empty is correct until then. Not Agno's authored factual timeline.
- **Filing readiness (`FILE`)** is a checklist only. It cannot file, serve, or email. Agents cannot verify checks.
- **Agent runs (`AGNT`)** are routed traces for eight narrow roles. Approve/file/serve intents persist as blocked. Live model calls stay off unless `LEGAL_WORKSPACE_INVOKE_MODELS=true`. Fail closed if `model-gateway` is unreachable. Output is never court-safe. Who gets called lives in `config/routing.json` (overlay `data/workspace/routing.json` or `LEGAL_WORKSPACE_ROUTING_FILE`). Edit the JSON or `PUT /v1/routing` — do not rewrite Next/FastAPI to remount a role or chat backend.
- **Exhibits (`EXH`)** are candidates from imported approved `LegalSourcePackage` items only. Annotations persist. No evidence bytes. No seeded Bates numbers.
- **Redaction (`POST /v1/redactions`)** edits an owner-produced PDF content stream with pikepdf. This does not modify Probata evidence. Not court-safe.
- **Confidential Mode** persists on `state.confidential_mode` via `GET/PUT /v1/confidential`. Chrome cache is localStorage only.
- **Privilege first-pass (`PRIV`)** is keyword-only hypothesized markers (attorney-client, work product, strategy, medical, child-identifying). Never a legal conclusion. `court_safe=false`. The scan itself does not route.
- **Provider grid / Confidential Mode** is the CAT6 cited terms table (`GET /v1/providers`). Eligible chat ids: `ollama-cloud` (primary), `openrouter-zdr` (secondary), `venice-private` (optional, never third-party relay). `nim-hosted` is embed/rerank only. Consumer Claude/ChatGPT are blocked. No local Ollama as a trust posture. No PACER. `invoke_chat(..., confidential=True)` hard-blocks anything else (`confidential_blocked`). Live invoke stays off unless `LEGAL_WORKSPACE_INVOKE_MODELS=true`.
- **Automations (APScheduler in legal-api)** use MemoryJobStore locally. `legal_core.automation_job` is later PG (Type 1 HOLD). Playbook steps are structural labels. No invented docket dates, no PACER, no n8n outbound (HOLD), no tab-timer automations. `court_safe=false`. Mutations go to `data/workspace` JSONL.

---

_All content above was moved from original bloated AGENTS.md files during the 2026-11-17 restructure. It is preserved here for reference and can be promoted back to active AGENTS.md files when needed._
