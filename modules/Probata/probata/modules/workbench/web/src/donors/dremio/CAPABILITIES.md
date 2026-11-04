# Dremio selection donor: capability checklist

Donor: `dremio/dremio-oss` @ `799ccbda47e6f2e1bfacf1ccbded174e00d4150a` (release 26.0.5, Apache-2.0). Mode: **PART** (docs/DONORS.md). The Dremio engine, REST server, SQL, jobs and reflections are not run and not shipped. Pin, file hashes and per-file adaptation notes: `UPSTREAM.json`. Every upstream file the ports derive from is stored byte-identical under `upstream/` (suffix `.txt`, never compiled) so a reviewer can diff each port against the real thing. All source paths below are relative to `dac/ui/src/` unless they start with `ui-common/` or `ui-lib/`.

This list was built from Dremio's own source (the Home page, Resource tree, Explore-page Wiki and Catalog details panel), not from memory of how Dremio looks. Anti-knockoff rule: a row is "done" only when the port keeps the upstream behavior named in the row; rows that are out of scope say why.

## 1. Compatibility with the Workbench web, and how it is bridged

| Concern | `dac/ui` | Workbench web | Bridge (behavior is not reduced) |
|---|---|---|---|
| React | 18.3.1 | 19.2.3 | Ports are function components with hooks. React 19 removed legacy context (`contextTypes`: 58 files in `dac/ui`), string refs and `findDOMNode` (3 files); the ports use none of them. |
| State | redux 4, react-redux 8 (180 files), redux-saga, redux-form 5, `Immutable` 3 (500 files) | TanStack Query, plain objects | Each `connect(mapState)` container becomes props supplied by the adapter and TanStack Query hooks; `Immutable.Map/List` becomes plain objects and arrays. The logic that read them (`node.get("type")`, `fullPath.size`, `resources`) is kept one-for-one. |
| Routing | react-router 3.2.6 (`Link`, `browserHistory`, `withRouter`) | TanStack Router | Links become buttons that set selection state; the selected path lives in the workspace URL (`prefix`, `unit`) through `router-compat`. |
| UI kit | `@mui/material` 5.9 (Menu), `@mantine` 5 (`useClickOutside`), `dremio-ui-lib` / `@dremio/design-system` (`IconButton`, `Popover`, `Tooltip`, `<dremio-icon>` web component) | Tailwind 4, Radix, shadcn | Small local equivalents in `dremio-ui.tsx`. The icons are the real `ui-lib/icons/dremio-dark/*.svg` files, copied verbatim into `icons/` and inlined (`currentColor` icons) or used as images (coloured entity icons). |
| Styles | 309 `.less` files with `:global` selectors and `~#oss/` imports | plain CSS | `dremio.css` carries the same class names (`.treeNode`, `.resourceTreeNodeWrap`, `.finder-nav`, `.Breadcrumbs`, ...) so the ported rules read like their `.less` source. |
| Theme | `_semanticTokens.scss` token names (`--fill--primary--hover`, `--icon--primary`, `--text--primary`, ...) | charcoal + blue/slate tokens in `workspace.css` `.pw-shell` | Dremio's token **names** are kept; their dark values are mapped onto the workspace palette inside `.dremio-ui`. No Dremio brand teal/purple, no yellow, no light panels. |
| i18n | `react-intl` + `locales/en.json` (1299 ids) | none | `messages.ts` exports only the ids the ports use; values are copied verbatim from `en.json` (stored as `upstream/dac/ui/src/locales/en.json.txt`). |
| Build | webpack + `#oss/`, `@inject/`, `dyn-load/` path aliases, pnpm `link:` packages (`dac/ui-common`, `dac/ui-lib`, root `ui/design-system`) | Vite 8, `@/` alias | Ports import local files only. |
| Data | `/api/v3/catalog`, `/api/v2/...`, `catalog/{id}/collaboration/{tag,wiki}` | `/api/intake/*` (BFF) | `adapter.ts` converts `/api/intake` responses into the node and entity shapes the ports consume (section 4). |

