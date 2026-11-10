# CS0: what Matt decided for Container Studio, laid against the code

> _Byline: Claude Code · Sonnet · 2026-11-10_

**Read-only.** No code, data or setting was changed. Code lines are read at `63cc70dfe` (the import, 2026-11-04) and at `main` `106ad3a7e` (Container Studio files are unchanged since `0c2b60059`, so the line numbers hold). Eight Container Studio files carry uncommitted edits by other sessions (`api.py`, `engine.py`, `workspace.py`, `sms_sets.py`, `detectors/sms_backup.py`, `detectors/snapchat.py`, two detector tests). I read `main` with `git show HEAD:`, never the working tree, and did not touch them.

## How to read this

Every claim carries a tag for how I know it and how strong the source is.

| Tag | Meaning |
|---|---|
| **M** | Matt's own words: an Engram `user` message, a Codex `user` message, or his Claude Code message copied into `conv_PYclv`. Quoted exactly. |
| **R** | A record of Matt written by an agent: Engram `assistant` notes, `AGENTS.md`, `PLAN.html`, the 10-31 handoff, `CHUNKS.md`, the external transcript. Not his words. |
| **C** | A claim made inside code: a docstring or commit message (for example "owner 11-05 07:48"). |
| **code** | I read the function body. |
| **NF** | Not found in anything I opened. Never read as "decided". |

