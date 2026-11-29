# Holdings shared production body pilot

- **DEAD** — SuperIndex remains retired.
- **PIVOTED** — Shared Holdings search uses the existing DuckLake catalog and active Tantivy generation. Filestash also has its own bounded native SQLite coverage.
- **RULINGS** — Lane A owns shared production extraction and projection under reopened TASK-66. The TASK-69 coordinator controls the existing shared writer slot and runtime release. The first run uses only the three already registered owner-scoped current provider observations.
- **UNCOMMITTED** — The run used the existing deployed binaries and current catalog. The exact-version reader byte hash matched canonical `ca97a507f5b3273cb2d2cac5e5a91cb1c6b9c7cd`. This handoff is the only file added for the run.
- **BLOCKED ON OWNER** — No owner input remains for the two bounded batches. Broader recursive inventory and extraction are separate work.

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

## Managed restart and next batch

The managed ELT restarted at `2026-11-29T06:54:41.533013231Z`. In VPS run `task66-restart-exact-20261129T065636835874Z-396`, all three original files reappeared in body-only searches on the same generation. Workbench opened each exact version from the hit and matched its full provider SHA-256. Each fixture read returned 404, each ungranted search and read returned 403, and each anonymous search and read returned 401. This verification used the running HTTP catalog and provider broker.

The next three measured candidates revalidated after the first restart in run `task66-batch2-sealed-20261129T065456401407Z-206`. The 312-byte `salem-data`, 3,790-byte `salemnet`, and 3,048-byte `salemnma` files were current, matched their full provider SHA-256, and were absent from the live catalog. Root-only normalized writer evidence is retained as run `task66-batch2-sealed-20261129T065729467637Z-465`.

TASK-69 ran the existing dedicated devbox writer in `task69-batch2-register-20261129T070958843794Z`. One transaction appended precisely three observations. Snapshot advanced from 5 to 6, all 1,009 prior rows matched at decoded field level, and exact replay matched three and inserted zero. The final catalog has 1,012 observations.

Lane A used current owner-scoped metadata from the running HTTP handler, re-read the exact provider versions, and invoked the existing shared Tantivy `project_batch` under the exclusive writer slot. Run `task66-next-body-publish-20261129T071031523093Z-775` wrote three bodies. Replay wrote zero. The prior index identities and body hashes were unchanged, with total index documents increasing from 1,009 to 1,012 and body documents from five to eight. Pre-restart body-only search, exact byte reads, and denial checks passed for each root. Lane A released the writer slot.

TASK-69 restarted the managed ELT once through Coolify job `gl5tt8pxke4qcko70w8o5sze`. The serving container started at `2026-11-29T07:13:39.788000673Z` and returned HTTP 200 health. Run `task66-restart-exact-20261129T071437166511Z-425` verified each new body-only owner search hit through the running gateway and Workbench backend, then used the Workbench hit's exact reference to open the full pinned version.

| Root | New body-only hit | Full bytes and SHA-256 | Fixture exact read | Ungranted search and read | Anonymous search and read |
| --- | ---: | --- | ---: | ---: | ---: |
| `salem-data` | 1 | 312 bytes, matched | 404 | 403 | 401 |
| `salemnet` | 1 | 3,790 bytes, matched | 404 | 403 | 401 |
| `salemnma` | 1 | 3,048 bytes, matched | 404 | 403 | 401 |

Independent post-restart Tantivy inspection found 1,012 documents, 1,012 distinct exact identities, and eight stored bodies. Search and direct index readback observed the same persisted generation `61dcb32b700590fc9318e3bc5ad97934026b6e9b6624685fff84f70187811d97`. The next-file-per-root acceptance passed. Full recursive provider coverage and provider-wide body extraction remain open. [TASK-66](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-66) · [TASK-69](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-69)
