# Sources screen: audit and rebuild plan

_Byline: Claude Code · Opus · 2026-11-20. Audit and plan only: no code was changed. Owner trigger, 2026-11-20 16:47: "the sources screen still sucks ass."_

Everything marked **[Claude]** is my own choice or reading, not Matt's. Lettered options carry a default that Matt can overrule.

## 0. What Matt asked for (the spec this is checked against)

- **Sources spec**, Engram `conv_PYclv8zPlfu5CeiqIwxEr` seq 18, Matt 2026-11-09 18:43–18:52: "Sources is where we create the [containers]. So I get to see data at the top. That I can search for utilizing the search tool. And then I can see. A little space where I can create a container. Make sure the packages are right preview files. … See a list of the existing fucking. Containers [work in] a container." "FILES/DIR AS PACKAGES PACKAGES INTO CONTAINERS". It is recorded in seq 19 and in `docs/planning/unity-conversion-20261109/CHUNKS.md` §"Sources card — what it is".
- **Order of work** (`docs/OWNER-RULES.md` top box): a detector suggests a candidate and stops. Matt fixes it, creates the container and puts the package in it. Only after that is anything hashed, indexed, processed or moved. Candidate, container and package mean different things.
- **One approval, in blocks** (owner C1, 2026-11-16, `OWNER-ANSWERS-20261116.md` line 9): "Just add more blocks to it. Do it block based … if you're adding a package, it has the package with the checkboxes in the selector … if you got two packages, we'll show both packages."
- **Donor** (`docs/DONORS.md` row "Selection: catalog → container → package → dataset"): Dremio PART. The tree, listing, wiki, labels and details panel are already ported under `src/donors/dremio`.
- **Standing UI rules:** one selector for each kind of choice; one layer selector; controls sit next to what they control; nothing may look functional when it isn't; no explanatory text; professional standard labels, not AI-style labels; correct type and spacing.
- **Dead names** (`docs/DEAD-PIVOTED.md`): the Superindex died on 2026-11-17 and was replaced by Holdings, the Unity search.

## 1. Where the screen is

All web paths are under `modules/Probata/probata/modules/workbench/web/src`.

| Piece | Path |
|---|---|
| Route | `/sources` redirects to `/workspace` (`router.tsx:112`). The screen is the Workspace's expanded **Sources** card, `?view=units` (`app/unit-workspace/page.tsx:61`, `:251`; `workspace-state.ts:10`). |
| Shell | `components/sources/sources-shell.tsx`: header, Intake/Catalog tabs, three-pane frame |
| Intake mode | `components/studio/intake-mode.tsx`: vault tree, Discover/Containers/Packages/Missing links, scan form |
| Folder browser | `components/studio/assembly-browser.tsx` |
| Right pane | `components/studio/assembly-pane.tsx` ("Organize selection") |
| Container detail | `components/studio/container-panel.tsx`, `package-triage.tsx`, `package-view.tsx` (preview) |
| Catalog mode | `components/catalog/catalog-mode.tsx` (Dremio tree, listing and details) |
| Block approval (separate page) | `app/proposals/*`, `proposal-blocks.tsx` |
| Compact Sources card (Workspace overview) | `app/unit-workspace/container-summary.tsx`, `b2-search.tsx`, `create-container.tsx` |
| Mobile `/m/` | `app/m/sources-page.tsx`. Out of scope here **[Claude]**. |

**The compact card already follows Matt's order; the expanded screen does not** (screenshot `01-workspace-overview.png`). The compact card shows, top to bottom: a B2 file-name search (`b2-search.tsx`, `GET /api/intake/discovery/search`, filename mode); "Your containers" (`chatgpt`, 1 package, 1 file); a "Name a new container… / Create container" row (`create-container.tsx:24`, a direct `POST /containers`); and a Proposals link. When Matt expands that card, he gets the screen audited below, which drops the search and reorders everything.

The compact card still has problems:
- Its search results cannot be added to a container.
- It carries the text "File names and paths only. Searching inside files is not wired yet."
- Its Create is a **third** way to make a container. The other two are the expanded right pane and `/proposals`.

