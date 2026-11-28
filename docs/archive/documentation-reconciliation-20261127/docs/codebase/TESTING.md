# Testing Patterns

> _Byline: Claude Code · Sonnet 5.5 · 2026-10-30. Counts are tracked-file counts. No test, build or install was run for this document;
> nothing here claims a suite passes._

## 1) Test Stack and Commands

| Module | Framework | Evidence |
|---|---|---|
| Probata Python | pytest `>=8,<9`, pytest-cov `>=5,<8`; custom plugin `-p server.observability.pytest_reporter`; `addopts = "-m 'not integration'"` | `modules/Probata/probata/pyproject.toml` |
| Go engine | `go test` + testify v1.11.1 | `engine/go.mod` |
| Workbench API | pytest (`-o addopts=""` in CI) | `.github/workflows/probata-workbench.yml` |
| Workbench web | `node --test` smoke contracts, ESLint, Storybook build | `workbench/web/package.json` |
| Intake | pytest `>=8.4` + pytest-asyncio; vitest 4.1.11 for UI | `Intake/backend/pyproject.toml`, `Intake/package.json` |
| Advocatio | pytest `>=8,<9` + pytest-asyncio | `Legal-desktop/pyproject.toml` |
| FL-MCP | `node --test` sidecar tests + vitest ^5.0.0 | `modules/family-court/workbench/package.json` |
| tool-runner | Node/Python checks run by CI workflows | `.github/workflows/docstore-helper-checks.yml`, `domain-mcp-runner-checks.yml` |
| Vestigia | validation scripts, one test file | `vestigia/ops/validate*.py`, `ops/test_load_raw.py` |

```bash
cd modules/Probata/probata && uv run pytest -q
cd modules/Probata/probata && uv run pytest -m integration           # live services; opt-in
cd modules/Probata/probata/modules/engine && go test ./...
cd modules/Probata/probata/modules/workbench/api && python -m pytest -q -o addopts="" tests
cd modules/Probata/probata/modules/workbench/web && npm run smoke
cd modules/Consignatio/Intake && npm run backend:test && npm run test
cd modules/family-court/workbench && npm test
```

## 2) Test Layout

| Module | Placement | Count |
|---|---|---|
| Probata Python | `tests/` (`test_*.py`), `conftest.py`, `fixtures/` | 203 test files |
| Go engine | `_test.go` beside source | 411 files (non-vendor) |
| Workbench API | `modules/workbench/api/tests/` | 91 files |
| Workbench web | `web/smoke/*.test.mjs` | 75 files |
| Intake | `backend/tests/`; TS `src/**/*.test.tsx` | 48 py, 5 ts |
| Advocatio | `tests/test_*.py` | 52 files |
| FL-MCP | `sidecar/tests/*.test.mjs`, `src/**/*.test.tsx` | 14 files |

Probata `norecursedirs` skips `server/tools`, `server/vendored`, `modules/engine`, `modules/forks`, `modules/custom` (first-party tests only).

## 3) Test Scope Matrix

| Scope | Covered? | Typical target | Notes |
|---|---|---|---|
| Unit | yes | parsers, chunking, SQL text (`sqlparse`), auth, routers | majority of files |
| Integration | partial | live Postgres/Neo4j/R2, marked `integration` (6 files use the marker) | skipped by default; `ci_integration_gate.py` fails the job if all skip |
| E2E / browser | partial | 4 Workbench browser journeys skip without `SMOKE_BROWSER`; run on the ovh-files devbox, never CI | `probata-workbench.yml` comment |
| Contract | yes | `web/smoke/*contract*.test.mjs`, Go registry-name JSON (`profferworker/testdata/assembly_registry_names.json`) | |
| Live acceptance | separate gate | Coolify deploy + VPS headless check | `probata-workbench.yml` header |

## 4) Mocking and Isolation Strategy

- AS IS: fakes are common. Go: `httptest` in 83 engine test files and fake/stub types in about 100. Python: `monkeypatch`/`unittest.mock` in 97 of 203 Probata test files and 11 Advocatio files. Intake tests inject an engine or store (`chunker` engine objects in `test_conversation_pipeline.py`).
- Owner policy (global `~/.claude/AGENTS.md`, "Testing & Deployment Policy — LIVE ONLY") says no mocks or stubs standing in for a real dependency. Code contradicts it; see CONCERNS.md. `[ASK USER]` Is the live-only policy meant to govern the existing unit suites, or only new work?
- Isolation: `pytest.mark.integration` gates live tests; `local_samples` marker for owner-supplied corpora; FL-MCP sidecar tests use `CUSTODY_CASE_DB=mem://...` (in-memory SurrealDB URL).
- STUB markers: 2 in production code (`server/timeline/generation.py`: governed_source resolvers; candidate availability default), tracked by the live-only policy as needing an `URGENT-TODO.md` entry [TODO verify they are listed].

## 5) Coverage and Quality Signals

- Coverage tool: `pytest-cov` declared in Probata dev extra; no `.coveragerc`, `[tool.coverage]` or threshold found. Current coverage: [TODO] not run.
- Known gaps:
  - Vestigia has one test file for 121 tracked files.
  - Advocatio has no declared run command/CI job (no `.github` workflow covers `modules/Legal-desktop`).
  - Intake backend and FL-MCP have no root CI job; the root workflows cover only tool-runner, Workbench and the knowledge-reconciler routes.
  - The `go test ./...`, Probata `pytest`, `ruff`, `mypy` and naming-gate jobs exist only in `modules/Probata/probata/.github/workflows/validate.yml`; `probata-workbench.yml` states GitHub runs only root workflows since the 2026-09-26 import. So those checks are not run by GitHub.
  - That nested workflow pins `go-version: "1.25.7"` while `go.mod` says `go 1.26.6`.
- Flaky areas: [TODO] none recorded.

## 6) Evidence

- `modules/Probata/probata/pyproject.toml` (`[tool.pytest.ini_options]`), `modules/Probata/probata/.github/workflows/validate.yml`
- `.github/workflows/probata-workbench.yml`, `docstore-helper-checks.yml`, `domain-mcp-runner-checks.yml`, `knowledge-reconciler-checks.yml`
- `modules/Consignatio/Intake/backend/pyproject.toml`, `modules/Legal-desktop/pyproject.toml`, `modules/family-court/workbench/package.json`
- `git grep` counts for `httptest`, `monkeypatch|unittest.mock` (2026-10-30)
