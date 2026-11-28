# Build phases: backend

> _Byline: Claude Code · Opus 5.5 · 2026-11-15; order corrected the same day; pauses, B3 gate and removals per Matt's 16:46–17:04 answers the same day. E1 exit's neural line corrected by Claude Code · Opus 5.5 · 2026-11-16 (S6)._
>
> **Order.** Matt's direction of 2026-11-15 14:17: Brain contract changes → chunks into Brain documents → router and LangExtract beside the Brain's own ai_chat extractor → compare → review, plus model reviews and multipass. Then his 14:53 instruction to verify intake earlier.
>
> **[Claude]** Each model review sits just before the phase that uses that model.
>
> **E1 comes first** **[owner 2026-11-15 15:39–15:40]**. Matt was asked "Do the engine work (E1) first, so the review pauses are built once?" and answered "Yes, E1 first".
>
> - Chonkie is a step in the same langchaingo/Temporal workflow.
> - Temporal handles human-in-the-loop by pausing between parts **[owner 16:46–16:50]**: P1 file metadata; P2 chunk boundaries, with the speaker and dates on each chunk; P3 held Brain candidates before commit. What Matt can adjust at each is listed in `WORK-PRODUCTS.md`.
>
> **Order:** B0 → B1 → **E1** (design sign-off first) → B4–B13, built inside the E1 workflow. B2 and B3 may run alongside E1: B2 is a vocabulary gate, and B3 is separate Brain code. **B3 is a hard prerequisite for B7 and B9:** no Brain document is created and no extraction starts until B3's hold-for-review is live.
>
> **Every phase:**
> - runs on the existing VPS devbox or the live service, never on the workstation;
> - is checked on the real `chatgpt` package (`IDENTITY.md`) unless stated otherwise;
> - purges any test rows afterwards;
> - stages explicit paths only;
> - if it adds a step, shows on the devbox that the step streams and stays under a checked memory bound, and reads formats and schemas from the one shared registry **[owner 2026-11-15 15:44, `docs/OWNER-RULES.md`]**.
>
> "Exit" is the test.
>
> **Old engine workflows** follow Matt's ruling of 16:59 (`REEVALUATION-20261115.md` §5d; per-row calls in `E1-ENGINE-DESIGN.md` §4a). Removed code is copied into `docs/archive/ARCHIVED-CODE-SNIPPETS.md` first **[owner 17:00]**. Anything else is removed, moved or retired only when Matt says yes; those items are listed in `GAPS.md`.

## B0. Preflight

- **Exit:** on the devbox, the following run and their results are recorded in `TASKS.md`, with failures listed as they are:
  - `go build ./...` and `go test ./...` in `modules/engine`;
  - `go test -tags fts5 ./...` in `modules/forks/sbv`;
  - `uv run pytest -q` and `ruff` in `modules/Probata/probata`;
  - the Brain unit tests;
  - the Workbench build.
- **Also:** current (non-receipt) docs that name SurrealDB 8471–8473 / 3.3.4 now say 8479 / 4.0.1.
- **Gotchas:** B-2.

## B1. Live intake verification **[owner 2026-11-15 14:53 "This will need to be done sooner."]**

- **Exit:** `docs/reviews/2026-11-15-vocabulary-alignment/A2-intake-followup.md` answers each of the five items, and its "not checked / blocked" list is answered or recorded in `GAPS.md` (E16) with an owner.
- **Status:** done 2026-11-15; A2 "B1 answers" written, residue recorded in GAPS E16.
- **Gotchas:** A-7, A-8, A-9.

## E1. One engine workflow **[owner 2026-11-15 14:42–14:44; "Yes, E1 first" 15:40]**

- **Goal:** one SBV-derived, Temporal-wrapped workflow for parse, extract and ingest, with a langchaingo front door.
  - It is `PackageProcessWorkflow`, evolved in place under `GetVersion` markers **[Claude, delegated by Matt 16:50]**.
  - Chonkie neural chunking is a step in it **[owner 16:50]**.
  - Human review is Temporal Update waits at three points: P1 file metadata, P2 chunks (boundaries, speaker and dates), P3 held Brain candidates before commit.
  - Each decision is an authenticated Platform API call that only Matt's identity may send **[owner 17:04]**.
  - The older `proffer` workflows are folded in.
