# Workbench workflow review — 2026-11-22

_Claude Code · Opus 5.5 · 2026-11-22 20:10 EST. Requested by Matt at 19:07 EST: "Do a full like workflow review. Open the cards. Look at how everything looks, how everything flows. Options are available. Do an in depth review of it."_

## How this was checked, and what was not

- **Live site:** `https://workbench.tilapia-skilift.ts.net` (deployed build, which still has Agent Chat as a card).
- **Browser:** Chrome inside the ovh-files devbox, read only. Each view was opened twice: once with no source selected, and once with the `chatgpt` container (`ctr_b13dad3e16caf1f2af7e7d6d6632b8f1`) selected. That container is the only one on the site.
- **Raw captures:** page text and layout facts for every view are in `survey-live/`. That covers 16 views with no source selected (`live/`, `live2/`, `live3/`) and 10 with the container selected (`container/`).
- **No screenshots.** Chrome in the devbox loads and reads pages but hangs on every screenshot, even of a blank page. So this review covers what each screen says and how screens connect. It does **not** judge colour, spacing or proportion by eye.
- **Missing text:** Geo and Graph timed out before their text could be read, probably on the map and graph canvases.
- **Not clicked:** nothing that changes data (approve, adopt, send, process).
- **The dock is not on the live site.** The right-side chat dock (committed 2026-11-22 as `1a3731289`) is not deployed, so everything below describes the live build.

## What each screen shows today

| Screen | No source selected | `chatgpt` container selected |
|---|---|---|
| **Overview** | 12 cards. Only Sources, GPS and Agent Chat show anything. The other 9 say **"Not wired yet"**. | Sources, Provenance, Metadata and Agent Chat fill in. Messages, Knowledge and Timeline still say "Not wired yet". |
| **Sources** | Container list (1 container, 1 package, 1 file), plus Create container. | Same list. Selecting the container does not change this screen. |
| **Metadata** | "Not wired yet", then a second empty message: "…view is not connected yet. Its status is unknown." | **The working review screen**: field-by-field Approve and Correction for `export_2025-12-20_hash.zip`. |
| **Provenance** | "Not wired yet". | Membership, revision 5, originals retained in B2, 61 created-work revisions. Good. |
| **Messages** | "Choose an exact source version from **Logical units**." | Same sentence. There is no screen or label called "Logical units" anywhere in the app. |
| **Context** | "Select a source … Open Sources". | **Works well**: 4 AI conversations (Court response options, 110 messages; Court prep guide, 29; Analyze and add feedback, 39; Clarify research request, 39), 217 messages, 61 work revisions. |
| **Knowledge Processing** | Proposed / Completed tabs. Completed says "Not connected: pending rewiring to the canonical unit path (ADR-0101)…" | Same. |
| **Timeline** | "Not wired yet" plus the second empty message. | "Event candidates 0. Event extraction has not run." Honest. |
| **GPS** | Live data: 39,974 points, 6,545 paths, 6,584 visits, Katrina Kinzel, 2017-09-20 to 2024-08-05. | (Same: Geo reads its own data whatever is selected.) |
| **Graph** | Text timed out. | Not checked. |
| **Claims** | "Not wired yet" plus the second empty message. | "Source accounts 153, Atomic claims 0. Atomic claim extraction has not run." |
| **Activity** | "No package selected. Open a package in **Source Package**, then choose **Process**." | One run: **"running · Temporal RUNNING … awaiting_metadata … Waiting 5 d 23 h"**. |
| **Audio & Video** | "No backend is chosen" plus the second empty message. | Not checked. |
| **Agent Chat (full page)** | The page heading reads **"Workspace"**, not "Agent Chat". | — |
| **Search** (rail) | **A different app shell**: "Probata Workbench" sidebar with "DAILY WORK", "Library & Review", "Case", "Choose files in Sources, follow processing in Activity, and work with the results in **Read**". | — |
| **Proposals** (rail) | **A third shell** with its own header. 5 proposals, all already decided; "Nothing waiting for you". | — |

## The flow problems, ranked

### 1. The one thing waiting on you is hidden

Your only package, `chatgpt/_TO_SORT/export_2025-12-20_hash.zip`, has sat at `awaiting_metadata` for almost **6 days**. Its run is still "running" in Temporal. The workflow is waiting for you to approve its metadata fields. But:
- the overview says nothing is waiting;
- the Proposals rail entry says "nothing waiting";
- the only way to find out is to open Activity or Metadata **with the container already selected**.

Code: the overview's metadata summary is only a card (`src/app/unit-workspace/workspace-summary.tsx:420`), and Proposals counts agent proposals only, not workflow waits. So the screen never tells you what to do next.

