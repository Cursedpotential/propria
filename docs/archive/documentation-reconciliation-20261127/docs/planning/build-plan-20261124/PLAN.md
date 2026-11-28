# Build plan — 2026-11-24

Byline: Claude Code · Fable 5.2 · 2026-11-24 16:10 EST. Status: **proposed, waiting for Matt's sign-off. No work goes out from this plan until he says so.**

## How to read this

- **Source of every row.** `H` = the original Intermediate Work Products handoff (`docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/`). `G` = the SurrealQL graph plan and its applied files (`surreal-graph-design-20261116/`, `phase4-20261122/`, `typed-analysis-20261123/`). `M` = Matt's ruling, with the date. `C` = added by Claude; every `C` item is also listed in "What Claude added" at the end so it can be struck.
- **Families** are the handoff's twelve record families R01–R12 (`foundation/Intermediate_Record_Model.md`).
- **Artifacts** are the handoff's six: Conversation Analysis Packet (CAP), Event Reconciliation Record (ERR), Evidence Assessment Card (EAC), Issue Analysis Card (IAC), Investigation Gap Ticket (IGT), Change Impact Record (CIR).
- **Outputs** are the eight living outputs: 1 Evidence and Assertions; 2 Chronology and Events; 3 People and Witnesses; 4 Parenting and Orders; 5 Issues and Proof; 6 Investigation and Discovery; 7 Case Strategy; 8 Litigation and Hearing Package.
- **Done-checks** are taken from the handoff's sixteen integration checks (`Implementation_Checklist.md`, written here as "check 1" … "check 16") and its eight queries (`Graph_Semantics.md`, "query 1" … "query 8"), or from the phase-4 README's live readback sequence. None are invented.

## Where things stand (verified 2026-11-24 16:00 EST)

| Fact | Evidence |
| --- | --- |
| One tree: `main` only, plus the parked geo branch Matt said to leave | `git worktree list`, `git branch -r` |
| Stores exist and are empty: `analysis/main` has 72 tables, `reference/case` has 13, zero rows of case data | `docs/receipts/2026-11-23-typed-analysis-apply.md`; live Messages API returns `{"items":[]}` (read by me) |
| The typed tables for almost every handoff form already exist in the store | applied files `phase4-20261122/01–06`, `typed-analysis-20261123/01–03` |
| Nothing writes to most of them. Of 43 required forms: 6 land typed, 4 lose their type, 7 are held with nowhere to land, 26 are never extracted | `ANALYSIS-TYPED-COVERAGE-20261123.md`, "Records and artifacts" |
| Messages view is deployed and empty | `https://workbench.tilapia-skilift.ts.net/workspace?view=messages` returns 200; API returns no items |
| SMS package stuck in `approving` since 11-23; Messenger thread with Katrina Kinzel has attachments only, no transcript | Codex, `docs/handoffs/HANDOFF-2026-11-24-selected-messaging-workbench.md` (not re-checked by me) |
| Two real AI conversations went through the Brain in the test tenant; a third of model calls returned empty at the 16,000-token cap; people do not link to identity | `docs/receipts/2026-11-24-brain-real-conversation-linktest.md` |
| Identity (people, numbers, names) is still in PostgreSQL; the SurrealDB identity tables are empty and keyed by full name | `docs/reviews/REVIEW-2026-11-24-shared-identity-surreal.md` |
| Personal history and Legal packs do not exist; only `ai_chat` (37 predicates, catch-all) and unfed `intermediate_context` | `modules/forks/inite-brain/packs/` |

## Work already out (before this plan)

| Builder | What it is doing | What it may still do before sign-off |
| --- | --- | --- |
| Codex | SMS adoption fix and preparing the Katrina Kinzel SMS thread. Matt is directing it in its own chat; it told me his instruction there is no deletions and no Messenger schema apply. | Continue under Matt's direct instructions. I send it nothing new. |
| Claude (Opus), identity step | Schema delta file, loader, read-only dry-run report. Applies nothing, loads nothing. | Finish and report. Nothing is applied until Matt sees the counts. |

---

## Phase 1 — Messages readable

