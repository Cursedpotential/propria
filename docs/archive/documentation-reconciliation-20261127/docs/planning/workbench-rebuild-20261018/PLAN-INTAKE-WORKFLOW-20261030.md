# Plan: the Intake workflow, rebuilt from what the owner asked for

> _Byline: Claude Code · Sonnet 5.5 · 2026-10-30_
> **Status: PROPOSED. Not approved, not implemented.** Written from the owner's own words (Engram, Codex transcripts, repo docs) after the 2026-10-30 review of unfinished Codex work. Nothing here is a claim that anything works. Current state lives in the paired handoff: `docs/handoffs/HANDOFF-2026-10-30-INTAKE-REBUILD-REALIGNMENT.md`.
> Rule applied: situational judgments are recorded as situation → tool → reason. Nothing below is "locked"; every choice in section 7 goes to the owner as lettered options with a default.

## 1. The one loop the owner asked for

The owner has said the same thing in different words since 2026-10-16: the **workflow** was broken, not the components (2026-10-26: "reuse existing structures… it was just the workflow that was very broken").

```
BROWSE existing storage  →  SELECT files / a complete unit  →  COMPOSE the unit (container)
   →  PROCESS (parse, metadata, chunk, extract)  →  REVIEW + EDIT (parsing, metadata, entities,
   extractions, contacts, ownership/party)  →  CURATE (dataset; RAGFlow manages the dataset and VIEWS chunks)
   →  SEARCH / reuse
```

- **Browse first, create second.** Owner 2026-10-30: view a bucket or directory, select, then create the dataset; "starting at give it a name and create a data set is just not going to work."
- **Review/edit happens while processing runs** and is the core of Intake (owner 2026-10-30: "that's the whole point of this intake process"). It was approved in design on 2026-10-18/24 (midpoint workspace) and has never been built.
- **Processing never waits on review.** Standing rule (owner 2026-10-08): every source enters context first with no approval, custody or hashing gate. Review edits are corrections applied on top; processing continues and later runs honor them.
- **Everything lives in one application:** the dark nine-card Propria workspace. Donors are components inside cards, never separate apps or pages.

## 2. Complaint timeline (why the loop is the target)

| Date | Owner complaint or decision | Source |
|---|---|---|
| 10-16 | Deployed UI unchanged; wants to see what was extracted, chunks, normalized messages; "I don't see any influence from the other donors." Selected files open the whole atomic group; global source search removed; search within selection stays; metadata editing and extraction options available. | Engram conv_Kuz6W8ttKIsulxOK5tqDN #1-9 (copy: conv_alj-12vRojaLm484pg_-M) |
| 10-17 | "We have a lot to rebuild and we haven't rebuilt anything yet." | Engram conv_UF8llHOpwOOmdoStmIomZ #1 |
| 10-18 | After selecting a unit: stop thinking folders, think collections/containers. B2 is home, R2 retired. | Engram conv_JpvFMxKUh2_pA0GJW-ivq #3, #5 |
| 10-24 | **Midpoint workspace approved:** select a unit; preview chunking via a donor surface; inspect entities, events, extractions; "validate and correct any entity associations, any events, some dates, context, metadata"; save corrections and use them in later processing; history survives reruns. Cross-source conflict reconciliation is core. | Engram conv_JpvFMxKUh2… #11-20 |
| 10-26 | Reuse mature internals; the workflow was the broken part. One unified application; keep all selected donors. | Engram conv_1NThjqJ8u8oYTRn1Dok2F #5-15 (stored as summaries) |
| 10-27/28 | Cool-blue dark dashboard is the visual direction; cards show common settings and expand on click; no placeholders; RAGFlow integration mandatory; keep Dremio Spaces/virtual datasets (not Polaris). UI "still dead wrong in almost every way"; "the workflow sucks… rebuild." | Engram conv_MSQ0E5siCjVJ9-5q_a6e1; conv_1NThjq… #27; Codex session d43177b6 (10-28 12:39, 18:01) |
| 10-29/30 | Everything starts fresh; no old data visible. Donor reconciliation was aimed at the wrong things ("what are you having them reconcile? They need to reconcile the chosen donors"). SurrealFS is a library: install it, don't "reconcile" it. One Intake workflow for unit discovery and dataset management with RAGFlow wired in; stop building separate systems. | Engram conv_vzAuzfkBnPvVdpp7dG7i4 #27-41, #58-63; Codex sessions 6e2994a4, 6afbe6a4, 4344ea1d (10-30 12:13, 12:30, 14:04, 17:50) |
| 10-30 | Agno is dead. Agent framework undecided (AG2, Mastra or LangGraph). Brain is for processing data and agents, a different memory system; asked whether it could be the basis of the filing system. New MCP endpoint for processing work. | Engram conv_vzAuzf… #49-57 |

