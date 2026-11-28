# Search card (Find-7): UI options

> _Byline: Claude Code · Opus 5.5 · 2026-11-10. Draft for Matt — options, nothing built._

**Decided (Matt, 2026-11-10 11:50, refined 12:05): Option D on base B — and the search function lives in BOTH places.** His words (12:05): "It can be. Both. Dedicated search and view with collect and send to studio as well as studio (the old sources tab) has the same search function embedded for its ease." So: (1) a dedicated Search workspace, B's shape (name and meaning lanes with their own counts and Load more, right-hand inspector with every copy, hashes, Open file / Show folder / Open in Container Studio as a link, query and position in the URL), plus the collect-and-send-to-Studio tray (held back until Container Studio can take a list of locations); (2) Container Studio / the old Sources tab embeds the same search function for ease; (3) scoped ugrep (Find-9) is an option within it. One function (Find-5), two doors. The open questions in §5 stand.

Tags, as in `CONTAINER-MODEL.md`: **[ruling]** = Matt's words on the record · **[code]** = read in the file named, today · **[proposal]** = Claude's design, Matt's to change · **[open]** = not decided.

**Method.** The brief asked for several thinking skills, with systems thinking first. What was actually run:

- `think:systems`: the family entry, plus the opening 80–120 lines of the **feedback-loops** and **theory-of-constraints** references (their method, not the full texts). This produced the map in §1.
- `think:decide`: the family entry, plus the opening 60–110 lines of the **reversibility** and **via-negativa** references, applied at micro depth. These shaped the option set and the recommended default in §3–§4.
- Socratic questioning, applied from first principles: the "Asks / Earns" lines on every element.

No skill invocation failed.

**What this doc is for.** Matt's purpose **[ruling 11-09 10:54]**: "So that when I go through intake I can easily find the files I'm fucking looking for, make containers and make and fucking add packages." Find-7's own definition of done (`SEARCH.md`) is narrower: "A search on the live page opens a file."

---

## 0. What the code and docs say today (checked before writing)

The brief was checked against the files. Where they disagree, the disagreement is recorded here. None of these has been resolved.