**When done, Matt can:** open the Workbench and read his SMS, MMS and Messenger messages with Katrina Kinzel in one time-ordered list, and open any message's original record.

| # | Step | Input | Typed record → table | Family | Feeds | Builder | State now | Done-check | Src |
| - | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1.1 | Package holds the source whole, dependents together | SMS XML + attachments folder; Messenger thread folder with transcript + media | package in Container Studio; `source_file`, `source_provenance` | R01 | Output 1 | Codex | SMS present. Messenger transcript missing from all three packages | Package lists transcript and media together; file catalog hash recorded | M 11-16 (packages stay whole); G phase-4 README "D13" |
| 1.2 | Matt confirms the package: which device, whose, dates. Approval is the move | package | `review_decision`; `device`, `holder_of` | R12 | Output 3 | Matt acts; Codex fixes the stuck approval | SMS stuck in `approving` | Approval completes; package sits in its home folder with `.propria` | M 11-23 17:03–17:19 |
| 1.3 | Parser reads the package and lists threads | adopted package | SBV context records in Intake (full capture stays in Intake) | R01 | Output 1 | Codex | Deployed today; never run on an adopted human-message package | Root and element counts and attribute coverage match the source (README readback 3) | G 07; M 11-23 (SBV is the one SMS parser) |
| 1.4 | Matt picks whole threads | thread list in the SBV viewer | `review_decision` (`surface='sbv_preview'`, `target_field='selection'`), target `thread` | R12 | Output 1 | Matt | Not reachable until 1.2–1.3 | Reload shows the same decision; an unselected thread stays viewable in Intake | G phase-4 README; M 11-23 16:32 |
| 1.5 | Selected threads copied to per-source raw tables, every field | selected native records | `sms_backup_sms`, `sms_backup_mms` (parts, addresses, attachment links, record digest); Messenger raw tables (reviewed DDL, not applied) | R01 | Output 1 | Codex | SMS/MMS tables exist, empty. Messenger tables held by Matt's instruction to Codex | For one SMS, one MMS with attachment, one Messenger message: raw row beside source record, every field matched | M 11-24 13:24 (all raw data, per source); G 07 selected-copy flow |
| 1.6 | Raw rows projected into the one normalized message table, linked back | raw rows | `message`, `thread`, `same_message` | R01/R02 | Outputs 1, 2 | Codex | Code on main; never run on real data | Normalized message → raw occurrence and reverse lookup both work; retry gives the same counts (README readback 3) | G 07 B3; M 11-23 16:38 |
| 1.7 | Sender resolved to a person | sender identifier | `said_by` → `person` via `identifier`, `identifies` | R02 + entity layer | Output 3 | Phase 2 | Blocked on Phase 2 | Known person, time-scoped alias, unknown number and device holder each resolve as the Case API says (README readback 2) | G 05 §1.1–1.2; M 11-16 (unknown numbers stay numbers) |
| 1.8 | Workbench shows the merged list in time order with source links | `message` | read only (a view, not a store) | V02 | Output 2 | Codex | Live, zero rows | Ten consecutive real messages per medium match the source; an SMS and a Messenger message from one day appear in order | M 11-23 16:38; M 11-24 13:11 |

Known gaps inside this phase, from the plan's own text, not yet solved:

- **Same-second collision.** The normalized-message key can collide for two different messages with the same device, direction, address, time and body. The phase-4 README says to prove matching on real overlapping exports before a live writer uses that key. `G`
- **Raw XML byte offsets** are not in the applied SMS tables; the raw row keeps element position and SHA-256 instead. Source links for SMS use position and digest, not byte range. `G` (Codex handoff)
- **Messenger direction.** Canonical message rows need an identifier and direction; the export gives display names. Resolved by Phase 2 (account holder set once per export). `M 11-17` (device holder decides)
- **Other mediums** (iMessage, Google Voice, call logs) have no raw tables yet. Not in this phase. `G` phase-4 README "Other graph layers"

## Phase 2 — Identity: one stable person ID

**When done, Matt can:** see real names on every message; add a screen name or number to a person once and have every message under it resolve.

