# Historical complaint ledger — 31 August through 15 October 2026

**Result:** 31 recurring requirement/complaint families are grounded in primary owner passages from Claude, Codex and accessible ChatGPT conversations. They describe a consistent product: use the existing tools to bring in a collection, review its complete output, correct gaps and associations, and send selected material to analysis. The earliest directly located repetition in this window is 2 September.

**Status:** this is a historical reconciliation and repair register. No row is closed as a live product fix. The coverage table below states what was searched and what remains unreviewed or inaccessible. It would be inaccurate to say every conversation in every branch was read or every complaint resolved.

All timestamps are UTC. Source locations refer to physical JSONL lines. Quoted text is limited to the owner's product requirements; private case/message bodies are excluded. Imported or resumed copies of the same originating conversation are not independent corroboration.

## Primary source registry

| Code | Source | Provenance/context |
|---|---|---|
| A | [Early Probata workflow history](C:/Users/matts/.claude/projects/E--AI-Workspace-Projects-Propria-Probata-probata/54ea26a6-88eb-4f26-b361-106ab31be052.jsonl:7389) | Claude records identify originating session `da5b5108-5039-4a47-b029-4d0337b6eab6`; former Probata root; `main`. |
| B | [September Workbench history](C:/Users/matts/.claude/projects/E--AI-Workspace-Projects-Propria/158b0721-8f44-4f58-a634-91989b8127e5.jsonl:6001) | Many records identify session `77aa963a-4603-4612-8266-de053f052a48`; Propria; `main`, `HEAD`, `fix/workbench-operations-route`. |
| C | [Six-step goal](C:/Users/matts/.claude/projects/E--AI-Workspace-Projects-Propria/f3081993-e5f9-4aa5-bf5f-b03138913f90.jsonl:3101) | Claude; Propria; `main`; some turns duplicate `a235e3bd-d7c0-4a4d-bd1d-c322ca69d584`. |
| D | [Contacts, identity and filing](C:/Users/matts/.claude/projects/E--AI-Workspace-Projects-Propria/4bc6e3dd-fa66-420d-b384-8cb3be023a95.jsonl:19400) | Claude; Propria; branches include `proffer-chunks-20261002`, `workflow-registry-20261002`, `fix/hf-refs-main-20261002`, `extract-surreal-20261002`. Also imported into Codex task “Use Smart Explorer in Reno. Memories (2),” `01a1055f-6052-7be2-b272-177ff3d327d9`. |
| E | [Whole-package review](C:/Users/matts/.codex/sessions/2026/10/12/rollout-2026-10-12T00-42-52-01a10546-e1ef-7ba2-bc6f-186ca6895247_01a12e6b-b114-79c3-b716-1bb4263179e5.jsonl:12) | Codex originating session `01a10546-e1ef-7ba2-bc6f-186ca6895247`; Propria; inventory metadata `main`. |
| F | [Source/search/analysis](C:/Users/matts/.codex/sessions/2026/10/04/rollout-2026-10-04T00-58-13-01a10546-e1ef-7ba2-bc6f-186ca6895247.jsonl:4567) | Codex; same originating session as E; Propria; `main`. |
| G | [Intake metadata selection](C:/Users/matts/.claude/projects/E--AI-Workspace-Projects-Propria-Consignatio-Intake/0718c80c-2342-4808-8b7f-0851ad815189.jsonl:410) | Claude; Consignatio/Intake; `main`. |
| H | [Images and visible tools](C:/Users/matts/.claude/projects/E--AI-Workspace-Projects-Propria/fa70bdb2-af81-4f16-8194-9fc14d7fcae0.jsonl:780) | Claude; Propria; `main`. |
| I | [Original bulk request](C:/Users/matts/.claude/projects/E--AI-Workspace-Projects-Propria/a235e3bd-d7c0-4a4d-bd1d-c322ca69d584.jsonl:776) | Claude; Propria; `main`. |
| J | ChatGPT **Sanity UI Framework Evaluation**, `6acc41d8-4c20-83ea-ac0e-699f8475f0dc` | All three returned turns read through `read_thread`; cwd/branch unavailable; assistant content partly opaque references. |
| K | ChatGPT **Compare Media Analysis Workflow**, `6ad042a5-2be0-83ea-ba63-2b34ae9952f9` | All four returned turns read; cwd/branch unavailable. |
| L | ChatGPT **Update Propria Documentation**, `6acb788e-c80c-83ea-987b-6d4b5fdaa9dd`, and **Branch · Update Propria Documentation**, `6acbb917-c1e4-83ea-b9b3-a32c2dbf8b87` | Returned pages exhausted; branch repeats original turns; cwd/code branch unavailable. |