| # | Finding | Source | Why it matters to the card |
|---|---|---|---|
| C1 | **"Card" vs "workspace".** The approved workspace design says Search is "a persistent destination and full workspace, not a thirteenth summary card", and that compact cards are read-only. The brief and `SEARCH.md` call Find-7 "the Search card". Today's search box (`B2Search`) sits *inside* the Sources compact card and shows 4 rows. | `docs/design/workspace-system/02-workspace-and-components.md` l.19; `04-search-and-data.md` l.8; `unit-workspace/AGENTS.md`; `unit-workspace/b2-search.tsx`, `container-summary.tsx` **[code]** | This is the main fork between the options (§3). |
| C2 | **The approved search design is older than the search rulings.** `04-search-and-data.md` (approved 11-05) asks for match excerpts with highlighting, "Processed" lanes, the Superindex as a source, and "Stage and Accept". The rulings since then say: no parsed text before intake, the Superindex is retiring, and "accept" is a retired word. | `04-search-and-data.md` l.10, 37–45, 55 vs `SEARCH.md` rulings **[ruling 11-09 13:02, 11-10 02:18, 11-09 12:15]** | The options keep its structure (lanes, inspector, coverage, return state) and drop what the rulings removed. |
| C2b | **Find-5 has no DONE note.** The brief says Find-1..5 are built. `SEARCH.md` records Find-1 to Find-4 as done; `search_core.py` exists (byline 2026-11-10), but its live check is not recorded there. | `SEARCH.md`; `app/service/search_core.py` **[code]** | The card builds on Find-5's shape; whether that shape has been checked live is not on record. |
| C3 | **Find-6 is not wired.** Nothing under `workbench/api/app` or `probata/server` imports `search_core.py`. The live route still takes `mode=filename_prefix/filename_substring/contents/hybrid` and returns the old `DiscoveryPage` shape (`id, kind, rel, name, size, has_more, coverage`), not the row shape the card will render. | `runtime/intake_discovery.py` l.113–126 **[code]** | The card is built against the Find-5 row shape. Whatever the card needs that the route lacks has to land in Find-6 first. |
| C4 | **Find-5's rows have no id, no total and no "more" flag.** Find-4 is recorded as returning "the total count" (36,692 for `katrinakinzel`). The Find-5 docstring says "the total is not returned", and the name side stops at `limit`. | `SEARCH.md` Find-4 note; `search_core.py` l.155–157 **[code]** | No option can say "showing 20 of 36,692" until Find-5 or Find-6 returns a total. |
| C5 | **Vector rows show one copy only.** Each vector hit carries an array of locators (1 to 171 per chunk). `search_core` keeps only `locators[0]`. This conflicts with "Every copy is kept and shown." | `search_core.py` l.118–119; receipt `docs/receipts/2026-11-09-b4-vectors-into-surrealdb.md` ("1 to 171 per record") **[code]**; `SEARCH.md` boundaries **[ruling]** | Every option needs all the locators, not just the first. |
| C6 | **Vector hits are chunks, not files.** `fn::vector_search` returns one row per chunk (KNN `<\|100,100\|>`, `LIMIT $limit`) with no grouping by file. A top 20 can be one file twenty times. | `docs/COMPACT-SUMMARY-2026-11-10.md` l.717 (function text) **[code]** | A flat vector list repeats the same file. Some collapsing per file is needed in every option. |
| C7 | **`sha1` can be empty.** r2 rows in the file list carry only `md5` (how many rows lack `sha1` has not been counted). Find-5 returns `sha1` and not `md5`. Find-4's own example (`sms-20250617122400.xml`, 8 copies across r2) is exactly the case where `sha1` is empty. | `SEARCH.md` Find-3 note; `search_core.py` `_NAME_COLUMNS` **[code]** | Grouping by `sha1` would *not* group that example. A missing hash must never be treated as "the same hash". |
| C8 | **The two kinds use different path forms.** Name rows use `path = provider:bucket/key` and `source = provider`. Vector rows use `path = relative_path` (relative to one vault key) and `source = source_id`. | `search_core.py` l.124–129, 194–199; B4 receipt l.21 **[code]** | The same file can show two different locations depending on how it was found, and the vector form cannot be opened directly. This needs fixing in Find-6, not in the card. |
| C9 | **"Both" fails as one.** If either side raises, `search(kind="both")` raises and the vector results are lost along with the name results. "Both" also waits for the slower side: the name scan takes 3.7–5.1 s, vectors 0.4 s warm. | `search_core.py` l.225–231; `SEARCH.md` Find-2/Find-4 timings **[code]** | The approved design says to "continue useful lanes independently". The card can do that itself by sending `kind=vectors` and `kind=names` as two requests. |
| C10 | **No route found to open a file.** No route under `workbench/api/app/runtime` opens an arbitrary `provider:bucket/key` (the rest of the Platform API was not searched). `presigned_get` exists as a helper. Container Studio's raw-bytes route needs a package id. | `repo/object_store_client.py` l.268; `studio-client.ts` `studioPackageRawUrl` **[code]** | "Opens a file" is Find-7's own done-when. Every option's cost includes this route. What "open" shows is Matt's call (§5). |
| C11 | **Container Studio cannot take a search hit.** Membership edits take only saved enumeration `entry_id`s or saved proposals. The `Decision` docstring says "never client-authored source coordinates". Enumeration needs `root_id` + `subpath` on a directory Container Studio can reach. | `ContainerStudio/.../membership_api.py` l.20–91, 152–163 **[code]** | The hand-off can only be a **link** that carries the file's location. Container Studio has to turn that into a scoped enumeration or scan. That receiving side is Container Studio work, after Find-7 **[ruling 11-10 08:37 "Search first, then this"]**. |
| C12 | **No code donor for Search.** `docs/DONORS.md` has no row for Search. The approved design's donor list names **Cloudscape split view / details hub** as a reference for "Sources/Search", possibly combined with Dremio, and repeats that compact cards stay read-only. | `docs/DONORS.md`; `docs/design/workspace-system/05-donors.md` l.44 | Options B to D follow the split-view pattern (list plus inspector) as a *reference* (idea only), on the approved chrome: workspace tokens, Glide Data Grid, the Inspector anatomy from `02-…`. Calling it anything more than a reference, or choosing a code donor, is Matt's call. |
| C12b | **"Show folder" reads the retiring store.** The discovery tree route (`/api/intake/discovery/tree`) reads `si.si_intake_catalog_fs_20260917` in PostgreSQL. Find-6's done-when is "no read of … PostgreSQL `si`". | `app/service/intake_discovery.py` l.30 **[code]**; `SEARCH.md` Find-6 | A "Show folder" action is not free. It needs a folder listing over the Unity file list (a prefix scan of `casevault.index.files`), or it has to wait. |
| C16 | **The file list covers the whole bucket.** It includes `db_backups`, `server_archives`, `superindex` and the other root prefixes. Two rulings pull against each other here: "Case search never includes Docstore or development material", and "A folder or path never hides … a file". | `SEARCH.md` Find-3 and boundaries; root `AGENTS.md` (eight root folders) | No option filters by prefix. Whether database dumps and server archives belong in case search is Matt's call (§5). |
| C13 | **Grep mode returns lines of text.** (Where grep would attach is worked out in Option B only; the other options would take the same scoped button.) Find-9 returns "matching files and lines", and through ugrep's `--filter` that includes converted PDF/docx text. That sits against "no parsed text shown" before intake. Grep also requires a bounded scope, so it is not a free-text kind like the other two. | `SEARCH.md` Find-9 **[ruling 11-10 09:48, 09:51]** | No option draws a dead "Grep" toggle. Each option shows where grep would attach once it exists, and whether lines may be shown is left open (§5). |
| C14 | **No route returns the coverage numbers.** 5,797 and 2,454,452 appear only in docs. A live count of the vector table takes more than five minutes. | `SEARCH.md` "Speed" **[code]** | Hard-coding them would drift after Find-8 or the re-embed. They have to come from a recorded count served by a route (§3, coverage). |
| C15 | **The design baseline's heading uses a retired word.** The approved PNG's heading is "Unit Workspace". | `02-…` l.31; `approved-workspace.png` | Out of scope for Find-7; noted so nobody copies it into Search. |

