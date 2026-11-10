# surreal-case: fct removed, test junk archived and dropped

> _Byline: Claude Code · Fable 5 · 2026-11-10. Every removal was approved by Matt in chat the same day ("Fct fucking period" 13:30; cleanup list 14:56; "go" 14:50 for the namespace drop). Every non-empty target was exported and checksum-verified in B2 before removal._

## fct, gone end to end (verified live)

| What | Action | Proof |
|---|---|---|
| `fct` root login | `REMOVE USER fct ON ROOT`; clean admin `propria_admin` (OWNER) defined | fct Basic auth answers 401; root users now `intake_root, matt, propria_admin, root` |
| `fct` namespace shell (44 tables, 15 rows of Proffer boot artifacts) | exported, then `REMOVE NAMESPACE fct` | `b2:salem-data/db_backups/surrealdb/fct-archive-20261109/fct-case-shell-20261110.surql` (17,836 bytes, listed back); `INFO FOR ROOT` has no fct |
| surreal-case Coolify bootstrap env (`SURREAL_USER`/`SURREAL_PASS`) | set to `propria_admin` + its password via script (values never printed); stale preview rows deleted | API readback: SURREAL_USER=propria_admin, password matches |
| Search path | `SEARCH_SURREAL_USER: propria_admin` in `deploy/exec.yaml`; redeployed | live route answers with vector hits as propria_admin |
| Proffer deploys | `ANALYSIS_SURREAL_NAMESPACE/DATABASE` → `propria`/`platform` in both yamls; engine `surrealsink` defaults → propria/platform; `validateAnalysisConfig` requires propria/platform | both containers swapped, healthy, env verified; fct not recreated |
| Proffer DB login | `analysis_projection` defined in `propria.platform` (EDITOR) | `/signin` 200 with the mounted credentials |

Admin password: ovh-files `/root/.secrets/surreal-case-propria-admin.pass` (0600) and ovh-app `/data/probata/secrets/search/surreal-case-pass` (mounted read-only into platform-api).

## Test junk, archived then dropped (Matt 14:56: court filing `documents` STAYS — real plugin)

Archive prefix: `b2:salem-data/cleanup-archive/surreal-case-20261110/`. Every upload byte-count-verified against the export.

| Target | Rows | Archive (bytes) |
|---|---|---|
| ns `chatrag_test` (donor test that wrongly made its own database) | 0 | 4,569 |
| ns `restore_drill_20260912` | 0 | 35,065 |
| ns `restore_drill_bridge_20260912` | 92 | 124,017 |
| ns `restore_drill_graph_20260912` | 76 | 113,454 |
| ns `restore_drill_ordered_20260912` | 79 | 114,329 |
| db `court_filing_system.verification_20261014` | 18 | 293,129 |
| db `court_filing_system.verification_20261014_v2` | 57 | 444,367 |
| 16 empty auto-created `main`/`geo` databases | 0 | — (nothing to export) |

The duplicate Vestigia geo tables inside `analysis.brain_tenant_propria` (80,296 rows per the 11-09 receipt) were already gone when checked today; the whole tenant database was archived anyway (`analysis--brain_tenant_propria-full-pre-geo-removal.surql`, 191,433 bytes) and nothing was removed from it.

Namespaces after: `analysis, consignatio, container_studio, court_filing_system, intake, main, probata, probata_memory, propria`.

## Still open (named, not silent)

- `consignatio.intake` (53 tables, 779,075 rows, old graph/timeline projection; nothing running reads it) — Matt has not ruled; untouched.
- Dead platform-api env `SURREALDB_URL` → ovh-data (offline 81+ days, ns `agno`) — in `deploy/exec.yaml`; untouched.
- `surreal-ziqumo…` container (in-memory, unauthenticated, persists nothing) — untouched; removing it is a Coolify service delete.
- `/data/probata/secrets/surreal-case/{user,password}` on ovh-files are empty directories since Oct 4 (Coolify missing-file bind) — the worker's case sink has never been configured; Proffer refactor work.
- Worker graph lanes still skip: `ANALYSIS_GRAPH_ROOT` (and the approved-graph flag) are unset on the worker; separate from the identity fix.