| # | Step | Input | Typed record → table | Family | Feeds | Builder | State now | Done-check | Src |
| - | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2.1 | Finish the identity tables: stable person ID; name-type identifier kinds (screen name, nickname, legal, maiden, misspelling, initials); platform in the identifier key; every raw spelling kept; status and period on each link; merged person points at survivor | applied `reference/case` schema + review §1 | `person`, `identifier`, `identifies`, `reference_revision` (forward-migration file) and the same-ID copies in `analysis/main` | entity layer | Output 3 | Claude (Opus), out now | File being written; nothing applied | File parses on SurrealDB 4.0.1; applied only on Matt's yes | M 11-24 15:53; review 11-24 §1 |
| 2.2 | Load existing people and identifiers from PostgreSQL | PostgreSQL case identity registry | rows in the tables above, with history | entity layer | Output 3 | same | Loader + dry-run being written; nothing loaded | Dry-run counts reconcile with SQL; second run creates nothing; review cases M1–M6 | review 11-24 §3A, §4 |
| 2.3 | Copy identity into Analysis with matching IDs and revisions | `reference/case` | `analysis/main` `person`, `identifier`, `identifies`, `device`, `holder_of` | entity layer | Outputs 1–3 | same loader | not started | `(id, ref_rev)` equal between source and copy (phase-4 README "Identity") | G phase-4 README |
| 2.4 | Each distinct sender name or number in a selected thread becomes an identifier; Matt confirms whose it is, once | Phase 1 raw rows | `identifier` (unlinked until confirmed), `identifies` (proposed → confirmed), `review_decision` | entity layer, R12 | Output 3 | to assign | not started | An unknown number stays an identifier with no person until he links it | M 11-16 19:41; M 11-24 15:51 |
| 2.5 | Account or device holder set once per export or device | package confirm (1.2) | `holder_of` | entity layer | Output 3 | to assign | not started | Messages from the holder show as outgoing; others as incoming from the named sender | M 11-17 (device holder decides the table) |
| 2.6 | Switch the app's identity readers and writers from PostgreSQL to the SurrealDB tables, one writer | Go `caseidentity.Store` and its consumers | none (code) | — | — | to assign, after 2.1–2.3 | not started | Review cases M7–M9: every consumer returns the same IDs; no editable PostgreSQL identity path left | M 11-24 (ChatGPT session: "surreal. Not pg"); review 11-24 §1, §3A |

## Phase 3 — One AI chat through the thin vertical path

This is the handoff's own first milestone (`Implementation_Checklist.md`, "Implement the thin vertical path first"): one existing parsed conversation → a Conversation Analysis Packet referencing separately stored statements, observations, questions and event candidates → event reconciliation proposed → one evidence assessment and one issue or gap record → projected into the living outputs, with every intermediate revision traceable.

**When done, Matt can:** take one real conversation, see what he said in it as separate typed items tied to his exact words, keep or drop each, and see the kept ones in Claims and Timeline.