## 3. Standing constraints (all from the owner; do not re-derive)

- **Fresh slate** (2026-10-29): same case identity, scope `intake-probata-rebuild-20261029`. Legacy output is reference only and must not appear as processed context, units, search results, claims or graph. No bulk back-fill.
- **Context first** (2026-10-08): no admission, approval, custody or hashing gate before context. AI chats are context and never evidence. Evidence promotion is a separate owner action.
- **Storage roles** (2026-10-30): originals in B2 Case Vault; derived works in SurrealDB, viewed through SurrealFS; PostgreSQL is process/metadata journaling only; graph and vectors in SurrealDB too; Weaviate retiring; Neo4j out of the flow (decision D5).
- **Orchestration:** the Go engine orchestrates through Temporal; each processing step is an Activity. n8n only for peripheral work.
- **No new infrastructure for testing** (2026-10-28): reuse existing services. No new containers or helper databases. Desktop first; mobile stopped.
- **Device holder decides the table** (memory note): device→person set once; the run's perspective never decides. Unknown numbers get placeholder people, not NULL parties.
- **Reuse before building:** find the sibling that already does the job and name it in the brief.
- **Visible proof:** each stage ships with a live read-back, not a green unit test.

Further points from the owner-supplied history, `docs/PROPRIA-60-DAY-HISTORY-2026-10-30.md` (an assistant reconstruction, truncated at its section 18; check against primary records before quoting):

- **The same complaint on 10-04:** agents refined the Review screen when the entire process was supposed to be redesigned. The accepted model then was Sources (find, inspect, select) → Activity (process, track, retry) → Read (review, correct, analyze). Decide how those map onto the nine cards before building.
- **Five-source acceptance (10-26/27):** AI conversations, human messaging, documents, images/screenshots, geodata. The end-to-end proof in Phase 1 uses all five, so failures separate workflow wiring from a defective parser.
- **Reuse (10-26):** adapt mature parsers and UIs into the one application. Neither disconnected donor apps with links nor rewrites that lose features.
- **Container target (10-22/23):** about 14 total instead of 55+. Remove only after checking purpose and retention. This bears directly on the ovh-app work in Phase 0.
- **Dremio's limit (10-27):** logical collections and dataset composition, not a second source-membership authority. PostgreSQL is that authority (confirmed by the owner, D6).
- **Work products alongside review (10-18/20):** chronology, claim/proof chart, contradictions, unanswered questions, as views over one source-linked factual record. As-lived versus hindsight stays at the analysis layer. These belong in Phase 5.

## 4. The Review + Edit stage (the missing core)

Attaches to a selected unit (container) in the workspace, next to the process status. Opens inside the existing cards (compact view, expand for full).

| Area | What the owner can inspect | What the owner can edit |
|---|---|---|
| Parsing | How the source was split; the original locator for each part; parser used | Re-assign a part, mark a part wrong, request re-parse |
| Metadata | Dates, device, source type, source package, provenance/version | Correct any field; every edit records old value |
| Entities | People, orgs, places found, with source anchors | Rename, merge, split, delete, add |
| Extractions / events | Facts, events, dates, places; contradictions across sources | Confirm, correct, reject, link |
| Contacts | Who each number/address belongs to | Assign, rename placeholder, merge |
| Ownership / party | First-party, second-party, third-party; device holder | Set once per device; flows to all its data |
| Chunks | View only (RAGFlow chunk card or the unresolved chunk viewer) | None. Chunk creation is never edited here |

Rules for the stage:

1. Original parse and source stay visible and untouched. An edit is a correction layer with who/what/when and the source anchor.
2. Corrections survive reruns and rechunking; affected outputs refresh without automatic corpus-wide reprocessing or new embedding gates.
3. Edits to anything derived from the contents live in SurrealDB; edits to unit membership or ownership update the index and catalog (D6). They do not promote anything to evidence.
4. Review never blocks processing and never blocks other units.
5. PROPOSED default for scope of a contact/party edit: apply to every unit that mentions it, with a visible "applied to N units" note (owner question Q1 in section 7).

## 5. Donor role map

