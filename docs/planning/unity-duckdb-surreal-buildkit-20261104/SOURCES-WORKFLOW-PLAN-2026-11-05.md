# Sources workflow: browse, assemble, work, then place

Byline: Codex orchestration, 2026-11-05. Current status: the owner approved the completed [Workspace Design System](../../design/workspace-system/README.md) with "Begin" at 14:26 EST; [APPROVAL.md](../../design/workspace-system/APPROVAL.md) supersedes its retained pending-approval wording. Scoped implementation resumes against that baseline. The design-system chat owns shell/overview; Sources owns its expanded workflow, with reader/backend owners retaining their boundaries. The earlier rejected prototype and retired visual system remain rejected. A production rollout still requires the reviewed combined revision and live checks. Membership and placement repairs are committed; live integration is pending. No particular original container/revision has been selected for a move.

## Current design authority

The authoritative kit is `docs/design/workspace-system`, version `1.0.0-rc.1`, reviewed digest `c4fdec8d40f9ae5ce528da0752b0ce94f4a551ddafdde7847eea51b35c19609f`. Its current card composition, domain split and donor/interaction rules override older exact-nine-card language in the historical notes below. Sources and Knowledge Processing are approved names; Knowledge Processing keeps Proposed/Completed views. Messages, Context, Geo Data and Audio & Video have distinct roles; Photos is deferred. First-class Search covers authorized content, SuperIndex, catalog, bucket discovery and SurrealFS derived works, excluding Docstore/development indexes.

The existing live interface, the old graphite/indigo or warm-paper design contract, the old General/Advanced mockups, and the rejected reader prototype are historical material, not specifications for the rebuilt UI. The reader owner reports the prototype moved to `E:/AI_Workspace/2026-11-05/con/to_be_deleted/rejected-propria-workspace-preview.html` and repository guidance corrected in `a137c737e`; keep historical artifacts without reusing their design by default. The owner's actual supplied dashboard image and applicable donor code/functionality must be reconciled component by component before any further production UI implementation. An invented approximation, a nine-card count or a passing browser/build check does not satisfy that requirement. The workflow rules below remain requirements; their references to existing panes/cards describe capabilities to preserve, not approval to preserve the rejected frontend architecture.

## Controlling requirements

The owner explicitly requires a plan before further viewer coding. This plan incorporates the whole correction sequence, not just the latest filter change:

1. See the actual files, folders and archives together; independently toggle each type with checkboxes in any combination.
2. Preview source files before discovery, container creation, acceptance, movement or sealing.
3. Scan displayed authorized roots successfully and show actual discovered containers/packages and gaps.
4. A directory can be a container containing several packages and loose supporting or unrelated items. Select the packages together, and exclude individual items that do not belong.
5. A directory can instead be only a source location. Select packages/items there and add them to an existing container or create a new container.
6. Container membership can span directories. Co-location alone does not establish membership, account identity, or package boundaries.
7. Assemble and work on a container incrementally. Processing does not wait for movement, sealing or completion.
8. Placement is a later, explicit operation. Excluded items may remain at their original paths while included members are placed elsewhere. No preliminary cleanup/move of leftovers is required.
9. Keep originals, exact source occurrences/versions, useful detectors/templates, the existing three-pane Sources module and nine-card workspace.
10. Report navigation, discovery, membership, processing and placement as distinct observed states. No move is currently selected or scheduled.

This is a task-specific implementation contract, not a new global agent rule. It supersedes the coupled assemble/Accept/move assumptions for this workflow. The newer Unity build-kit decision also places relocation after identification/grouping; older documents that require moving before ingestion do not govern this new flow.

Latest owner wording, independently read in the infrastructure chat: **Discover -> Create container -> Accept packages -> Seal -> Move**, with the container workable throughout. Accept packages means accepting explicit package membership into the working container. Seal records a stable revision; Move changes physical placement later. This is the intended organizational sequence, not a gate on processing or review. The owner also wants the accepted structure and exact catalog references to generate a reviewable complete placement script in one run. The selected scope is accepted members of selected containers; no particular container/destination has been selected for execution here.

## Thinking mode and constraint

Applied the installed `think:thinking-model-router` and its integrated `workflows/plan` combination. In Think 2.0.3 the router owns selection, combination and depth; a separate public combination skill is not needed. Focused first-principles reasoning establishes source location versus membership; focused constraint analysis identifies the missing editable membership contract; micro effort/buffer estimates size the work; focused pre-mortem checks exclusions, stale versions and accidental moves. Reflex keeps evidence, scope and verification connected. One integrated plan is the output.