Why not vendor `dac/ui` wholesale. The import closure of the five entry points used here (`ResourceTree.jsx`, `MainInfo.jsx`, `WikiView.jsx`, `Wiki.jsx`, `LeftTree.tsx`) is 631 files (516 code files) before any page shell, and each component alone reaches 300 to 500 files (`TreeNode.jsx` 358 code files, `MainInfo.jsx` 489). That closure pulls in the redux store and sagas, redux-form 5, react-router 3, jQuery, MUI 5.9, Mantine 5, `react-dnd` 7, `react-virtualized`, Monaco, `dagre`, `echarts` and the Nessie/Arctic clients. Running it unchanged under React 19 is not possible, and running a second React 18 app in an iframe would be WHOLE mode, which is not the owner's decision for this donor. The ports therefore keep each component's structure, class names, ids, messages, keyboard handling, thresholds and state machine, and replace only the data layer.

## 2. Capability checklist

Plan values: **copy** = byte-for-byte asset or string; **adapt** = port of the real component, same behavior, data layer replaced; **out** = not carried, with the reason.

### A. Spaces, sources and folder tree

| # | Capability (Dremio behavior) | Source | Plan | Port |
|---|---|---|---|---|
| A1 | Node expand/collapse by chevron or by clicking the row; chevron `right-chevron` / `down-chevron`; `aria-level`; container nodes only (`CONTAINER_ENTITY_TYPES`) | `components/Tree/TreeNode.jsx`, `ResourceTree.jsx#isNodeExpandable` | adapt | `tree-node.tsx` |
| A2 | Lazy load children on first expand; loading spinner shown only after a 200 ms delay; per-node error message instead of children | `TreeNode.jsx#handleLoadingState`, `renderResources` | adapt (TanStack Query per `root`+`prefix`, paged by `next_cursor`) | `tree-node.tsx`, `adapter.ts` |
| A3 | Active node highlight (`active-node`), selection callback with id, `formatIdFromNode` | `ResourceTree.jsx#handleSelectedNodeChange`, `TreeNode.jsx` | adapt | `resource-tree.tsx` |
| A4 | Entity icons by type: home, space, folder, queryable folder, virtual dataset, physical dataset, file, source status good/bad/degraded | `pages/HomePage/components/EntityIcon.jsx`, `utils/iconUtils.js#getIconByEntityType`, `ui-lib/icons/dremio-dark/entities/*` | copy (SVG assets), adapt (type mapping) | `icons/`, `dremio-ui.tsx` |
| A5 | Row hover reveals the icon block (open details, add); `hide` while an overlay is open | `TreeNode.jsx` `iconBlock`, `ResourceTree.less` | adapt (open details, copy path) | `tree-node.tsx` |
| A6 | Tree heading (`TreeBrowser-heading`, "Data" tab), sort menu Name asc/desc, home node first then sorted others | `components/Tree/TreeBrowser.jsx`, `resourceTreeUtils.ts#RESOURCE_LIST_SORT_MENU`, `sortByName` | adapt (sort logic copied) | `resource-tree.tsx`, `resource-tree-utils.ts` |
| A7 | Search in the tree: query box, results popover, open result | `components/DatasetList/SearchDatasetsPopover.jsx` | adapt (`GET /api/intake/search`) | `resource-tree.tsx` |
| A8 | Left nav sections with title, count, collapse chevron, item list, "Show All (n) »" | `components/FinderNav.jsx`, `FinderNavSection.jsx`, `FinderNavItem.jsx` | adapt (sections: Roots, Containers) | `finder-nav.tsx` |
| A9 | Breadcrumbs: every crumb a link, more than 3 crumbs collapse into a "..." menu, tooltip when ellipsised, copy-path button | `components/BreadCrumbs.tsx` | adapt | `bread-crumbs.tsx` |
| A10 | Empty tree and "no results" states | `TreeBrowser.jsx` `TreeBrowser--empty`, `HomePage/components/EmptyStateContainer.tsx` | adapt | `resource-tree.tsx` |
| A11 | Starred tab and starring | `TreeBrowser.jsx`, `TreeNode.jsx` | out: per-user favourites need a user store; none exists for intake. |
| A12 | SQL-editor "Scripts" tab, drag a node into the SQL editor, "Add to editor" | `TreeBrowser.jsx`, `TreeNode.jsx` (`DragSource`) | out: there is no SQL editor; processing is a Temporal workflow, not ad-hoc SQL. |
| A13 | Nessie/Arctic branch picker, versioned-source icons | `TreeNode.jsx` (`SourceBranchPicker`) | out: no versioned catalog; B2 file versions are shown per member instead. |
| A14 | Hover summary popover (`EntitySummaryOverlay`, `DatasetSummaryOverlay`) | `components/EntitySummaryOverlay/*`, `components/Dataset/DatasetSummaryOverlay.tsx` | out as a popover; the same fields are in the details panel (C1). |
| A15 | Manage-access (locked space) | `TreeNode.jsx` `isManageAccessEnabled` | out: access control is the existing tailnet/proxy contract (AGENTS.md); the locked-space icon is kept for containers whose manifest is `credential_missing`. |