## 2. Live look

The screen was rendered with headless Chrome (agent-browser) **in the ovh-files devbox** against `https://workbench.tilapia-skilift.ts.net`, which uses the tailnet identity, so no credentials were needed. Each screen got 6 s after load. The screenshots are in `screenshots/`. Nothing was clicked except navigation: no Scan, no Create, no previews of case files.

| Shot | What it shows |
|---|---|
| `02-sources-intake-discover.png` | Two "Sources" titles plus a description; Intake/Catalog tabs; Discover/Containers/Packages/Missing links tabs; three panes. Most of the visible text is explanation. |
| `03-sources-discover-root.png` | The casevault folder listing works. The tree filter and the folder filter both show. There are two "hidden names" toggles, at `intake-mode.tsx:123` and `assembly-browser.tsx:33`. |
| `04-sources-containers.png` | Skeleton rows after 6 s. The API answers in 88 ms. |
| `05-sources-container-open.png` | "Loading container…" after 6 s. The API answers in 88 ms. |
| `06`/`07`/`08` | Packages, Missing links and Catalog are all still loading after 6 s. In `07`, even the vault tree says "Loading…". |
| `10-sources-phone.png` | At 390 px everything stacks into one very long column, and file names wrap one character at a time. |

API timings, measured from the devbox through the same door:

| Endpoint | Status | Time | Size |
|---|---|---|---|
| `GET /api/studio/api/containers` | 200 | 0.09 s | 363 B (1 container: `chatgpt`) |
| `GET /api/studio/api/containers/{id}/view` | 200 | 0.09 s | 1.9 KB |
| **`GET /api/studio/api/packages`** (every candidate) | 200 | **23.8 s** | **81 MB** |
| `GET /api/studio/api/findings` | 200 | 0.40 s | 1.05 MB |