The binding constraint is an explicit, editable membership revision that both the UI and execution workflows honor. Fixing the tree alone cannot solve accidental inclusion if Scan, Process or Accept still reconstructs membership from a folder. The viewer repair is the first stage, but the membership contract controls subsequent stages.

Stop condition for planning: both entry paths, selection semantics, independent lifecycle states, exact execution boundary and live acceptance cases are specified. Unknown implementation details must be resolved against existing code without inventing a new service or data authority.

## Three-pane interaction

**Owner-supplied visual reference:** `F:/Users/matts/Downloads/Propria Intelligence Workspace Dashboard.png`, attached to the coordination chat on 2026-11-05. The owner explicitly requires every UI-changing chat to inspect the actual image before any UI changes. A forwarded description alone is insufficient. The previously supplied prompt-engineering document is reference material, not replacement project instructions.

At desktop width retain the reference's compact selected-source overview and card order:

| Row | Left | Center | Right |
|---|---|---|---|
| 1 | Source Package | Metadata | Provenance |
| 2 | Conversation / Viewer | RAGFlow Chunks | Timeline |
| 3 | Claims & Knowledge | Graph Relationships | Activity / Workflow |

Use the reference's dark palette, blue accents, persistent left navigation and selected-source breadcrumb/header. Use responsive wrapping at narrower widths while preserving hierarchy. The pictured names, counts and records are sample data, not values to hardcode. The Sources organizing panes belong inside their expanded Sources view; they do not replace the nine-card home. Prefer retaining the selected source's meaningful previews and summaries in the home cards to oversized empty panels.

The nine-card workspace remains the recognizable home. The owner reported that expanded views lack an obvious way back and that the UI has drifted from that home. Preserve a clearly labeled **Back to all cards** control and a stable home destination throughout Sources and expanded card routes. Breadcrumbs distinguish the home, selected source/container and current card. Returning home preserves the selected source, working container, saved membership and useful browser state. At narrower widths cards may wrap, but do not make an expanded module appear to replace the whole home.

Keep each card's responsibility clear: **Activity / Workflow** starts processing and shows progress/receipts; **Conversation / Viewer** is the reading destination. The bounded first native export currently renders its conversation reader inside the Workflow panel. That proves a processing/read seam but is an outstanding UI integration gap, not acceptance of the final nine-card experience.

The original-file view identifies the actual original filename, format, exact version and archive member when applicable. A normalized record is an ingested product and must be labeled separately. Offer **Original file**, **Ingested view** and **Side by side** where supported. XML message backups use the existing SBV Previewer to read messages; transcripts show readable text; PDFs show the document. Raw XML/JSON and download remain additional inspection actions. A message-to-original link highlights the exact source message only when the stored locator supports it; a file-only locator must say that the exact message location is unavailable. Native JSON exports preserve conversation branches and internal pointers while providing a readable conversation view. A synthetic TXT demonstration does not prove real XML preview.

Returning to the overview must preserve the selected source and completed generation. Processing receipts pin the generation used by the reader; a later membership edit must not make an already completed generation disappear. Reconcile the shared Conversation / Viewer mount between the native-export and existing Context/SBV reader owners before either edits the shared shell. Inspect the actual supplied image before UI changes and record that inspection in the coordination ledger; a copied description is not sufficient.

| Area | Behavior |
|---|---|
| Left: location browser | Browse authorized vault locations and archives; retain breadcrumbs, expansion and the current folder. Navigation does not add members or select a move. Include loose files at the configured vault root, not only subfolders. |
| Center: contents and preview | Show the current directory's files, folders, archives and detected package groups. Include name, type, size, source path and membership/detection state. Independent Folders / Archives / Files checkboxes start enabled; hidden entries are a separate checkbox. Clicking a row opens its preview/details. A distinct checkbox selects it. |
| Right: working container | Choose an existing draft/container or create one. Show selected packages, their members, loose supporting members and unresolved items. Accept selected packages into its membership, add supporting items, remove from this draft, leave at source, inspect preview, and show selection counts. The current source directory can also be used as a starting point for a new container. |

The preview uses existing handlers for text/structured data, images, HTML, documents, PDF, audio/video and supported archive contents. Large files use bounded/range/streamed reads and honest truncation/page controls. A 1.78 GB SMS XML must not be fetched whole just to preview it. Unsupported or unavailable content shows a specific reason and the source/open option; it does not silently disappear.

