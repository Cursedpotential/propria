# Photo library candidates for Google Drive originals

Date: December 13, 2026, America/New_York. Session: Codex `01a1e504-2443-74e2-bf4c-3c57a81257b0`.

Status: preliminary documentation review. The owner identifies images as the largest expected storage category, requires Google Drive, and is considering a customizable photo-management application for storage, catalog, search and library. The owner completed the requirement: "and able to work with our app some how". Integration with Propria is required; a final product and runtime boundary remain unselected. No new architecture is approved and no runtime compatibility is claimed.

## Existing Propria context

The [primary storage plan](../planning/2026-12-11-primary-storage-cutover-plan.md) already assigns bulk originals to Drive and fast operational storage to Linode. The original approval in Engram `conv_7POX_j0YGopcjGMd3vBeZ` retains native provider IDs/revisions, exact source reads and a single application API. Stele TASK-25 owns library/migration work; this review does not create a competing task or disturb TASK-310's existing frontier. The [donor register](../DONORS.md) does not select any of the three candidates below. Its stale Brain entry must not override [DEAD-PIVOTED](../DEAD-PIVOTED.md).

## Candidate boundaries

| Candidate | Documented capability | Customization and adoption question |
| --- | --- | --- |
| Immich | External filesystem libraries, timeline/albums/maps, faces, contextual search, OCR and metadata filters. | Candidate for a largely complete photo application with API integration. Web frontend is SvelteKit; backend is TypeScript/NestJS; ML is a separate Python service. It is not a React component import. Custom CSS is documented, but that does not establish arbitrary workflow extensibility. |
| PhotoPrism | Indexes existing originals; separates originals from cache/database/sidecars; network folders are supported; documented REST API. | Candidate for a catalog/API integration. Go backend, Vue frontend; its substantial private Go packages are not external library imports. The Go client linked in its docs is third-party, not a core supported SDK; use the pinned server's actual API contract to assess compatibility. |
| Photoview | Filesystem-oriented albums, RAW/EXIF, faces, video and generated thumbnails. | Candidate for source adaptation because its API is Go and UI is React/TypeScript. Its current UI manifests include React18/Vite2/Apollo, while Propria uses React19/Vite8/TanStack. Shared languages alone do not prove compatibility or plug-in integration. |

Primary references: [Immich external libraries](https://docs.immich.app/features/libraries/), [search](https://docs.immich.app/features/searching/), [architecture](https://docs.immich.app/developer/architecture/), [custom CSS](https://docs.immich.app/administration/system-settings/); [PhotoPrism volumes](https://docs.photoprism.app/getting-started/advanced/docker-volumes/), [indexing originals](https://docs.photoprism.app/user-guide/library/originals/), [project structure](https://docs.photoprism.app/developer-guide/directories/), [API](https://docs.photoprism.app/developer-guide/api/), [Go client](https://docs.photoprism.app/developer-guide/api/clients/go/); [Photoview repository](https://github.com/photoview/photoview), [actual UI dependencies](https://github.com/photoview/photoview/blob/master/ui/package.json).

## Storage and identity questions that decide fit

The consulted documentation establishes filesystem originals/external libraries; it does not establish native Google Drive file-ID/revision integration. A Drive mount is a possible transport to evaluate, not proof of a complete integration. Photo indexing still has to read image bytes to extract metadata and build previews. The database, thumbnail store and read cache need measured capacity even when full originals stay on Drive. PhotoPrism recommends local SSD for its application storage folder. Immich documents periodic refresh for network libraries, where automatic file watching may not work.

The proposed evaluation boundary is: Drive retains full originals; the photo application provides its documented catalog/search/library functions and derived previews; Propria retains exact original identity and links to its own records. This is a proposal, not a new approved application boundary. The mapping between an app's asset ID and Drive's file/revision plus Propria occurrence identity remains to be demonstrated. An external filesystem path alone does not satisfy that mapping. Provider outages and renamed files must be included in real acceptance, because the catalog may interpret disappearance as deletion or a new asset.

Provisional shortlist: Immich for the most ready application functionality, PhotoPrism for catalog/API integration, Photoview for Go/React donor investigation. The now-clarified Propria integration requirement prioritizes the API route before a frontend port. Piwigo appeared in discovery but was not fully reviewed; forum experiments with Drive are not production compatibility evidence.

## Propria integration requirement — clarified

Proposed user journey: search images in Propria, see catalog results and previews, select a result for an existing Package or work product, and return to the exact Drive original. The photo engine would perform its own documented image/catalog tasks; Propria's existing API would expose the appropriate operations to its interface and agents. This is an integration proposal, not an approved new runtime or implemented workflow. A whole photo application behind its API preserves more existing functionality with less source maintenance than a frontend/framework port, but adds a runtime dependency to approve and operate.

Immich publishes an [official TypeScript SDK](https://github.com/immich-app/immich/tree/main/packages/sdk) and [OpenAPI description](https://github.com/immich-app/immich/blob/main/open-api/immich-openapi-specs.json). Its Svelte UI does not prevent a React application using its API. Propria's backend language need not match that SDK; any backend client must follow the pinned HTTP contract. An official SDK alone does not demonstrate native Drive identity or a working Propria adapter.

PhotoPrism exposes [photo/file search with UIDs and file hashes](https://docs.photoprism.app/developer-guide/api/search/) and a [thumbnail API](https://docs.photoprism.app/developer-guide/api/thumbnails/). Its [Go client page](https://docs.photoprism.app/developer-guide/api/clients/go/) explicitly identifies that client as third-party and requires version/auth verification. Search IDs and thumbnail hashes are application identities, not Drive file IDs or revision pins. Preview URLs have their own access-token semantics; their behavior must fit Propria's existing access model without exposing privileged catalog credentials.

Acceptance proposal: one representative existing image remains in Drive; a search initiated in Propria obtains the engine result and a usable preview; selecting it preserves the engine asset identity and exact original provider identity through the existing source contract; opening the original matches its bytes. Repeat after an engine rescan and a provider rename or unavailability event, preserving historical source links. Package links, metadata ownership and authentication must follow the current contracts rather than create a second analytical graph or a filename-based identity shortcut. These checks are proposed and have not run.

## Evidence and continuation

Documentation and public source metadata were reviewed only. No application was installed, no new service/worktree/database was created, and no source images were uploaded, reorganized or deleted. No candidate has passed a real Drive-to-library-to-Propria flow. CCC semantic search could not start because its existing safety-active record blocks automatic restart; bounded named-document reads were used instead, without changing that state.

Next: compare the relevant API/customization surface, native storage boundary, identity mapping and operational footprint against an exact release. The missing requirement is resolved. Any runtime acceptance belongs to the existing VPS and approved task sequence. Selection and integration depth remain an owner decision.
