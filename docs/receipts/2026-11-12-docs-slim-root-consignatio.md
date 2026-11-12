# Docs slimming: root `docs/` and `modules/Consignatio/docs/` (2026-11-12)

_Byline: Claude Code · Sonnet · 2026-11-12_

Scope: root `docs/**/*.md` except `docs/decisions/` and `docs/agents/`; `modules/Consignatio/docs/**/*.md` except `LOG.md`, `URGENT-TODO.md`, `COMPLETED-TODO.md`. Probata docs were handled by another agent.

## Counts (tracked `.md` files in scope)

| | Before | After |
|---|---|---|
| Root docs | 623 files, 5,322,080 bytes | 392 files, 4,166,604 bytes |
| Consignatio docs | 115 files, 2,963,790 bytes | 112 files, 2,954,505 bytes |
| Total | 738 files, 8,285,870 bytes | 504 files, 7,121,109 bytes |

Plus six untracked, gitignored `docs/COMPACT-SUMMARY-*.md` hook dumps moved with plain `mv` (18 files before, 12 after).

Moved files sit under `to_be_deleted/docs-slim-20261112/docs/<path>` (root) and `modules/Consignatio/to_be_deleted/docs-slim-20261112/<path>` (Consignatio). Only Matt deletes from there. Docstore keys are in `docs/receipts/2026-11-12-docstore-retract-list.txt` (240 lines from this pass).

## What moved and why

| Files | Reason | Superseding doc |
|---|---|---|
| 163 | `docs/planning/custody-analysis-20261007/sections/**/*.md`: exact byte-range splits of the two source documents. Recombining the sections in `byte_start` order reproduced both SHA-256 values. | `docs/planning/custody-analysis-20261007/sources/decision-register.md` and `sources/system-design.md`; the kept `sections/manifest.json` locates every section by line and byte range. `INDEX.md` gets a note about the moved sections. |
| 64 | `docs/planning/workbench-rebuild-20261018/revisions/**`: earlier snapshots of documents kept in their current form (HANDOFF-CURRENT, REBUILD-PLAN, README, AI-EXPORT-CONSOLIDATION, dispatch briefs, two AGENTS.md copies). Every line mentioning the owner or Matt was compared with the kept docs; the unmatched lines were earlier wording of statements the kept docs carry (for example the 2026-10-18 17:25 EDT AI-export clarification, the 2026-10-20 authorization in COMMON-BRIEF). | The current versions in `docs/planning/workbench-rebuild-20261018/`; Git history keeps the old text. |
| 3 | `docs/planning/workbench-rebuild-20261018/references/{chart-visualization-libraries-2026-09-14,maybe-useful-apps-2026-09-22,shadcn-block-libraries-2026-09-14}.md`: byte-identical duplicates. | `docs/reference/` copies of the same names. |
| 1 | `.../dispatch/DOCSTORE-CROSS-FORMAT-BODY-20261021.md`: byte-identical duplicate. | `.../dispatch/SUPERVISION-CHECKPOINT-20261021-0843.md` |
| 3 | `modules/Consignatio/docs/receipts/wiki-publication-20261006/bundle-initial/INDEX.md`, `bundle-initial-v2/INDEX.md`, `bundle-initial-v2/plugin-inventory.md`: byte-identical duplicates. | `modules/Consignatio/docs/wiki/INDEX.md`, `wiki/plugin-inventory.md` |
| 6 | `docs/COMPACT-SUMMARY-{2026-09-12,10-03,10-04,10-05,10-06,10-07}.md`: hook dumps holding only the raw PostCompact JSON payload (no summary text). | none, no content |

Links from kept docs: a search for the moved paths found them only in dated records (reconciliation, handoff, receipt and planning files), which stay as written. The custody-analysis packets link into the moved `sections/`; the `INDEX.md` note explains how to find a section without them.

## Facts folded in

None. Every moved file was a duplicate, a mechanical split, an earlier version of a kept doc, or empty hook output, so there was nothing unique to fold.

## Kept on purpose (not moved)

- 12 `docs/COMPACT-SUMMARY-*.md` files with real session summaries: they quote Matt in many places (for example 2026-10-01 07:05 and 07:37, 2026-11-10 02:38) and 90 percent or more of those quotes appear nowhere else in the docs. The PostCompact hook keeps writing them into `docs/` (gitignored); ask Matt before moving or turning the hook off.
- `docs/planning/superindex-rebuild-20261101.md` and `si-reconciliation-20261102.md` (Superindex retired, but they hold dated owner rulings: thinning rules, pass order, naming, "Matt deletes").
- `docs/planning/portkey-cloud-migration-20261026.md`, `2026-11-09-mcp-one-url-authentik-only.md`, `HANDOFF-2026-10-15-gateway-auth-authentik.md` and the Consignatio Authentik receipts: retired topics, but they carry owner quotes ("Once they're in the system, they can access whatever they need", the 2026-11-09 08:46 to 08:51 statements) and the Keycloak plan only supersedes part of them.
- `docs/handoffs/to_be_deleted/TODO-propria-5c.md`, `modules/Consignatio/docs/receipts/wiki-index-before-20261006.md`, `.../bundle-initial/plugin-inventory.md`: not byte-identical to anything kept.
- `modules/Consignatio/docs/wiki/plugins/` (30 generated plugin references, 593 KB): possibly stale, no newer replacement found.
- `docs/planning/unity-duckdb-surreal-buildkit-20261104/` (48 docs), `workbench-rebuild-20261018/dispatch/SUPERVISION-CHECKPOINT-*`, and the dated root receipts and handoffs: records of what happened, kept under rule 5.