- **First:** `E1-ENGINE-DESIGN.md` in this folder goes to Matt for sign-off before any engine code changes.
- **Exit,** on the VPS devbox:
  - Matt has signed off the design.
  - The `chatgpt` package re-runs through the evolved workflow, on a throwaway parity generation, to the same 225-row count and digest over the pre-label field set. The two recorded histories replay.
  - **P1 and P2** each wait and then resume on Matt's authenticated decision, per file. A decision from any other identity gets 403; a stale one gets 409.
  - The stages after P2 (Brain documents, extraction, P3, commit) are built but switched off until B3 is live. Nothing commits automatically.
  - `imessage_*`, `google_voice_html` and `google_chat_json` route to their SBV adapters.
  - One format and schema registry, kept as data, is read by Container Studio detectors, DuckDB templates, SBV, engine routes and extractors **[owner 2026-11-15 15:44]**.
  - The langchaingo agent, inside the rebuilt `proffer-worker` **[owner 16:50]**, starts the workflow and reads its status.
  - Chonkie's neural stack is installed on the Python worker from `deploy/docker/temporal-worker/requirements-chunking.txt`, and the image's build check confirms the installed versions match it (S6, 2026-11-16).
  - Every step streams; Python steps have a checked memory bound.
  - The old workflows follow `E1-ENGINE-DESIGN.md` §4a:
    - each removed one had no open run, and was copied into `docs/archive/ARCHIVED-CODE-SNIPPETS.md` before it was deleted;
    - the Brain failovers are still registered and labelled;
    - `go build ./...` and `go test ./...` pass.
- **Gotchas:** A-6, A-7, A-8, A-10.

## B2. Vocabulary decision (owner gate)

- **Exit:**
  - Matt has approved or struck each **[Claude]** row in `VOCABULARY.md`.
  - `modules/forks/inite-brain/propria/vocabulary-crosswalk.json` maps every current name from reviews A–E to the target name, and a unit test fails on any unmapped predicate or edge kind.
  - Whether to retire the `intermediate_context` pack waits for Matt (GAPS Q11); until then it is mapped and left installed.
- **Gotchas:** S-10, B-1, B-3.

## B3. Brain contract changes

These are Brain changes 1–4, plus nullable valid time, the entity enum and opening the door.

- **Exit:**
  - On the hosted Brain in tenant `context`, one synthetic document and one submitted candidate batch read back with:
    1. character spans in code points and UTF-16;
    2. `objectMeta` qualifiers (speaker role, hedge, knowledge basis, stance, `discovered_at`);
    3. held status that survives all runs settling;
    4. a correction saved by Matt that is reapplied after a forced reindex;
    5. a fact with no `validFrom`;
    6. entity types `person`, `location`, `device`, with `place` mapped to `location`.
  - Then all of it is purged.
  - `DOCUMENT_INGEST_ENABLED` is on, an `indexer:write` key is minted into the secrets store, and the job workers run under Temporal.
  - The Brain unit tests pass on the devbox.
- **Gotchas:** S-3, S-6, S-9, S-11, A-1, A-2, A-3.

## B4. Package metadata and tri-temporal labels at S1/S2

These are steps in the E1 workflow.

- **Exit:**
  1. **Parity first.** Before any new field, the `chatgpt` package re-runs and gives 225 canonical rows whose count and digest over the **pre-label field set** match the 2026-11-14 receipt.
  2. **Then the fields are added.** For `chatgpt` and one second-party SMS package, a query over the canonical records shows the following on 100% of rows, each filled or explicitly `unknown`:
     - `occurred_at` with offset, precision and `tz_source`;
     - a proposed `discovered_at`;
     - `recorded_at`;
     - named sender and recipients with raw identifiers, or `unresolved: <raw id>`;
     - communication party.
  3. The package shows `device_holder`, `device_id`, `platform`, `export_tool`, `export_format`, `source_party` (`first`, `second` or `third`), `acquired_at`, `acquisition_method` and `device_timezone`.
  4. Where package metadata lives is decided once (GAPS Q4) and recorded in `IDENTITY.md`.
  5. On the second-party package, outbound messages are attributed to its holder.
  6. `knowledge_time` is no longer used as a horizon.
  7. Completeness counts are recorded by year.
- **Gotchas:** S-5, S-7, S-8, A-9.

## B5. Per-file metadata review: backend and gate **[owner 2026-11-15 14:21]**

- **Exit:**
  - The metadata route returns every field in the P1 list of `WORK-PRODUCTS.md` with its proposed value and source.
  - A decision narrows, never widens. It returns 409 on a stale revision and 403 for anyone but Matt.
  - The E1 P1 pause releases each file to the next stage as soon as that file is approved; files not yet approved keep waiting.
  - Approved values, and the relevance checkbox, appear on the package's records.
- **Gotchas:** S-4.
- **Sync:** the frontend's F1 needs this.

## B6. Model review: segmentation and chunking

