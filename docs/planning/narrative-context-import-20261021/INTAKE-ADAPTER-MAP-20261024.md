# Intake selected-object to Go context adapter map

Byline: Codex, 24 October 2026. Requested by the existing Workbench integration/release parent. Scope: bounded read-only current-source and deployment mapping. Base main: `57965da2b`. No product code, catalog schema, data, processing or lifecycle changed. **NAR-06, NAR-07 and A04 remain open until a typed adapter is deployed and exercised. Sources paste/upload alone does not fulfill Intake selection.**

## Identity boundaries

| Identity | Existing source | Meaning / limit |
|---|---|---|
| `catalog://<source>/<scope>/<recorded path>` | Native Intake Rust catalog and Xplorer selection | Recorded occurrence and current overlay-aware address; not a provider version. |
| Mounted `/srv/openlist/b2/salem-data/<key>` | Native Intake engine configuration | Access path to a B2 object; not an immutable version pin or portable processing reference. |
| `(provider, bucket, key)` / `vault_key` | Intake current catalog feed and occurrence mappings | Exact object address. The inspected current feed does not expose provider `object_version_id`. |
| Intake `document_id`, `version_id`, graph IDs and chunk IDs | Indexer, Parquet and graph adapters | Derived index identities. Never substitute these for B2 `provider_version_id`. |
| Workbench `root_id` plus browser-relative `key` and `source_ref` | Configured source roots and object browser | Allowlisted object selection. Root prefix must be stripped once, not duplicated. |
| B2 `provider_version_id` | Existing Workbench source-version HEAD | Immutable provider version used by the Go context route. Keep separate from Intake/PG IDs. |
| Registered context `source_version_ref` | Go source registration Activity | Platform source identity returned after registration; not an old artifact UUID by analogy. |

For the live Workbench `b2-vault` root, `root_ref` is `b2://salem-data/consignatio/casevault/` and the request key is relative to that prefix. `b2-salem-data` is also configured, rooted at `b2://salem-data/`; use its correct relative key for allowed objects outside the Case Vault prefix. The configured object-store mapping points B2 to `/run/secrets/casebible-b2.json`. No credentials belong in the renderer.

## Native Intake selection and privileged resolver

Paths below are under `modules/Consignatio/Intake/xplorer-copilot-buildkit/xplorer-copilot/`.

- `apps/client/src/components/panels/chat-context-helpers.ts:40-76`: `SelectionEntry` / `XplorerState` and `buildSelectionManifest` preserve name/path/is_dir/size and metadata-known state. They contain no native provider version. The helper intentionally does not stat or open selected files.
- `apps/intake-engine/src/http.rs:44-47`: hosted engine exposes `/healthz`, `/api/asset`, event SSE and `POST /api/{command}`. This is the existing privileged command boundary.
- `apps/intake-engine/src/catalog.rs:58-84`: `CatalogEntry` and `FileRow` contain path/size and the internal current vault key, not B2 version ID. `file_rows:396` reads the existing catalog metadata.
- `catalog.rs:596-613`: `Catalog::resolve_file` applies current catalog overlays and returns `(mount_path, current_vault_key)` without opening source bytes. This is the closest existing seam for a metadata-only catalog selection resolver. Reuse its overlay resolution rather than reconstructing a B2 key from a display path.
- `catalog.rs:616+`: `lookup_b2_path` returns recorded provenance/occurrences from the snapshot and overlays. It still does not establish immutable provider version identity.
- `apps/intake-engine/src/routing.rs:300-329`: `real_path` / `file_metadata` resolve catalog selections and expose `resolved_path`; metadata extraction may inspect actual files. Do not turn file/media inspection into a prerequisite for context submission. A resolver for processing needs only authorized coordinates and provider metadata.
- `apps/client/src/components/panels/ReviewDockPanel.tsx:189` calls `lookupPath(file.path)`; `apps/client/src/lib/intake-backend.ts:115-116` sends it to `/filesystem/lookup?path=...` as an absolute path. This is not a typed object/version resolver.