## Requirements, fixes and acceptance

Implementation groups G0–G7 refer to the [repair plan](Workbench-rebuild-and-repair-plan-2026-10-15.md). Every row remains **open for live acceptance**. “Located in source” is a separate state from “works in the deployed application.”

| ID | Priority | Dated owner requirement and locator | Required resolution and acceptance | Group |
|---|---|---|---|---|
| HIST-01 | P1 | Sep22 C:3101: open indexed file/folder, relevance, hash, parser/extractor, preview, fill gaps. | One item stays identifiable through the complete journey. Apply the latest context/evidence boundary; do not invent a universal custody gate. | G2,G3,G5 |
| HIST-02 | P1 | Sep2 A:7389: “see if the metadata was applied correctly, fill in the gaps, not fill it all out.” | Derive known metadata with provenance, mark uncertainty, correct the gaps, save and reopen. Preview checks both parse and metadata. | G3,G4 |
| HIST-03 | P1 | Sep21 I:776 asks for bulk options for over 2TB; B:7552 says folder batching is part of it. | Exact file/folder/query selection, shared action preview, bounded scheduling, per-item exceptions. Avoid item-by-item UX. | G2,G5 |
| HIST-04 | P1 | Oct12 E:12,36,38: “not everything is a conversation”; entire package including chunks, events, timelines, entities, strategies, documents. | Every produced artifact is discoverable in the selected package and has applicable review/correction controls. | G3 |
| HIST-05 | P1 | Sep3 A:7746 distinguishes chats/messages; Oct12 E:232 names SMS, AI chat, screenshots/images, first/third party and device. | Type-appropriate reader and fields; source owner and participants explicit; irrelevant controls absent. | G1,G3 |
| HIST-06 | P1 | Sep14 G:410: select/filter/add/subtract; Sep25 B:10728 asks for broad metadata, people/topics/relevance/hindsight/entities/aliases. | Inspect extracted fields, preview applicable bulk edits, preserve originals and revisions, reopen. Relevance and hindsight remain separate fields. | G4 |
| HIST-07 | P1 | Oct3 D:22222,22237,22279: source came from another device; fix the workflow. | Device/account owner, sender, recipient, mentioned person and reviewer are distinct. Classification agrees across storage and review. | G1 |
| HIST-08 | P1 | Oct2 D:19375,19400: placeholders update all records; find existing contacts through catalog. | Persisted contact/alias receipt, provenance, participant readback and visible suggestions. Distinguish dry run from saved import. Current trace confirms missing materialization. | G1 |
| HIST-09 | P1 | Oct2 D:19499 asks what verifying a conversation means; D:19535 says unresolved aliases preclude confirmation. | Plain explanation of unresolved names and action consequences. Alias resolution is separate from formal evidence approval. | G1,G3 |
| HIST-10 | P1 | Oct3 D:22302,22342,22551: wrong classification affects tables/files; improve routing and state whether prior material was repaired. | Correct the routing rule centrally; preview affected historical set; distinguish future behavior from authorized backfill and its receipts. | G1 |
| HIST-11 | P1 | Oct7 F:4567: send to Surreal for analysis, then distinct evidence promotion; Oct2 D:18199 distinguishes discovery/intake/analysis/evidence. | Selected input preview, existing governed transfer, actual graph/result readback with source links. Promotion remains separate. | G6 |
| HIST-12 | P1 | Oct12 E:159 asks for graph beginnings/edges; Sep25 B:10807 asks to add missed events. | Entity/event/edge views explain findings in English, show support and uncertainty, permit correction/addition, and persist/reopen. | G3,G6 |
| HIST-13 | P1 | Oct12 E:641,643: all extractors failed on missing operating mode but looked successful. | A deliberately failing controlled run shows failed/partial state consistently in Activity, review and backend receipts. | G0,G5 |
| HIST-14 | P1 | Oct12 E:244,714,767,785: model choice, independent tools, Temporal retry and visible failure. | Retry selected failed stages with explicit inputs/model, preserve successes and provenance, return a real outcome. | G5 |
| HIST-15 | P1 | Oct12 E:3831: a failure two-thirds through 10k records must not redo all work. | Controlled interrupted batch resumes from a durable checkpoint without duplicate writes, with reconciled totals. | G5 |
| HIST-16 | P1 | Oct13 E:4008,4030: repeated Facebook messages, missing dates, failed steps. | Reconcile source/version/generation counts; preserve timestamps/timezone; stable paging; expose partial failures. Live audit independently found repeats; cause remains open. | G0,G3 |
| HIST-17 | P1 | Sep21 B:6757 rejects filtering only loaded rows; Sep22 B:8932,8981 asks for existing catalog/search tools. | Search actual declared corpus beyond current page; retain scope/selection; open exact source result. | G2 |
| HIST-18 | P1 | Sep2 A:7389; Sep21 B:6855,8128: original SBV viewer, original/parsed comparison, inline media. | Original and extracted content correspond visibly; attachment present/missing states distinguishable; source jumps work. | G3 |
| HIST-19 | P1 | Sep20 B:4412,4470: real sources 500MB to multiple GB; memory-safe extraction. | Paged/streamed large-source review and bounded processing with progress; no tiny-upload workaround. | G2,G5 |
| HIST-20 | P1 | Oct2 D:18843: mobile-ready preview for imported content. | Phone journey selects, reads, inspects properties, uses an action, and returns without clipped panes. Current browser audit fails this. | G3,G7 |
| HIST-21 | P2 | Oct12 E:3775: grouping and folding groups. | Collapse/expand useful groups; preserve exact selection; display group totals and partial failure. | G2 |
| HIST-22 | P1 | Sep21 H:780: images dominate over PDFs; Sep3 A:7806,7890: screenshots/OCR, sidecars, Snapchat/WhatsApp. | Explicit format/viewer coverage; representative image/OCR/sidecar and communication/media journeys. Unsupported formats are stated. | G3,G5 |
| HIST-23 | P1 | Sep3 A:8877,8906,8939: batch/folder/bucket intake and conversations across exports/types. | Preserve source packages/occurrences and related-export provenance; explain corroboration without flattening originals or multiplying displayed messages. | G2,G3 |
| HIST-24 | P1 | Sep21 H:1120: API/tools alone are insufficient; Sep2 A:2783: call existing activities through controls. | Every advertised action invokes the real tool, exposes current state and supplies an outcome. A tool-only delivery cannot close the screen. | G5,G6,G7 |
| HIST-25 | P1 | Sep3 A:7927 objects to rewritten parsers; Sep21 B:6014 adopts borrowing shape/code; Oct12 E:40,337 repeats supplied donors. | Capability inventory and reuse/adapt decision per screen, with source pin and functional acceptance. Preserve working tools. | G0,G3,G7 |
| HIST-26 | P1 | Sep21 B:6290 rejects excessive invented gates; Sep20 B:2240 rejects a read-only product for sorting/repair. | Each gate serves an actual contract; context review remains usable. Audit read-only scope is not a permanent product restriction. | G0,G4,G6 |
| HIST-27 | P2 | Sep25 B:10642,10687: repair options/step list, validate inputs, Temporal first. | Understandable steps, applicable parameter choices, early input validation, advanced orchestration detail on demand. Optional n8n editing is not a new prerequisite. | G5 |
| HIST-28 | P1 | Oct12 E:148,337: no demonstrations as substitutes; actual editable workflow. | Real representative browser journey plus authorized durable save/reopen/readback; source tests and component screenshots alone insufficient. | G7 |
| HIST-29 | P2 | Oct11 J user turns `995f859b-322a-4686-bbdc-2d2733fc1af5`, `ac530ec9-51d0-46e8-b468-8a718f7c33e3`, `a2984d9b-fb16-4d6e-8492-da38b9db29bd`: Sanity/Directus UI inquiry. | Record fit/reuse assessment against existing stack. Inquiry is not an adopted CMS migration decision. | G0,G7 |
| HIST-30 | P1 | Oct15 K user turn `b89a1049-9a57-4e6c-9dfd-c27824635eac`: “But I also want the screen.” | Media tools receive a usable intake/status/search/review screen. Earlier assistant claimed tests but no deployed screen; that claim was not independently verified here. | G3,G5,G7 |
| HIST-31 | P1 | Oct11 L user turn `9f604c29-ab7f-46f1-a10d-b37a7755bb32`: reconcile stale documentation and directions. | Current contract links requirement → code → deployment → live proof; superseded directions cannot recreate rejected workflow. | G0,G7 |