- **Exit:** a receipt in `docs/receipts/` for the segmenter (conversations by subject **[owner 2026-09-24]**) and the neural chunker settings. This phase covers AI chats and documents; messages are segmented on the analysis side, in stage 2 (`docs/OWNER-RULES.md` "Messages go straight into analysis", owner 2026-11-16; Claude Code · Opus 5.5 · 2026-11-16). It names the model and prompt, the misses on held-out stretches with Matt's labels marked apart from Opus/Fable labels, and Matt has seen the misses.
- **Gotchas:** S-10.

## B7. Episodes and chunks into Brain documents (S3)

Chonkie runs as a step of the E1 workflow (a Python Activity on the Python worker) **[owner 2026-11-15 15:39]**.

- **Exit:**
  - The 153 text turns are covered by episodes (B6 model) and by neural chunks of 16,000 characters or fewer, each with turn headers `[#n · date · role · speaker]`.
  - Matt can check and correct the split and chunk boundaries, plus the speaker and dates on each chunk, before Brain documents are created **[owner 2026-11-14 11:22 "addd a preview hitl step during split and chunck", OpenCode e252; 2026-11-15 16:46]**: the E1 P2 pause, with the fields in the P2 list of `WORK-PRODUCTS.md`.
  - Only after B3's hold-for-review is live: each chunk is one Brain document in tenant `context`, with `meta` per `IDENTITY.md`.
  - All documents read back.
  - A sample of 20 spans maps back exactly to canonical code points.
  - Each of the 61 created works is also its own Brain document.
- **Gotchas:** A-3, A-4.
- **Sync:** the frontend's F2 needs this.

## B8. Model reviews: router, NER, extraction, episode pass

- **Exit:** for the router, GLiNER NER, LangExtract, the Brain's `brain-extract` route and the episode-level `ep_*` pass, there is a receipt with:
  - model, prompt and examples;
  - held-out misses;
  - Matt's labels marked apart.

  Also: Matt has seen the misses; `recipes.py` examples are not used as evaluation evidence; every LiteLLM route is re-probed first.
- **Gotchas:** S-10.

## B9. Multipass extraction, held for review

- **Exit:**
  - Only after B3's hold-for-review is live: four passes run as steps of the E1 workflow (Activities on the Python worker), and candidates wait at the E1 P3 pause, before anything commits:
    1. router plus deterministic facts (code);
    2. **GLiNER as a Brain external indexer** (NER and dates);
    3. **LangExtract as a Brain external indexer**, and the Brain's own ai_chat extractor;
    4. the episode-level `ep_*` pass.
  - All candidates are **held**.
  - The candidate route lists them per extractor with offsets, qualifiers and kind labels.
  - Zero assistant turns are credited to a person.
  - Every `ep_*` candidate has a quote, a counter-reading and both parties checked.
  - Per-extractor misses against the B8 references are recorded.
- **Gotchas:** S-3, S-9, S-10, A-5.
- **Sync:** the frontend's F3 needs this.

## B10. Midpoint review: backend

- **Exit:**
  - The decisions route records tick-to-approve, corrections, the relevance flag (`relevant`, `irrelevant`, `unmarked`) and the flags `known_original`, `evidence_candidate` and `hindsight`.
  - Approved items commit.
  - The Conflicts queue lists conflicting accounts per event.
  - ACCEPTANCE A1, A3 and A6 pass on the real package.
  - What "irrelevant / remove" does waits for Matt (GAPS Q1).
- **Gotchas:** S-4, S-11.

## B11. Work products on the Brain

- **Exit:**
  - New view routes return the specifications in `WORK-PRODUCTS.md` from Brain facts plus full records.
  - Every row has a kind label and a source link.
  - Each work product's acceptance example passes on real data, or is recorded as blocked by a named phase (WP4 needs B12).
  - The hindsight filter changes the WP1 and WP3 results on one dated example (A9).
  - Whether the existing `views.py` is replaced or kept beside the new routes waits for Matt (GAPS Q11).
- **Gotchas:** B-4.
- **Sync:** the frontend's F4 needs this.

## B12. Analysis stage (designed after B10, then built)

- **Exit:**
  - Matt approves a short design covering support links, event identity, patterns across episodes, mood series, the order and obligation extractor (WP4), the testimony record, and the Legal-desktop name mapping (S-1, S-2).
  - ACCEPTANCE A2, A4, A5 and A7 pass on real data.

## B13. Evidence promotion: one path

- **Exit:**
  - Matt chooses the single promotion path (SurrealDB `evidence` namespace).
  - Promoting one primary source records it there with its original hash.
  - An attempt to promote an AI-chat item is refused (A8).
  - The other two paths stay as they are until Matt says what happens to them.

