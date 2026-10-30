# Coding Conventions

> _Byline: Claude Code · Sonnet 5.5 · 2026-10-30. Observed from tracked source and tool configs; sample sizes noted.
> No linter or formatter was run._

## 1) Naming Rules

| Item | Rule | Example | Evidence |
|---|---|---|---|
| Python files, functions | `snake_case` | `shared_placement.py`, `shared_placement_request` | `Intake/backend/src/casebible_index/shared_placement.py` |
| Python tests | `test_<topic>.py` | `test_context_store.py` | `Intake/backend/tests/`, `Legal-desktop/tests/` |
| Go files | `snake_case.go`, tests `_test.go` | `approved_graph_query_api.go` | `engine/runtimeapi/` |
| Go identifiers | Exported `PascalCase`, unexported `camelCase` | `NewRouter`, `tailnetServiceAuth` | `engine/runtimeapi/router.go`, `internal_service_auth.go` |
| TypeScript files | kebab-case | `sources-screen.tsx`, `workflow-links.ts` | `workbench/web/src/` |
| TS path alias | `@/*` -> `./src/*` | | `workbench/web/tsconfig.json` |
| Env vars | `UPPER_SNAKE`, product-prefixed (`INTAKE_*`, `LEGAL_*`, `TRACEIQ_*`, `PROFFER_*`) | `INTAKE_WEAVIATE_URL` | the `.env.example` files |
| SQL / dated artifacts | `<name>_<yyyymmdd>.sql`; schema source is `schema_snapshot_20260907.sql` | | `Probata/probata/sql/bootstrap/` |
| Product names | Retired names are gated (`Proffer` not UIW; `Vestigia` not TraceIQ Rebuild; `Advocatio` for `Legal-Workspace`) | | `Probata/probata/scripts/check_naming.py`, `vestigia/AGENTS.md` |

Naming gate canon is `modules/Probata/probata/docs/NAMING.md` (D-137..D-142).
[TODO] Whether the naming gate still runs anywhere: it lives in the nested `validate.yml`, which GitHub does not execute (TESTING.md).

## 2) Formatting and Linting

- Python formatter/linter: **ruff 0.15.17**, line length 120 (Probata `pyproject.toml`), 100 (Advocatio, Intake; Intake selects `E,F,I,UP,B,SIM`). Types: **mypy 2.1.0** (Probata dev extra). Probata excludes `docs`, `server/vendored`, `modules/engine`, `modules/forks`, `modules/custom` from ruff.
- Go: `.editorconfig` mandates tabs for `*.go`; `go vet ./...` in nested CI. No `golangci` config for first-party code (only vendored packages carry one). `gofmt` enforcement: [TODO] not found in a gate.
- TypeScript: ESLint ^9 flat config + `typescript-eslint` recommended + react-hooks; rules include `eqeqeq: always`, `no-console` (warn/error allowed), `prefer-const`, `no-var`. `tsconfig` `"strict": true` (Workbench).
- Repo-wide: `.editorconfig` in Probata (UTF-8, LF, final newline, 4-space Python, 2-space YAML/JSON). Prettier/Biome: none found for first-party code (only the `timesketch` fork has `.prettierrc`).
- Run: `uv run ruff check --config pyproject.toml server tests`; `npm run lint` (Workbench, FL-MCP). Commands per STACK.md.

## 3) Import and Module Conventions

- Python: `from __future__ import annotations` at top; stdlib, third party, then local; relative imports inside packages (`from .context.api import router`), absolute `server.*` in Probata (`from server.context_chunks.config import ...`).
- TypeScript: alias `@/` for `src/`; Workbench exports stay in feature folders; Storybook stories alongside components.
- Go: module `github.com/Cursedpotential/probata/engine`; `vendor/` committed; cross-package import by package path only. `replace github.com/lowcarbdev/sbv => ../forks/sbv`.
- Lazy-import rule for optional heavy Python libs (comment block in `probata/pyproject.toml`: imports inside functions so the tool registry does not crash).

## 4) Error and Logging Conventions

| Layer | Strategy | Evidence |
|---|---|---|
| Go | Return `error`; prefixed lowercase messages with `%w` wrapping (`"immutable acquisition resolver: resolve source-object root: %w"`); HTTP handlers return generic text, not internals | `runtimeapi/acquisition_resolver.go`, `internal_service_auth.go` |
| Python HTTP | `HTTPException` with fail-closed 4xx/5xx and non-leaking messages (`503 ... unavailable`) | `shared_placement.py`, `context/api.py` |
| Logging | Go `log/slog` (17 files); Python stdlib `logging.getLogger` (17 server files); no structlog | `git grep` counts, 2026-10-30 |
| Redaction | Secrets read from mounted token files, validated by regex/size, never returned to clients | `shared_placement.py::_service_headers` |

Owner rule: fail closed; uncertainty is recorded as metadata, not a hidden default (root `AGENTS.md`).

## 5) Testing Conventions

- Location: Python tests in each module's `tests/`; Go `_test.go` beside source (411 files in `engine`); Workbench smoke contracts `web/smoke/*.test.mjs` (75). Details in TESTING.md.
- Mocking: heavy use of fakes despite the live-only policy (see TESTING.md and CONCERNS.md).
- Coverage expectation: [TODO] none configured.

## 6) Documentation and Governance Conventions (observable, owner-stated in `AGENTS.md`)

- Every tool, Activity, workflow, route and MCP tool carries a docstring: first line one sentence, then "Inputs / Outputs / Effects / Choose when" (root `AGENTS.md`, owner 2026-10-02). Observed in sampled Go and Python files; compliance across the repo: [TODO] not measured.
- Files carry a byline `tool/platform · model · date` (seen in headers of `go`, `py`, `yaml`, `sql`).
- Git: stage explicit paths only; one Git root; worktrees under `_worktrees/` (root `AGENTS.md`).
- `[ASK USER]` Is the docstring rule meant to be enforced by a gate? No checker was found.

## 7) Evidence

- `modules/Probata/probata/pyproject.toml`, `.editorconfig`, `scripts/check_naming.py`
- `modules/Probata/probata/modules/workbench/web/eslint.config.mjs`, `tsconfig.json`
- `modules/Probata/probata/modules/engine/runtimeapi/router.go`, `acquisition_resolver.go`, `internal_service_auth.go`
- `modules/Consignatio/Intake/backend/pyproject.toml`, `src/casebible_index/shared_placement.py`, `context/api.py`
- `AGENTS.md` (root documentation and governance rules)