- **A (recommended).** Add a "Waiting on you" strip under the heading. It lists every package whose run is stopped at a review step (like `awaiting_metadata`), with how long it has waited and a button straight to the right review screen.
- **B.** Count workflow review waits in the Proposals badge and list them on the Proposals page, next to agent proposals.
- **C.** Highlight the Metadata card (and the Activity card) when a review is waiting.

### 2. Three different app shells

Search opens the old "Probata Workbench" shell, which has its own sidebar, its own words ("Daily work", "Library & Review", "Read") and its own case header. Proposals opens a third shell. Every trip to Search or Proposals throws you out of the workspace and its selected container. Code: Search is an `applicationRoute` under the old desktop `AppShell` (`src/router.tsx:86`). Proposals is its own root route (`src/router.tsx:129`). The old navigation labels live in `src/surfaces/primary/navigation.ts:48`.

- **A (recommended).** Render Search and Proposals inside the workspace shell: same top bar, same rail, the selected container kept in the URL. The right-hand chat dock then comes along too.
- **B.** Keep them separate, but give them the workspace top bar and rail, so it at least looks like one app.

### 3. An empty overview with no source selected

With no source selected, 9 of the 12 cards say "Not wired yet". That's most of the screen, telling you nothing. When a container is selected, a different and more useful set of cards fills in. The page doesn't tell you to pick one first.

- **A (recommended).** When nothing is selected, show one "Choose a container" panel (your containers, one click each), plus the cards that work without a selection (Sources, GPS). Show the full grid once a container is chosen.
- **B.** Choose the last-used container automatically. The breadcrumb shows which one, and one click changes it.
- **C.** Keep all 12 cards, but shrink the "Not wired yet" cards to a one-line row at the bottom.

### 4. Two empty messages, stacked, in expanded views

Metadata, Timeline, Claims and Audio & Video show "Not wired yet …" and then a second paragraph: "The selected-source … view is not connected yet. Its status is unknown; no results or counts have been inferred." Code: `src/app/unit-workspace/page.tsx` `ExpandedModule` falls through to its last `return`, which renders `WorkspaceSummary` (which already says "Not wired yet") plus its own paragraph.

- **A (recommended).** Show one message only, the card's own reason, and keep its "Inspect source in Sources" button.

### 5. Dead names in the screens

These labels point at things that no longer exist under those names:
- Messages: "Choose an exact source version from **Logical units**".
- Activity: "Open a package in **Source Package**, then choose **Process**" (`src/components/units/unit-process-progress.tsx:27`).
- Knowledge: "pending rewiring to the canonical unit path (**ADR-0101**)" (`src/app/datasets/dataset-panels.tsx:35`).
- Search: "work with the results in **Read**".

- **A (recommended).** Rename each to today's labels: Sources, the container's package, and one plain sentence instead of an ADR number.

### 6. Selecting a container doesn't change Sources

Sources looks the same whether or not a container is selected. From Sources there is no visible next step into the container's Context, Metadata or Activity, except going back to the overview. Context is the screen that works best today, and nothing points you to it.

- **A (recommended).** When a container is selected, give Sources a short "In this container" row: Context (4 conversations), Metadata (1 waiting review), Activity (1 run). Each one opens that screen.
- **B.** Rely on the new chat dock and the rail instead, with no change to Sources.

### 7. Smaller items

- **The full Agent Chat page is titled "Workspace".** `page.tsx` deliberately blanks the title for `view=chat` (around line 202). With the dock this page matters less; give it its own title or drop it.
- **"Open Source" sits next to the rail's Sources entry.** They do nearly the same thing. Keep one.
- **"Indexed: Not recorded" is in the header on every container screen.** It is a pinned field with no value. Hide it until it has one.
- **Context is not on the overview grid.** The approved twelve-card layout (`docs/design/workspace-system/README.md:53`) put Context in row 2 and had no Agent Chat card. Now that Chat has moved to the dock, putting Context back brings the grid to exactly the approved twelve.
- **Knowledge Processing:** the Proposed and Completed tabs are both empty or unconnected. Hide the card's tabs until one of them works.

## What already works well

- **Context Reader** with the container selected: real conversations, message counts, created-work revisions.
- **Provenance** with the container selected: membership, revision, originals, verification.
- **Metadata review**: field-by-field approve and correct, with the source of each proposed value stated.
- **GPS**: a full live dataset, and it is honest about its range.
- **Empty states are honest.** Nothing invents counts. Timeline and Claims say plainly that extraction has not run.

## Suggested order

1. The "Waiting on you" strip (1A). It unblocks the run that has waited 6 days.
2. One shell for Search and Proposals (2A).
3. The empty overview (3A), with Context back in the grid.
4. The quick text fixes (4A, 5A, and the chat title), one small change.
5. The next steps on Sources (6A).

Each one is a separate change for your go-ahead. Nothing in this review has been built.