### B. Folder and dataset contents (the Home page listing)

| # | Capability | Source | Plan | Port |
|---|---|---|---|---|
| B1 | Listing header: entity icon, breadcrumbs, copy-path | `pages/HomePage/components/MainInfo.jsx#render`, `CatalogListingView.tsx` | adapt | `catalog-listing.tsx` |
| B2 | Filter box (expands from a search icon, 250 ms debounce, Ctrl+F focuses it) | `CatalogListingView.tsx` | adapt (`keydown` handler replaces Mousetrap) | `catalog-listing.tsx` |
| B3 | Contents table with sortable columns (`columnSorting`), fixed header, loading skeleton rows, empty state, error message | `ui-common/src/sonar/components/CatalogListingTable/*`, `MainInfo.jsx` | adapt (leantable replaced by a semantic sortable table; columns Name, Size, Uploaded, Status, Actions in place of Name, Jobs, Created, Actions) | `catalog-listing.tsx` |
| B4 | Name cell: type icon, link to open, ellipsis with title, copy-path button, label pills with overflow | `MainInfoItemName.jsx`, `MainInfoItemNameAndTag.jsx`, `TagList.jsx`, `Tag.jsx` | adapt | `catalog-listing.tsx`, `tag-list.tsx` |
| B5 | Details-panel toggle (`interface/meta`) in the header; selecting a row opens the panel | `MainInfo.jsx#renderDatasetDetailsIcon`, `openDetailsPanel` | adapt | `catalog-listing.tsx` |
| B6 | Header buttons: add folder, upload file, add dataset, format wizard | `HeaderButtons.jsx`, `HeaderButtonsMixin.js` | out: marking moves, copies and deletes nothing (ADR-0101 section 3); the BFF has no folder or upload routes. |
| B7 | Convert a folder/file to a dataset ("Folder format", "Save as"), name-first dataset creation | `MainInfo.jsx#renderConvertButton`, `Forms/SaveAsDatasetForm` | out: owner rule, datasets are composed from packages and never created name-first. "Mark container" and "Mark package" replace it (section 3). |
| B8 | Jobs column, query/edit links | `catalogListingColumns.tsx` | out: Dremio jobs do not exist. |

### C. Dataset page (virtual dataset = package)