| # | Step | Input | Typed record → table | Family | Feeds | Builder | State now | Done-check | Src |
| - | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 3.1 | Conversation is chunked by the neural chunker; Matt checks the chunks. No metadata step; his approval is the commit | AI-chat package | chunk plan; `review_decision` | R01, R12 | — | done on main (not deployed) | Built and tested on devbox today | Deployed; his waiting run is unaffected; a new chat stops once | M 11-24 07:12–07:15; M 11-23 17:15–17:19 |
| 3.2 | Brain extracts from each chunk and holds the candidates | approved chunks | Brain held candidates (Brain store, not Analysis) | R02–R04 | — | to assign | Works in the test tenant with losses: 10 of 30 model calls empty at the 16,000-token cap; 5 of 15 chunks produced nothing; our caller cuts off at 600 s | No chunk returns empty for size; a document completes inside the caller's limit; check 8 (partial coverage is reported as partial) | M 11-24 08:44; receipt 11-24 |
| 3.3 | Matt reviews: Keep / Modify to keep / Not now / Drop. Default keep. Only junk is dropped | held candidates | Brain review decisions; Brain commit with `commitRef` | R12 | — | to assign | Review screen on main; "Modify to keep" is a marked stub | Each kept item carries its exact commit reference; a dropped item writes nothing (check 3: "I think / I remember" survive) | M 11-23 17:28–17:31; M 11-24 07:21 |
| 3.4 | Output filter turns committed Brain results into typed Analysis records | committed entities, facts, edges with source spans | `claim` (assertion and its qualified forms), `event`, `said_by`, `describes`, `mentions`, `participated_in`, `occurred_before`, `item_revision`, `processing_run`, `knowledge_snapshot` | R02, R03 | Outputs 1, 2 | to assign | Filter code on main (`server/analysis/intermediate/committed_publication.py`), run only against the empty test copy | Checks 1, 3, 4, 16: statement time separate from occurrence time; uncertainty words kept; "said" is not "true"; exact span and input revisions reproduce the finding | M 11-24 07:17; G 05 §1.4–1.7 |
| 3.5 | The run is frozen as a packet | the extraction run | `conversation_analysis_packet` | — | **CAP** | to assign | Lands typed for kept claims and events only | Check 7 (rerun makes a new snapshot, no duplicate events, no lost review decisions); check 15 (packet never points at a missing object) | H Graph_Semantics §"Six artifacts" 1 |
| 3.6 | A second telling of an event is proposed as new / same / related / split / defer; Matt decides; nothing merges on similarity | two event candidates | `event_reconciliation`, `same_event_as` | R03 | **ERR**, Output 2 | to assign | Manual merge built; never run on real events | Check 6; query 1 (all statements about one event, incompatible accounts included) | H artifact 2; M 11-24 07:53 (manual for now) |
| 3.7 | One evidence assessment: what a message or record does and does not support about one statement | one kept claim + one message from Phase 1 | `evidence_relation`, `evidence_assessment`, `proposition`, `supports` | R07 | **EAC**, Output 5 | to assign | Tables exist; nothing writes them | Check 4, check 5 (repeats are not independent support); query 8 | H artifact 3 |
| 3.8 | One open question or gap from the same conversation | one kept item | `question` or `lead`, `investigation_gap` | R04 | **IGT**, Output 6 | to assign | Tables exist; nothing extracts or writes them | Gap states what is missing and what would settle it; it authorizes nothing | H artifact 5 |
| 3.9 | Kept items appear in Claims, Timeline and the Graph card with a link to the exact turn | Analysis rows | read only | V02, V03 | Outputs 1, 2 | to assign | Screens on main read Analysis; never seen with real rows | Follow the span from Claims and Timeline back to the Intake turn (README readback 4) | G phase-4 README readback 4 |

## Phase 4 — The rest of the typed forms

The store already has a table for each. What is missing is the producer (a pack predicate that emits it) and the route in the output filter. Source for the state column: `ANALYSIS-TYPED-COVERAGE-20261123.md`.

**When done, Matt can:** have a conversation's thoughts, questions, leads, theories, strategies, conditions, decisions and drafts each land as its own item instead of being flattened into "claim".

| # | Forms | Table | Family | Feeds | State now | Needs | Src |
| - | --- | --- | --- | --- | --- | --- | --- |
| 4.1 | Report and quotation, allegation, denial, admission, observation report | `claim.statement_kind`, `claim.stance`, origin chain | R02 | Output 1, 5 | Lose their type (flattened to assertion) or never extracted | Predicate per form; filter sets `statement_kind` | H; G 05 |
| 4.2 | Recollection | `recollection` | R02 | Output 1 | Held with nowhere to land | Filter route; keeps memory wording, uncertainty, separate recalling and occurrence times | H check 1 |
| 4.3 | Event date and place qualifiers, participants in dispute | `event` qualifiers | R03 | Output 2 | Held with nowhere to land | Filter route | H |
| 4.4 | Thought by function, interpretation, interest, question, evidence lead | `interpretation`, `interest`, `question`, `lead` | R04, R06 | Outputs 6, 7 | Never extracted | Pack predicates + filter routes | H; Matt's typed objects |
| 4.5 | Issue and issue definition, proposition identity | `issue`, `issue_definition`, `proposition`, `issue_analysis` | R05 | **IAC**, Output 5 | Never extracted | Legal pack + filter; definitions seeded (the seed file failed on apply 11-23 and has a corrected version waiting) | H artifact 4 |
| 4.6 | Theory, assessment, strategy option, condition, decision, task | `theory`, `assessment`, `strategy`, `condition`, `decision`, `task`, relations `depends_on`, `assesses`, `records_decision_about`, `competes_with`, `reopens` | R06–R10 | Output 7 | Never extracted (episode hypotheses held) | Legal pack + filter. Independent lifecycle, viability, selection, authorization states (check 11) | H; M 11-24 07:20 (strategy, briefs, drafts all reach the legal side) |
| 4.7 | Draft work, draft revisions and branches, report, case-law citation as written | `draft_work`, `draft_revision`, `draft_revision_disposition`, `report`, `case_law_reference`, `forks_from`, `expresses` | R11 | Outputs 7, 8 | Held with nowhere to land / never extracted | Recover exact created works from conversations and attachments; check 12 | H; M 11-23 17:46 |
| 4.8 | Review result, change impact | `review`, `corrects`, `change_impact` | R12 | **CIR**, all outputs | Corrections land typed; change impact never extracted | Dependency traversal after a correction; check 13, query 7 | H artifact 6 |