---

## 1. The search loop as a system (systems thinking)

### Stocks (things that accumulate)

| Stock | Size today | Who changes it |
|---|---|---|
| Files listed in Unity (`casevault.index.files`) | 2,454,452 rows; 738,773 unique by SHA-1 among B2 rows | The Find-3 load job (one writer) **[code]** |
| Files reachable by meaning (have vectors) | 5,797 files / 447,730 chunks | Find-8 or the re-embed **[ruling 11-10 04:29–04:37]** |
| Files found but not yet in a container | Today they live in Matt's head, a notes file or a re-run search | Nobody holds them **[observation]** |
| Containers, and packages inside them | Not re-counted for this doc (a dated note of 11-09 recorded 0 created containers and 1,312 `cs_package` rows) | Container Studio only **[ruling 11-09 12:40]** |
| Matt's attention per session | Finite, and the scarcest of all | — |

### Flows

1. **Query → results.** Paced by latency: names 3.7–5.1 s (a full scan), vectors 0.4 s warm and 3.6–4.5 s cold.
2. **Results → opened.** Checking that it is the right file. Today there is no open route (C10).
3. **Opened → hand-off.** A link into Container Studio (C11).
4. **Hand-off → membership.** Done by Container Studio, never by search.
5. **Membership → next query.** Matt searches again for the next file that belongs with it.

### Feedback loops

- **B1, refinement (balancing).** The gap between what Matt wants and what he sees leads him to rewrite the query, which brings new results. The delay in this loop is search latency plus the time to scan rows. Long delays mean fewer refinements and earlier giving up.
  - *Leverage:* show the fast lane (vectors) as soon as it answers, without waiting for the name scan (C9). Keep the query editable in place.
- **B2, verification (balancing).** "Is this the right file?" is answered by opening it, which settles the doubt. Every extra click to open raises the cost of this loop, and Matt verifies less.
  - *Leverage:* open is one action on the row.