| # | Capability | Source | Plan | Port |
|---|---|---|---|---|
| C1 | Overview section (entity fields, labels) on the right; collapsible "Overview" in panel layout | `Wiki/WikiModal/WikiWrapper.tsx#datasetOverviewComponent` | adapt (fields: container, root, path, manifest revision, member and package counts, processing state) | `wiki.tsx` |
| C2 | Columns section: title with count, search icon that expands to a field, typed rows with icon, search-term highlight | `WikiWrapper.tsx#dataColumnsComponent`, `Wiki/DataColumns/DataColumns.tsx`, `ShrinkableSearch.tsx`, `DataColumns/DataColumn.jsx`, `HighlightedColumnName.tsx` | adapt: the package's members are the "columns"; each row shows path, B2 version and status ok/changed/missing | `wiki.tsx` |
| C3 | Collapsible sections with chevron, keyboard toggle (Enter/Space), toolbar slot | `Wiki/Collapsible/Collapsible.tsx` | adapt | `wiki.tsx` |
| C4 | Two layouts: full page (left Columns + Wiki, right Overview, right column collapsible) and compact panel | `WikiWrapper.tsx` | adapt | `wiki.tsx`, `catalog-details-panel.tsx` |
| C5 | Details panel: header icon, name, close button focused on open, hosts the Wiki | `pages/HomePage/components/CatalogDetailsPanel/CatalogDetailsPanel.tsx` | adapt | `catalog-details-panel.tsx` |
| C6 | Explore page: SQL editor, data grid preview, transforms, joins, group-by, reflections, lineage, query history | `pages/ExplorePage/*` | out: requires the Dremio engine. Preview of records is the existing reader. |

### D. Wiki

| # | Capability | Source | Plan | Port |
|---|---|---|---|---|
| D1 | Wiki section renders markdown read-only; empty state with icon and title when there is no wiki | `Wiki/Wiki.jsx#renderWikiContent`, `components/WikiEmptyState.tsx` | adapt: the text is generated from the real manifest (status, revision, path, mismatches, members); markdown is rendered with raw HTML escaped | `wiki.tsx` |
| D2 | Load state: spinner while loading, error message with retry text ("Failed to load wiki.") | `Wiki.jsx#initEntity`, `ViewStateWrapper` | adapt | `wiki.tsx` |
| D3 | Edit wiki in a modal markdown editor, version conflict handling, leave-route guard | `Wiki.jsx#editWiki`, `WikiModal/*`, `components/MarkdownEditor.jsx` (easymde) | out for this change: the intake contract has no wiki write route. The edit entry point is built behind `capabilities.wikiWrite` (false) and appears only when the BFF offers it. Reported as a gap. |

### E. Labels (tags)

| # | Capability | Source | Plan | Port |
|---|---|---|---|---|
| E1 | Label pills with overflow, "No Label" empty text | `Wiki/Labels/Labels.tsx`, `TagList.jsx` | adapt | `labels.tsx`, `tag-list.tsx` |
| E2 | Edit mode: Edit icon, add on Enter/Tab, remove with the x, Backspace/Delete on a focused pill, arrow-key and Home/End navigation, 128-character limit, case-insensitive uniqueness error ("Tag names need to be unique"), click-outside closes | `Labels.tsx` | adapt (logic kept line for line; Immutable `tags.size/get/find` become array operations) | `labels.tsx` |
| E3 | Remove-label confirmation ("Remove Label", "Are you sure that you want to remove {tag} label?") | `Wiki.jsx#removeTag` | adapt | `wiki.tsx` |
| E4 | Click a label to search for it | `Labels.tsx` `onTagClick`, `startSearch` | adapt (runs `GET /api/intake/search?q=`) | `catalog-listing.tsx` |
| E5 | Persist labels with `version` (optimistic concurrency) | `Wiki.jsx#saveTags` | out for this change: no label write route in the contract (the container `label` set at marking time is shown as its label). Editing is behind `capabilities.labelsWrite` (false). Reported as a gap. |

### F. Selecting and composing (Workbench-native, in Dremio styling)