Prerequisite for 4.1–4.7: the two atomic packs (Personal history, Legal) that replace the catch-all `ai_chat` pack, each predicate mapped to one table above. `M 11-24 07:16`. They do not exist yet and have no owner.

## Phase 5 — Behaviour records, good and bad

The handoff's "Add behavior analysis through the same path". This is the phase that compares what was said with what happened.

**When done, Matt can:** pull every instance of a described behaviour with its source words, see what contradicts it, and see a changed story side by side with the earlier version.

| # | Step | Table | Feeds | State now | Done-check | Src |
| - | --- | --- | --- | --- | --- | --- |
| 5.1 | Versioned behaviour definitions with criteria, exclusions, examples | `behavior_definition` (Reference and Analysis) | Output 5 | Table empty; twelve episode definitions exist in the `ai_chat` pack; their seed failed on apply | Check 9 (exact definition version kept) | H |
| 5.2 | Source-grounded observation of specific conduct | `behavior_observation` | Outputs 1, 2 | Never extracted | Anchored to accounts and context, with knowledge basis | H |
| 5.3 | Classification of an observation under a definition, with alternatives | `behavior_annotation` | Output 5 | Held with nowhere to land | Check 9 | H |
| 5.4 | Proposed link between separately recorded items (sequence, overlap, information flow) | `association_candidate` | Outputs 2, 5 | Never extracted | Check 10 (overlap is not motive); query 3 | H |
| 5.5 | Contradictions and changed stories | `contradicts_candidate`, `replaces`, `narrows`, `broadens`, `elaborates`, `repeats` | Output 5 | Tables exist; nothing writes them | Query 1; a candidate contradiction stays visible after it is reconciled | H; Matt's goal |
| 5.6 | Pattern hypothesis with episodes, counterexamples, comparison population | `pattern_hypothesis` | Outputs 5, 7 | Held with nowhere to land | Query 2 | H |
| 5.7 | Gatekeeping (plans with the child blocked, or the child used as a tool) tracked as an unofficial flag | to be placed on `behavior_definition` | Outputs 4, 5 | not started | — | M 11-23 17:36–17:41 |

## Phase 6 — The eight living outputs

Each is a view over the records above, not a new store. `H` "Each view is a query or projection, not another authority for the facts."

| Output | Reads | Earliest phase that gives it real rows | Screen today |
| --- | --- | --- | --- |
| 1 Evidence and Assertions | `claim`, `recollection`, raw message tables, `source_file` | 1 (messages), 3 (claims) | Claims; Messages |
| 2 Chronology and Events | `event`, `message`, `timeline_entry`, `occurred_before`, `same_event_as` | 1, 3 | Timeline; Messages; Graph card |
| 3 People and Witnesses | `person`, `identifier`, `identifies`, `mentions`, `said_by` | 2 | Graph card (people) |
| 4 Parenting and Orders | orders and obligations (no tables in the applied files) | not planned yet | none |
| 5 Issues and Proof | `issue`, `proposition`, `evidence_relation`, `evidence_assessment`, `contradicts_candidate`, behaviour records | 3 (one), 4–5 | none |
| 6 Investigation and Discovery | `question`, `lead`, `investigation_gap`, `task` | 3 (one), 4 | none |
| 7 Case Strategy | `theory`, `strategy`, `condition`, `assessment`, `decision`, drafts | 4 | none |
| 8 Litigation and Hearing Package | pinned selections of all the above, `report`, `draft_revision` | after 4–5 | none; legal side is out of scope for now (`M 11-23 17:36`) |

