# Scaffold integration map

All production-facing functions here are inert stubs. Copy/adapt individual pieces only during their named phase; do not install this kit as another runtime. The preview is the only implemented execution path, and it reads the checked-in synthetic example through the actual existing detector.

| Scaffold | Eventual integration destination | Phase |
|---|---|---|
| backend/preview_existing_detector.py | Development check only; keep in this kit | Scaffold verification |
| backend/src/propria_catalog_ingest/contracts.py | server/intake/catalog_ingest/contracts.py after contract reconciliation | B1-B3 |
| backend/src/propria_catalog_ingest/catalog.py | ContainerStudio/src/propria_containerkit/catalog_unity.py and bounded API reader selection | B1 |
| backend/src/propria_catalog_ingest/normalization.py | server/intake/catalog_ingest/normalization.py and publication.py | B2 |
| backend/src/propria_catalog_ingest/projection.py | server/intake/catalog_ingest/projection.py | B3 |
| backend/src/propria_catalog_ingest/placement.py | server/intake/catalog_ingest/placement_plan.py; existing engine/placement adapter | B4 |
| temporal/workflow.go | modules/Probata/probata/modules/engine/catalogingest/workflow.go | B2-B3 |
| frontend/contracts.ts | Existing Workbench src/lib/catalog-ingest-client.ts types | F0 |
| frontend/client.ts | Existing Workbench same-origin client implementation | F0-F1 |

Backend instructions and frontend instructions below are scoped only to this new scaffold. They do not replace or amend existing repository AGENTS.md files. Deployment compose files are deliberately absent: actual existing Coolify resource and worker composition must be verified in P0 rather than invented here.
