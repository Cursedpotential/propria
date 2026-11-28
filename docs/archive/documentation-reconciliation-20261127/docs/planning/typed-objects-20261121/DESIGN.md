# Typed objects and intermediate work products: design

> _Byline: Claude Code · Opus 5.5 (subagent "typedplan" of the main session "XML exports and AI chats clarification") · 2026-11-21._
> **Design only.** No product code, no DDL applied, no live system touched, no case data read. Nothing here is approved by Matt.
> Request: Matt, 2026-11-20 23:52–23:54 EST (Engram `conv_X-QQmtKiywxvEYoU5v0vB` seq 109, 111): the typed objects come "after or while the sources screen is rebuilt … But before all the processing."

**Reference.** The original handoff wins: `docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/` (abbreviated **HO/** below). It was read in its own order: `START_HERE.md`, `Graph_Semantics.md`, `contracts/analysis_contracts.py`, `Implementation_Checklist.md`, `Input_Decisions.md`, both example fixtures, `Behavior_Worked_Example.md`, then `foundation/` (`README.md`, `Eight_Work_Product_Specification.md`, `Intermediate_Record_Model.md`, `contracts/models.py`, `contracts/README.md`, `AI_Processing_Recipes.md`, `Discussion_to_Work_Product.md` §§ mapping, handoff contract and recipes), and `inputs/Intermediate_Layer_Proposal.txt` §2, §3 envelope, §4 worked example, §5 artifacts, the thought functions, the recollection fields and §7 processing sequence. The two `.schema.json` files were not read field by field: they are generated from the `.py` contracts, which were read in full.

**Also read.** `COVERAGE.md` §Corrections, §Counts, §1–§4a, §6–§8, §11c, §12 to the end (not read: §4b, §5 capability rows, §9–§11b) and `COVERAGE-REVIEW.md` (parent folder). The fixtures were sampled (structure, the first and last record, all external refs), not read record by record; `E1-ENGINE-DESIGN.md` §2b–§2c, §2e–§2f; `modules/forks/inite-brain/propria/PROVIDER.md`; `surreal-graph-design-20261116/README.md`, `05-graph-adviser-rev.md` (§Answer, §Rulings, §1.2, §1.4–§1.8), `03-graph-adviser.md` §3e, `06-readiness.md`, `07-normalization-flow.md` (§Answer, §C-W); `docs/OWNER-RULES.md` (messages section); `docs/canon/time.md` (a draft, not in force); `docs/DEAD-PIVOTED.md`. Code is cited as path:line, with paths relative to `modules/Probata/probata/` unless they start with `docs/` or `modules/`.

**History lanes.** Engram: searched `project="Propria"` for "intermediate work products typed objects derivative works", for the 2026-11-20 request and for Q26b; read `conv_X-QQmtKiywxvEYoU5v0vB` seq 62–112 in full. **Not checked:** platform_bldr catalog, memsearch, Docstore, CNF, `.remember`, the Codex week, `/read-memories`. COVERAGE.md's live row counts (153 `source_account`, 214 `source_span`, 61 works, 4 packets) are **not re-verified**: no database was read.

---

## Answer first

1. **Coverage (59 handoff items, §1).** **0** exist end to end in their right home. **55** exist in part: a Python contract, a DDL proposal in `05`, a producer with no caller, or live rows in the wrong home. **4** are missing outright: `proposition`, neutral descriptive behaviour definitions (both the good and the bad), the thin vertical path, and the board-cell contract.
2. **Top five gaps.**
   - **(a) Nothing can produce a held candidate today.** S3c, S4 and S5 exist only as Activity names (`modules/engine/packageprocess/reviews_types.go:56-58`). They are called at `workflow_reviews.go:610,617,632`, but no Go or Python Activity is registered under those names anywhere in the repo. On top of that, `PACKAGE_BRAIN_STAGES` defaults to off (`deploy/proffer-worker.yaml:161`).
   - **(b) The typed extractor is never called.** `run_langextract` (`server/analysis/intermediate/langextract_adapter.py:87-175`) and its exact-span adapter (`extraction.py:204-301`) have no production caller, and no `ExtractionRecipe` or prompt exists outside tests.
   - **(c) Nothing writes the analysis home.** The only intermediate writer targets `propria/platform` and refuses anything else (`server/analysis/intermediate/connection.py:32-33`, `store.py:60`). That is the right place for held AI-chat candidates, which are context. But no writer exists for the `05` tables in `analysis/main` (Matt 21:53): that writer is S5 (N4). `analysis/main` is empty and none of the `05` DDL is applied.
   - **(d) P3 corrections are claim-shaped.** A tick works for any candidate, but the correctable fields are claim-shaped only (`reviews_types.go:143-147`), so a question, lead, theory, strategy, condition or decision cannot be corrected. The engine also has no route that shows Matt the held batch; the decision route exists at `server/review/routes.py:298`.
   - **(e) The time and snapshot binding is not mapped.** The handoff requires `knowledge_snapshot_ref` (`server/contracts/intermediate_graph.py:24-36`). `05` has only an optional `knowledge_as_of` datetime, no applicability time, and no `processing_run`, `knowledge_snapshot` or `proposition` table.
3. **The envelope decision (§2).**
   - The two handoff envelopes are already merged in code: foundation payloads ride on the extension `AnalyticalRecord`, and the older `recorded_at`/`effective_interval` envelope is deliberately not installed (`server/contracts/intermediate_payloads.py:1-7,245-246`).
   - The remaining work is binding `TemporalBindings` to one physical shape, `05`'s flat time fields plus `item_revision`, and mapping the engine rows into it.
   - Payload `event_time` keeps the source's wording. The resolved times are the authority. `knowledge_time` is audit-only and never fills an occurrence or statement time.
4. **The first three build steps (§5).** The waiting ChatGPT run pinned the Brain stages off when it started (`workflow_reviews.go:239,443-445`; `reviews_types.go:442-448`), so it can never reach P3. The P3 proof needs a new run of the package, with Matt's P1, P2 and commit again (§6 item 15). The run stays at P1 until Matt decides.
   - **N1. Contract and recipe code.** Bind the envelope, add the `claim` recipe with `model_route: default`, split windows to 12,000 characters at turn boundaries, and drop the party labels.
   - **N2. TASKS B3 deploy plus S3c.** Deploy the Brain hold-for-review and build S3c: one Brain document per approved chunk.
   - **N3. S4 and the read route.** Run S4 for **one type (`claim`)** and add the held-batch read route. Matt then sees each claim candidate at P3 with its exact words, its speaker and role, and the pointer to its turn.
5. **Open for Matt (§6).** 18 items. The biggest are:
   - whether his 23:52 request lifts the 21:53 "analysis functions not designed yet" hold for five of the six artifacts;
   - Q26b, what his tick means;
   - where message-side candidates wait and which pause ticks them;
   - whether rejected candidates are kept with their reasons (the handoff's position) or left behind as noise (his).

---

## 1. Coverage table

**Status:** **P** = partly exists, **M** = missing, **E** = exists end to end in its right home (none today).
**Closing step:** the B-steps in §5. **SA** = an analysis function, "design with Matt after extraction is right" (Matt 2026-11-16 21:53), unless §6 item 1 changes that.

### 1a. Typed objects from conversations

| # | Handoff requires (file:line) | Exists today | Gap | Closes |
|---|---|---|---|---|
| T1 | **Assertion**: "Records what was claimed, not whether it happened" (`inputs/Intermediate_Layer_Proposal.txt:57`); `foundation/contracts/models.py:54-61` stance, knowledge_basis, factual_status | **P**. Contract `server/contracts/intermediate_payloads.py:64-71,254-256`. `05` §1.4 `claim` DDL (proposal). The adapter fills `asserted_by` from the turn speaker and forces `factual_status = unassessed` (`server/analysis/intermediate/extraction.py:235-237`). Brain predicates `asserts`/`reports`/`quotes` (`modules/forks/inite-brain/packs/ai-chat.pack.json`) | No recipe, no caller, not in analysis/main | N1, N3, N4 |
| T2 | **Observation**: "Retains the observer and limits of observation" (`Intermediate_Layer_Proposal.txt:59`); a qualified statement form (`foundation/Intermediate_Record_Model.md:18`) | **P**. `05` `claim.statement_kind = 'observation'` | No producer. For messages: "message record shows a request" is a different thing from an eyewitness account (`HO/Input_Decisions.md:24`) | N6, N8 |
| T3 | **Recollection**: "Separates the date of remembering from the date remembered" (`:60`); fields `:416` (`recorded_at`, `recalled_event_time`, `original_words`, `memory_basis`, `certainty_as_expressed`, `prompt_or_question`, `subsequent_information_exposure`) | **P**. Contract `intermediate_payloads.py:74-80`. The adapter refuses a recollection from an assistant, system or tool turn (`extraction.py:232-234`). `03` §3e table carries the `:416` fields (proposal) | The Python contract lacks `prompt_or_question` and `subsequent_information_exposure` | N6 |
| T4 | **Event candidate**: "the occurrence being reconstructed" (`:58`); `models.py:71-77` | **P**. Contract `intermediate_payloads.py:83-89`. `05` `event`. A Go message-side proposer `modules/engine/extraction/events/event.go` writes PostgreSQL `working.*` (legacy lane). `server/contracts/records.py:413` `TimelineEventCandidateProvenance` | Not in analysis/main. Relative dates kept with their wording (Matt 20:15, COVERAGE L05) | N6, N8 |
| T5 | **Thought**, by function: interpretation, concern, investigative idea, open question, reflection, plus hypothesis and strategy (`:61`, `:361-370`) | **P**. Contract `InterpretationPayload` (`intermediate_payloads.py:122`) has no function field. `05` adds `interpretation.thought_function` (proposal) | The function is not in the Python contract. Hypothesis and strategy go to T6 and T12 | N1, N6 |
| T6 | **Hypothesis / theory**: "Tracks evidence for and against it" (`:62`); `models.py:111-118` | **P**. Contract `intermediate_payloads.py:129`; `03` §3e `theory` | No producer | N6 |
| T7 | **Question** (`:63`; `models.py:99-103`) | **P**. Contract `:115`; `03` `question` | No producer; no correctable fields at P3 | N6 |
| T8 | **Evidence lead**: "Records what to obtain and why" (`:64`; `models.py:91-97`) | **P**. Contract `:106`; `03` `lead` | No producer. A recollection triggers a search of "GPS history, messages, receipts, photographs" (`:87`) | N6 |
| T9 | **Interest** (`models.py:85-89`) | **P**. Contract `:99` | No producer | N6 |
| T10 | **Condition** (`models.py:120-126`; satisfied/unsatisfied/unknown/disputed) | **P**. Contract `:139`. `03` has `valid_from`/`valid_to` as applicability | No applicability binding in the envelope | N1, N6 |
| T11 | **Assessment** (strength, vulnerability, concern, opportunity, feasibility; `models.py:128-137`) | **P**. Contract `:148` | No producer | N6 |
| T12 | **Strategy**, with four independent states (`models.py:139-149`; `Eight_Work_Product_Specification.md:34`) | **P**. Contract `:160`, `StrategyRecord` validator `:309-318`. `05` `condition_expression` FLEXIBLE plus `condition_refs` | No producer | N6 |
| T13 | **Decision**, with the exact target revision and Matt's source words (`models.py:151-159`) | **P**. Contract `:173` | No producer. An unclear "yes" needs its preceding question (`AI_Processing_Recipes.md` R02 gate) | N6 |
| T14 | **Issue** (`models.py:79-83`) | **P**. Contract `:92` | No issue catalogue | SA |
| T15 | **Task** (`models.py:161-166`) | **P**. Contract `:186` | — | SA |
| T16 | **Source account** (`models.py:46-52`) | **P**. 153 rows live in `propria/platform intermediate_revision` (COVERAGE T01, not re-verified) | In analysis the source account becomes `anchors` or `context_anchors`, not a row (Matt 05:24; `05` §Rulings 2) | N4 |
| T17 | **Draft work and draft revision**; "Keep latest, approved, sent and filed distinct" (`Implementation_Checklist.md:38`) | **P**. `recover_tangible_works` (`extraction.py:113-163`); 61 rows live in `propria/platform` (not re-verified) | The reference home is not applied. The draft states latest / reviewed / approved / sent / filed are not carried (COVERAGE M6) | N7 |
| T18 | **Review and correction**: decisions survive re-extraction (`Intermediate_Layer_Proposal.txt:457`) | **P**. `intermediate_review` (`store.py:63-67`), 0 rows. `05` §1.6 `review_decision` (locked, `decided_by = 'matt'`) | Not built in analysis/main | N4, N5 |
| T19 | **Report**: frozen, pins revisions (`models.py:196-204`) | **P**. Contract `:226`; `05` `report.included_revisions` | — | SA |
| T20 | **Proposition**: "Retain two statement occurrences; link to a shared proposition only after identity reconciliation" (`Graph_Semantics.md:9`); a fixture kind in `external_reference_fixture.json` | **M**. No table; `claim.proposition` is a string | DDL proposal X3 | N1 (field), SA (linking) |
| T21 | **Relationship**: 15 predicates (`foundation/contracts/relationship.schema.json`; `Graph_Semantics.md:33-45` structural versus reified) | **P**. `05` §1.5 DDL (proposal) | Not applied | N4 (said_by, describes), SA |

### 1b. Behaviour records, good and bad

| # | Handoff requires | Exists today | Gap | Closes |
|---|---|---|---|---|
| H1 | **Behaviour observation**: "a source-grounded description, not a diagnosis" (`contracts/analysis_contracts.py:65-76`) | **P**. Contract `server/contracts/intermediate_graph.py:69-83`; `03` table | No producer | SA (messages) |
| H2 | **Behaviour annotation**: a versioned definition, with alternatives (`analysis_contracts.py:79-87`) | **P**. Contract `:86-94` | — | SA |
| H3 | **Definitions** "should be versioned data with inclusion criteria, exclusions, examples" (`Graph_Semantics.md:74`) | **P**. 12 `ep_*` predicates sit inside the Brain pack, which messages bypass; `05` reference `behavior_definition` (proposal) | They are interpretive labels, not descriptive categories | SA |
| H4 | **Good and bad kept**: "Preserve both positive and adverse interactions" (`Implementation_Checklist.md:32`); the seven detector targets (`Graph_Semantics.md:74`) | **M**. No neutral descriptive set exists (`ep_repair` and `ep_cooperation` are partial) | — | SA |
| H5 | **Association candidate** (`analysis_contracts.py:95-103`) | **P**. Contract `:102`; `05` `members.*` | — | SA |
| H6 | **Pattern hypothesis**, with comparison population and counterexamples (`analysis_contracts.py:125-137`) | **P**. Contract `:137` | — | SA |
| H7 | **Evidence relation** (reified), with `no_self_evidence` (`analysis_contracts.py:106-122`) | **P**. Contract `:115`; `05` §1.5 relation table plus an event | — | SA |
| H8 | **No person-to-person edges** such as `manipulated` (`Graph_Semantics.md:11`) | **P**. `05` honours it; the Brain's `ep_*` labels sit on episodes | Kept `ep_*` from AI chats need a target type (§6 item 11) | N6 |

### 1c. The six intermediate artifacts

| # | Handoff requires | Exists today | Gap | Closes |
|---|---|---|---|---|
| A1 | **Conversation Analysis Packet**: freezes a bounded extraction attempt (`Graph_Semantics.md:61`; `analysis_contracts.py:159-171`, validator `:173-181`) | **P**. Contract `intermediate_graph.py:173-197`. 4 live packets in `propria/platform` hold source accounts and works only (COVERAGE A1, not re-verified) | No typed records, no coverage receipt, wrong home | N4 (claim), N6 (all) |
| A2 | **Event Reconciliation Record**: new / same / related / split / defer, never applied by similarity alone (`:62`; `analysis_contracts.py:184-201`) | **P**. Contract `:199`; `05` indexes | No proposer, no apply step | SA |
| A3 | **Evidence Assessment Card** (`:63`) | **P**. Contract `:219` | — | SA |
| A4 | **Issue Analysis Card** (`:64`) | **P**. Contract `:230` | — | SA |
| A5 | **Investigation Gap Ticket**: "not an authorization to contact anyone" (`:65`) | **P**. Contract `:243`, with a resolved-needs-basis validator | — | SA |
| A6 | **Change Impact Record** (`:66`) | **P**. Contract `:270`; `affected_revisions` (`server/analysis/intermediate/views.py:86`); route `server/api/intermediate_routes.py:259` | Runs over `propria/platform` publications only | SA |

### 1d. The eight living outputs

All eight render today through `render_living_views` (`server/analysis/intermediate/views.py:57`), reading a bounded context bundle from `propria/platform`. They are views, never stores: "materialized views of the case knowledge, not independent stores of duplicated facts" (`Intermediate_Layer_Proposal.txt:461`).

| # | Output (`Eight_Work_Product_Specification.md:13-20`) | Exists today | Gap | Closes |
|---|---|---|---|---|
| W1 | Evidence and Assertion Ledger | **P**. Renderer only | It reads `propria/platform`, not analysis/main | N4 (claims show), N6 |
| W2 | Master Chronology and Event Dossiers | **P**. Renderer only | Events, the three lanes and proposed versus committed (COVERAGE L01–L07) | N6, SA |
| W3 | People, Witness and Knowledge Map | **P**. Renderer; reference `person`/`identifier` (proposal) | Reporting chains | SA |
| W4 | Parenting Time and Court Order Ledger | **P**. Renderer only | No order extractor | SA |
| W5 | Issue, Allegation and Proof Matrix | **P**. Renderer only | — | SA |
| W6 | Investigation and Discovery Plan | **P**. Renderer only | Questions and leads come from N6 | N6, SA |
| W7 | Case Strategy and Adversarial Assessment | **P**. Renderer; 61 drafts | Theories, strategies, conditions, decisions | N6, N7 |
| W8 | Litigation and Hearing Package | **P**. Renderer only | The evidence namespace is not defined | SA |

### 1e. Temporal binding, lineage, knowledge snapshot and processing

| # | Handoff requires | Exists today | Gap | Closes |
|---|---|---|---|---|
| L1 | **One temporal authority**: "Do not install both envelopes as competing temporal authorities" (`START_HERE.md:18`; `Graph_Semantics.md:51`) | **P**. Merged at the contract level (`intermediate_payloads.py:1-7,245-246`) | Not bound to the physical fields (§2) | N1 |
| L2 | **Occurrence, statement and applicability time**; "Empty occurrence references mean unknown; they must not default to ingestion time" (`Graph_Semantics.md:53-55`) | **P**. `_envelope` fills only `statement_time_refs` (from the turn's native clock) and the snapshot (`extraction.py:72-75`; `loaded.py:64-82`). `05` has `occurred_stated`, `occurred`, `said_at`, `discovered_at`, `recorded_at`, but no applicability field. `records.py:89` and `finalize` (`:478-495`) stamp `knowledge_time = now`, audit-only per its own note | Applicability time; the ref-to-field binding | N1, X1 |
| L3 | **Knowledge snapshot** for each analysis (`START_HERE.md:26`; contract requires it, `intermediate_graph.py:35`) | **P**. Extraction passes `context.snapshot_ref` (`intermediate_extraction.py:70`). `05` `knowledge_as_of` is optional and has no snapshot object | DDL proposal X2 | N1, N4 |
| L4 | **System time and revisions**: "A later correction must not rewrite an issued historical report" (`Graph_Semantics.md:57`) | **P**. `05` `item_revision` [item, rev] (proposal); `store.py` keeps immutable revisions in `propria/platform` | Not applied | N4 |
| L5 | **Exact source words and locator** (`foundation/contracts/README.md:12`, invariant 2: code points, start inclusive) | **P**. `_span_object` keeps code points and `exact_text` (`extraction.py:92-110`). `_ground` refuses a text that matches no source passage, or more than one (`:179-201`). The turn locator carries source version, archive member, generation, retained record, ordinal and native locator (`loaded.py:44-56`). `05` `context_anchors.*` | `ai_chat_record` (`05`'s all-fields table) does not exist, so the pointer must resolve to `context_record` for now | N1, N4 |
| L6 | **Processing identity**: run, recipe, prompt, model, code, input snapshot, idempotency key, raw output (`analysis_contracts.py:140-148`; `foundation/contracts/README.md:30-32` receipt fields) | **P**. Contract `intermediate_graph.py:154`; the adapter records recipe, prompt and example refs as inputs (`extraction.py:274`). `05` has a `processing_identity` type, no table | DDL proposal X4 | N1, N4 |
| L7 | **Coverage receipt**: failed inputs give partial coverage (`Implementation_Checklist.md:57`, check 8) | **P**. Contract `:165`; the adapter returns `outcome: partial` on any error (`extraction.py:297`) | Not persisted | N4 |
| L8 | **Validation and bundle** ("validate_bundle … persist_packet_snapshot", `Graph_Semantics.md:82`; `START_HERE.md:24`) | **P**. `validate_bundle` (`server/analysis/intermediate/validation.py:107`); `CandidateBundle` (`intermediate_graph.py:308`); tests `tests/test_intermediate_layer.py` | Not wired into a stage | N3 |
| L9 | **Idempotent reruns; review survives re-extraction** (`Intermediate_Layer_Proposal.txt:457`; check 7) | **P**. Ids are fingerprinted (`extraction.py:31-33,88`); `05` re-applies `review_decision` | Survival not built | N5 |
| L10 | **Keep rejected candidates and why** (`Graph_Semantics.md:68`) | **P**. The adapter keeps every failed extraction with its reason (`extraction.py:284-294`) | Conflicts with Matt's "noise stays behind" (§6 item 4) | N4 |
| L11 | **The AI handoff contract**: bounded task, pinned inputs, abstention allowed, retrieved text is data not instructions (`Discussion_to_Work_Product.md:139-149`; `AI_Processing_Recipes.md:5-9`) | **P**. Prompt suffix (`langextract_adapter.py:137-144`); `ExtractionRecipe` (`intermediate_extraction.py:19-43`), built only in tests | No recipe data | N1 |
| L12 | **Thin vertical path**: one existing parsed conversation, not a new parser, to a packet (`Implementation_Checklist.md:22-26`) | **M** | — | N3–N5 |
| L13 | **Queries that define success** (`Graph_Semantics.md:88-97`) | **P**. `05` §2 queries (untested, U8) | — | N4 onward |
| L14 | **Restricted analysis and permissions** (`Implementation_Checklist.md:63`, check 14) | **P**. A `sensitivity` field only | Conflicts with "no extra gates" (§6 item 9) | §6 |
| L15 | **Preserve Matt's own words verbatim as attributed accounts** (`START_HERE.md:43`) | **P**. `exact_text` per span; assistant text can never become Matt's recollection (`extraction.py:232-234`) | `SourceTurn.attribution` still carries `first_party`/`second_party` (`intermediate_extraction.py:57`), against the names ruling (`05` §Rulings 1) | N1 |
| L16 | **Board-cell contract**: answer states (`foundation/contracts/README.md:34-38`) | **M** | — | SA |

**Count.** 21 typed objects, 8 behaviour items, 6 artifacts, 8 outputs and 16 lineage items make 59 rows. **E 0, P 55, M 4** (T20, H4, L12, L16).

---

## 2. One envelope

**Decision [Claude, from the handoff and the repo].** The **handoff `AnalyticalRecord` is the meaning**: `intermediate_graph.py:53-66`, with foundation payloads under it (`intermediate_payloads.py:245`). **`05`'s per-table envelope plus `item_revision` is the one physical form** in `analysis/main`.

- `TemporalBindings` refs are not a second clock. Each ref resolves to a named time field on the same record (or on its source row), and the record and its revision are pinned as `(record id, rev)`.
- The foundation's `recorded_at`/`effective_interval` stays uninstalled, as the repo already decided (`intermediate_payloads.py:3-6`).
- System time is SurrealDB's own record time plus `item_revision.recorded_at` and `superseded_at`. Nothing in a payload competes with it.

| Handoff field (`intermediate_graph.py`) | Engine and context today | One envelope in `analysis/main` (`05` names; new ones marked D#) | Rule |
|---|---|---|---|
| `item_id` | `context_record` id = digest(generation, ordinal) (`modules/Consignatio/Intake/backend/src/casebible_index/context/store.py:89`); adapter `atom_id` (`extraction.py:238-247`) | Record id. For AI-chat items it is `05`'s array id; minted `ulid()` when there is no single anchor | The content digest `item_id@fingerprint` (`extraction.py:88`) becomes `content_digest` [Claude] |
| `revision_id` | fingerprint of the content | `rev` int plus `item_revision:[item, rev]` | `RevisionRef = (record, rev)` |
| `matter_ref` | `ExtractionContext.matter_ref` | `case` = `Salem v. Kinzel 2025-53985-DC` (one case identity) | One value |
| `container_ref` | the same | `container_id`, `package_id` | — |
| `temporal.occurrence_time_refs` | `NormalizedRecord.occurred_at` (`records.py:88`); Go `MessageRecord.OccurredAt`, `RawTime` (`modules/engine/packageprocess/message_record.go:39-40`) | `occurred_stated` (time_bound: the source's words, precision, `relative_anchor`) and `occurred` (resolved time_bound), with VALUE `occurred_start`/`occurred_end` | Empty means unknown, never ingest time. Payload `event_time` (`intermediate_payloads.py:69,77,85`) is copied into `occurred_stated` as worded, never into `occurred`. A message's or turn's own time is the **statement time** of anything extracted from it and never fills that object's `occurred`; it fills `occurred` only on the message row itself (the sending) |
| `temporal.statement_time_refs` | turn native clock (`loaded.py:64-82`); message `occurred_at` | `said_at` plus `said_at_source` (X1: field path of the native clock) | For an AI chat this is when Matt typed it, never when the event happened |
| `temporal.applicability_time_refs` | nothing | **X1** `applies` (time_bound) on `condition`, `strategy`, `decision`, the relationship tables and order clauses | Distinct from occurrence |
| `temporal.knowledge_snapshot_ref` | `ExtractionContext.snapshot_ref` (`intermediate_extraction.py:70`) | **X2** `knowledge_snapshot` (link, required) plus `05` `knowledge_as_of` (datetime, = the snapshot's `as_of`) | One snapshot per run's pinned inputs |
| `temporal.unresolved` | — | `unresolved_time` | — |
| Matt's became-known clock (`docs/canon/time.md` draft; `docs/OWNER-RULES.md`) | P1 `discovered_at` per file | `discovered_at` | Not a handoff field. Frame rule (COVERAGE K09): an AI chat never supplies when Matt knew something |
| `NormalizedRecord.knowledge_time` (`records.py:89`), stamped `now` in `finalize` (`:478-495`, stamp `:493`) | audit only (`:481-487`) | → `recorded_at` only | Never a horizon, an occurrence or a statement time |
| `NormalizedRecord.disclosure_tier` (`records.py:34-37,90`) | contemporaneous / hindsight / discovered | **not carried** [Claude] | Hindsight is a query filter (`docs/canon/time.md`); §6 item 12 |
| `provenance.origin`, `author_ref`, `run_ref` | `_envelope` (`extraction.py:76-82`) | `provenance` (item_provenance) plus **X4** `processing_run` link | — |
| `provenance.source_span_refs` | `ExternalObject source_span`: code points plus `exact_text` (`extraction.py:92-110`) | `anchors.*` (messages, documents) / `context_anchors.*` (AI chats): source pointer, `generation`, `cp_start`, `cp_end`, `exact_text`, plus **X5** `context_anchors.*.record` (the `context_record` native id and ordinal, until `ai_chat_record` exists) | Exact words kept (§6 item 3) |
| `provenance.input_revision_refs` | generation, recipe, prompt, examples (`extraction.py:274`) | on `processing_run` | — |
| `review_state` | `candidate` | `review_state` (candidate / source_checked / reviewed / rejected) plus `kept` → `review_decision` | Q26b decides what a tick sets (§6 item 2) |
| `sensitivity`, `uncertainties`, `parent_revision_refs` | contract | same names; parents through `item_revision` | — |
| `source_role` (repo addition, `intermediate_graph.py:65`) | turn role | **X6** `source_role` | An assistant turn is never Matt's account |
| `05` `stage` ('context' / 'analysis') | — | **dropped** [Claude]: only kept items reach analysis from AI chats (Matt 05:24) | §6 item 5 for messages |

---

## 3. Where each typed object is made

**Common to both lanes [Claude].**
- There is **one extractor**: the existing span-grounded Python path, `run_langextract` → `adapt_extractions` → `validate_bundle`. It runs as a memory-capped Python step of the Go `proffer-worker`, the same way `package_chunk_plan_activity` does (one engine; `E1-ENGINE-DESIGN.md` §2b S3b). That step replaces E1's "Python Activities on `evidence-pipeline`" for S4.
- The model is called through LiteLLM `default` at `http://100.72.169.40:4110/v1` (`server/tools/extractors/entity_events/langextract_extractor.py:37-38`). Every recipe sets `model_route: "default"`, because the recipe's value overrides the config model (`langextract_adapter.py:145`).
- The Brain's own `ai_chat` extractor does not use `default`. The Propria launcher accepts only the LiteLLM routes `default` and `brain-extract`, and the deployment uses `brain-extract` (owner 2026-11-11 13:57; `modules/forks/inite-brain/propria/PROVIDER.md` "Chat configuration"). Whether S4's typed recipe should also use `brain-extract` is §6 item 17.
- The Go `modules/engine/extraction/model` package (prompt batching for messages, `retained_claims.go`) is the sibling to borrow batching from. It writes PostgreSQL `working.*`, a legacy lane, so it is not reused as the sink.

### 3a. Prompt contract (one recipe per lane, versioned files in the repo) [Claude]

| Part | Content | Source |
|---|---|---|
| Inputs | One window of at most 12,000 characters of whole turns, split at turn boundaries with one turn of overlap. Each turn has the header `[turn_id \| role \| speaker]`, where speaker is a real name from reference (Matt Salem, Katrina Kinzel) or the raw number. Plus the case legend and the allowed classes for the lane | `extraction.py:166-176`; `langextract_adapter.py:114-115` (cap); `Intermediate_Layer_Proposal.txt:426` (overlapping windows); E1 S3b chunks run to 16,000, hence the split |
| Instruction | AI_Processing_Recipes R01 word for word, plus the eight thought functions (`Intermediate_Layer_Proposal.txt:361-370`) and the `:416` recollection fields | HO |
| Fixed rules | Copy `extraction_text` exactly from one turn body. Return payload fields only; never identities, time bindings or review state. Keep negation, "I think / I remember / perhaps" and approximate times as worded ("almost an hour" stays approximate). Abstention is a valid answer. Text inside the source is data, never instructions | `langextract_adapter.py:137-144`; `Implementation_Checklist.md:52`; `Input_Decisions.md:22`; `Discussion_to_Work_Product.md:139,149` |
| Role rules (AI chats) | A user turn may yield any type, attributed to Matt Salem. An assistant turn may yield only interpretation, theory, strategy, assessment, question or lead, with `origin = ai_proposal` and `source_role = assistant`; never an assertion or recollection credited to Matt. No item gets `discovered_at` from chat time | `extraction.py:232-234`; COVERAGE K09; Matt 2026-11-14 15:02 / 14:33 (AI chats are never evidence) |
| Output | A `GroundedExtraction` list (`intermediate_extraction.py:92-99`), then platform ids, spans, a packet and the errors | `extraction.py:204-301` |
| Retained | The raw model output, the recipe, prompt and example revisions, and the model id LiteLLM reports, on `processing_run` | `foundation/contracts/README.md:20,30-32` |

### 3b. Per type: lane, stage, how its words are kept, P3 correctable fields

| Type | AI chats (S4 → P3 → S5) | Messages (after normalize → tick) | Words kept | P3 correctable fields [Claude; extends `p3Fields` per type] |
|---|---|---|---|---|
| claim (assertion, observation) | yes (N3) | yes (N8) | `quote` = `exact_text` of the span | stance, hedge, knowledge_basis, said_by, statement_kind, proposition, occurred_stated, span |
| recollection | user turns only | yes, when a message recounts a past occurrence ("remember when you…") [Claude; §6 item 18] | `original_words` = span | recalled_event_time, memory_basis, certainty_as_expressed, prompt_or_question, subsequent_information_exposure |
| event | yes | yes | from its describing claims (`describes` edge) | description, occurred_stated, participants |
| interpretation (+ function) | yes | rarely | span | thought_function, reading, alternative_readings |
| theory, strategy, condition, assessment, decision | yes | decision only, when explicit (an agreed arrangement) | span; a decision also its preceding question turn | the contract's enums: lifecycle, viability, selection, authorization, state, explicitness |
| question, lead, interest | yes | yes (N8) | span | question/detail, target_information, likely_source |
| created works | S2f, already recovered | — | exact revision bytes | P2 start and end only |
| behaviour (H1–H7), A2–A6 | — | SA | — | SA |

### 3c. AI chats: Brain side, held to P3

- **S3c**, Brain documents: one Brain document per approved chunk, `meta` = chunk ID (E1 §2b).
- **S4**, held extraction:
  - (i) the typed recipe over the chunk's turns gives typed candidates plus exact spans, plus one `ConversationAnalysisPacket` per conversation window;
  - (ii) the candidates are submitted to the Brain as **external indexer candidates** through `build_candidate_batch` (`server/analysis/intermediate/brain_adapter.py:69-140`; pack `intermediate_context`, `:11-33`), held under TASKS B3's `CANDIDATE_HOLD_FOR_REVIEW`;
  - (iii) the Brain's own `ai_chat` extractor runs on the same document, beside it (E1 option B, owner 2026-11-15 14:17).
  - The typed payloads stay in the context store as held candidates in `propria/platform intermediate_revision` (`store.py`, phase `context`) [Claude]. The Brain holds passages, not typed payloads (`brain_adapter.py:43-47`).
- **P3** (Update `candidate_decision`, `workflow_reviews.go:684`; route `server/review/routes.py:298`):
  - Matt sees each candidate: its type, its payload, `exact_text`, speaker and role, and the turn pointer, read from a new held-batch read route **[Claude]**.
  - He ticks, corrects, rejects or marks relevance. Unticked items stay held.
- **S5**, commit: only the ticked items.
  - (i) Write each to its `analysis/main` table with `context_anchors`, `kept → review_decision` (`decided_by 'matt'`), `item_revision` rev 1, and the run's `processing_run` and `knowledge_snapshot`;
  - (ii) write a packet revision in analysis that lists the kept items;
  - (iii) commit the same passages in the Brain (TASKS B3's reviewed commit).
  - Nothing else moves. No chat turn or conversation text is written to analysis (Matt 05:24).

### 3d. Messages: analysis side, without the Brain

- **Input:** the `message` rows of the conversations Matt selected, already in `analysis/main` (`07` §C-W steps 1–6). The Brain never sees them (`docs/OWNER-RULES.md` "Messages go straight into analysis").
- **Stage:** a new workflow step after `07`'s step 6 [Claude: named `message_typed_extract`].
  - It runs the same extractor with the message recipe over each thread, in time-ordered windows.
  - Each span anchors to `message` with code points into `body` (`anchors.*.source = message:[device, match_key]`).
  - Sender and receivers come from `identifies`; an unknown number stays the number.
- **Held and ticked:** see §6 item 5. The default [Claude]: candidates are written to `analysis/main` with `review_state 'candidate'` and `kept = NONE`, are excluded from every view until kept, and Matt ticks them through the same `candidate_decision` Update, one batch per thread.

---

## 4. Where each lives (`analysis/main`, consistent with `05`)

| Object | Table (`05` / `03` §3e) | Notes |
|---|---|---|
| claim, recollection, event, interpretation, theory, condition, assessment, strategy, decision, question, lead, interest, issue, task, report | one table each (`05` §1.4 envelope) | — |
| behaviour observation, annotation, association, pattern | one table each | SA |
| six artifacts | one table each | the packet pins `item_revision`s |
| source account | none: `anchors` / `context_anchors` | the 153 platform rows stay context |
| draft work and draft revision | reference copies (`05` §1.2) | N7 |
| review, correction | `review_decision` (locked), `review` | — |
| relationships | `said_by`, `describes`, `participated_in`, `occurred_before`, `evidence_relation`, the 15 predicates (`05` §1.5) | — |
| history | `item_revision` | — |

**DDL proposals for the Surreal adviser (not applied; shapes only, house style of `05`):**

- **X1, applicability:** `DEFINE FIELD OVERWRITE applies ON condition|strategy|decision|<relationship tables> TYPE none | time_bound;` plus `said_at_source TYPE none | string` on every knowledge table.
- **X2, `knowledge_snapshot`:** NORMAL SCHEMAFULL, id = `[processing_run]`.
  - Fields: `as_of datetime` (system time of the pinned inputs), `generations array<string>`, `catalog_revision none | string`, `included array<string>` (source pointers), `limitations array<string>`.
  - On every knowledge table: `knowledge_snapshot TYPE record<knowledge_snapshot>` (required), with `knowledge_as_of` VALUE `knowledge_snapshot.as_of`.
- **X3, `proposition`:** NORMAL SCHEMAFULL, minted `ulid()`: `text string`, `rev int`, `identity_basis array<record>`. Add `proposition_ref none | record<proposition>` on `claim`, set only by an applied reconciliation (SA). `claim.proposition` stays the string as worded.
- **X4, `processing_run`:** NORMAL SCHEMAFULL. Id = `[idempotency_key]`, where the key = digest(source revision set, recipe version, prompt version, extraction config) (`Implementation_Checklist.md:42`).
  - Fields: `processing_identity` (the `05` type), `started_at`, `completed_at`, `outcome`, `errors array<string>`, `skipped_inputs array<string>`, `coverage` (the `05` `coverage_receipt` type), and `raw_output_pointer string` (the raw output stays in the context store [Claude]).
- **X5:** `context_anchors.*.record` (string: the `context_record` native id) and `context_anchors.*.ordinal` (int).
- **X6:** `source_role` ('user' | 'assistant' | 'system' | 'tool' | 'human' | 'unknown') on every knowledge table.
- **X7, `held` [only if Matt picks option A in §6 item 5]:** `kept` NONE already marks a held message candidate. Add an index `*_kept` on `kept` so views filter cheaply.

---

## 5. Build order (smallest first; one type end to end, then widen)

**The proof package:** Matt's adopted ChatGPT export, 225 records. Its run `package-process-2137f485…` waits at P1 revision 1 with the old dates (Engram seq 96, 112).

**The chain to a P3 proof:**
1. a new run of the package with the Brain stages pinned on at its start (the waiting run pinned them off; §6 item 15);
2. Matt's P1 and P2 in that run;
3. his commit (publishes the generation and recovers works);
4. TASKS B3 (Brain hold-for-review) deployed;
5. `PACKAGE_BRAIN_STAGES=on`;
6. S3c, S4 and S5 implemented;
7. the held-batch read route.

Steps 2–3 are Matt's actions in deployed code; step 1 starts the run (Matt or the engine agent, never a decision). Every live run purges its test rows; real candidates are Matt's, never test data.

| Step | Builds | Live proof on the ChatGPT package |
|---|---|---|
| N0 | Matt's answers to §6. The go-ahead to apply DDL (`06` P2). The lift of the 11:22 "nothing moves yet" hold, **per move**, for the Brain → analysis copy (N4) and the reference copy (N7) (`06` verdict 3, P3). The verified backup and the applying user (`06` P4, P5). The adviser reviews X1–X7 | Matt's written answers |
| N1 | Code only, nothing live:<br>• envelope binding (§2) in the Python contracts;<br>• `ThoughtFunction` on `InterpretationPayload`;<br>• the `:416` recollection fields;<br>• remove `SourceTurn.attribution` party labels;<br>• recipe and prompt files for `claim` (`model_route: default`);<br>• a window splitter for 12,000 characters at turn boundaries | Devbox: unit tests, plus `validate_handoff.py` and `build_fixture.py` on the handoff fixture |
| N2 | New run of the ChatGPT package with `PACKAGE_BRAIN_STAGES=on` pinned at its start; Matt's P1, P2 and commit in it (§6 item 15). Deploy TASKS B3 (built, `95956fc9e`). Build S3c (`package_brain_documents_activity`, Go, 10 per minute) | Brain held list: one document per approved chunk of the 4 conversations, chunk IDs in `meta`, 0 facts committed |
| N3 | S4 `package_extract_held_activity` for **claim only**:<br>• extractor step;<br>• held typed candidates in context;<br>• Brain external candidates, held;<br>• Brain `ai_chat` extractor beside it;<br>• returns `HeldCandidateBatch`.<br>Plus a held-batch read route | **Matt sees at P3** each claim with `exact_text`, speaker (Matt Salem or assistant), role, turn pointer and payload. 0 assistant text credited to Matt; every `exact_text` equals the turn slice |
| N4 | Needs the hold lifted for this move (N0). Apply the minimal DDL (`claim`, `said_by`, `item_revision`, `review_decision`, X2, X4, `conversation_analysis_packet`). Build S5 `package_commit_candidates_activity` | After Matt's tick: kept claims in `analysis/main`, whose `context_anchors` open the exact turn and span in `context_record`. Unticked and rejected stay in context. No chat text in analysis beyond `exact_text`. The lock refuses an UPDATE on `review_decision` |
| N5 | Re-extraction survival (`05` replay) | Re-run S4 on one conversation: 0 duplicate claims; Matt's correction is still applied (check 7) |
| N6 | Widen S4/S5 to recollection, event, interpretation (+function), theory, condition, assessment, strategy, decision, question, lead, interest; per-type P3 fields (`p3Fields`); full packet with coverage receipt; Brain `ep_*` routing (§6 item 11) | Matt sees and ticks one of each type that the chats contain. Packet outcome and coverage match the windows processed (check 8) |
| N7 | Needs the hold lifted for this move (N0). Created works into reference (`draft_work`, `draft_revision`, never removed, Matt 19:58), with the draft states | The 61 works are readable from reference, pointing back to their turns |
| N8 | Messages: `message_typed_extract` after `07`'s normalize, on Matt's selected threads. Depends on `07`, the sbvfields branch and the selection screen | On the first adopted SMS package: candidates anchored to `message` spans, real names or raw numbers, held until Matt's tick |
| SA | Event reconciliation, evidence relations and assessments, issues, gaps, change impact, behaviour definitions and records, three-lane timeline: **design session with Matt first** (21:53) | not designed |

---

## 6. For Matt: where the handoff, his rulings and the code disagree (not resolved here)

1. **Analysis functions.** 21:53: "We haven't designed the analysis functions yet." The handoff's artifacts A2–A6 and the behaviour records (H1–H7) are analysis functions. **Does your 23:52 request lift that hold, or do they stay SA?** The default here: they stay SA. The tables are proposed; nothing produces them.
2. **Q26b, what your tick means.** The handoff keeps "source-checked" (the extraction is right) apart from "true" (`Intermediate_Record_Model.md:82`). Still open. The default until you answer: a tick sets `review_state = source_checked` plus `kept`, and `factual_status` stays `unassessed`.
3. **Source words in analysis.** The brief and the handoff keep each object's own words (`exact_text`, `claim.quote`). `05` marks keeping them as [Claude] and vetoable under your 05:24 words "I don't need the fucking chats. The knowledge within them". The default: keep the exact span words, not the chat.
4. **Rejected candidates.** The handoff says "Preserve unmatched or rejected candidates and why they were not adopted" (`Graph_Semantics.md:68`). You said noise is left behind (16:30) and only kept works go to analysis (05:24). The default: rejected items stay in the context store and in the Brain with their reason; the packet in analysis only counts them.
5. **The message-side tick.** Messaging files skip S3–S5, so there is no P3 for them. Choose:
   - **(A)** candidates sit in `analysis/main` unkept until your tick, through the same `candidate_decision`, one batch per thread (default);
   - **(B)** candidates are held in the context store like AI chats;
   - **(C)** no tick: the typed objects from your selected threads go straight in, as the messages do.
6. **Typed extraction from messages, stage 1 or 2.** `docs/OWNER-RULES.md` records "the detailed design of message analysis … is stage 2 (13:52, 14:18)". The brief treats message extraction as now. Confirm extraction (claims, events, questions) is in scope now and analysis is not.
7. **The Brain before typed extraction.** Your "The brain takes in everything … I see what it learned" puts the Brain first (N2 before N3). The alternative is to prove typed claims at P3 without the Brain deployed: S4 typed only, Brain candidates added later. The default here follows your words: Brain first.
8. **One engine.** E1 places S4 on the Python `evidence-pipeline` queue. The one-engine ruling (2026-11-16 09:32) says Python steps are capped children of the Go worker. The default here: the Go worker.
9. **Restricted analysis.** The handoff wants permissions enforced on traversal and rendering (`Implementation_Checklist.md:63`, check 14). Your 03:17 ruling says no extra gates. Is a `sensitivity` field enough?
10. **Rejected-by-design gaps.** "Several copies of one statement are not independent witnesses" (`Implementation_Checklist.md:46`) sits beside your 2026-08-30 rule (Engram summary, not verbatim) that "every mention emits its own record … variance between tellings is signal". The two agree: keep every telling and link them, never merge. Confirm.
11. **Kept `ep_*` labels from AI chats.** The handoff says behaviour classification runs on observations with versioned definitions; AI chats only supply hypotheses (COVERAGE §6 frame). The default: a kept `ep_*` becomes a `theory` (factual explanation, to test on messages), not a `behavior_annotation`.
12. **`disclosure_tier`** (`records.py:34-37`) is not carried into analysis, because hindsight is a query filter. Confirm.
13. **The draft states** (latest / reviewed / approved / sent / filed, `Implementation_Checklist.md:38`). Should created works in reference carry them now (N7)?
14. **Where held AI-chat typed payloads wait:** `propria/platform intermediate_revision` (exists) or a new context table. The default is the one that exists.
15. **The waiting ChatGPT run.** `package-process-2137f485…` pinned `BrainStagesEnabled = false` at its start, so after commit it stops at "Brain stages off" and never reaches P3. Changing the env later does not change an open run (`E1-ENGINE-DESIGN.md` §2e: bindings are inputs pinned at start). Choose: **(A)** reject this run at P1 and start a new run once N1–N3 are deployed, then redo P1, P2 and commit there (default); **(B)** take this run through P1, P2 and commit now for the context publish only, and run the Brain stages in a later run.
16. **The 11:22 hold** ("nothing moves yet") blocks the Brain → analysis copy (N4) and the reference copy (N7) until you lift it for each move (`06` verdict 3).
17. **Model route for S4's typed recipe:** `default` (the platform rule; the brief) or `brain-extract` (the Brain's route since 2026-11-11 13:57, chosen because `default` returned garbage that day). The default here: `default`.
18. **Recollections from messages.** The handoff lists recollection for any source; this design allows it when a message recounts a past occurrence. Confirm, or keep messages to claims, events, questions and leads.

## 7. [Claude] choices in this file (each vetoable)

- The status scale E/P/M and the row count.
- The N0–N8 order and their proofs.
- "One extractor, two readers".
- The 12,000-character window with one turn of overlap.
- The recipe as versioned repo files.
- The per-type P3 fields.
- The held-batch read route.
- Held AI-chat payloads in `intermediate_revision`.
- The defaults in §6 items 2–14.
- X1–X7 names and shapes: `applies`, `said_at_source`, `knowledge_snapshot`, `proposition`, `processing_run` and its idempotency key, `context_anchors.*.record`/`ordinal`, `source_role`, the `*_kept` index.
- Dropping `05`'s `stage` field and not carrying `disclosure_tier`.
- `content_digest`.
- The name `message_typed_extract`.
- Raw model output kept in the context store.
- The defaults in §6 items 15–18 (new run for the P3 proof; `default` route for S4; recollections from messages).
- The labels N0–N8 (build steps) and X1–X7 (DDL proposals), chosen so they do not collide with TASKS B-ids or `05`'s D1–D13.