## Existing corpus lookup does not resolve B2 versions

Paths below are under `modules/Consignatio/Intake/backend/src/casebible_index/`.

- `sql/catalog_source_current.sql:10-23` / `catalog_source.py:29-39,68-95`: query and `CatalogObject` expose object key/size/hash plus provider/bucket/provenance fields, without a typed native provider version. The underlying `modules/Consignatio/casebible/tools/superindex_source_current_20261003.sql:23-37` also omits it.
- `vault_source.py:93-104`, `indexer.py:145-160` and `parquet_store.py:29-39,80-90`: content/index/configuration determine logical Intake identities. They are not B2 version IDs.
- `api.py:132-140` -> `search.py:313-378`: `/filesystem/lookup` resolves the supplied path with `Path.resolve()` and requires containment under `settings.source_dir` before joining the active Parquet snapshot. A B2 URI/key or virtual catalog path is not a local source path. This is the confirmed NAR-07 seam; do not manufacture a local path prefix to get past it.
- `search.py:183-222`: lookup columns omit provider/bucket/native version. `/filesystem/search` and `/chunks/search` return useful indexed locators but do not supply the native provider version either. `/filesystem/graph/resolve` accepts an Intake index/graph version, not a B2 version pin.

## Workbench already supplies the reusable bridge

Paths below are under `modules/Probata/probata/modules/workbench/`.

1. **Pre-ingest discovery:** `api/app/runtime/intake_discovery.py:21,59-66,111+` offers same-origin catalog/tree/search endpoints. `api/app/repo/intake_discovery.py:16,84-112` queries the existing September catalog projection and intentionally sets `source_ref=None`. `catalog_by_vault_key:197+` supplies recorded provenance, not a provider version. The content-search adapter in `api/app/service/intake_discovery.py` also preserves `source_ref=None`. Do not silently reinterpret those entries as verified source refs.
2. **Configured object selection:** `api/app/types/source_roots.py:28-53` and `api/app/repo/object_store_client.py:80-100` define named roots and validate relative keys. The browser obtains source refs from `SourceRoot.source_ref`, not arbitrary endpoints/buckets supplied by the UI.
3. **Exact provider pin:** `api/app/runtime/source_inspection.py:44-56` exposes existing `POST /api/proffer/source-version`. `SourceInspectionRequest` in `api/app/types/source_inspection.py:22-29` includes `root_id`, relative `key`, exact `source_ref`, expected length and optional ETag/provider version. `service/source_inspection.py:120-161` validates the root/ref relation, HEADs the selected version when supplied, checks listing metadata and returns `source_ref`, native `provider_version_id`, size and ETag. No source-body hash/read is required. `web/src/lib/api-client.ts:900` is `getProfferSourceVersion`.
4. **Typed document submission:** `api/app/runtime/context_sources.py:91+` defines `DocumentContextSource`; the existing actor-bound `POST /api/context/sources` relays to Go. It supports narrative/document/AI-derived-document and plain text/Markdown. Optional checksum/historical-lineage forwarding currently needs the U04 contract correction already reported to the parent.
5. **Go orchestration:** `modules/engine/runtimeapi/context_source_api.go:51,57-77,116-177` accepts `POST /reference-import/context/sources`, binds actor/idempotency, and forwards source/provider version/type/attribution to `proffer.WorkflowInput`. `modules/engine/temporal/context_starter.go` starts/status-queries the existing Temporal workflow. `proffer/context_first.go:311+` selects the document branch; `proffer/context_document.go` schedules the atomic stages. These engine paths are relative to `modules/Probata/probata/`.
6. **Current UI dispatch gap:** `web/src/components/sources/sources-screen.tsx:517-560` uses the native context/version helper for SMS, then sends other selected documents to the legacy `startProffer` fallback. `startAIContextSource` is separate at 665+. Thus generic document selection is not connected merely because the typed document BFF exists. U04 owns this consumer delta; do not change unrelated reader/search controllers.

