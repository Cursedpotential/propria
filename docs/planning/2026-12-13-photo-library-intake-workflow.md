# Photo library, Intake and metadata reconciliation

Development and operator guide · December 13, 2026 · [TASK-25](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-25) · [PhotoPrism source review](../reviews/2026-12-13-photo-library-candidates.md)

[Use Workbench today](#1-how-to-use-workbench-today) · [System boundaries](#2-system-boundaries) · [Complete photo workflow](#3-complete-photo-workflow-once-integrated) · [Dependencies and code entry points](#4-developer-entry-points-and-dependencies) · [Build and verification order](#5-build-and-verify-in-order)

**Intake is the processing and reading layer you reach from a selected Package in Workbench.** Sources lets you find and open files. Container Studio establishes Package membership and placement. The Package's **Process** action starts the existing Intake workflow for supported sources and shows its progress. The proposed photo workflow uses that same path to produce source-linked metadata for a selected image and its sidecar.

PhotoPrism is the preferred library candidate. Its role in the proposal is to index readable image folders, find images and serve previews. Propria ties a result to an exact Drive occurrence and Package member, reconciles metadata, and gives the user a way to inspect or correct the result. The photo connection and sidecar reconciliation are still development work. PhotoPrism's October 29 release was reviewed in source. Live Drive indexing, PhotoPrism deployment and the integrated photo journey are unverified. [Storage direction](../planning/2026-12-11-primary-storage-cutover-plan.md) · [Intake contract](../../modules/Consignatio/Intake/docs/contracts/platform-interfaces.md) · [PhotoPrism release](https://github.com/photoprism/photoprism/releases/tag/261029-963b58c50)

## 1. How to use Workbench today

1. Open [private Workbench](https://workbench.tilapia-skilift.ts.net/workspace) and go to **Sources → Browse**. Choose the available Drive root and find the export folder. Select a file to open **Source preview**. Use **Open raw file** where the file reader offers it. Use the export's folder structure to locate the accompanying JSON or XMP. An accessible preview establishes that the current path can be read. A processing reference also needs the exact provider identity and version. The documented Drive browser proof used an SMS file. The later Workbench proof opened a ZIP and a member from Linode, with byte verification. [Drive browser receipt](../handoffs/HANDOFF-2026-12-11-drive-recovery.md) · [Workbench reader receipt](../receipts/2026-12-12-operational-storage-recovery.md#normal-workbench-source-access--verified)
2. If the export already has an adopted Package, select that Package from Sources/Cells and inspect its members. For a candidate, use **Candidate Packages** and **Review placement** as applicable to inspect the source selection and intended destination. Use the existing adoption/Apply workflow when the membership is correct and placement is intended. For an extracted Takeout, the detector's existing boundary is the product directory and its dependent files. For multipart archives, Studio groups the parts into the export's candidate container and retains each whole archive part as a Package. Opening an image for inspection does not require a new image-only Package. [Studio placement contract](../../modules/Consignatio/ContainerStudio/docs/contracts/adoption-and-placement.md) · [Takeout detector behavior](../../modules/Consignatio/ContainerStudio/src/propria_containerkit/providers/google_takeout/README.md)
3. Open the adopted Package in Workbench. In the selected Package's processing view, **Process** starts the registered package workflow where available. The progress panel reports each member's format, route, stage, result and available reader links. An existing run can be reopened through the workflow ID. A mounted file preview does not establish a usable processing pin. If placement or source identity is unresolved, inspect the Package receipt and source before starting a run. [Processing panel](../../modules/Probata/probata/modules/workbench/web/src/components/units/unit-process-progress.tsx) · [Start and status endpoints](../../modules/Consignatio/Intake/backend/src/casebible_index/investigation/package_process.py) · [Drive source pin requirement](../decisions/2026-12-11-google-drive-source-recovery.md)
4. For photos, you can use this route today to locate and inspect the source files and an existing Package. The **Process** button starts the general workflow. The specific image-plus-sidecar extraction and reconciliation in this guide still needs a registered photo route and a real readback. A catalogue thumbnail or a completed general run alone cannot show that Takeout metadata was read.

## 2. System boundaries

```mermaid
flowchart LR
    Drive["Drive: intact export, image and original sidecar"]
    Catalog["Holdings: discovery and provider identity"]
    Studio["Container Studio: adopted Package and receipt"]
    API["Platform API: authenticated Workbench operations"]
    UI["Workbench: Sources, Process and Review"]
    Intake["Intake and Go worker: selected-source processing"]
    Evidence["Source observations and reviewed metadata"]
    Products["Probata: source-linked context and work products"]
    PP["PhotoPrism: catalogue and previews, proposed"]
    SSD["Server storage: PhotoPrism database, cache and thumbnails"]
    Drive --> Catalog --> Studio
    UI <--> API
    API <--> Studio
    Studio --> Intake
    API <--> Intake
    Drive -->|"Exact image and companion versions"| Intake
    Intake --> Evidence --> Products
    API <--> Evidence
    Drive -.->|"Readable extracted folder, read-only"| PP
    PP <--> SSD
    API -.->|"Search and preview adapter, proposed"| PP
```

Solid lines show existing roles and the proposed metadata processing boundary based on current contracts. Dotted lines show the proposed PhotoPrism integration. The diagram describes ownership, so it does not assert every depicted transition is already wired for photos.

| Boundary | Owns | Hands off |
| --- | --- | --- |
| Google Drive and Holdings | Original bytes, provider file/revision identity, path and individual occurrence. | Exact source locators for discovery and reads. A path can aid discovery while identity survives a rename. |
| Container Studio | Candidate grouping, approved Package membership, placement and receipt. | Package, revision, member identities, original relative paths and companion relationships. |
| Intake and the existing worker | Version-pinned reads, extraction and reproducible normalization for the selected source. | Source observations, partial/failure outcomes, a proposed preferred value and a durable run reference. |
| Workbench and Propria review | Inspect original metadata, proposed values and reasons. Submit an attributable correction through the appropriate settled scope. | A reviewed revision and source links. The existing metadata correction model is a reuse candidate with matter/case scope requirements. |
| PhotoPrism | Catalogue discovery, albums, own metadata rendering and cached previews. | A photo/file identity plus documented root, filename and hash. Links into Propria require a verified source match. |
| Probata analysis | Use reviewed or explicitly provisional source-linked information in context and work products. | Keep a distinction between metadata that a file reports, a reconciled capture estimate and an analytical finding. |

The source and destination storage are governed by the current [storage and identity contract](../specifications/PRP-003_Data_Knowledge_and_Storage.md). Processing state and receipts follow the existing Go/Temporal and PostgreSQL workflow. Any later photo fields or projections use the owning contract and existing API. There is no proposed new source authority or extra application workflow. [Architecture](../specifications/PRP-002_System_Architecture.md) · [Analysis graph](../../modules/Probata/probata/docs/specifications/analysis-graph.md)

## 3. Complete photo workflow once integrated

```mermaid
sequenceDiagram
    actor User
    participant WB as Workbench and Platform API
    participant PP as PhotoPrism
    participant Studio as Package and source resolver
    participant Worker as Existing Intake worker
    participant Drive as Google Drive originals
    participant Review as Source metadata review
    User->>WB: Search photos or open an adopted export
    opt Search through PhotoPrism
        WB->>PP: Search catalogue and obtain preview
        PP-->>WB: File UID, relative path, hash and image metadata
    end
    WB->>Studio: Resolve result to a Package member and export occurrence
    Studio-->>WB: Exact image and companion identities, or an unresolved match
    alt A verified member pair is available
        User->>WB: Start existing Package processing
        WB->>Worker: Start or join the run by request key
        Worker->>Drive: Read pinned image and sidecar versions
        Drive-->>Worker: Original inputs and provider metadata
        Worker->>Review: Record observations and proposed values
        Review-->>WB: Return source links, status and reason
        User->>WB: Inspect a conflict or correct an interpretation
        WB->>Review: Save attributable revision if applicable
        User->>WB: Reopen original image and original sidecar
    else Match is missing or ambiguous
        WB-->>User: Show the missing source or competing matches
    end
```

**Pair before processing.** A sidecar belongs to an image occurrence within its own export. Use the existing Package/member identity with the original relative path and observed companion relationship. A content digest can confirm image bytes. The same digest can legitimately appear in several exports with different sidecars. Use the provider file ID and revision, Package revision and original member coordinates for the actual link. Preserve a missing or ambiguous association for inspection. A catalogue UID, filename or hash by itself cannot identify the matching sidecar across exports.

**Extract once per actual input and recipe.** Read embedded tags using the existing ExifTool reader where available, parse the matched JSON/XMP via the relevant reader, and collect provider and Package metadata in their native roles. Keep the source value, field name or JSON pointer, source reference and extractor version. Read a chosen archive member only through the authorized processing/read boundary with intact archive parts and appropriate coverage. PhotoPrism documents indexing extracted originals. A ZIP retained in Drive does not automatically become a browsable photo tree in PhotoPrism. The release lookup recognizes normal JSON names and needs a real-export check for supplemental filenames. If mapping or derived sidecar input is necessary, keep it traceable and separate from the original export. [Takeout contract](../../modules/Consignatio/ContainerStudio/src/propria_containerkit/providers/google_takeout/README.md) · [PhotoPrism Google Photos indexing](https://docs.photoprism.app/user-guide/use-cases/google/) · [Pinned sidecar implementation review](../reviews/2026-12-13-photo-library-candidates.md#photoprism-release-feasibility)

**Reconcile by field meaning.** Capture, upload, filesystem modification and export times describe different events. Compare capture candidates using their actual offset and precision. An unknown offset stays unknown. Store meaningful conflicting claims with their origins. Leave a field unknown or unresolved when the source cannot support one value. An invalid value can be excluded from the preferred result and retained in its source observation with a reason. A manual correction records who made it, what it supersedes and its basis. Field-specific precedence and the scope of automatic selection remain design decisions.

```mermaid
flowchart TD
    Raw["Read attributed source value"] --> Valid{"Valid for its recorded role?"}
    Valid -->|"Invalid"| Invalid["Keep raw value and give exclusion reason"]
    Valid -->|"Yes"| Role["Group by meaning and normalize precision or units"]
    Role --> Agree{"Evidence supports a preferred value?"}
    Agree -->|"Yes"| Preferred["Record preferred value, basis and source links"]
    Agree -->|"Unclear"| Unresolved["Retain alternatives and mark unresolved"]
    Preferred --> Read["Show original observations and current interpretation"]
    Unresolved --> Read
    Invalid --> Read
    Read -->|"Authorized correction"| Revision["Record a new attributable revision"]
```

| Example | What the result should preserve |
| --- | --- |
| Image EXIF reports `10:15` without an offset. Sidecar reports a UTC capture time. | Keep both values and precision. Compare only with a supported offset or record the unresolved relationship. |
| Sidecar creation time describes an upload two weeks later. | Present it as upload time. Leave capture unknown if no capture evidence exists. |
| EXIF and Takeout provide different plausible GPS coordinates. | Show each origin and any available scope, precision or documented correction. Use a preferred location only with a defensible basis. |
| Drive returns a restored file's modification time. | Keep it as a provider/filesystem observation for that occurrence. |
| Same image bytes appear in two exports with different sidecars. | Reuse a byte-derived thumbnail if appropriate. Preserve each export's source fields, links and approved interpretations. |
| A supplied sidecar is malformed or a value is outside the field's valid range. | Keep its exact source and record a parse or validation outcome. Continue supported reads and describe the result as partial. |

**Display and use.** Show the image preview, preferred value or unresolved state, and a link to both originals in the selected Package. Give the user access to the alternative values and their reasons. A PhotoPrism date filter initially follows PhotoPrism's indexed metadata. A Propria filter based on reconciled values needs a verified projection or other approved query path. Check those semantics before labelling the two filters equivalent. Use existing source attachments or source-linked work product controls as applicable after the link is verified.

## 4. Developer entry points and dependencies

| Resource | Existing implementation and requirement for this lane |
| --- | --- |
| Workbench and API | Source browsing and Package operations already have a UI. `UnitProcessProgress` mounts `PackageProcessPanel`. The mounted Platform entry point is `POST /api/intake/packages/{package_id}/process` with a `request_key`. `GET` on that path reads the latest run, and `GET .../process/{workflow_id}` reads the specific run. Status and run acceptance depend on a verified caller and supported Package. Connect photo results through this API and the existing UI patterns. [Monitor UI](../../modules/Probata/probata/modules/workbench/web/src/components/units/unit-process-progress.tsx) · [Process handler](../../modules/Consignatio/Intake/backend/src/casebible_index/investigation/package_process.py) · [Platform mount](../../modules/Probata/probata/server/intake/mount.py) |
| Drive access | Need authorized reads of the actual image and sidecar, with native file IDs and revisions, from the API/worker and access to the chosen mounted originals if testing PhotoPrism in place. Confirm the actual grant, scope, full reads and quota before running a collection scan. The December 11 handoff verified mounted browsing. The [storage decision](../decisions/2026-12-11-google-drive-source-recovery.md) records the gap between that and native processing. [Existing Drive adapter](../../modules/Consignatio/Intake/backend/src/casebible_index/gdrive_store.py) |
| Studio | Use the current Package manifest and placement verification. Honor whole multipart files and structural dependencies. Resolve the source occurrence independently of PhotoPrism's database. [Takeout grouping implementation](../../modules/Consignatio/ContainerStudio/src/propria_containerkit/takeout_sets.py) · [Package contract](../../modules/Consignatio/ContainerStudio/docs/contracts/adoption-and-placement.md) |
| Go, Temporal and PostgreSQL | Reuse the existing `PackageProcessWorkflow`, route/Activity registration, request-key replay and operational receipts. Pass exact refs through orchestration and read media with the approved source resolver inside the bounded Activity. Confirm the real worker queue, credentials, retry and receipt before declaring integration. [Intake processing contract](../../modules/Consignatio/Intake/docs/contracts/platform-interfaces.md#processing-and-data-contract) |
| Extraction | `image_facts.py` already parses embedded tags via ExifTool and takes caller-provided Takeout JSON. `original_time.py` preserves parsed time candidates but can choose upload time and uses a fixed conflict threshold. The legacy Go embedded reader inspected in source returns a durable empty result. Establish the owning production image worker call, then adapt proven readers and record exact image/sidecar refs. ExifTool and format support are prerequisites for those embedded reads. Tesseract and HEIF-to-JPEG decoding are optional for this metadata slice and can be checked separately where needed. [Image reader](../../modules/Consignatio/Intake/backend/src/casebible_index/image_facts.py) · [Time resolver](../../modules/Consignatio/Intake/backend/src/casebible_index/original_time.py) · [Go embedded reader](../../modules/Probata/probata/modules/engine/runtimeapi/source_observation_tools.go) |
| Review and analysis | `sourcemeta` already describes native observations, source member locators and append-only corrections with revisions. Its correction scope requires matter and court case. Verify applicability for the proposed photo paths before binding UI or persistence. Reuse existing Review/Context interaction patterns and the owning record contracts. [Metadata types](../../modules/Probata/probata/modules/engine/sourcemeta/types.go) · [Analysis work products](../../modules/Probata/probata/docs/contracts/intermediate-work-products.md) |
| PhotoPrism | Pin a reviewed release. Requires a readable photo tree, writable separate application storage, supported database and bounded disk/CPU for previews and optional background analysis. Official recommended app storage is local SSD and supported DB choices depend on the release. Confirm deployment funding/capacity and approved service boundary before provisioning. Use the documented REST contract. PhotoPrism's documented Go client is third-party. Keep catalog authentication and preview credentials server-side under the existing private access model. [Storage requirements](https://docs.photoprism.app/getting-started/advanced/docker-volumes/) · [Search](https://docs.photoprism.app/developer-guide/api/search/) · [Preview token behavior](https://docs.photoprism.app/developer-guide/api/thumbnails/) |

## 5. Build and verify in order

| Increment | Deliver and demonstrate |
| --- | --- |
| 1. Source baseline | Identify a real extracted Takeout image with a sidecar and an approved Package boundary. Record absolute provider identity privately, exact Package members, sidecar naming and original hashes. Reopen each source through the existing access path. If only a mounted preview works, resolve the native provider pin in the existing storage lane. |
| 2. PhotoPrism round trip | With the chosen release and authorized read-only folder, measure scan reads, worker memory/disk and derivative growth for the bounded sample. Find the real image by search, inspect API file UID/path/hash, open the preview, and compare claimed dates and location with the actual sidecar. Record unsupported sidecar naming and any embedded-over-sidecar precedence. |
| 3. Source binding and processing | Map search result to exactly one intended occurrence or surface the ambiguity. Open the original bytes using the pinned record. Resolve the companion version from the same export. Register the image extraction route in the existing workflow and make partial coverage and retries visible. Validate that repeated requests return a consistent result and do not duplicate output. |
| 4. Reconciliation and review | Carry typed observations and source links through the existing result and review contract. Verify preferred and unresolved cases on real source data. Review a material conflict and reopen both raw observations. Verify a correction revision can be read back where the existing scope permits it. |
| 5. Use and operations | Exercise Workbench search → preview → Package → process/review → reopen originals → source-linked work product. Add a later real export with overlapping files if available. Verify historical links, duplicate occurrences, refresh/rescan and recovery from an unavailable Drive input. Preserve existing Package behavior throughout. |

Use the existing VPS devbox and existing approved release infrastructure for build and real flow verification. No test-only stack is part of this guide. Keep private paths, media, hashes where appropriate and any screenshots in the existing private receipt location. Publish the scoped readback and clear status. A successful list query, generated thumbnail or complete worker run is one checkpoint. The acceptance condition is opening the exact image and sidecar from the selected Package and seeing a reconciled value or a clear unresolved state with its sources.

Guide verification on December 13: all relative file links resolved and all three Mermaid diagrams parsed and rendered in Chromium on the existing VPS devbox. Diagram verification covers the documentation. The live photo workflow still requires the checks above.

### Recovery and operating questions

- **Missing or renamed input.** Report unavailable or a stale provider revision. Retain existing source references. Re-resolve an authorized current occurrence before making a new processing attempt.
- **Provider quota or mount failure.** Bound work and retries, surface the provider error, and distinguish stale preview cache from a currently readable original. Confirm originals before any PhotoPrism cleanup that could remove catalogue entries because the mount is absent.
- **Refresh and storage.** Measure original-read traffic, cache, database, thumbnails and backup size separately. Back up non-reproducible catalogue edits and Propria review state according to their owning services. Establish the indexing cadence after observed refresh and quota behavior.
- **Scope and permissions.** A private photo catalogue and underlying Drive grant have separate access rules. Verify search, previews, and original reads for the same intended user and denied scopes before enabling access. Keep catalogue preview tokens out of reusable client links.
- **Remaining decisions.** Field-level precedence and automatic selection criteria, treatment of unsupported supplemental JSON names, whether reconciled values can be surfaced safely in PhotoPrism search, and the production runtime/storage budget. Keep these with the existing [Drive library](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-25), [provider access](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-24), [Studio](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-20) and [processor reconciliation](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-19) lanes.