The Sources audit reports that the current vault preview identifies a mounted root and relative path without a B2 version/ETag. That is a browsing locator, not an exact-version source receipt. Resolve an authorized object occurrence and provider pins before exact-original inspection or a reproducible processing run; retain provisional browsing identity honestly while assembling a draft. A mounted current file must not silently substitute for the version named by a completed generation.

Coordinator source inspection confirms two different limits: Container Studio `preview.py` caps generic raw preview at 512 MiB, while the existing Go `sourcepreview` provider performs conditional, version-aware range reads with a 1 MiB scan window and bounded message pages. The real SMS XML is 1,775,320,597 bytes. Plan its human-readable message view through the SBV Previewer and this bounded Go path, resolving the required ETag/version first. Do not route the entire XML through generic raw preview or raise that global limit as the solution. Verify pagination/resume, message identity and original-to-ingested matching on the actual pinned XML through the live workspace; existing source capability is not a claim that this wiring already works.

Filters affect visibility only. They neither change membership nor clear selected items. Show counts of selected items hidden by filters. Navigation ancestors remain available so hiding folder rows cannot strand the user. All eight combinations of the three entry-type checkboxes must behave predictably, including an explicit empty-view state when all are off.

## Two supported assembly paths

### A. Use this directory as the basis of a container

1. Browse and preview the directory's contents.
2. Discover package candidates using existing detectors; display all recognized packages, loose files, supporting files and unresolved items.
3. Choose **Use directory as container**. This opens an editable draft based on a concrete enumeration, not a permanent recursive wildcard.
4. Use **Select all detected packages**, package-level checkboxes, and individual member checkboxes. A parent becomes partially checked when children differ.
5. Leave unrelated loose items unchecked. They remain visible as outside the draft and remain physically where they are.
6. Save/work on the draft now; continue assembling or processing selected packages without first moving or sealing it.

Known-pattern detector suggestions may arrive preselected as a clearly labeled proposal, honoring the existing auto-recognition requirement. They must not silently commit membership or include unnamed siblings. The owner can adopt the proposal in one operation rather than reviewing every message.

### B. Add selected packages/items to a chosen container

1. Browse any authorized directory; no container is inferred from its path.
2. Choose an existing target container in the right pane, or **New container**.
3. Select one or more detected packages and/or individual supporting items. Add those exact selections to the target.
4. Browse another directory and add more. The target and draft selections persist across navigation, filters and refresh.
5. Show both each member's original location and its role in the target container. No physical move occurs during Add.

A package is a logical processing unit, not necessarily a directory. One JSON export may produce many conversation packages; each package still points to its exact original file and internal locator. Loose files can be attached as container support without being mislabeled as a package. A file that needs its own package can use an explicit create-package operation with a type/handler or unresolved status.

## Selection and membership rules

- Row focus/preview, checkbox selection, saved membership and placement intent are different states with different UI controls.
- A folder-level selection enumerates a declared scope: direct contents or include subfolders. Show the scope and count before adding it. Do not silently select unseen/unloaded pages or future files.
- Selecting a package includes its declared members. Shared physical members are counted once for copying while package associations remain intact.
- Excluding a loose unrelated file is ordinary draft editing. Excluding a parser-required member displays the affected package as incomplete with a concrete dependency warning. Do not report it as a complete original export, silently put the item back, or prevent unrelated available packages from being worked on.
- Preserve special logical-export constraints such as Takeout part/account/gap review. Unrelated siblings can be excluded; splitting a required export set must be explicit and visibly incomplete.
- **Remove from draft / Leave here** removes only the association or pending selection. It does not delete, quarantine or move source bytes.
- A directory can contribute to several containers. A package has one container owner under the existing contract; reassignment is an explicit revisioned operation, not a duplicate hidden copy. Shared source occurrences can remain referenced with their exact lineage.
- Detector results are proposals with their basis and confidence. Manual exclusions and saved membership must survive rescans. New findings are presented as a change to review, not an overwrite.

## Independent lifecycle states

| Dimension | Meaning |
|---|---|
| Assembly | Draft membership can be edited and saved; a complete/ready indication describes the current revision. |
| Processing | Not started, running, partial, complete or failed for specified package and membership revisions. It is available while the container is still being assembled. |
| Sealing | Optional later snapshot of a specific manifest/revision. It does not become a prerequisite for preview, parsing, search or analysis. Further edits create a new revision without rewriting the sealed snapshot. |
| Placement | Original locations, a proposed placement plan, execution, verified placement or failure. It is independent of processing and sealing. |