- **R1, trust in meaning search (reinforcing, either direction).**
  - Downward: a meaning search misses a file that exists. If Matt reads that miss as "not there" rather than "not covered", he stops trusting meaning search, uses names only, and stops asking for Find-8. The vector lane then stays small.
  - Upward: the coverage line is visible, so a miss reads as "not covered", trust holds, Find-8 gets done, and coverage grows.
  - *Leverage:* the coverage statement next to the meaning results (§3).
- **R2, lost context (reinforcing, harmful).** Each trip to open a file or to Container Studio loses the query and position. Searching again costs more each time and fatigue builds. The approved design already demands that query, filters and position are restored on return (`04-…` l.14, 59).
  - *Leverage:* query and kind live in the URL.
- **Copies flood the list (attention drain).** The B2 listing has 2,454,452 rows and 738,773 unique SHA-1s. That is roughly three rows per content, but only as a rough figure, because rows without a `sha1` are in the first number and not the second. Find-4's own example returned 8 copies of one file. A flat list of names is often the same file again. Hiding copies is forbidden **[ruling]**, so the list has to *link* them, not drop them.

### Where the constraint is (theory of constraints)

- **For the purpose** (find, then containers, then packages), the binding constraint is downstream of search. Container Studio cannot yet take a found file (C11). Polishing the card past "find it and open it" raises nothing until that link exists.
- **For Find-7's own done-when**, the constraint is the missing open route (C10).
- **Inside the card**, the constraint is Matt's attention when scanning rows, not query speed. The design levers that serve it: collapsing chunks into files (C6), linking copies (C7), and a coverage line that stops misreads.

### Where the card sits

The card sits on the boundary between the index stocks (Unity list, vectors) and the membership stocks (containers, packages). It reads the first and changes nothing.

It has exactly two outflows:

- **open** (into verification)
- **hand-off link** (into Container Studio)

Anything that writes is out of bounds **[ruling: "It changes nothing"]**.

```
 words ──► [Search card] ──► rows ──► open ──► "right file?" ──┐
   ▲         │  reads: Unity file list, propria.index          │yes
   │         │  writes: nothing                                ▼
   └── B1 ◄──┘                                   link ──► Container Studio
   (rewrite query)                                          (membership, revisions)
   ▲                                                               │
   └──────────── R2: return with query intact ◄────────────────────┘
```

---

## 2. Rules every option keeps (Socratic pass)

Each element of the card has to answer two questions:

- **Asks:** what is Matt asking at that moment?
- **Earns:** what does the element earn on screen?

If it earns nothing, it is not drawn.

| Element | Asks | Earns | Rule |
|---|---|---|---|
| Query box | "Find X" | Everything | Kept. The query is in the URL so it survives a trip out and back. **[proposal]** |
| Kind control: **Names**, **Meaning**, **Both** | "Do I know what it's called, or what it's about?" | Speed and honesty: names cover every file, meaning covers 5,797 | Three visible segments, no dropdown (`02-…` "Segmented view control"). **Grep is not drawn** until Find-9 exists (C13). **[proposal]** |
| Coverage line | "If it's not here, is it really not anywhere?" | Stops R1's downward spiral | Next to the meaning results: "Meaning search covers **5,797** of **2,454,452** files." Numbers come from a route (C14), never typed into the UI. **[proposal]** |
| Distance number | "How close is this?" | Little. Distances only mean something relative to each other, and the re-embed will change the scale | Show the raw distance with "lower is closer", or the rank only. Never a percentage, a bar or a threshold. Never compared with name rows, which have no score (`04-…` l.49). **[proposal]** |
| Location | "Where is it?" | The core answer | Full `provider:bucket/key`, never shortened in a way that hides `_quarantine` or `_backup`. A folder never down-ranks a row **[ruling 11-05 11:41]**. |
| Copies | "Is this the same as that other one?" | Fewer re-reads of the same file | Linked, never dropped. A row whose hash appears on other rows says "N copies". Rows without a hash are never grouped with each other (C7). **[proposal]** |
| Size, media type | "Is it the 40 MB export or the 2 KB stub?" | A quick sanity check | Shown. Media type is a label, never an exclusion **[ruling 10-31]**. |
| Text from inside the file | — | **Not allowed before intake** | Not shown **[ruling 11-09 13:02]**. That includes the chunk's characters. A vector row may say *which part* matched ("chunk 12"), but this doc does not propose even that. |
| Hand-off | "Put this in a container" | The purpose | A link to Container Studio carrying the location. The card never writes membership **[ruling]**. Label: **Open in Container Studio**. |

