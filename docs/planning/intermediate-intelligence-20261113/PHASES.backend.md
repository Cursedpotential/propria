# Build phases: backend

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._
>
> **Order.** The order is Matt's direction of 2026-11-15 14:17 (Brain contract changes → chunking into Brain documents → router and LangExtract beside the Brain's own extractor → compare → review; plus model reviews and multipass) with his 14:53 instruction to verify intake earlier. Placing the engine refactor at B4 is **[Claude]**: Matt queued it "after we figure out the plan" (14:44).
>
> **Every phase:**
> - runs on the existing VPS devbox or the live service, never on the workstation;
> - is checked on the real `chatgpt` package (`IDENTITY.md`) unless stated otherwise;
> - purges any test rows afterwards;
> - stages explicit paths only.
>
> "Exit" is the test, not a description of the work.

## B0. Preflight

- **Goal:** know the baseline before changing anything.
- **Exit:** on the devbox, the following run and their results are recorded in `TASKS.md`, failures listed as they are:
  - `go build ./...` and `go test ./...` in `modules/engine`;
  - `go test -tags fts5 ./...` in `modules/forks/sbv`;
  - `uv run pytest -q` and `ruff` in `modules/Probata/probata`;
  - the Brain unit tests;
  - the Workbench build.
- **Also:** `propria/RUNTIME.md` and the receipts that name SurrealDB 8471–8473 / 3.3.4 now say 8479 / 4.0.1.
- **Gotchas:** B-2.

## B1. Live intake verification **[owner 2026-11-15 14:53 "This will need to be done sooner."]**

- **Goal:** answer every "not checked" intake item from live or schema reads.
- **Exit:** `docs/reviews/2026-11-15-vocabulary-alignment/A2-intake-followup.md` answers each of the five items, and its own "not checked / blocked" list is either answered or written into `GAPS.md` with an owner. **Status:** A2 written 2026-11-15; its blocked list still to triage.
- **Gotchas:** A-7, A-8, A-9.

## B2. Vocabulary decision (owner gate)

- **Goal:** one vocabulary before code changes.
- **Exit:**
  - Matt has approved or struck each **[Claude]** row in `VOCABULARY.md`.
  - `modules/forks/inite-brain/propria/vocabulary-crosswalk.json` maps every current name from reviews A–E to the target name, and a unit test fails on any unmapped predicate or edge kind.
  - The `intermediate_context` pack is retired; its 19 passage predicates are mapped or dropped.
  - The `ep_*` set is the behaviour definition set.
- **Gotchas:** S-10, B-1, B-3.

## B3. Brain contract changes

These are Brain changes 1–4, plus nullable valid time, the entity enum and opening the door.

- **Goal:** the Brain can hold what the plan needs.
- **Exit:**
  - On the hosted Brain in tenant `context`, one synthetic document and one submitted candidate batch read back with:
    1. character spans in both units (code points and UTF-16);
    2. `objectMeta` qualifiers (speaker role, hedge, knowledge basis, stance);
    3. held status that survives all runs settling;
    4. a correction saved by Matt that is reapplied after a forced reindex;
    5. a fact with no `validFrom`;
    6. entity types `person`, `location`, `device`, and no `source_passage`.
  - Then all of it is purged.
  - `DOCUMENT_INGEST_ENABLED` is on, an `indexer:write` key is minted into the secrets store, and the Brain's job workers run under Temporal.
  - The Brain unit tests pass on the devbox.
- **Gotchas:** S-3, S-6, S-9, S-11, A-1, A-2, A-3.

## B4. Engine refactor: one path **[owner 2026-11-15 14:42–14:44]**

This is its own task, with its own short plan written first.

- **Goal:** one SBV-derived, Temporal-wrapped parse, extract and ingest path, with a langchaingo front door.
- **Exit:**
  - The `chatgpt` package re-runs through the single path and produces the same 225 canonical rows (count and digest match the receipt).
  - The older `proffer` ingest workflows are folded in or retired, with Temporal version markers so existing histories replay.
  - `imessage_*`, `google_voice_html` and `google_chat_json` route to their SBV adapters.
  - Container Studio and engine format IDs come from one registry.
  - A langchaingo agent endpoint can start the package workflow and read its status.
  - `approvedwalkflow` is removed if Matt confirms.
- **Gotchas:** A-6, A-7, A-8, A-10.

## B5. Package metadata and tri-temporal labels at S1/S2

- **Goal:** every record carries correct people, parties, devices and clocks, or says it doesn't know.
- **Exit:**
  - For the `chatgpt` package and one second-party SMS package, a query over the canonical records shows the following on 100% of rows, each filled or explicitly `unknown`:
    - `occurred_at` with offset, precision and `tz_source`;
    - `discovered_at` proposal;
    - `recorded_at`;
    - named sender and recipients, with raw identifiers or `unresolved: <raw id>`;
    - communication party.
  - The package shows `device_holder`, `device_id`, `platform`, `export_tool`, `export_format`, `source_party` (`first`, `second` or `third`), `acquired_at`, `acquisition_method` and `device_timezone`.
  - On the second-party package, outbound messages are attributed to its holder, not to Matt.
  - `knowledge_time` is no longer used as a horizon.
  - Counts are recorded by year.