There is no forced chain of `assemble -> move -> seal -> process`. A valid journey is `create draft -> add packages -> process available packages -> add/exclude more members -> continue work -> optionally seal a revision and/or plan placement later`.

Workflows receive frozen references to the selected membership/package revision and exact source versions. Editing the draft does not mutate an already-running job's inputs. Results remain attached to the revision they processed; only affected selections need a new generation. Do not impose a whole-container readiness gate on an available package.

## Later placement

The owner approved deploying the shared-parent Containers volume arrangement: one catalogued home volume with one directory per logical container, managed by the existing placement workflow. The implementation uses the existing B2 home registered as an external Unity volume. Feasibility, native Unity managed-volume semantics and the workflow are recorded in [PLACEMENT-VOLUME-PROPOSAL-2026-11-05.md](PLACEMENT-VOLUME-PROPOSAL-2026-11-05.md). This authorizes implementation/deployment of that arrangement, but no particular original container/revision/destination has yet been selected for transfer. Placement chat `01a1ac7b-58de-75c1-8df4-f2698e3d36ac` owns the new backend scope; existing UI owners retain their files.

Placement starts only from a separately selected, concrete plan for a chosen membership revision. It lists included source objects, destination paths, sizes/versions, conflicts, missing dependencies and what will remain at the source.

The owner requests a separate Placement sub-card/window: list logical containers, select several, choose a common destination parent or per-container overrides in the same batch, and preview the complete plan and conflicts. Organizing remains catalog-based before movement; later placement applies a selected revision without freezing the logical model.

Generate the complete placement script from the reviewed member manifest, exact catalog versions and intended structure. The script can execute the chosen scope in one resumable run, with destination verification and recorded locators for each included object. Do not imply an atomic all-or-nothing operation across B2 objects. If a source folder contains selected packages A and B plus an excluded note, placement moves/copies only the included members; the note stays at the original path. Preserve relative paths needed by each package and retain old and new locators. The container remains workable throughout execution.

Under the new parent home, the container-level directory is the top of the placed subtree. Do not reproduce old source ancestors above that root. Members collected from multiple source locations receive explicit container-relative destination paths, with collisions resolved before execution. Structure can gain layers, clarifications and revised mappings as discovery progresses; these are versioned changes, not hardcoded assumptions about the source directory. Logical container identity persists when its placement changes.

The owner explicitly permits removing only verified-empty source directories after placement. Recheck emptiness immediately, operate non-recursively, and retain any directory with excluded, hidden, sidecar or other contents. Never remove contents to make a directory empty. B2 virtual prefixes are not physical directories to delete. This later empty-directory cleanup does not authorize deleting source files or executing a move now.

Stale source versions, stale membership and destination collisions require a revised plan rather than silent overwrite. Existing retry/receipt/verify mechanics should be reused. The requested product flow is **Copy -> Validate -> Show results -> Owner clicks Remove verified source copies**. Keep both copies for inspection until that final human action. Show per-member completeness, exact pinned-version byte verification, conflicts and failures; changed or unverified sources remain intact. The owner explicitly requested no quarantine stage for this product flow. This specification is not authorization for the agent to remove originals or move a particular source today. Empty-folder cleanup follows the final owner-triggered removal and the constraints above.

The current backend **Accept** operation combines movement and publication. It cannot be wired unchanged to the newly required **Accept packages** action: that action saves membership without moving source bytes. Adapt/split the old operation only after tracing its existing manifest and receipt behavior; keep later Seal and Move actions explicit and labeled by their actual effects. Processing stays available throughout.

## Existing stack and implementation boundary

Use the existing React/TypeScript/Vite Workbench, Python/FastAPI Platform/Container Studio routes, and Go/Temporal workflows with the existing Python Activity worker. No .NET/C#/ASP.NET application layer is proposed. PowerShell is only local Windows tooling.

Use Unity source IDs/versions through the reconciled adapter, existing Container Studio working state for drafts/proposals, durable normalized Delta generations and Surreal readback. Do not introduce another source catalog. PostgreSQL full-text/pgvector retrieval remains a separate existing role.