Dremio has no multi-select of files or "mark" action; its closest equivalents are "Save as" and "Add to editor", which are name-first and engine bound (B7, A12). The owner's selection flow is therefore new Workbench code that reuses the Dremio tree node, row, badge and panel components and their CSS. It is not Dremio code and is not described as such.

| # | Capability | Plan | File |
|---|---|---|---|
| F1 | Check files, folders and archives in the tree (tri-state, Space, Shift+Space range) | new checkbox slot in the ported `tree-node.tsx` row | `tree-node.tsx`, `resource-tree.tsx` |
| F2 | "Mark container" for a folder or archive (`POST /api/intake/containers`, `Idempotency-Key` = `request_key`) | new | `src/components/intake/selection-tray.tsx`, `mark-dialogs.tsx` |
| F3 | "Mark package": a named subset of members inside one marked container (`POST /containers/{id}/packages`); folders are expanded to files through the tree API | new | `selection-tray.tsx`, `mark-dialogs.tsx` |
| F4 | Show manifest status, members with ok/changed/missing, marks on tree nodes (a refresh never drops a mark) | new, rendered with the ported `Tag`/icon styles | `selection-tray.tsx`, `container-page.tsx`, `tree-node.tsx` |
| F5 | Process a package and show detected format, route, step, record count and errors per member; no format picker; verified members open the reader | new | `src/components/intake/package-process-panel.tsx`, `intake-status.tsx` |

## 3. Dremio concept to ADR-0101 mapping

| Dremio | Propria (ADR-0101) |
|---|---|
| Source (data lake / object store) | Intake root: `kind: "b2"` bucket or `kind: "catalog"` (Superindex) |
| Folder | B2 prefix (read only, never changed) |
| File | B2 object (version recorded) |
| Space | **Container**: a marked folder or archive, kept intact, never split |
| Virtual dataset / physical dataset | **Package**: the processing unit inside one container. "Dataset" is not a separate object |
| Wiki | Generated, read-only manifest summary of the container or package |
| Labels | Container label and package name today; editable labels only when a write route exists |
| Columns | Package members (path, B2 version, status) |
| Dataset "created" | Datasets are only ever created by marking members; no name-first creation exists |

## 4. Adapter

`adapter.ts` is the only module that knows both shapes. It converts `/api/intake/roots`, `/tree`, `/search`, `/containers`, `/containers/{id}` into the Dremio node/entity shapes the ports consume (`{id, name, type: "SOURCE" | "SPACE" | "FOLDER" | "VIRTUAL_DATASET" | "PHYSICAL_DATASET" | "FILE", fullPath: string[], resources, tags, state}`), builds ids from `root` + `path` + `b2_version`, and maps `marks[]` to labels and badges. It performs no network I/O; fetching stays in `src/lib/intake-client.ts` and TanStack Query hooks so the ports stay pure and testable.

## 5. Recorded patches to upstream behavior

The selection interaction spec (`docs/planning/intake-to-view-20261031/SELECTION-INTERACTION-SPEC.html`, section 5) makes accessibility gaps in upstream code a recorded patch. Each is in `UPSTREAM.json` under `patches` with the upstream file, the gap, the change and the port that carries it: `aria-tree` (roles, roving tabindex, APG keys), `tree-load-error`, `search-label`, `breadcrumb-landmark`, `collapsible-controls`, `listing-table`, `tag-delete`, `theme-contrast` and `reduced-motion`. Dremio's click, expand, sort, filter, breadcrumb, label-edit and wiki behavior is otherwise unchanged.

## 6. Gaps

- Wiki and label editing: no write route in the `/api/intake` contract. `src/lib/intake-capabilities.ts` holds `wikiWrite` and `labelsWrite` as false and the controls do not render.
- The spec's "Retry write" has no route in the contract; the container page re-sends the mark for the same root and path with a new request key. The BFF must confirm that this rewrites the manifest and does not create a second container.
- An archive with an extracted sibling is marked as a pair only when both are checked; the contract carries a single `path`.