## Contacts: the missing handoff is documented

Source D establishes owner intent to use existing exports, an initial bug-finding dry run, a corrected second dry run, then a dependency hold. The 3 October 13:22 status at line 22705 says contacts were held until the device-holder filing fix landed; the same status says that filing fix was built/tested but not committed/deployed. It also holds Extract/Send to Surreal and dedupe.

The current [contact trace](contact-pipeline-diagnosis-2026-10-15.md) independently verifies `dry_run: true` in the actual workflow records, preserved parsed contact data, and absent current registry associations. Do not retroactively convert dry-run “created” counts into committed counts, blame a parser that retained the name, or resume old held work without validating its dependencies and current authorization.

## Conflicts resolved in the repair specification

1. The product must edit and repair; this audit remains read-only. These are different scopes.
2. Device/source ownership differs from sender identity. A familiar sender number cannot establish who owned the export device.
3. Discovery, intake, analysis and formal evidence are separate stages. “Completed” must name what actually completed.
4. September's hash wording is read with the newer root contract: ordinary context processing does not require a universal PostgreSQL/custody hop; evidence promotion remains explicit. This lane did not independently recover the later no-hash-context conversation, so the current root contract is the cited newer authority.
5. Earlier “one activity per file” proposals do not override later explicit independent tools/stages, durable checkpoints and retry requirements.
6. Tool tests, a source branch, a dependency declaration and a dry-run receipt do not establish an accepted screen.
7. Native package corrections and legacy normalized extraction corrections retain their own valid identifiers/contracts. A shared workspace can adapt both without pretending they are interchangeable.
8. Supplied GUI references require a reuse decision and a delivered action. Saving another reference list cannot close HIST-25.