**Wording check.** None of these words appear in any label proposed here: unit, accept, seal, kit, mark, pick. Detector output, wherever it shows, is called "candidates".

---

## 3. The options

Every option assumes the same backend work. It is listed once here and not counted again inside each option's cost.

**Shared backend (Find-6 and the open route).** All **[proposal]**.

- The route calls `search_core.search`.
- Vector rows carry **all** locators, collapsed to one row per file, with the closest distance and the number of matching chunks (C5, C6).
- Both kinds use the **same location form**, `provider:bucket/key` (C8).
- Rows carry `md5` as well as `sha1` (C7) and a stable row id (the Find-3 `file_id` where known) (C4).
- Name rows return a **total**, or at least "more than N" (C4).
- A small coverage read: recorded counts plus the date they were taken (C14).
- One **open** route, by location, read-only, that streams the bytes or redirects to a short-lived signed URL. It works for B2, and for R2 too if r2 rows are to open (C10).
- **For B, C and D (not A):**
  - **Copies by hash:** a lookup that, given a `sha1` or `md5`, returns every location in the whole file list, not just the page shown. Without it, the copies count and the inspector's "every location" would only cover the rows already on screen.
  - **Paging:** for "Load more". `search_core` has none; the name side stops at `limit`.
  - **More meaning hits:** the vector function is fixed at K 100 chunks, so "Load more" on the meaning lane can't go past those 100 without changing the function.
  - **A folder listing over the Unity file list:** for "Show folder" (C12b).

### Option A: Search box in the Sources card (smallest)

**What it looks like.** It replaces today's `B2Search` in place, inside the Sources compact card:

- The query box with the **Names / Meaning / Both** segments under it.
- At most 5 rows. Each row shows:
  - an icon (file or folder)
  - the filename in bold
  - the location on a second muted line, clipped from the left so the tail of the path stays readable, with the full path on hover
  - size
  - a tag, **Name** or **Meaning**; Meaning rows also show the distance
- One line under the rows: "Showing 5 of 36,692 by name · Meaning covers 5,797 of 2,454,452 files".
- Clicking a row's filename **opens the file** in a new tab. A small icon on the row is the **Open in Container Studio** link.
- Copies are a plain "3 copies" count with no expansion.

**Question it answers best.** "Quick: does a file called X exist, and where?"

**Trade-offs.**

- It is the cheapest option and reuses the existing card and CSS.
- Five rows cannot carry a 36,692-match result or a file's eight copies, so B1 (refinement) runs on very little.
- It contradicts the approved baseline (C1): search inside a summary card, and compact cards are read-only. That conflict already exists in `B2Search` today.
- Returning from Container Studio drops you back on the Workspace overview, not on your results (R2).

**Cost.** About one component swap (~150 lines of TSX), plus the shared backend. Reversible within a day.

**Kinds, coverage, copies, scores, hand-off:**

- **Kinds:** segments; Both sends two requests and fills as each answers.
- **Coverage:** one line.
- **Copies:** a count only.
- **Scores:** raw distance on Meaning rows.
- **Hand-off:** an icon link per row.

### Option B: Search workspace with two lanes and an inspector (recommended default)

**What it looks like.** The sidebar's **Search** destination, which the approved PNG already has, opens a full-width workspace inside the shell.

- **Top bar:** the query box, the **Names / Meaning / Both** segments and a running/cancel state.
- **Main area, Both selected:** two **lanes stacked**, each with its own header, count and error state:
  - **By name or path, all 2,454,452 files.** A Glide grid with columns: filename, location (full `provider:bucket/key`), size, media type, copies. Ordered by the server's order, with no fake ranking.
  - **By meaning, 5,797 of 2,454,452 files.** The same columns plus **distance** (lower is closer) and **chunks matched**, ordered by distance.
  - Each lane shows "N shown of M" and **Load more**.
  - A failure in one lane shows its own error ("Names unavailable: <the server's message naming the setting>"); the other lane stays.
  - Names or Meaning alone show that lane only.