- **Gotchas:** S-5, S-7, S-8, A-9.

## B6. Per-file metadata review: backend and gate **[owner 2026-11-15 14:21]**

- **Goal:** Matt approves the labels before extraction.
- **Exit:**
  - For the `chatgpt` package, the metadata route returns every field with its proposed value and source (catalog, B2, archive member, source date, detector).
  - A decision narrows, never widens, and returns 409 on a stale revision.
  - The package workflow waits at the metadata gate until every file is approved, then resumes on the release signal.
  - Approved values appear on the package's records.
- **Gotchas:** S-4.
- **Sync:** the frontend's F1 needs this.

## B7. Episodes and chunks into Brain documents (S3)

- **Goal:** the Brain receives the right units.
- **Exit:**
  - The 153 text turns are covered by episodes (segments by subject) and by neural chunks of 16,000 characters or fewer, each with turn headers `[#n · date · role · speaker]`.
  - Each chunk is one Brain document in tenant `context`, with `meta` carrying the IDs in `IDENTITY.md`.
  - All documents read back.
  - A sample of 20 spans maps back exactly to canonical code points.
  - Each of the 61 created works is also its own Brain document.
- **Gotchas:** A-3, A-4.
- **Sync:** the frontend's F2 needs this.

## B8. Model reviews (per task)

This can run alongside B4–B7.

- **Goal:** each task has a measured model.
- **Exit:**
  - For the router, NER, LangExtract extraction, the Brain's `brain-extract` route and the episode-level behaviour pass, there is a receipt in `docs/receipts/` naming the model, prompt and examples, and the misses on held-out samples.
  - Held-out samples are kept apart from prompt examples.
  - Matt's own reference labels are marked separately from Opus/Fable labels.
  - Matt has seen the misses.
  - `recipes.py` examples are not used as evaluation evidence.
- **Gotchas:** S-10.

## B9. Multipass extraction, held for review

- **Goal:** both extractors' candidates, side by side.
- **Exit:**
  - For the `chatgpt` package, four passes run as Temporal Activities:
    1. router plus deterministic facts;
    2. GLiNER NER and dates;
    3. LangExtract as an external indexer, and the Brain's own ai_chat extractor;
    4. the episode-level `ep_*` pass.
  - All candidates are **held**.
  - The candidate route lists them per extractor with offsets, qualifiers and kind labels.
  - Zero assistant turns are credited to a person.
  - Every `ep_*` candidate has a quote, a counter-reading and both parties checked.
  - Per-extractor misses against the B8 references are recorded.
- **Gotchas:** S-3, S-9, S-10, A-5.
- **Sync:** the frontend's F3 needs this.

## B10. Midpoint review: backend

- **Goal:** Matt's decisions are durable.
- **Exit:**
  - The candidate decisions route records tick-to-approve, corrections, the relevance mark (`relevant`, `irrelevant`, `unmarked`) and the marks (`known_original`, `evidence_candidate`, `hindsight`).
  - Approved items commit.
  - The Conflicts queue lists conflicting accounts per event.
  - ACCEPTANCE A1, A3 and A6 pass on the real package.
  - What "irrelevant / remove" does stays as Matt decides (open question).
- **Gotchas:** S-4, S-11.

## B11. Work products on the Brain

- **Goal:** the eight homes answer their questions.
- **Exit:**
  - Each view in `WORK-PRODUCTS.md` returns its specified columns and relationships from Brain facts plus full records, never from the Python bundle-by-type grouping.
  - Every row has a kind label and a source link.
  - Each work product's acceptance example passes on real data, or is recorded as blocked by a named later phase (WP4 needs B12).
  - The hindsight filter (`discovered_at` horizon) changes the WP1 and WP3 results as expected on one dated example.
- **Gotchas:** B-4.
- **Sync:** the frontend's F4 needs this.

## B12. Analysis stage (designed after B10, then built)

- **Goal:** the S6 operations in `CAPABILITY-MAP.md`.
- **Exit:**
  - Matt approves a short design covering support links, event identity, patterns across episodes, mood series, the order and obligation extractor (WP4), the testimony record, and the Legal-desktop name mapping (S-1, S-2).
  - ACCEPTANCE A2, A4, A5 and A7 pass on real data.

## B13. Evidence promotion: one path

- **Goal:** one definition of evidence.
- **Exit:**
  - Matt chooses the single promotion path (SurrealDB `evidence` namespace).
  - Promoting one primary source records it there with its original hash.
  - An attempt to promote an AI-chat item is refused.
  - The other two paths are retired or redirected.