## Search coverage and outstanding gaps

Existing Search/Smart Explorer and selected-store recall were used first; no broad repository reindex or transcript index was built. Primary transcript reads followed targeted locators. The counts below measure search coverage, not semantic review of every record.

| Surface | Enumerated / searched | Limits |
|---|---|---|
| Active local Codex | 123 JSONL files, about 1.25GB; 1,443 date-window candidate user-role records across 55 session IDs; 329 topic hits. | Candidates include automation, pasted history and handbacks; only selected verified owner passages enter the ledger. |
| Archived local Codex | 7 JSONL files, about 108MB; 192 candidates across 2 matching session IDs; 13 topic hits. | Not every archived turn semantically reviewed. |
| Local Claude | 8,770 JSONL inventoried; 3,901 modified since Aug31 searched, about 3.93GB; 2,389 candidate records across 121 sessions; 135 topic hits; 2,005 repeated same-session texts deduplicated. | Modification-date filtering and local retention do not establish all-platform completeness. |
| Code-branch context | Records include `main`, `HEAD`, `master`, Workbench fixes, mobile-imported, identity, parser/extraction and other feature/worktree branches. | Recorded execution branch is provenance, not proof of merge/deployment; not every extant Git branch was searched exhaustively. |
| ChatGPT active list | 9 pinned and 50 recent entries; relevant conversations J–L read through `read_thread`. | Active response had no pagination cursor; older active chats remain a coverage gap. |
| ChatGPT archives | 15 returned, page exhausted; 6 updated in the window; relevant “Reconcile Project Review” also read. | Some assistant replies are opaque content references; some long items are truncated. |
| Codex app archives | 100 summaries over two pages; second page reached before Aug31. | Many are delegated tasks. Summaries served as locators, not owner-quote proof. |
| Optional recall stores | Codex/Claude memory returned results; CNF/Remember returned zero. | Docstore search adapter failed; memsearch recall timed out. That is missing search coverage, not evidence of no relevant records. |

The 477 combined topic hits are not 477 distinct complaints. Unread candidates, opaque ChatGPT material, older active ChatGPT history and potentially absent local history remain open. Some older rollout paths no longer exist after migration. This ledger deliberately does not claim exhaustive review.

## How a complaint is closed

Each HIST row must have an owner, implementation pointer, exact deployed revision, representative browser journey, relevant backend receipt/readback, and remaining limitations. A row moves from Open to Implemented to Deployed to Verified only with its corresponding proof. Acceptance of a design, branch tests, Docstore publication or passing simulation cannot jump those states.

The [27 September reconstructed specification](E:/AI_Workspace/Projects/Propria/modules/Probata/probata/docs/planning/2026-09-27-workbench-spec-from-record.md) is useful secondary corroboration. Its historical transcript counts are its own dated claims, not this audit's coverage.