## Phase 7 — Code health (his standing rules, run beside the phases, never ahead of Phase 1)

| # | Work | State now | Done-check | Src |
| - | --- | --- | --- | --- |
| 7.1 | Remove Weaviate from the Probata side (148 live files) | Consignatio side done (6 text lines left) | My count on main is zero outside docs | M 11-24 08:46 |
| 7.2 | One definition for each shared value: bucket, server addresses, ports, store names, model names | Embedding model done (44 files still carry the old name, mostly in Weaviate-era code) | Count of literals on main is zero outside the definition | M 11-24 08:27–08:31 |
| 7.3 | Remove the Intake "live selection" panel that listened for Xplorer | present (`Intake/src/app/App.tsx:10`) | Intake builds without it | M 11-24 (Xplorer dead) |
| 7.4 | The caller's 600-second limit becomes one named setting | literal at `server/temporal/package_brain_activities.py:173` | A document completes; no literal | M 11-24 08:27; receipt 11-24 |

## Builders

| Builder | Use for | Rule |
| --- | --- | --- |
| Codex (one chat) | Phase 1, then 3.2–3.5 | One order at a time. Matt also directs it directly; his word there overrides mine. |
| Claude Opus agent | Schema and design steps (2.1–2.3, pack design for 4) | Design and files; applies nothing without Matt's yes |
| Claude Sonnet agents | Bounded build steps with a done-check (2.4–2.6, 3.6–3.9, 7.x) | Own files only; build on the devbox; commit to main |
| Claude (this chat) | Writes each order from this plan as step, input, output, done-check; checks results on main and the live site | Sends nothing while Matt is still planning |

## Not decided (shown, with no design attached)

1. **How messages are analysed** beyond being readable: entities, events, mood, multi-pass. Matt parked it on 11-23 16:38 for a later discussion. Phases 3–5 as written draw typed items from AI chats only.
2. **Personal history and Legal packs:** predicate lists, who writes them, his review of the lists before install in his own Brain tenant.
3. **The 16,000-token cap** that emptied a third of Brain calls: smaller chunks, a higher cap, or a different model.
4. **OpenRouter free providers** now receive his conversations for extraction; free providers may keep or train on what they are sent.
5. **Fresh start of the `chatgpt` container** (he ordered it 11-23; its dry-run list was never produced). His waiting run `package-process-efc6de69…` is still paused at chunk review.
6. **The Messenger raw tables:** he told me yes at 15:47 and told Codex not to apply them. Codex followed the later instruction. They are not applied.
7. **The test copy** `propria_test_analysis_20261124_45f58531` (schema only, zero rows) and the Brain test tenant `linktest_20261124`: keep or drop.
8. **Output 4, Parenting and Orders:** no tables exist for orders and obligations in the applied files.
9. **Same-second message collisions** (Phase 1 known gap): how two different messages with identical key fields are told apart.
10. **Identity cutover order** (2.6): before or after the first real conversation.

## What Claude added (strike any of these)

- The phase order 1 → 7. The handoff orders only the thin path first; Matt ordered messages first today. The rest of the ordering is mine.
- Splitting Phase 4 into eight rows by family.
- Putting Phase 7 beside the phases rather than before them.
- The builder table and which builder gets which step.
- Step 2.4 as a separate confirm step for sender names found in a thread.
- "When done, Matt can" lines.
- Item 10 in "Not decided".

## Addition, 2026-11-24 23:06

Classification, hindsight and the reference datasets are in [CLASSIFICATION-AND-DATASETS.md](CLASSIFICATION-AND-DATASETS.md). It is unsigned, like this plan.