## Smallest compatible delta to assign

The parent should assign the following across existing U04/U09 and the actual Intake owner. No new writer or route name is selected by this report.

1. Add an explicit metadata-only selected-object descriptor at the existing privileged Intake boundary. Resolve catalog overlays or validate the configured B2 mount/root to obtain exact provider/bucket/key. Keep occurrence identity and any Intake index version as separate fields. A moved/deleted/unresolved occurrence returns an explicit per-item result.
2. Resolve/pin the actual B2 version through the existing allowlisted Workbench source-version HEAD seam, or its shared server-side helper. Persist that native pin in the clicked selection before dispatch. A fresh HEAD can establish the current object version without a global catalog-schema migration. If the action promises an older indexed occurrence/version, it must resolve that historical provider version or report it unavailable; never substitute latest silently.
3. Add the selected document `Import as context` consumer using the same actor-bound document BFF/Go workflow as paste/upload. Pass type/format/attribution, stable operation identity and verified native version. Never pass an Intake logical `version_id` as provider version or an artifact UUID as a historical context source version. Keep optional checksum absent unless actually supplied; no original/hash/date gate.
4. Bind returned workflow/source-version to status, full-document reopen and exact search-source return. Preserve failed attempt IDs and allow the separately implemented resume operation to use the original generation. A cross-app open link that requires an untracked second hidden step does not satisfy the one-action A04 journey.
5. Verify typed catalog and mounted-B2 selection; exact historical version; same object changed/deleted after selection; unknown/missing version; unauthorized/out-of-root key; local-like traversal; Unicode paths; repeat click; and unrelated indexed sentinel. No filtered shared corpus replacement or normalization/evidence route is needed.

If the owner later needs immutable provider pins preserved throughout all index snapshots, extend the current catalog view and typed object fields under the catalog owner's contract. That broader change is distinct from reusing the existing metadata HEAD to close the selected-object submission adapter.

## Current runtime and ownership evidence

- Live `intake-engine` Coolify app `dbae59tufgs5zqvb7ym9fozk`, ovh-files, configured branch main/base `/modules/Consignatio/Intake/xplorer-copilot-buildkit/xplorer-copilot`, compose `/docker-compose.intake-engine.yaml`. Configured commit reports `HEAD`; that label alone is not an exact deployed revision. Observed container image tag is `...:957d2efd74a4406e132a2ea0b849f44f8abf0aa5`; no new deployment was performed.
- Tracked engine compose binds `/srv/openlist`, state and credential directory; `INTAKE_B2_ROOT=/srv/openlist/b2/salem-data`, port 8790. Source inspection of this recipe is not a fresh authenticated user-journey proof.
- Live Workbench runtime independently reports roots `b2-vault` and `b2-salem-data`, configured B2 credential path and `PROFFER_STARTER_URL=http://100.91.190.107:8091`. It still runs old commit `7eb2981...`, so reviewed source features and actual route availability must be checked at release.
- Parent `01a13a49-2627-7e40-809e-7d71d43177b6` is sole integration/release writer. U01 owns resume/Go contracts; U04 typed Sources/BFF/reader; U09 Python document resolver/stages and source-return/search. The register keeps U02 queued. Native Intake selection/resolver ownership must be explicitly assigned by the parent; this read-only map does not claim a reserved writer.
- Current-worker read-only S3 HEAD checks returned 200 with matching size/native versions for all seven private selected objects. No body, schema or data mutation, workflow or model call occurred. Private receipt paths are in the casework coordination checkpoint; no case payload is copied here.

Delivery is this bounded map and the private read-only receipts. NAR-06/NAR-07/A04 stay open until deployed typed selection, Go workflow, body/search readback and authenticated VPS browser journey pass.
