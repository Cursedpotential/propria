# Task register

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._ One row per phase. A state changes only with a receipt. "Built, not checked" is never written as done. The 2026-11-13/14 register is in Git history; its two still-open user issues are carried below.

| Phase | Task | State | Evidence |
|---|---|---|---|
| — | Re-evaluate and rebuild the plan (Matt 2026-11-15 13:56–14:46) | built, awaiting Matt's review | this folder; reviews A–G |
| B0 | Preflight baseline | done 2026-11-15 (`0b83849bb`); results in "B0 baseline" below. Container Studio's broken working tree (GOTCHAS A-11) and SDK pin failures (A-12) are open items | below |
| B1 | Live intake verification | done 2026-11-15 (`e45db2642`); residue in GAPS E16; catalog and store home is open question Q26 | `A2-intake-followup.md` |
| E1 | One engine workflow, with three pauses (runs next) | design doc `E1-ENGINE-DESIGN.md` awaiting Matt's sign-off; no engine code yet | owner 2026-11-15 15:40 "Yes, E1 first" |
| B2 | Vocabulary decision (owner gate) | waiting for Matt | `VOCABULARY.md` |
| B3 | Brain contract changes | not started | — |
| B4 | Package metadata and tri-temporal labels | not started | — |
| B5 | Per-file metadata review backend | not started | — |
| B6 | Model review: segmentation and chunking | not started | — |
| B7 | Episodes and chunks into Brain documents, with preview gate | not started | — |
| B8 | Model reviews: router, NER, extraction, episode pass | not started; existing Jev and decision-test receipts are inputs, not choices | `modules/Probata/probata/docs/receipts/jev-eval/` |
| B9 | Multipass extraction, held | not started | — |
| B10 | Midpoint review backend | not started | — |
| B11 | Work-product views on the Brain | not started | — |
| B12 | Analysis stage | not started; design first | — |
| B13 | Evidence promotion, one path | not started | — |
| F0–F4 | Workbench cards | not started | — |
| on main | Phone detector, Container Studio search, calls-XML route, DuckDB-ELT locator mode (`9962bf9e3`, `92302914d`, `2e926fab4`, `c5824c81d`, `9921c8b84`) | landed; deployment not verified | review G §E–F |
| carried | The sidebar Search entry is disabled while `/search` exists (old T10) | open | Matt's screenshot, 2026-11-14 |
| carried | The ~40-second load of the `chatgpt` container (old T11) | not reproduced; cause open | timings in `LIVE-READBACK-20261114.md` |

## B0 baseline (2026-11-15)

Run on the VPS devbox `devbox-pd3xc78ahqkfswq12bpfqgy1-20261112T152913` (host ovh-files 100.91.190.107), lane `/home/kasm-user/work/b0-baseline-20261115`, source = `git archive` of `modules/Probata/probata` at commit `f752c03f7` (no Probata changes in `53d97026c`). Failures are listed as found; nothing was fixed. Go 1.27.4, Node 22.23.5. _Byline: Claude Code · Sonnet 5.5 · 2026-11-15_

| Check | Result | First failure |
|---|---|---|
| engine `go build ./...` | pass | — |
| engine `go test ./...` | 2 packages FAIL, rest ok | `engine/postgres` `TestToolkitRecoveryMigrationContract`: `open ../../../../../Consignatio/casebible/catalog_reconcile/toolkit_recovery_catalog_20261004.sql: no such file` (a sibling module outside the copied subtree, so a copy artifact, not proven a repo defect); `engine/profferworker` `TestToolkitValidationDeploymentContract`: "platform worker supervisor no longer runs the Go worker and the Python worker" |
| sbv `go test -tags fts5 ./...` | pass | — |
| `uv sync --frozen --extra dev --inexact` | fail (exit 1) | `Unable to find lockfile at uv.lock` (no `uv.lock` is tracked in `modules/Probata/probata`) |
| `uv run pytest -q` as briefed | fail (exit 2) | `Failed to spawn: pytest` (dev extra not installed because the sync failed) |
| `uv run ruff check server tests` as briefed | fail (exit 2) | `Failed to spawn: ruff` |
| extra: `uv run --extra dev pytest -q --continue-on-collection-errors` | 2155 passed, 92 failed, 108 errors, 173 skipped | collection error `tests/release/test_cocoindex_completion.py`; failures include `test_public_surface.py::test_five_tools_discovery_read_and_explicit_write`, `test_release.py::test_embed_safe_defuses_every_data_uri_and_never_sends_blank` |
| extra: `uv run --extra dev ruff check server tests` | 21 errors | 10 E701, 8 E702, 3 E402 |
| Brain (`inite-brain`) `pnpm install --frozen-lockfile` | pass | — |
| Brain `pnpm test:unit` | 401 of 577 suites failed; 2093 tests passed, 11 failed | 390 or more suites: `Must use import to load ES Module` for `@nestjs/common@12.3.2` (jest wants Node 24.9+ for require(esm); devbox Node is 22.23.5). Real test failures (11): 0135_flexible_reconcile (2), alloy replica scrape, `docs/openapi.json` artifact match, hooks script executable, six industry-pack JSON artifact matches |
| Workbench web `npm ci --no-audit --no-fund` | pass | — |
| Workbench web `npm run build` | pass | chunk-size warning only |

Notes: the briefed Python commands cannot pass on current main (no lockfile), so the extra rows are the usable baseline. The Brain suite needs a Node version the devbox does not have; its 401-suite failure is an environment mismatch until Node 24.9+ is available there.

SurrealDB address drift: `forks/inite-brain/propria/RUNTIME.md` now says surreal-analysis, `ws://100.91.190.107:8479/rpc`, 4.0.1. The cutover receipt says 8471-8473 still answer on surreal-analysis, and the Brain's deployed env still points at 8473, so 8479 is the documented address, not a changed setting. Dated "verified on 3.3.4" statements in `docs/planning/unity-conversion-20261109/*` (e.g. BRAIN-DEEP-DIVE lines 74, 442, 488) were left as dated observations and need an owner call.