Engram ids (short → full): `3GuE0` = `conv_3GuE0cMfI1gO9mzazDBOd`; `W8cOy` = `conv_W8cOyDix_IfNtuinRn0Fh`; `mwGO5` = `conv_mwGO50xrdcV7DCoYiCuJ5`; `bhltK` = `conv_bhltK4MQD4UVQZ4d5TMb7`; `PYclv` = `conv_PYclv8zPlfu5CeiqIwxEr`; `LIAW0` = `conv_LIAW0tr3UuqP0gOifEKEg`; `w2J0C` = `conv_w2J0CGv3wpm-W0uaH9Mra`; `ijQJ3` = `conv_ijQJ3txhfp5dMcu3t5Sov`; `GXOsZ` = `conv_GXOsZumYA-145Z3JTo28v`; `JpvFM` = `conv_JpvFMxKUh2_pA0GJW-ivq`. Times are EST. Codex rollouts stamp UTC (checked: thread `01a1ac07`'s file name says it started 09:05 local, and its owner lines begin at 14:49Z, which fits UTC with EST = UTC−5), so "14:49Z" = 09:49 EST. The Codex lines stamped 03:26–04:28Z in `01a1a9be` are replayed history and are not dated here. Codex threads: `01a1a9be` = orchestrator, `01a1ac07` = Sources UI, `01a1ac26` = membership backend.

### Sources I opened, and those I did not

- **Opened in full:** Docstore `document:g3dad9986rrea60csrb9` (10-31 handoff), `document:d0l1zdk0axmnydy5c36k` (v0.1.0 receipt), `document:97atr2i0ludwchfis66u` (v0.3 handoff); Engram `3GuE0`, `W8cOy`, `mwGO5`, `bhltK`, `PYclv`, `LIAW0`, `w2J0C`, `ijQJ3`, `GXOsZ`, `qLhn3` (Delta, unrelated), first ten messages of `JpvFM` (Workbench redesign; nothing on Container Studio logic in them); `PLAN.html`; ADR-0101; `docs/DONORS.md`; root `AGENTS.md` "Product ownership"; `CHUNKS.md`; the external transcript; C1 receipt and hand-over; D9 review; `DETECTOR-AUDIT-2026-11-04.md`; `MEMBERSHIP-API-CONTRACT-2026-11-05.md`; sibling notes `c1-step0-tables.md` and `cs-local-2026-11-04-desktop-diff-and-state.md`.
- **Opened in part:** `SOURCES-WORKFLOW-PLAN-2026-11-05.md` (owner lines by search only); `SMS-DEVICE-GROUPING-PROPOSAL-2026-11-05.md` (owner lines by search only); `C4-ACCEPT-PROPOSAL.html` (first 2,600 characters); Container Studio's own `README.md`, `docs/UI.md`, `docs/ARCHITECTURE.md` (first 45 lines), `LOCAL-RUN.md` (headings only).
- **Codex:** only the owner's lines from threads `01a1a9be`, `01a1ac07`, `01a1ac26`. Not read: the other Codex threads, the Codex agents' own replies, `MEMBERSHIP-SOURCES-FINDINGS`, `SOURCES-APPROVED-SLICE-BRIEF`, the rest of the `unity-duckdb-surreal-buildkit-20261104` folder.
- **Docstore search** for "container studio" and "membership": domains `consignatio` and `intake` only. Nothing newer than the three handoffs came back (hits were unrelated Intake and Xplorer notes). Other domains not searched.
- **Not found / not opened:** a C2 receipt (none exists in `docs/receipts/`); Matt's verbatim words for the "settled package-detection rule" and the "files-not-records decision" that `3GuE0` and `mwGO5` cite; the Container Studio `HANDOFF.md`, `SOURCE_PATTERNS.md`, `PLUGINS.md`, `CAPABILITIES.md`, `ACCEPTANCE_TESTS.md`, `DATABASE_MODES.md`, `SECURITY.md`; the web UI code (`web/`, the Workbench `AssemblyPane`, `useStudioAssembly`); the diffs of `cli.py` and `storage.py`; function bodies of `home.py`, `placement.py`, `preview.py`, `handlers.py`, `takeout_sets.py`, `sms_sets.py`, `sms_backup.py`, `ai_chat.py` (docstrings and outlines only).
- Matt's 18:38–18:52 and 00:51–00:56 lines are from `PYclv`, where the orchestrator copied them by script from its session transcript (its own statement, `PYclv` #1). I did not check them against that transcript.

---

## 1. What was decided, one row per topic

### 1.1 What a container is

| Source | Record | Tag |
|---|---|---|
| `W8cOy` 12:50 | "Containers contain all of their associated packages." | M |
| `W8cOy` 12:50 (cleaned) | "Often, all of the packages we want to keep are contained within one export. But a container could just be a collection of surveillance videos, or a collection of phone-call audio." | M |
| `PYclv` 15:15 | "Because realistically the container should be the full data set." | M |
| Codex `01a1a9be` 14:15Z | "I remember that a directory might be a container. And may contain multiple packages. Within it, all of which need to be selected as well as the ability to. Not select an individual item that is not a package or belong in the container. And move that." | M |
| Codex `01a1a9be` 14:17Z | "There's also the possibility that a directory isn't the container at all. And then a container needs to be selected or created while selecting individual packages within that directory to be added to said selected container." | M |
| Codex `01a1ac07` 14:49Z | "A folder is not automatically a container." | M |
| `PYclv` 18:38–18:40 | "THERE SHOULD BE NO APPROCVED CREATED CONTAINTERS" … "I said there should be no approved or created containers. None whatsoever. None have been approved. None have been created." … "A detector is not a fucking container, is it?" … 18:41 "Now you have the idea idea. Make the code fucking match." | M |
| 10-31 handoff | Container is "the entire LOGICAL GROUP of associated originals, archives, uncompressed trees, and sibling representations, even across folders; never equate container with ZIP by default." Phone set = `+number.zip`, `.txt`, `.pdf` and the `- Contact` folder as one container. | R |
| ADR-0101 §1 (10-30) | "one export as it arrived … kept intact and never split." | R, **older**; `AGENTS.md` Product ownership says the 11-09 12:48–12:50 rulings supersede it |
| External transcript | "A top-level logical dataset … Not necessarily an export. No subcontainers." | R (the other assistant's reading; Part 2 confirmation covers four rows and not this one). Matt's words for "no subcontainers": **NF** |

**Where records disagree:** ADR-0101 §1 ("one export") against `W8cOy` 12:50 ("a collection"). The 11-09 12:50 statement is newer and is Matt's own words; it wins.

### 1.2 What a package is

| Source | Record | Tag |
|---|---|---|
| `W8cOy` 12:47 | "That there I have to stop you. Packages need to move. As package." | M |
| `W8cOy` 12:48 | "The entire point of this is just to make sure. Files that depend on other files that are in a structure don't get ripped apart and shredded like they have in the past." | M |
| `W8cOy` 12:49 | "As well as to label and classify them and figure out what the fuck is relevant." / "And reassemble. Packages that have been previously destroyed and apart." | M |
| `PYclv` 18:52 | "FILES/DIR AS PACKAGES PACKAGES INTO CONTAINERS" … "To make sure, because we've went over it a dozen times. It's ended [in] the container studio code. We've corrected it five times today. Be sure you fucking got it." | M |
| Codex `01a1ac26` 14:48Z | On a shared JSON file or archive: "That won't be a thing. If that's the case and it belongs in the container. For the data we have, I don't think that's gonna be an issue. Don't focus on it." | M |
| 10-31 handoff | Package = "individual identifiable content unit INSIDE a container, ranging from full archive/file to thread file group to a JSON record subset"; Snapchat: "package points into shared chat_history.json at per-username record level without rewriting the source." | R |
| ADR-0101 §1 and its 11-04 amendment | Package = group of files that hold one related set of data; may be "files, ZIP entries, or a record range inside a shared JSON". | R |
| `AGENTS.md` Product ownership | Packages keep dependent files together, label and classify, sort out relevance, reassemble. | R (copies the M lines above) |
| External transcript | "The defining boundary is physical files and their dependencies, not records inside the files. An SMS XML must not be split into packages for every phone number." | R, other assistant's reading. Matt's words for it: **NF** |

**Where records disagree (open, not resolved here):**
- Record-range packages: allowed by the 10-31 handoff and the ADR amendment (older, R); the 11-09 transcript reads "physical files, not records inside the files" (newer, R, other assistant); the only 11-09 words of Matt's are "FILES/DIR AS PACKAGES PACKAGES INTO CONTAINERS", which do not say either way.
- Matt, relayed 11-05 22:21 in `sms_sets.py` and the SMS proposal (C/R): "same device, same file type, same person: one container." That is about containers, not packages.

### 1.3 Detection: what a detector may and may not do

| Source | Record | Tag |
|---|---|---|
| `3GuE0` 11:49 | "Correct, with proper modular fucking detectors." (Assistant note: "detectors/schemas highly modular, easily swapped in/out, new ones addable (reaffirms the settled package-detection rule)". The rule it calls settled: **NF**.) | M for the first line; R for the gloss |
| `PYclv` 18:42 | "Make those into candidates. If it's still relevant if the. Detectors detected them properly, but some of them have done ass wrong and the package detection was very wrong. Because the fucking computer studio [Container Studio] is not properly Implemented." | M |
| `PYclv` 18:42 | "So since you have to rewrite all of the detectors because they were not properly imported. Probably just get rid of that fucking dB DATA" | M |
| `3GuE0` 13:36 | "we have not discussed extraction, normalization or named-entity recognition. None of that has happened yet. … It happens through the SBV-derived Go engine, and it will call a container listing for data to view, then process." | M |
| 10-31 handoff | Detector contract: "probe fingerprint, identity signals, source-container grouping, package candidates, index expected members, representations, attachment resolver, cross-version comparator, fixture validator. Must provide evidence and confidence; no writes to originals." "Manual explicit detector selection not overridden, automatic classification only proposals until scoped approval, never global new rule." | R |
| External transcript | "Structure identification during assembly, not record-level parsing or normalization." | R |
| `DETECTOR-AUDIT` byline | Matt, 11-04 20:04: "a lot of the detectors are broke"; 11-05: "make sure each thing can be detected"; 11-05: no Autopsy provider. | R (quotes inside an agent document) |

### 1.4 How files are picked, and what is selected by default

| Source | Record | Tag |
|---|---|---|
| `mwGO5` 10:54 | "I just want all of the files searchable and indexed. I don't really fucking care how. … So that when I go through intake I can easily find the files I'm fucking looking for, make containers and make and fucking add packages and then fucking move it into God damn intake into the platform and then work it from the platform." | M |
| `PYclv` 15:01 | "That's half of it. the other half. Would be the file system on B-2 drip. By a. Index based search. And file system search, but yeah, search." | M |
| `PYclv` 18:43 | "Sources is where we create the consumers [containers]. So I get to see data at the top. That I can search for utilizing the search tool. And then I can see. A little space where I can create a container. Make sure the packages are right preview files." | M |
| Codex `01a1ac07` 14:49Z | "I want checkboxes to select individual files and folders, then use the right pane to decide what belongs together, what stays out, and what moves where." | M |
| Codex `01a1a9be` 14:06Z | "a filter shouldn't be One option or the other. There should be check boxes so it can be any combination of the options." | M |
| Codex `01a1a9be` 14:11Z | "Some some directories are going to have items that need to be moved out, or just need to stay where they're at and they don't belong or something. There needs to be some kind of workflow for that." | M |
| `PYclv` 00:51–00:52 | "Why the fuck don't you just pull the container studio code in fucking hole [whole]? The logic was there. The fucking picking was there. The. Fucking decisions were there." … "Less the web UI and more the fucking logic" … "And the detectors." … "The views and what gets selected?" | M |
| Default selection | 10-31 handoff: "No bulk auto-keep. Group chat requires explicit thread-level override." `PLAN.html` §2: "Nothing is kept automatically." Codex plan (`SOURCES-WORKFLOW-PLAN` line 85): detector suggestions "may arrive preselected as a clearly labeled proposal … must not silently commit membership." | R. Matt's own words on the default: **NF** |

### 1.5 What the views show

| Source | Record | Tag |
|---|---|---|
| Codex `01a1a9be` 14:03Z | "I said I wanted a better viewer so I could actually see the files, maybe even preview the files and you give me less views." / "I have to choose between seeing files and folders or files and archives. I can't just fucking see everything." | M |
| `W8cOy` 11:01 | "I want to be able to see everything that's in that quote unquote container. From the beginning." | M |
| `PYclv` 15:10 | "I just want to be able to view. Containers and work within them. Keep containers together. Keep the packages together inside the containers. That's what I want." | M |
| `bhltK` (stamped 14:54Z = 09:54 EST) | "I assume that'll be a catalog listing." / "Containing. Anything within that? Container. Including derived works that are stored in surreal FS." | M |
| `PYclv` 18:44 | "See a list of the existing fucking. Containers worker in [work in] a container." | M |
| Codex `01a1ac07` 15:18Z | "obviously not editable in. Card forming edits have to be expanded." (about the condensed card) | M |
| `PLAN.html` D8, D11 | Space = type folder, folder = container, virtual dataset = package; one surface, the Sources card. | R. D8's last term is replaced by `PYclv` 15:15 ("the container should be the full data set"); `DONORS.md` records the replacement. |

### 1.6 How membership is recorded and revised

| Source | Record | Tag |
|---|---|---|
| Codex `01a1ac07` 15:53Z | "Stage and accept comes before saving. And the saving and move can come days or steps or. You know, way later. It needs to be mostly committed once it gets accepted, but it doesn't get saved and moved. … Until later, in a completely different step." | M (the word "accept" was retired 11-09, below) |
| `3GuE0` 12:43 | "UNIT AND ACCEPT AND SEAL ARE DEPRECATED TERMS" (and 12:15, on the old name for this app: "There's no such thing as kit.") | M |
| Codex `01a1ac26` 15:01Z | "Once you have all the necessary plans, begin coding." | M |
| `W8cOy` 12:44–12:46 (cleaned) | "Nothing is permanently locked. It's workable from the beginning, even before the package is moved." / "…there needs to be no hard-coded logic rejecting moves and complicating everything. Keep it fucking simple." | M |
| Codex membership contract (11-05) | Revisioned, immutable membership snapshots; a package has one owning container; reassignment is explicit; a rescan cannot overwrite an accepted definition; "`removed` means absent from that detector definition, not absent from disk". | R (the Codex agent's design, written under Matt's "begin coding") |
| 11-09 12:40 confirmation (pasted by Matt) | "Container Studio governs membership decisions and revisions. Unity Catalog governs registration and placement." | R (Matt pasted the external answer as his confirmation; `AGENTS.md` copies it) |
| External transcript | "accepted membership is versioned. Later rescans must not silently replace those decisions." | R, other assistant; not among the four confirmed rows |

### 1.7 Reassembly

| Source | Record | Tag |
|---|---|---|
| `W8cOy` 12:49 | "And reassemble. Packages that have been previously destroyed and apart." (cleaned: "to reassemble packages that were previously torn apart.") | M |
| `PLAN.html` §2a | Expected inventory from the export's own indexes; search all of v1 through the Superindex; "A file becomes a member only on evidence: an index reference, an archive-entry match, or a hash match. Name plus size alone stays a candidate until the owner confirms it." | R (a plan "for owner sign-off"; the ADR amendment of 11-04 names it the plan of record) |
| 10-31 handoff | Four independent completeness checks; "Never claim globally missing on bounded Drive folder sample." | R |

### 1.8 Duplicates and survivors

| Source | Record | Tag |
|---|---|---|
| `PLAN.html` "Defaults in force" | "Every copy is shown. Survivors are pre-selected by the retention rule (up to two per same-source set: the oldest credible date and the richest metadata), and the owner confirms them. Only survivors move. Leftover copies stay in v1 … and are never deleted automatically." Survivors chosen per member file. | R ("owner confirmed 2026-11-04" per the plan). Matt's words: **NF** |
| 10-31 handoff | "Preserve every distinct occurrence and conflicts; no dedup-by-filename, source folder count, timestamp, file length or top-level structure." "EXACT_DUPLICATE ONLY after hash." | R |
| Global `AGENTS.md` (quoting Matt, 2026-11-05 11:41) | Folders and prefixes never decide what counts, so copies in `_quarantine` or `_backup` folders count. | R |

### 1.9 What happens on rescan

| Source | Record | Tag |
|---|---|---|
| v0.3 handoff (11-01) | "local triage stays on rescan." | R |
| `DETECTOR-AUDIT` 11-05 | A rescan "replaces a container's rows and keeps triage selections" (`b4a8483d`). | R, an agent's fix |
| `PYclv` 18:42 | Detector rows: "Probably just get rid of that fucking dB DATA". | M |
| Codex contract | Rescan may supersede detector proposals but not accepted membership; deltas shown, nothing adopted until the owner does. | R |
| Matt's own words on rescan behaviour | **NF** | NF |

---

## 2. What the original code does (`63cc70dfe`)

| Topic | Original | Tag |
|---|---|---|
| Container | `grouping.py:50-147` `group_containers`: groups paths by phone stem (:73-78), Takeout filename series keyed by parent folder + date + batch (:80-91), Snapchat root stem (:93-100), Facebook root or structure (:102-114). `Container(id=stable_id('ctr', source_identity, prov, group))` at :138-146; `classification` is `conversation_export` for phone, else `export_collection`. Members are every path in the group. | code |
| Package | `models.py:75-90`: `kind`, `group_key`, `representation`, `selection="pending"` (:85). Detectors: `phone.py:56-58` one `human_conversation` per number (`multi_representation`); `facebook.py:55-63` one per thread folder per representation plus `media_fragment`; `snapchat.py:73-89` record packages pointing into the shared JSON, :139-141 HTML pages, :171 `media_collection`; `takeout.py:77-78` `service_collection` per product; `unknown.py:1` "cataloged, never force-classified". | code |
| Detector contract | `detectors/base.py:1` "A detector may propose packages; it may not modify sources."; :8-12 `detect(container, reader) -> (packages, issues)`. `detectors/__init__.py:1-16` loads five providers from validated plugin manifests; `register_external_provider(..., explicit_approval=False)`. `rules.py:9-48` scoped detector drafts: propose from examples, test, approve only with an actor, a reason and passing fixtures. No route in `api.py` (routes :105-262) calls `rules.py`; `cli.py` not checked. | code |
| Picking, default selection | `engine.py:27-36`: a package is `keep` only if its key is in the caller's `keep` list; otherwise `pending`. `triage.py:7-52`: bulk keep / exclude / priority / review; a person match never takes in a group chat of more than two participants (:37); contradictory choices raise (:43); every change audited and reversible. `workspace.py:542-575` writes the choice and a manifest for `keep`. | code |
| Views | `api.py:105-262` routes: health, settings, scan-roots, scans, containers, packages, manifests, sidecars, roster, findings, triage, bundle, stage, outbox. Pages per `docs/UI.md`: Overview, Containers, Packages & Triage, People Roster, Missing Links, Source Discovery, Platform Bridge, Settings. | code (routes), R (pages) |
| Membership | None. `workspace.py:578-613` `unit_bundle(kept_only)` and `stage_for_platform` build an outbox bundle from packages whose selection is `keep`. | code |
| Reassembly | No module. Detectors list expected files as `unresolved` issues; `engine.py:109-129` `roster`; `engine.py:43-56` links same-key packages across containers as `SAME_CONVERSATION_CANDIDATE`. | code |
| Duplicates, survivors | No retention rule in the code. (`git grep survivor` over Container Studio `src` and `web` and the Workbench studio code at `main`: no hits.) | code |
| Rescan | `workspace.py:381-437` `save_report` overwrites container and package rows and keeps a package's `selection` by id (:393-396); it deletes nothing, so rows a later scan no longer produces stay (the 11-05 audit found this live). | code |
| Move | `vault.py:1-54` copies local to local with SHA-256 receipts; docstring: "Never deletes source." | code |

---

## 3. What `main` does now (`106ad3a7e`), and the commit that changed it

| Topic | Now | Commits | Tag |
|---|---|---|---|
| Container | `grouping.py:110-224` `group_containers`: provider-named root anchors a container (:125), Takeout keyed by stamp + job across folders (:166), formatted phone numbers (`phone_of` :20), one container per folder of SMS backups (:154), files beside an export become `generic` (:208), explicit `ai_chat` scope (:213); `_container` :226. Container id scheme is unchanged. A **created** container is separate: `membership.py:126-148` `create` writes an empty container with `record_kind: "working"` (:144) and a `ctr_` + digest id. | `e5b4efcb1 eb85dfd97 4753d2832 883f8acd2 e13b5bf4c bde0a5588 4f433e45d b42cf758d`; `2df9a8a7f` (create); `fff806fb0` (created-only reads) | code |
| Package | Same `Package` model. New detectors: `detectors/sms_backup.py:215` `SmsBackupDetector` (docstring: "one package per number or group"); `detectors/ai_chat.py:337` `AiChatDetector` (one `ai_conversation` per conversation, as record ranges `json:/[i]`, `lines:a-b`). Membership adds `create_package` from saved observation ids (`membership.py:334`), `remove_package` (:355), explicit `reassign` (:379). | `b42cf758d 57245638e` (sms), `be909706c e13b5bf4c 4f433e45d 3d6003be4` (ai_chat), `2df9a8a7f` | code |
| Detector contract | Unchanged (`base.py`, `rules.py`). Registry adds `ai_chat` and `sms_backup` (`detectors/__init__.py:4`). `engine.py:13-41` `_ai_chats_in_generic` sniffs generic folders for AI chats by content. Hash check: every `detectors/*.py` at `63cc70dfe` equals the owner's desktop folder `E:\AI_Workspace\Projects\ContainerStudio` (line endings ignored); `main` differs from the desktop in `phone.py`, `snapchat.py`, `takeout.py` and `detectors/__init__.py` only by the later fixes. | `e13b5bf4c b42cf758d`; `7f8c5519d` | code (hashes) |
| Picking, default selection | `triage` unchanged except a guard: an owned package refuses legacy triage (`workspace.py:926`). New: enumeration lists a folder entry by entry (`membership_enumeration.py:16`, docstring: the folder "must already pass the app's authorized-root resolver"; `observation_basis: live_directory_listing_not_atomic_snapshot`); `membership.edit` includes or excludes saved entries. Catalog-first scanning of B2 rows: `reassembly.py:64` `reassemble` runs the normal detectors over Superindex rows with a byte opener (`CatalogStorage`), routes `/api/superindex` (`api.py:454`) and `/api/reassemble` (:615). Default selection is still `pending`. | `2df9a8a7f 11fd9e0a7 d9007064f 89a944bdc` | code |
| Views | `api.py` adds `/api/tree` (:411), package and container `tree` / `preview` / `raw` (:793-880), `/containers/{id}/view` (:760), Takeout and SMS set routes, `/api/platform/accept` (:1013); `membership_api.py:152-312` adds membership, listing and volume routes. `listing.py:55-75` `containers` lists only `record_kind = 'working'` with a committed revision; `/api/containers`, `/{id}`, `/view`, `/volume` answer only for created containers (`workspace.py:721,:734`). | `d422a9bb5 416b677f9 096766f94 82a2634c4 71cd8863a`; `e2035f699`; `fff806fb0 f8490399e` | code |
| Membership | `membership.py`: immutable revisions, request keys, one owner per package (`package_owned_elsewhere` :268), `_commit` :409, `bundle` :529; `membership_proposals.py:50` keeps changed detector proposals aside. Writes `home` metadata under `propria-containers/<ctr_id>/.propria/` (`home.py:133`) after each revision (`membership_api.py` `/containers/{id}/home` :289). | `2df9a8a7f 70379e122 e2035f699 335fad59e 8e7d26790` | code |
| Reassembly | `reassembly.py:64-109`: expected files looked up bucket-wide; each hit becomes `FOUND_ELSEWHERE_CANDIDATE` ("Names never become members on their own: the owner confirms."); misses become `expected_not_found` with the scope searched. `takeout_sets.py:93`, `sms_sets.py:175`: one container per Takeout export / per person. Same-number link across export forms in `engine.py`. | `89a944bdc 881b62eba e21c4bc51 3798bca41 57245638e 593055056` | code (reassembly), docstring only (sets) |
| Duplicates, survivors | Not implemented: no survivor or retention code. The Takeout and SMS set builders treat copies as one part. | — | code (grep), docstring |
| Rescan | `workspace.py:588-687`: `_clear_container_rows` removes a container's old packages, occurrences, findings and edges (:588-606); `save_report` skips created containers (:627-628), keeps triage selections (:642), and for a package with a revision stores the new proposal in `cs_meta` instead of overwriting it (:636-641). | `b4a8483da`, `87c7a1a10 ee93fa237`, `2df9a8a7f` | code |
| Move | `placement.py:96` `plan`, `:237` `publish`: copy-only; docstring "this module never deletes". `vault.py` unchanged. | `8609bac11 dd8673657 8e7d26790` | docstring only |

---

## 4. Every change since the import and every added file, matched to the record

**Verdicts:** *Implements* = a recorded decision backs it (named, with its tag). *Fixes* = a defect Matt reported or approved (cited). *No decision* = I found nothing behind it. I do not judge quality.

### 4.1 Modified source files (13)

| File | Commits | Verdict and basis |
|---|---|---|
| `grouping.py` | `e5b4efcb1 eb85dfd97 4753d2832 883f8acd2 e13b5bf4c bde0a5588 4f433e45d b42cf758d` | **Implements** orchestrator relay "Owner decision, grouping.py: B. Keep the rewritten grouping.py" (CNF recall, R). Takeout across folders: **implements** the 2026-09-20 bulk-intake requirements 1, 7, 8 (cited in `takeout_sets.py`, R). Anchors, formatted numbers: **fixes** defects in `DETECTOR-AUDIT` (under Matt's 11-04 "a lot of the detectors are broke", R). |
| `engine.py` | `e5b4efcb1 593055056 e13b5bf4c 7e73fa3ee` | Root anchor: **fixes** a false match found live (commit text, C). AI-chat sniff: **implements** ADR-0101 §6 and the PLAN defaults (R). Same-number link: **no decision**; `DETECTOR-AUDIT:15` says merging export forms "is the owner's call", so the link is candidate-only. |
| `catalog.py` | `d9007064f 89a944bdc 4753d2832 3798bca41 57245638e` | **Implements** `PLAN.html` §6 "Reading si" and phase C2 (the ADR amendment of 11-04 names the plan; R). |
| `workspace.py` | 16 commits | Rescan replace (`b4a8483da 87c7a1a10 ee93fa237`): **fixes** a defect the agent found (`DETECTOR-AUDIT`, R); no Matt words. Membership persistence (`2df9a8a7f`): **implements** the Codex contract under "begin coding" (M) but the design is Codex's (R). Created-only reads (`fff806fb0 f8490399e`): **implements** Matt 18:38–18:41 (M). Session lock (`d19ebf023`): **implements** "port it" (R, `cs-local` note; docstring quotes "don't leave any code behind", C). Batching and caps (`7e2fd4f43 6d7283248`): **no decision**. Not individually matched: `49a91be1f` (hosted sign-in names the namespace), `d422a9bb5`, `a23ef02ae`, `1512a3b53` (merged-container aliases), `4680bfdb8`, `92ed2bd4d`, `82a2634c4`. |
| `api.py` | 25 commits | `/api/tree`, `/api/superindex`, `/api/reassemble`: **implements** `PLAN.html` §2 Find and §2a (R). Takeout and SMS set routes: **implements** the bulk-intake requirements and Matt's 11-05 22:17 / 22:21 SMS statements as relayed (R/C). `/api/reassemble/ai-chat`: owner 11-04 per docstring (C). `preview` / `raw` / `tree`: **implements** Matt 11-04 20:04 "We'll need different file handlers" (quoted in `handlers.py`, C) and 11-05 "The preview can read a head or tail" (Codex `01a1ac07` 15:35Z, M). `/platform/accept`: **implements** C4, accepted by the owner 11-04 (`C4-ACCEPT-PROPOSAL`, R); the word was retired 11-09 12:43 (M) and registration moved to Unity (`AGENTS.md`, R). Membership routes: Codex contract (R). Health real read: **fixes** the D9 review's 500s (R). Created-only: Matt 18:40–18:41 (M). |
| `async_transport.py` | `0b72f19a9` | **Fixes** the dropped sign-in in the D9 review (R, chunk B1 in `CHUNKS.md`). Matt's own words about it: NF. |
| `detectors/__init__.py` | `e13b5bf4c b42cf758d` | **Implements** AI-chat home (PLAN defaults, R) and SMS Backup XML (Matt 11-05 07:48, quoted in the detector docstring, C; `DETECTOR-AUDIT:32` "owner 2026-11-05", R). |
| `detectors/phone.py` | `bde0a5588 4f433e45d` | **Fixes** `no_thread_anchor` for `+number - Name.pdf` and HTML folders, and formatted numbers (`DETECTOR-AUDIT`, R). |
| `detectors/snapchat.py` | `4f433e45d` | **Fixes** the 2025 export layout (`DETECTOR-AUDIT` sample check, R: Matt 11-05 "make sure each thing can be detected"). |
| `detectors/takeout.py` | `4753d2832 883f8acd2 7f8c5519d 3798bca41` | **Implements** the bulk-intake requirements (R); `7f8c5519d` returns two files to the desktop's bytes (commit text "byte-for-byte", C; my hash check agrees for the files in the folder). |
| `cli.py` | `d9007064f 89a944bdc a23ef02ae e13b5bf4c b42cf758d` | Follows the API and provider additions above. Diff not read. **No separate decision found.** |
| `publisher.py` | `a343d5292` | **Implements** C4 (owner accepted all four recommendations 11-04, R); superseded in word and flow by 11-09. |
| `storage.py` | `a23ef02ae 4259cb0a9` | "scan loose files directly in a folder", "stat a folder's entries in parallel" (commit text). Diff not read. **No decision found.** |

### 4.2 Added source files (26)

| File(s) | Commits | Verdict and basis |
|---|---|---|
| `detectors/ai_chat.py`, `providers/ai_chat/` (3 files) | `be909706c e13b5bf4c 7e73fa3ee 4f433e45d 3d6003be4` | **Implements** ADR-0101 §1/§6 and the PLAN default `containers/ai-chats/<platform>/` (R); the orchestrator's relay "AI-chat provider built from the existing templates … context, never evidence" (R). One package per conversation as record ranges: **see 1.2 disagreement**. |
| `detectors/sms_backup.py`, `providers/sms_backup/` (4 files) | `b42cf758d 57245638e` | **Implements** Matt 11-05 07:48 / 07:49 (docstring, C; `DETECTOR-AUDIT`, R). One package per number or group: **see 1.2 disagreement**. |
| `membership.py`, `membership_api.py`, `membership_enumeration.py` | `2df9a8a7f` and later | **Implements** the Codex contract under "begin coding" (M) and Matt's 11-05 14:11Z–14:17Z, 14:49Z, 15:53Z lines (M). Codex's design choices (revision tables, request keys) are R, not Matt's. |
| `membership_proposals.py` | `70379e122` | Retained rescan proposals. Matt said "Find another task to work on. There's many more tasks." (`01a1ac26` 17:23Z, M); the content is Codex's pick. **No Matt decision on it.** |
| `listing.py` | `e2035f699 8e7d26790` | **Implements** "a catalog listing" (`bhltK` 09:54 EST, M) and "it will call a container listing for data to view" (`3GuE0` 13:36, M). |
| `home.py`, `unity.py` | `e2035f699 335fad59e 8e7d26790` | **Implements** the 11-09 storage rulings: external volume, `propria-containers/` (`PYclv` 18:06–18:15, 20:15, M). Matt 18:14: "I don't consider this a guard I consider this proper code." |
| `placement.py` | `8609bac11 dd8673657 8e7d26790` | Codex's pinned copy-verify workflow; Matt 11-05 16:09Z "OK well, let's go with that deployment" (M); the Codex plan, line 123, reads it as approval of the shared containers volume (R). The volume ruling was later replaced (11-09 18:06–18:15, 20:15). Copy-only; the 10-31 amendment (copy, verify, then delete the old copy) is not implemented here: **see section 6**. |
| `reassembly.py` | `89a944bdc 881b62eba e21c4bc51` | **Implements** `PLAN.html` §2a (R) and Matt's `W8cOy` 12:49 "And reassemble." (M). |
| `takeout_sets.py` | `3798bca41` | **Implements** the 2026-09-20 bulk-intake requirements 1, 7, 8 (docstring, C). |
| `sms_sets.py` | `57245638e c7e32a19b 8f66cbf91` | **Implements** Matt 11-05 22:17 / 22:21 "same device, same file type, same person: one container" (relayed in docstring and proposal, C/R). The staging container for unknown owners is the orchestrator's (R, `23:22`), not Matt's. |
| `handlers.py`, `preview.py`, `vault_preview.py` | `82a2634c4 096766f94 d19ebf023 3798bca41 71cd8863a 11fd9e0a7 b55c6a965` | **Implements** Matt 11-04 20:04 "We'll need different file handlers" (C) and "preview files" (`PYclv` 18:43, M). |
| `manual_ai.py` | `e13b5bf4c` | Docstring: "owner 2026-11-04" selects AI exports (C). |
| `sessions.py` | `d19ebf023` | **Implements** "port it" (R) / "don't leave any code behind" (C). |
| `outbox_reader.py` | `92ed2bd4d` | Plumbing for the old Accept flow (C4, R). |

---

## 5. Where tonight's chats departed from the record

C1 = `docs/receipts/2026-11-09-c1-created-containers-only.md` and `c1-handover.md`. **C2 has no receipt.** What exists for C2: the `CHUNKS.md` row ("Not started"), C1's "Step 3" section, and the session memory note that the package-from-picks work was undone with nothing built.

| # | What the C1 / C2 / CHUNKS text says | What the record says | Verdict |
|---|---|---|---|
| 1 | C1: container list, view, volume answer only for rows with `record_kind == "working"`; a detector id is 404. | `PYclv` 18:40–18:41: "A detector is not a fucking container, is it?" / "Make the code fucking match." (M) | **Matches.** |
| 2 | C1 left the 58 detector rows in the database and kept detector-id routes (`tree`, `preview`, `raw`, `manifest`, `bundle`, `accept`). | `PYclv` 18:42: "Probably just get rid of that fucking dB DATA". `CHUNKS.md:63`: removal "after an archive" (R, Claude's wording). | Consistent with the hold, but **not done**; the archive step is outstanding. |
| 3 | C1: "Candidates get no display." | `PYclv` 18:42 "Make those into candidates." `CHUNKS.md:62` (R): candidates "appear only as suggestions in the create space". Matt's words for where candidates show: NF. | **Differs from CHUNKS.md:62**; Matt's words do not settle it. |
| 4 | C1 put a create form in the compact Sources card, citing `unit-workspace/AGENTS.md` ("compact cards are read-only"). | `PYclv` 18:43 (M): "A little space where I can create a container" in Sources. Codex `01a1ac07` 15:18Z (M): "Card forming edits have to be expanded." | **Two statements of Matt's disagree** (11-05 against 11-09 18:43). 11-09 is newer, and C1 followed it. C1 did not cite the 11-05 line. |
| 5 | C1 hand-over: "the real design question" is that `POST /membership/enumerations` resolves only mounted scan roots, not B2 keys. | `membership_enumeration.py:16` docstring confirms the mounted-root limit (code). The code also has a catalog-first route: `POST /api/reassemble` (`api.py:615`, `reassembly.py:64`) takes a folder's listing from the Superindex table `si.si_catalog_current`, reads bytes from the read-only `vault/v1` mount, works only under a mounted scan root, and writes detector proposals; `/api/superindex` (`api.py:454`) only reports whether that is configured. Built for `PLAN.html` §2 "Find: … reads the si rows … catalog first, no byte reads" (R) and Matt 10:54 `mwGO5` (M). Neither C1 nor CHUNKS mentions them. | **Incomplete, and that route is not the answer either.** C1 left the route out. It is the 11-04 scan-and-propose flow on the Superindex and the vault mount, so it does not pick B2 files without a mount. Matt, 2026-11-10 02:03, on the orchestrator's reading that it was the existing B2 picking path: "Quite sure you still have this wrong considering the new architecture and search process." _(Row corrected by the orchestrator, Claude Code · Fable 5.2, 2026-11-10; the first version said the only gap was that membership `enumerate` did not use this route.)_ |
| 6 | C1 and `CHUNKS.md` C2: use the Dremio `AssemblyBrowser` as the picker. | Codex `01a1ac07` 14:49Z (M): checkboxes on files and folders and a right pane for what belongs together. Whether `AssemblyBrowser` has that: **NF** (web code not read). | Unverified. |
| 7 | C2's chat produced a list of what can and cannot be chosen in Sources, built from the limits it found in the code. (The list itself: not found; Matt's reply to it is `PYclv` message 26.) C1's hand-over built the same way: its Step 3 lists `resolve_scoped` and `cs_occurrence` rows with `container_id: null` as the constraints. | `PYclv` 00:51 (M): "Most of this is wrong. Why the fuck don't you just pull the container studio code in fucking hole [whole]? The logic was there. The fucking picking was there. The. Fucking decisions were there." 00:52: "Less the web UI and more the fucking logic… And the detectors… The views and what gets selected?" 00:55: "We've spent no less than fucking 50 hours in the last 3 days Discussing containers, packages, detection, membership, all of that. Why the actual fuck was anybody trying to fucking reinvent that fucking shit?" | **Departed.** C2 started from the code's limits, not the record. Nothing was kept. |
| 8 | `CHUNKS.md:61` says membership "has never been used live" and "is not wired into the Sources card"; the C1 hand-over names the Codex-built `AssemblyPane` as the existing path. | Codex contract (R): "Not deployed or accepted in the live Workbench"; `d9-review` item 9: acceptance "Not done". | Consistent. |
| 9 | `CHUNKS.md:64`: "Detectors are being rewritten because they were not imported properly." | `PYclv` 18:42 (M) says that. My hash check: at `63cc70dfe` every `detectors/*.py` equals the desktop folder. So the detector source files were imported as they were; what "not properly imported" refers to (wiring, grouping, registration, the hosted scan path) is not stated in anything I opened. | Open. |
| 10 | `CHUNKS.md` and the C1 hand-over use "accept" for the step ("enumerate → create → create_package → accept"). | `3GuE0` 12:43 (M): "UNIT AND ACCEPT AND SEAL ARE DEPRECATED TERMS". C1 kept the code names (`accept-packages`) and reworded only the card. | **Consistent**; code names remain, as `AGENTS.md` allows. |
| 11 | Codex receipts (`d9-review` item 8 and the contract's design section) still describe "Discover → Create container → Accept packages → Seal → Move". | 11-09 12:43 retired accept and seal; 12:44 "Nothing is permanently locked." | Older record; the 11-09 statements win. |

---

## 6. Questions the record does not answer

1. **Record-range packages.** `sms_backup` (one package per number or group), `ai_chat` (one per conversation) and Snapchat (one per username) make packages from records inside one file. The 10-31 handoff and the ADR amendment allow it; the 11-09 transcript reads "physical files, not records". Matt's own words on it: not found.
2. **Default selection and survivors.** The "nothing is kept automatically" rule and the survivor retention rule are in `PLAN.html` only. Matt's own words and any implementation: not found.
3. **What "not properly imported" (`PYclv` 18:42) refers to**, given that the imported detector files equal the desktop's.
4. **The detector rows.** Whether and when the 58 stored detector rows are archived and removed (18:42), and what becomes of the routes that still take detector ids.
5. **Compact card.** Create form in the card (11-09 18:43) or edits only when expanded (11-05 15:18Z).
6. **Where "candidates" show** (18:42–18:43): Matt's words do not say.
7. **Move.** `placement.py` copies and never deletes; the 10-31 amendment and `AGENTS.md` say copy, verify, then delete the old copy; 11-09 12:44–12:48 says simple, no hard-coded refusals. No record says which the placement module should do.
8. **The "settled package-detection rule" and the "files-not-records decision"** that `3GuE0` and `mwGO5` cite: I could not find where they were decided.
9. **"No subcontainers"** (external transcript): Matt's words not found.