Counts disagree in the record: 127 rows (`DONOR-OWNERSHIP.csv`), 155 entries (`donor-reconciliation-20261029/INVENTORY.json`), "157" in the owner's complaint. `CHOSEN-DONORS-20261030.md` says the large list is **not** a backlog; only chosen donors count.

| Stage / card | Donor | Role | Verified state (as of 2026-10-30) |
|---|---|---|---|
| Browse / select / compose | Dremio (Spaces, virtual datasets) | Navigate existing B2/catalog; compose units/datasets | **Never inspected.** No server, code or deployed app evidenced. Owner decision is only in Engram (#27), not independently revalidated |
| Unit storage | SurrealFS (library) | Derived content as files in hosted SurrealDB | Deployed (0.2.0, write/read-back pass, OpenList WebDAV). Not wired to parser output |
| Process: chunk | Chonkie | scan/tag → split → chunk; neural only task-specific | Proposed only, not implemented |
| Process: messages | SBV fork | Viewer for all message platforms; streaming SMS parse | Reader deployed (validation scope only). Streaming parser + attachment sink not done |
| Process: documents | Retab / Extend | Document extraction | Not audited |
| Review/edit | (none chosen) | The stage in section 4 | **Not built.** PR 17 listed entity/alias correction as remaining |
| Chunks (view) | RAGFlow ChunkCard etc.; separate chunk-viewer app (name unresolved) | View chunks only | Chunk card deployed, no populated chunks verified |
| Datasets | RAGFlow (manage/view) | Dataset interface | Card opens, `/api/datasets` 200; backend not adopted |
| Timeline | Timesketch fork | Primary timeline | Source only, no deploy evidence |
| Graph | Neo4j explorer / alternative | Relationship view | Source only; conflicts with 2026-10-30 "Neo4j sidelined" |
| Claims / extraction | Synapse, Taro, INITE Brain | Extraction, investigation, competing assertions | Synapse projection deployed (2 assertions, no model extraction); Taro partial; Brain image deployed but search stalled, not wired |
| SQL engine | DuckDB 2.0 server | Presentation/ELT | Deployed with 11 templates; UI wiring pending |

## 6. Phases

Each phase ends with a **live read-back** by someone other than the author, then the owner accepts or rejects. No phase starts new surfaces; all mount in existing cards.

- **Phase 0: Stabilize (before anything else)**
  - ovh-app: disk 91% (4.4G free), ~1.9G RAM; Brain load spike took the host down. Decide the 14G `tool-gateway/seal`, 5.9G SMS preview, 5G quarantine (owner decides). Confirm whether Brain/tool-runtime is stopped (Coolify stop request was never confirmed).
  - Working tree triage: commit only the clear keepers (Agno quarantine, processing route) after owner OK; move junk to `to_be_deleted`.
  - Decide merge order for the 20+ unmerged codex branches (handoff section 4). Many were cut from a base ~650 commits behind.
  - Acceptance: host healthy with headroom; one clean `main` agreed with the owner.
- **Phase 1: Restructure the pipeline (before anything else is built; owner 2026-10-30)**
  - Owner complaint: the pipeline should have been restructured first and was not. No UI or donor work proceeds until this phase is accepted.
  - Map every current write path, then repoint to the D6 boundary: normalized messages and all other derived output to SurrealDB/SurrealFS, metadata and membership to the catalog, receipts and status to PostgreSQL, originals untouched in B2.
  - Go/Temporal Activities: scan/tag → split → chunk (Chonkie) → extract; SBV streaming parser for SMS. Reuse mature parsers; replace the orchestration and the wiring. Every unit enters context immediately.
  - Acceptance: all five source types processed end to end on the existing services; read-back shows derived rows in SurrealDB and none in PostgreSQL; test data purged.
- **Phase 2: Browse → select → compose**
  - Fresh-slate catalog view over B2 (no legacy data shown). Pick a directory/bucket, select files or a complete atomic unit, create a unit container (membership in the catalog, derived works in SurrealFS), list containers with domain/source/device/ownership filters. Selection feeds the Phase 1 pipeline, with status visible in the card.
  - Acceptance: owner browses real B2, selects one package, sees one container and its processing status; old data absent.
- **Phase 3: Review + Edit (the core)**
  - Section 4, minimum slice first: metadata + contacts/ownership/party, then entities, then extractions. Correction layer with history; rerun honors corrections.
  - Acceptance: owner edits a contact and a party type on a real unit, reruns, edit persists, original untouched.
- **Phase 4: Curate + chunks**
  - Dataset created *from* the selection (Phase 2), managed and viewed in RAGFlow, chunks view-only. Chunk viewer resolved (D4).
  - Acceptance: dataset from a selection, chunk view shows real processed chunks (no pre-existing legacy chunks).
- **Phase 5: Extraction, timeline, graph**
  - Model entity/event extraction (Synapse), Timesketch module, graph view per decision D5.
- **Phase 6: Brain, processing MCP, agent framework**
  - Brain callable on demand; `/processing/mcp` endpoint; framework per D8. Only after host headroom is proven.

## 7. Decisions the owner must make (lettered; default marked)

- **D1. Catalog/browse layer.** (a) Dremio Spaces/virtual datasets as the owner said, requires first inspecting and standing it up; (b) DuckDB-over-B2 catalog browse now, Dremio later; (c) another. *Default: (a), starting with an audit of what Dremio would need on this stack.*
- **D2. Who owns datasets.** Docs conflict: "RAGFlow manages datasets" vs "RAGFlow is not a second source/unit authority; retained datasets code is not the approved processing path." (a) Units are authoritative in SurrealDB; RAGFlow is a view/manage layer over datasets derived from them; (b) RAGFlow authoritative. *Default: (a).*
- **D3. Edit scope for contact/party corrections.** (a) everywhere, with "applied to N units"; (b) this unit only; (c) ask each time. *Default: (a).*
- **D4. Chunk viewer.** Name unresolved ("not creation, just viewing"). (a) use RAGFlow's ChunkCard/ChunkResults as the viewer (what is deployed now); (b) a separate app once identified. *Default: (a) until the owner names the app.*
- **D5. Graph and vectors. DECIDED by the owner, 2026-10-30:** all data goes in SurrealDB, including graph and vectors. Test SurrealDB's graph capability first. Graph edges might later be projected out to Kuzu for advanced algorithms; that is a possible projection, not a second home for the data, and is not started. Replaces the 10-24 Neo4j-centered direction and the "No Kuzu" line in the U16 brief.
- **D6. PostgreSQL role. DECIDED by the owner, 2026-10-30:** the data goes in SurrealDB; recording the process (receipts, status and similar) can stay in PostgreSQL. **The boundary (owner, same day): what a unit is made of is recorded in the index and the catalog, and is not data. Anything that comes from the contents is data and goes in SurrealDB.** The PostgreSQL catalog gets metadata, membership and the like, never raw data: original bytes stay in B2. So unit membership and unit ownership stay in the index and catalog; identities, claims, contacts, entities, extractions and every correction to them go in SurrealDB. The 10-26 wording is replaced except for membership and ownership.
- **D7. Brain.** (a) memory/agent system only; (b) also the basis for the filing system. Owner asked, nothing decided. *Default: (a) until decided.*
- **D8. Agent framework.** AG2, Mastra or LangGraph, or none yet. *Default: none; Agno stays removed.*
- **D9. Branch consolidation.** (a) merge in dependency order; (b) cherry-pick the proven pieces onto fresh branches from current `main`; (c) abandon old-base branches. *Default: (b) for branches more than 600 commits behind.*
- **D10. SurrealDB Studio.** Docker server portal (blocked: no official image) vs the installed Kasm desktop package. Two owner stances in one record.

## 8. Rules for any agent doing this work (the "no more hold my beer" contract)

Every lane brief and every delivery carries:

1. **Which phase, which card, which donor.** No new page, route or app outside the nine cards.
2. **The sibling that already exists.** Name it, read it, then build.
3. **A contract:** inputs, outputs, side effects, where it mounts. Docstring on every tool/Activity/route (repo rule).
4. **Live proof the owner can repeat:** host and service, what was read back, test data purged. "Verified" means the end-user-facing result, not a 2xx or a build.
5. **Stub tracking:** a stub is marked `STUB:` inline and listed in `docs/URGENT-TODO.md`. Silent stubs are defects.
6. **Verification clause:** before coding, confirm the brief against the code; if they disagree, stop and report.
7. **One integration owner:** a single chat merges lanes; lanes message it, not each other. Explicit-path staging only.
8. **No "done" without the owner.** A plan or phase is done when the owner says so.

## 9. What this plan does not claim

No phase is started. The Dremio flow, the chunk-viewer identity and the dataset-ownership model are open owner decisions, not facts. Quotes marked as summaries in Engram are assistant paraphrases and need the original owner lines before being treated as verbatim.