Before implementing membership, inspect existing container/package/member, selection, outbox and placement contracts. The required behavior is a revisioned server-owned membership manifest with explicit included/excluded references and package associations, idempotent edits and revision-conflict responses. The implementation may extend existing records/routes; these are not instructions to create a second model merely because a new name is convenient.

## Ordered work and ownership

| Stage | Work | Exit and owner |
|---|---|---|
| 1 | Establish this workflow contract; preserve current repairs | Coordinator presents integrated plan covering all owner complaints before further viewer coding |
| 2 | Finish browser foundation: all entry types, checkboxes, direct previews, fixed scan-root mapping | Sources chat; independently verify the owner's actual folders live |
| 3 | Implement explicit target-container and package/member selection with persisted revisions | Sources chat plus a separately assigned backend scope; both assembly paths and leave-here readback pass |
| 4 | Connect process/read operations to exact draft revision, independent of Accept/move/seal | Native implementation and Temporal infrastructure chats; first selected native export completes live |
| 5 | Add later placement preview/execution from that manifest, preserving excluded items | Separate concrete placement scope; owner selects actual target/revision and destination before execution |

Existing owner requests authorize the viewer repair, bounded native export, and infrastructure work on existing services. They do not select a particular physical move. Parent coordinates deployment of the existing Platform API; preserve the intentional Go workflow/Python Activity queue split. Apply a change only when concrete tests and deployment target are known; completion is independently verified on the live app.

Effort estimate is in reviewable work blocks, not a promised deadline: browser/preview/root repairs 2-3 blocks; membership UI/API/revision integration 3-4; process-from-draft integration 1-2; live and failure verification 2-3. Base 8-12 blocks. Reserve 50% additional effort (4-6 blocks) for existing Accept coupling, source-version/replay behavior and large-file edge cases. Later placement is separately sized after manifest integration; it is not a prerequisite for the first usable export.

## Pre-mortem and live acceptance

| Failure or previous complaint | Required proof |
|---|---|
| Folder appears empty while files exist | Owner's `Evidence/Call data/SMS Backup & Restore Data` lists its eight current API entries with all filters enabled; file names/sizes match readback |
| A better viewer removes useful views | Existing container/package/archive handlers remain accessible; direct vault preview adds access before discovery |
| Filters force exclusive modes | Exercise all eight checkbox combinations; selected membership does not change |
| File click does nothing | Preview XML/text and a representative image/PDF/archive entry through actual UI; unsupported types show explicit fallback |
| Normalized JSON or a small synthetic file is mistaken for original-file proof | Identify and open the real version-pinned SMS XML in SBV before processing, read bounded message pages, then match an ingested message back by its stored locator |
| Scan fails on displayed roots | `vault-v1/Evidence` and bounded `vault-v1/transcript/mattsalem85` resolve configured parent prefixes; scan returns real visible result or an honest data finding |
| Highlighted folder is called a selected package/move | UI and receipt separately show current location, discovered proposals, selected members and placement plan; no automatic move flag |
| Entire directory is assumed to be one container | Exercise both directory-as-container and adding selected packages to an existing/new target |
| Unrelated loose file is forced into a package/container | Leave it unchecked, save/reload draft, verify it is absent from membership and still readable at original source |
| Parent selection hides individual exceptions | Select all packages, exclude one unrelated item, observe partial state and exact final count |
| Work requires moving or sealing first | Process a selected package in an unsealed/unmoved draft and read it in the Workbench; original source remains intact |
| Rescan or filter changes saved intent | Add new discovery and change filters; explicit exclusions and membership revision survive |
| Stale/partial writes produce wrong output | Reject stale revision, resume interrupted generation/projection, and read exactly the committed manifest generation |
| Later placement takes excluded siblings | Inspect manifest and preview of a mixed directory; a future authorized execution proves excluded objects remain at original versions |
| Healthy endpoints are called end-to-end success | Browse/find -> select target/members -> process draft -> open conversation/branch/message -> exact original, with deployed revision and workflow/batch/source receipts |

Independent coordinator baseline: the owner's SMS folder API returned eight files, including `sms-20250218025955.xml` at 1,775,320,597 bytes and supporting HTML/XSL/CSS/JS. The current live UI hides files by default and ignores file clicks. Scan failure was independently reproduced for `vault-v1/transcript`; owner reported `vault-v1/Evidence`. Existing repair edits passed author checks but remain uncommitted and undeployed at the planning stop. These are observations, not acceptance of the repair.