The right pane fires the 81 MB candidate read every time Sources opens (`assembly-pane.tsx:30`). So do the Containers screen (`intake-mode.tsx:250`, for counts) and the Packages screen (`:302`). The cause of the stalled panes is my reading: one 81 MB read is held open alongside the live event stream **[Claude: inferred from the timings; I did not trace the browser's network panel]**. The target-container dropdown shows only "Choose a container" although one container exists, which fits the same cause.

The deployed openapi lists `/api/candidates/rescan`, `/api/sms/sets/propose`, `/api/sms/sets/jobs/{id}` and `/api/proposals/blocks`, so today's merge `bf135c00c` is **deployed**. I did not read the exact deployed commit hash.

## 3. Audit against the spec

| Spec item | State | Evidence |
|---|---|---|
| Data at the top | **Missing.** The files are a 300 px left-pane tree, not the top of the screen. | `sources-shell.tsx:67-75`, `intake-mode.tsx:65-70` |
| …searchable with the search tool | **Missing.** The tree filter matches only names already listed (`intake-mode.tsx:116`). The top-bar and rail Search buttons are disabled with "not connected" (`page.tsx:192`, `:206`). Yet the search tool exists: `/search` page, `/api/intake/discovery/search` (`lib/search-client.ts:15`), `/v1/search` (`server/api/search_routes.py`). | screenshots 02–03 |
| A space to create a container | **Present but broken.** "Create empty container" (`assembly-pane.tsx:153-154`) writes `POST /containers` on its own. Adding packages is a separate Stage → Add to container step (`:235`, `:232`, `POST /containers/{id}/accept-packages`). This is not the one block approval of C1, which exists only on `/proposals` (`proposal-blocks.tsx`). Live, the target list was empty while it waited on the 81 MB read. | screenshot 02 |
| Make sure the packages are right | **Present but broken.** Candidates sit in a collapsed list, "Packages the detectors found (0)" (`assembly-pane.tsx:181-184`). It showed 0 live because the read had not finished. The **Packages** tab lists candidates under the word "Packages" (`intake-mode.tsx:301-306`; the API docstring says these are candidate rows, `api.py:1207-1216`). There is no per-package block with file checkboxes in Sources. | screenshots 02, 06 |
| Preview files | **Present.** Opening a vault file renders `StudioVaultFile` (`intake-mode.tsx:50`, `package-view.tsx:427`). A candidate opens `StudioPackageView` from a triage row (`package-triage.tsx`). The preview takes over the centre pane and is not beside the list it belongs to. | — |
| List of existing containers | **Present but broken.** It is behind the Containers tab (`intake-mode.tsx:248-296`) and again in Catalog mode (`catalog-mode.tsx`). Live, it was a skeleton at 6 s. | screenshots 04, 08 |
| Work in a container | **Present but broken.** `StudioContainerPanel` (`intake-mode.tsx:56`) plus a "Select for Workspace" link (`:55`). Live: "Loading container…". For a created container the panel shows detector-era fields: "Evidence rule", confidence tags and triage (`container-panel.tsx:44-60`). | screenshot 05 |
| Detect a folder, and rescan candidates | **Missing UI.** The SMS propose and rescan workflows (`api.py:915-1034`, merged and deployed today) have no web caller. "Scan this folder" (`intake-mode.tsx:184-188`) calls `POST /scans` and `POST /reassemble`, which run detection inside the request instead of as a workflow step. | — |

### Controls that look functional and aren't

1. The top-bar **Search** icon, **Review** and **Export** are disabled but look active; Export even has the accent border (`page.tsx:192`, `:195`, `:196`; screenshot 02).
2. The rail **Search** and **Help** are disabled but render like live links (`page.tsx:206`, `:210`).
3. The **Packages** tab reads as adopted packages, but it is candidates (`intake-mode.tsx:301`).
4. **"Superindex catalog, with reassembly"** is a listing choice for a dead system (`intake-mode.tsx:207`).
5. **Catalog** and **Containers** are two layer selectors that both list the same containers.
6. **Folders / Archives / Files** checkboxes (`intake-mode.tsx:117-122`) only filter the display, as the help text under them says.
7. `SourcesCompactCard` (`sources-shell.tsx:27-42`) is dead code; nothing renders it.

### Breaks of the UI rules

- **Two layer selectors stacked:** Intake|Catalog, then Discover|Containers|Packages|Missing links (`sources-shell.tsx:53`, `intake-mode.tsx:83`).
- **The title appears twice:** the Workspace heading "Sources" plus its description (`page.tsx:215-216`), then the module header "Sources" (`sources-shell.tsx:52`).
- **The same control appears twice:** name filters (`intake-mode.tsx:116`, `assembly-browser.tsx:28`); hidden-name toggles (`intake-mode.tsx:123`, `assembly-browser.tsx:33`); "Back to all cards" next to the breadcrumb.
- **Controls sit away from what they control:** the folder checkboxes are in the centre while their result ("Pending files") is in the right pane. "Discover package suggestions in this folder" is a collapsed disclosure below the listing (`intake-mode.tsx:51`).
- **Explanatory text** at `intake-mode.tsx:124`, `:217`, `:228`, `:322`; `assembly-browser.tsx:36`, `:50`; `assembly-pane.tsx:146`, `:166`, `:202`, `:237`; `sources-shell.tsx:35`; and the heading description.
- **AI-style labels:** "Organize selection", "Stage selection", "Undo pending choices", "Revise staged selection", "Planned relative destination", "Folder checkbox scope", "Missing links", "Select current folder scope", "Retry exact request", "Refresh membership and proposals for review".
- **Type and spacing:** the focused h1 draws a full-width outline box (screenshot 02); the "Sources" header is 20 px against the 28 px heading; the phone layout wraps names one character per line (screenshot 10).

## 4. Backend routes

Browser calls go through the same-origin door only: `/api/studio/api/*` and `/api/intake/discovery/*`. Never `/v1/*` on port 8000.

| Need | Route | State |
|---|---|---|
| Search the data | `GET /api/intake/discovery/search?q&kind&scope&limit` (the same handler as `/v1/search`) | exists, deployed; **unused by Sources** |
| Copies of one file | `GET /api/intake/discovery/copies` | exists; unused by Sources |
| Browse a folder | `GET /scan-roots`, `GET /tree` | used |
| Preview a vault file | `GET /vault/tree`, `GET /vault/preview` | used |
| Candidate containers, paged | `GET /candidates/candidate_containers?provider&after&limit` and `/{id}` | exists; **unused** |
| Candidate packages, paged | `GET /candidates/candidate_packages?candidate_container_id&kind&after&limit` and `/{id}` | exists; only `/{id}` is used (by `/proposals`) |
| All candidates at once | `GET /packages` (81 MB) | used three times; **to be dropped from Sources** |
| SMS folder detection (workflow) | `POST /sms/sets/propose`, `GET /sms/sets/jobs/{id}` | exists, deployed; **no web caller** |
| Candidate rescan (workflow) | `POST /candidates/rescan`, `GET /candidates/rescan/{workflow_id}` | exists, deployed; **no web caller** |
| Folder detection as a workflow, for every detector | — | **missing**: `/scans` and `/reassemble` run detection inside the request |
| Candidates for one folder | — | **missing**: the candidate routes filter by provider and container, not by root/path **[Claude: needed for "suggestions for this folder"]** |
| One block approval | `POST /proposals/blocks`, `POST /proposals/{id}/approve` with `{blocks:[…]}` | exists, deployed; used only on `/proposals` |
| Direct writes for Matt | `POST /containers`, `/containers/{id}/accept-packages`, `/containers/{id}/membership`, `/packages/{id}/reassign` | used by the right pane (Matt's identity only, `membership_api.py:351-359`) |
| Container list with counts | `GET /listing/containers`, `/listing/containers/{id}` | exists; Catalog uses `listStudioCatalogContainers` |
| Container contents and preview | `GET /containers/{id}/view`, `/tree`, `/preview`, `/raw` | used |

## 5. The rebuilt screen, top to bottom

This is one surface and one layer. The expanded screen becomes the full-size version of the compact card's order (search → create → containers), so expanding the card no longer changes what Matt sees. The compact card's Create then uses the same path as region C. Order of the regions follows Matt's sentence: data on top, then create, then the list, then working inside one. **[Claude: the region layout is my reading of his words.]**

**A. Header row.** One "Sources" title and the breadcrumb. The Workspace heading and description are dropped for this card, and the separate "Back to all cards" goes too; the breadcrumb already returns. The disabled top-bar buttons are handled by option O5.

**B. Data (top).**
- A search box calls `GET /api/intake/discovery/search` with scope `file_system` and kind `both`. Results show in a Glide grid with columns Name, Path, Kind, Size, Modified and Copies. **[Claude: column set]**
- A **Search | Browse** switch is the only selector in this region. Browse is the Dremio `ResourceTree` and listing over `/scan-roots` + `/tree`, as today but with one filter and one hidden-files toggle.
- Each row has a checkbox. Checked files and folders go to region C as a new package block. A folder stays one package: files and directories become packages.
- Opening a row shows the preview in a side panel next to the grid (`StudioFileViewer` / `StudioVaultFile`), not in place of the grid.
- The Detect button is per folder. For SMS folders it calls `POST /sms/sets/propose` and polls `/sms/sets/jobs/{id}`; for other detectors it depends on O6. The result lands as candidate suggestions in region C.
- Donor: Dremio PART (tree, listing); the search grid reuses `app/search` (Find-7). **[Claude]**

**C. Create a container.** This is the block template from `/proposals`, reused here.
- **Container block:** a new container with a name field, or "Add to" an existing container chosen in one dropdown.
- **One package block per package:** its name, its files each with a checkbox, a preview, and where the files land. Every block follows the same hard rules shown on `/proposals`: never split a file, keep dependent files together (`boundaryProblem`).
- **Candidates** for the open folder or selection are listed above the blocks from `/candidates/candidate_packages` (paged). "Add" turns a candidate into a package block, and Matt fixes it in the block.
- **One button, Create,** and one approval: `POST /proposals/blocks`, then `POST /proposals/{id}/approve` with the typed names and the unticked files. See O1.
- Donor: the existing `ProposalBlocks` and `StudioFileViewer` (owner C1), not a new form.

**D. Containers.** The Dremio `CatalogListingView` over `GET /listing/containers`, with columns Name, Packages, Files, Created and Revision. A row opens region E. This replaces both the Containers tab and Catalog mode (O2).

**E. Inside a container.** The Dremio tree runs container → packages → files, next to the listing and the details panel (`CatalogDetailsPanel`), with preview (`StudioFileViewer` over `/containers/{id}/tree|preview`).
- Actions sit on the selected package row: **Move to…** (`/packages/{id}/reassign`) and **Remove** (`/containers/{id}/membership` `remove_package`).
- **Add packages** reopens region C in existing-container mode.
- **Open in Workspace** sets `container=<id>`.
- Findings for this container appear in its details panel (O4).

**Phone.** A single column in the order A–E. The grid becomes a name and kind list, and file names truncate with an ellipsis and a title tooltip instead of wrapping by character. **[Claude]**

### Removed

- The Intake|Catalog tabs and the Discover|Containers|Packages|Missing links tabs. Regions replace them; see O2 and O4.
- The Folders/Archives/Files display checkboxes, the second hidden toggle and the second name filter.
- The "Superindex catalog" listing option and `studioApi.superindex`.
- Every explanatory paragraph listed in §3.
- The right pane's "Create empty container → Stage selection → Add to container" chain, with its staged, pending and revise states (`assembly-pane.tsx`). Region C replaces it.
- Detector-era fields on created containers: "Evidence rule" and the confidence tags.
- Triage (Keep/Priority/Review/Exclude); see O3. `CHUNKS.md:67` retires "triage-as-approval".
- The dead `SourcesCompactCard`, and the Sources `.wip` files after their content is checked against this plan **[Claude]**.
- All three `GET /packages` reads.

## 6. Options for Matt (default first)

| # | Question | A (default) | B |
|---|---|---|---|
| O1 | How does your own Create write? | Through the block proposal + approve, the same Temporal workflow agents use, so there is one path (C1). | Direct `POST /containers` + `accept-packages` in one click: faster, but a second path. |
| O2 | The Intake/Catalog tabs from your 2026-11-04 mockup (D11) | Remove them; region D is the one container list. | Keep them as they are. |
| O3 | Triage (Keep/Priority/Review/Exclude) on candidates | Remove it. | Keep it as a filter column on candidates. |
| O4 | The "Missing links" (findings) tab | Fold findings into the candidate and container details. | Keep a findings tab. |
| O5 | The disabled top-bar Search/Review/Export/Help | Search links to `/search`; hide the others until they work. | Leave them disabled. |
| O6 | Folder detection for detectors other than SMS | Add a workflow start + status route like SMS (a new route, so your design call). | Keep `/scans` / `/reassemble` running inside the request. |

All six defaults are **[Claude]**.

## 7. Build order (each step is checked live in the devbox browser on the deployed Workbench)

1. **Stop the 81 MB read.** Replace the three `GET /packages` calls with paged `/candidates/candidate_packages`, fetched only when region C shows candidates, and use `/listing/containers` for the list.
   _Check:_ opening Sources transfers under 1 MB **[Claude threshold]**, and the tree, container list and container detail render in under 2 s.
2. **One header, no explanatory text.** Remove the duplicate title, the dead buttons (O5) and the paragraphs, and rename the labels to standard words (Create, Add, Move, Remove, Name, Path).
   _Check:_ screenshot review against §3; a text search finds none of the removed strings.
3. **Region B search.** Search box, grid and the Search|Browse switch over `/api/intake/discovery/search` and `/tree`, with one filter and one hidden toggle.
   _Check:_ search a known file name and see it with its path; Browse opens casevault; a checkbox adds to C.
4. **Preview beside the list.** `StudioFileViewer` in a side panel for search rows, browse rows and container files.
   _Check:_ open a non-case file and see its preview while the list stays visible. Use a test file Matt names, never case data.
5. **Region C block template.** Reuse `ProposalBlocks` with a container block, package blocks from checked items and candidates, and Create as decided in O1.
   _Check:_ create a container from one test folder, read it back through `/listing/containers/{id}`, then remove it and confirm the purge.
6. **Detect.** The SMS propose and rescan workflow start and status, with progress shown on the folder row. Add the O6 route if approved.
   _Check:_ start SMS detection on a test folder, see the workflow ID and its completed state, and see the candidate appear in C.
7. **Regions D and E.** The Dremio listing, tree and details over `/listing/containers`, with Move, Remove, Add packages and Open in Workspace, and findings in the details panel (O4).
   _Check:_ open `chatgpt` and see packages → files with counts matching the API; Open in Workspace sets `container=`.
8. **Remove the old pieces.** The tabs (O2), the right-pane chain, triage (O3), the Superindex option, `SourcesCompactCard` and the reviewed `.wip` files.
   _Check:_ `npm run lint` / `build` / `smoke` in the devbox; screenshots at 1600 and 390 px saved beside this plan.

Gates for every step: the module commands run in the devbox (`web/AGENTS.md`), Coolify deploys explicitly (auto-deploy is off), and the rendered check happens in the devbox browser.

## 8. Not checked

- Interaction on the live screen (Scan, Create, Stage, previews). I avoided it so as to write nothing and read no case files.
- The browser network trace behind the stalled panes. The cause in §2 is inferred from the API timings.
- The exact deployed commit hash. Routes from `bf135c00c` are present in the deployed openapi.
- Whether a folder-scoped candidate filter can be done inside the existing candidate routes without a new route.
- The 2026-11-04 mockup image (`docs/planning/container-studio-20261104/PLAN.html`, D11) was not opened. O2 cites it from `sources-shell.tsx:2`.

## 9. Sources → Processing handoff

Sources ends at adopting and queueing a whole, typed package. Its adopted-package table uses the existing Container Studio queue routes for queue/unqueue, the recurring switch (off initially), and Run queue now, which triggers the global queue rather than only the displayed container. No new queue or bypass of owner authorization. Unqueue does not cancel a run.

The queue response supplies the workflow address named by the **exact** package ID and stored queue timestamp. It is an address, not a start receipt. **Open processing** opens a separate tab pinned to that package and workflow, even before it has started. The Processing page makes read-only calls for progress, the exact source version, retained parser records and matching pending reviews. P1 decisions stay in the existing metadata editor, with the workflow and file pinned. A marked entry leaving the queue no longer has a link in Sources; an already-open Processing URL keeps its original address and never silently follows a newer mark.

Both windows use the existing Platform API. Go/Temporal runs the worker as before, including the existing Container Studio child steps; the handoff adds no inter-module HTTP relay. WebMCP is a later browser-edge adapter, not part of this slice.

**Devbox acceptance:** From Sources on the approved build, verify desktop and narrow widths, set one authorized test-package mark, open its Processing tab while the schedule is off, trigger the queue, and compare the reported workflow address, source occurrence/version, parser generation, and first review revision. Reload Processing; verify it reads the same run without starting another. Check the original and retained extraction side by side. Do not advance or reprocess real evidence to prove the handoff. Owner-session verification and deployment are separate from code/build verification.

**Partial acceptance (2026-11-21):** The ovh-files devbox built the Workbench; eight Platform API and six Container Studio queue tests passed, as did the focused Go queue/identity tests. A devbox Workbench preview read a run already held at P1 from the real Platform API. It rendered the exact-original viewer and retained parser records, kept the workflow on reload, and navigated to the existing Metadata view with the same run and file pins. Chromium measured no horizontal overflow at 320, 390, 768, or 1440 px after fixing the file selector; comparison stacks on narrow screens. Live queue-list still returns `404`, so Sources queue controls could not be exercised against the deployed API. No new run, queue mutation, review decision, or deployment was made.
