# Holdings shared production body pilot

- **DEAD** — SuperIndex remains retired.
- **PIVOTED** — Shared Holdings search uses the existing DuckLake catalog and active Tantivy generation. Filestash also has its own bounded native SQLite coverage.
- **RULINGS** — Lane A owns shared production extraction and projection under reopened TASK-66. The TASK-69 coordinator controls the existing shared writer slot and runtime release. The first run uses only the three already registered owner-scoped current provider observations.
- **UNCOMMITTED** — The run used the existing deployed binaries and current catalog. The exact-version reader byte hash matched canonical `ca97a507f5b3273cb2d2cac5e5a91cb1c6b9c7cd`. This handoff is the only file added for the run.
- **BLOCKED ON OWNER** — No owner input was required for the pilot. A managed ELT restart window is with the TASK-69 coordinator. Fresh process readback has passed.

## Live VPS receipt

The read-only extraction run `task66-shared-extract-20261129T063507454460Z-2059` opened exactly one verified production version per root on `ovh-files`. A second read confirmed all three provider versions were current. Every full byte count and SHA-256 matched the catalog's independent provider receipt. Production text was decoded strictly as UTF-8 and projected with whole-file byte coordinates.

In the coordinator-confirmed exclusive writer slot, `task66-shared-extract-20261129T063857475121Z-2458` invoked the existing `HoldingsCatalog.project_batch` once as the managed ELT user. It wrote three body projections. Replaying the exact batch wrote zero. The existing DuckLake reader remained read-only, and snapshot 5 stayed unchanged. The writer slot was released.

| Root | Discovered | Selected | Eligible | Extracted | Projected | Replayed provider bytes | Failures, stale, or unsupported |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `salem-data` | 1 | 1 | 1 | 1 | 1 | 2,823 | 0 |
| `salemnet` | 1 | 1 | 1 | 1 | 1 | 293 | 0 |
| `salemnma` | 1 | 1 | 1 | 1 | 1 | 19,335 | 0 |

The named Workbench backend and owner gateway each returned one exact body-only hit per tested root. Each hit resolved to its pinned provider-native ID and version. The fixture search omitted the record and its exact metadata lookup returned HTTP 404. An ungranted Workbench caller returned 403 and anonymous owner-gateway search returned 401.

An independent census retained all 1,009 catalog and index identities with zero stale joins. Body documents increased from two to five. The two fixture bodies were retained. A fresh process reopened the persisted index and repeated all three current-source, body-only, identity and denial checks in run `task66-shared-extract-20261129T063935589711Z-2682`. Both runs observed generation `39f79196d9a59ff0a54f30b5a58e12af71917aef6aad12fe1d134bece0543bb0`.

## Resume

Repeat the redacted readback after the next coordinated managed ELT restart. Reuse the measured native direct-folder inventory for a small follow-on batch after obtaining provider-authoritative current IDs and versions, then use the same shared writer after coordinating its slot. Full recursive provider coverage and provider-wide body extraction are open. [TASK-66](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-66) · [TASK-69](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-69)