- **Right inspector:** opens when a row is selected and keeps the selection while you scroll. It shows:
  - the filename
  - **every location** of that content (all copies, each its own line, none hidden by its folder)
  - size, media type, `sha1` and `md5` (each shown as "not recorded" when missing)
  - for meaning hits, the distance and how many chunks matched
- **Inspector actions** are written out as buttons, not hidden in a menu:
  - **Open file**: opens this copy
  - **Show folder**: the discovery tree at this location
  - **Open in Container Studio**: a link carrying `provider`, `bucket`, folder, key and hash; it changes nothing here
- **Copies in the grid:** the "copies" column reads "3". Clicking it filters the name lane to that hash and shows a chip ("Same content as `IMG_3284.HEIC`") that you clear to go back.
- **Return:** the query, kind, lane positions and selected row live in the URL. Coming back from Container Studio or from an opened file lands exactly where you were. The Sources card's existing box becomes an entry point: Enter there opens this workspace with the query filled in.

**Question it answers best.** "Which of these is the file I want, where are all its copies, and is it the right one?" That is the verify-then-hand-off loop (B2).

**Trade-offs.**

- It matches the approved baseline (C1) and the lane model in `04-…`, minus the parts the rulings removed (C2).
- The two lanes never mix scores (C9).
- Coverage sits in the meaning lane's own header, where the misread would happen (R1).
- It costs more than A.
- The two stacked lanes take vertical space. Side-by-side lanes are a variant if Matt prefers.

**Cost.** A route and page in TanStack Router, two Glide grids, the inspector and URL state: roughly 500–800 lines of TSX/CSS on existing components (a guess, not measured). On top of that, the shared backend, including the B-only items: copies by hash, paging and a folder listing. Reversible: one route that can be removed.

**Kinds, coverage, copies, scores, hand-off:**

- **Kinds:** segments; two independent requests.
- **Coverage:** the lane header, from a route.
- **Copies:** a flat list with a linked "copies" filter; every copy is a row.
- **Scores:** raw distance, meaning lane only.
- **Hand-off:** an inspector button (a link).

**Grep, once Find-9 exists.** A **Search inside this folder** button in the inspector, whose scope is the selected row's folder. It is never a fourth free-text segment, because grep refuses an unscoped run.

### Option C: Workspace grouped by content, file-first

**What it looks like.** The same shell and inspector as B, but the main list has **one row per content**, not per location:

- Content is keyed by `sha1`, else `md5`.
- A row with no hash stands alone, labelled "no hash recorded".
- A group row shows the filename (the most common name among its copies), "8 copies", size and media type, and for meaning hits the closest distance.
- Expanding a group lists every copy's location inline, each with its own **Open file**.
- The two kinds can share one list, with a **Found by: name / meaning / both** column instead of separate lanes.

**Question it answers best.** "What *distinct* files match?" This cuts the copy flood the most (attention constraint).

**Trade-offs.**

- Best for scanning.
- Highest risk against "every copy shown": copies are shown, but one click deep, and a collapsed group can read as "one file".
- Grouping depends on hash coverage. The r2 rows (md5 only) and any rows with no hash at all make groups inconsistent (C7).
- A combined list invites comparing name matches against meaning distances, which the approved design forbids (`04-…` l.49), so it needs a careful sort rule. Proposed: meaning groups by distance first, then name-only groups in server order.
- Needs the server to group across the **whole** match set, not just the page shown, or counts lie. For the name side that means returning totals per hash: more backend.

**Cost.** B's front end, plus grouped expansion and the combined sort. On the backend, B's copies-by-hash lookup becomes grouping of the *whole* match set by hash before paging. That is a bigger step than B's lookup, but the same kind of work. The most expensive option. Reversible.

**Kinds, coverage, copies, scores, hand-off:**

- **Kinds:** segments; one merged list.
- **Coverage:** a line above the list.
- **Copies:** grouped by hash; rows without a hash never grouped.
- **Scores:** distance on groups that came from meaning.
- **Hand-off:** per group (whole content) or per copy.

### Option D: B or C plus a "found files" tray

**What it looks like.** Option B (or C) plus a slim tray along the bottom edge:

- Each row and inspector has **Add to tray**.
- The tray lists the files collected across *several* searches: filename, location, a remove ×.
- The tray has one action, **Open in Container Studio with these N files**, which carries the list as the hand-off.
- The tray lives in the browser (and the URL, if short) and is *not* membership. Its header says so: "Not in a container. Container Studio decides."

**Question it answers best.** "I'm collecting the eleven files that make up one export from four different searches." That is the "search again" loop (stock: *found but not yet in a container*).

**Trade-offs.**

- It is the only option that gives the "found, not yet placed" stock a home. Today it has none (§1).
- It looks a lot like membership, which is exactly the boundary search must not cross **[ruling]**.
- It is only useful if Container Studio can take a **list** of locations, and today it takes neither one location nor many (C11).
- Browser storage is not durable, so a tray can vanish.

**Cost.** B or C, plus the tray component and its state, plus a Container Studio endpoint that takes a list of locations (Container Studio work, not search). Do not build it before Container Studio can receive it (via negativa).

**Kinds, coverage, copies, scores:** as in B or C. **Hand-off:** a batch link from the tray.

---

## 4. Recommended default: B

Recommended: **Option B, two lanes and an inspector, built as the Search destination**, with the Sources card's box kept as its entry point.

B is the smallest shape that both opens a file (Find-7's done-when) and fits what Matt does with results: scan many rows, see every copy, open one, go to Container Studio and come back with the query intact. A is cheaper but gives five rows and no way back. C hides copies one click deep, behind a hash the r2 rows don't have. D sends a list that Container Studio cannot yet receive. B is reversible, and C's grouping or D's tray can be added on top later.

In more detail:

- It is the smallest shape that both meets Find-7's done-when (a search on the live page opens a file) and fits what Matt actually does with results: scan many rows, check the copies, open one, then go to Container Studio and come back.
- A meets the done-when but leaves Matt five rows and no way back (R2). It also repeats the conflict with the approved baseline (C1).
- C pays for grouping on a hash that r2 rows don't have (C7), at the price of putting copies one click deep.
- D is a good idea held back by Container Studio, which cannot receive what it would send (C11).

B is a two-way door: one route, built on existing components. C's grouping or D's tray can be added on top later without undoing anything.

The parts of B that matter most come from the systems map:

- independent lanes, so the fast one shows first and a failed one doesn't blank the other
- coverage stated where the misread happens
- every copy listed in the inspector
- query and position kept in the URL

The hand-off is a link and nothing more until Container Studio can take a location.

---

## 5. Open questions for Matt

1. **Card or workspace?** The approved design says Search is a full workspace, not a summary card; the Find-7 row says "the Search card" (C1). B treats "card" as "the Search screen". Is that what you meant, or do you want it inside the Sources card (A)?
2. **What does "open a file" show?** Choices:
   - (a) the raw file in a new browser tab: PDFs, images and text display, others download
   - (b) download only
   - (c) the folder it sits in

   B offers (a) and (c).
3. **Copies:** a flat list with every copy as its own row, linked by a copies filter (B), or grouped by content with copies one click deep (C)?
4. **Distance:** show the raw number (B), the rank only, or nothing?
5. **Grep lines (Find-9):** grep returns matching lines, and through its converters that includes text from PDFs and Word files. Does showing a matched line count as "parsed text" under the no-text rule before intake? If yes, grep would show only which files matched.
6. **R2 files:** should r2 rows open too? That needs R2 credentials on the open route.
7. **The hand-off target:** Container Studio enumerates folders it can reach (`root_id` + `subpath`). Is the B2 drive reachable as such a root, or does Container Studio need a new way to take a B2 location? This is Container Studio work after Find-7, but it decides what the link can carry.
8. **The tray (D):** wanted later, once Container Studio can take a list?
9. **Whole-bucket results:** the file list covers every root prefix, including `db_backups`, `server_archives` and `superindex` (C16). Should those show in case search like everything else, or are they the "development material" that case search leaves out?
10. **"Show folder":** worth the folder listing over the Unity file list now (C12b), or later?

## 6. Not part of this

Building any option. Find-6's backend changes (listed in §3 so they are not forgotten). Container Studio's receiving side. Find-8, Find-9 and search after intake.
