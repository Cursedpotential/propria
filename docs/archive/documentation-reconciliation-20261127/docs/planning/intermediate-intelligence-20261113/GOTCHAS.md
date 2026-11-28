# Gotchas: intermediate intelligence (the extraction layer)

> _Byline: Claude Code · Opus 5.5 · 2026-11-15; corrected the same day._ Ranked by damage:
> - **S:** silent corruption, the claim/evidence barrier broken, or a security hole.
> - **A:** costs a day.
> - **B:** costs an hour.
>
> Each entry names the file it comes from: reviews A–G (`docs/reviews/2026-11-15-vocabulary-alignment/`) or the Brain capability map in the decision record. No item was run; each is from reading code or from a live read in A2.

## Process

### S-0. A second lane instead of reconciling
- **What happened:** an agent built `server/analysis/intermediate/recipes.py`, `server/temporal/intermediate_chunk_activities.py`, the brain-consolidation documents and `docs/blueprint/` without reconciling the supplied handoff. It also re-proposed an Activity that already existed. Agents also derived package names that Matt types himself (review G §C).
- **Avoid:**
  - Before adding any file, find the existing owner of the job and name it in the brief.
  - Never derive a name Matt types.
  - Stop and ask when the structure looks wrong **[owner 2026-11-14 15:05 "When you have something wrong, we stop. and discuss"]**.

## Cross-tier (Workbench ↔ Platform API ↔ Brain)

### S-1. Legal-desktop "assertion" means an accepted source span
- **Trigger:** `modules/Legal-desktop/api/legal_workspace/contracts/source_package.py`, where `assertion_id` is a custody-located span, against the intermediate `AssertionPayload`, which is a claim.
- **Mechanism:** wiring the two field for field turns claims into evidence.
- **Avoid:** rename the Legal-desktop field to `approved_span_id` before any link (B12). WP8 cites only `primary_source` items. (Review D 4.1.)

### S-2. Citations default to "established fact"
- **Trigger:** `EvidenceCitation.epistemic_class` defaults to `ESTABLISHED_FACT` (`contracts/citations.py`).
- **Avoid:** default to `unassessed`; derive it from the kind label (B12). (Review D 5.2.)

### S-3. The Brain auto-commits before Matt reviews
- **Trigger:** `src/documents/external-candidates.controller.ts:46` (`commitIfSettled`).
- **Avoid:** Brain change 3 (hold-for-review) before any real extraction (B3). Check that the candidates stay held after the runs settle.

### S-4. The client can set the actor or matter
- **Trigger:** review routes that take actor or matter fields from the request body.
- **Avoid:** derive both from the host identity (`SPLIT.md`). Check that a body field is ignored.

## Time labels

### S-5. `knowledge_time` holds ingest time but is used as the hindsight filter
- **Trigger:** `server/contracts/records.py:89`; `finalize()` at `:479-496` stamps `now()`; `working.horizon_visible()` filters on it.
- **Mechanism:** every "without hindsight" query filters on load time.
- **Avoid:** in B4, treat it as `recorded_at`, store `discovered_at`, and stop using it as a horizon. (Review C 6.1.)

### S-6. Message time is written as truth time, and undated sources can't be stored
- **Trigger:** `chunk_conversation.py:39-46` puts the first dated turn into Brain `validFrom` (`brain_extract.py:33`). Brain `knowledge_fact.validFrom` is non-optional.
- **Avoid:** in B3, make `validFrom` nullable. Statement time is the claim's own `occurred_at`; event time sits on the event. (Review C 6.3–6.4.)

### S-7. Zoneless times are read as UTC
- **Trigger:** SBV `parseMessagingTime` (`internal/messaging_importer_helpers.go:25-51`); the DuckDB Facebook HTML template hard-codes `America/Detroit`.
- **Avoid:** in B4, read the device timezone from package metadata; keep the original offset and `tz_source`. (A2 §2; review A.)

## People and parties

### S-8. `self` assumes the device holder is Matt
- **Trigger:** SMS, iMessage, Google Voice and CSV importers set `self` for outbound; SMS Type 2 becomes `self` (A2 §2).
- **Mechanism:** on Katrina Kinzel's phone backup, her messages are attributed to Matt.
- **Avoid:** in B4, resolve `self` through the package `device_holder` (ADR-0101 §8). Check against one second-party package.

### S-9. Assistant text becomes a person's claim
- **Trigger:** `server/analysis/intermediate/extraction.py` sets `asserted_by = assistant:<turn>` with no gate. The ai_chat pack stored "Lee was being manipulative" through `attributes_to` (review E).
- **Avoid:** in B3 and B9, gate on `source_role` and add a must-not-appear fixture. An empty-expectation fixture passes vacuously today.

### S-10. Behaviour labels attached to persons or single messages
- **Trigger:**
  - seed categories `npd_*`, `narcissistic_*`, `parental_alienation`;
  - jev tags-v0 label one message;
  - `recipes.py ENTITY_NER` emits a `behavior_observation` per name mention (`recipes.py:~998`).
- **Avoid:** use the `ep_*` set only (B2). Treat `recipes.py` examples as invalid evaluation evidence: one held-out expected extraction is absent from its own input (`recipes.py:1787`, review F point 6).

## Brain

### S-11. A Brain re-extraction can lose Matt's corrections
- **Trigger:** `DocumentReindexService` re-reads documents on a pack upgrade (`documents-ingest.controller.ts:61-73`).
- **Avoid:** Brain change 4 (B3). Corrections are keyed to the source span and the target identity, and reapplied. ACCEPTANCE A6 checks this.

### A-1. The Brain's door is closed and its workers paused
- **Trigger:** `DOCUMENT_INGEST_ENABLED` off; no `indexer:write` key; `WORKER_LOOP_ENABLED=0`; 20 pending `job_run` rows and zero documents in tenant `context` (A2 §4b).
- **Avoid:** in B3, enable ingest, mint the key, and wrap the workers in Temporal.

### A-2. Grounding drops structured values; the 2,000-character cap
- **Trigger:** `src/documents/candidate-grounding.ts` keeps verbatim objects only; `MAX_OBJECT=2_000` (`external-candidates.service.ts:67`); `objectMeta` cannot be set through the DTO.
- **Avoid:** Brain change 2. Long items go in full records (`RELATIONSHIPS.md`).

### A-3. Offsets don't line up
- **Trigger:** the Brain chunker slices UTF-16 over normalized text (`src/documents/chunker.ts`); LangExtract and the canonical turns use code points.
- **Avoid:** in B3 and B7, store both units and a map from normalized back to canonical. Test with emoji and combining characters.

### A-4. The Brain re-chunks whatever it gets
- **Trigger:** `ingest-document.dto.ts` takes one `text`, re-chunked at 12,000 characters, hard limit 16,000.
- **Avoid:** in B7, one Brain document per chunk of 16,000 characters or fewer.

### A-5. Throttles and batch limits
- **Trigger:** 10 per minute on ingest and on candidates; 200 items per kind; the Brain is shared at about 8 calls at a time; 3 GiB memory.
- **Avoid:** in B9, rate-limit the Temporal Activity queue and split batches.

### B-1. Entity type and edge names
- `place` becomes `other` today; the target is `location` (`VOCABULARY.md` §3).
- `source_passage` is outside the enum.
- `contradicted_by` and `conflicted_by` name one relation.
- `before` and `interacted_with` each have two meanings.
- **Fix:** the §4 registry, in B2.

## Engine, parsers and intake

### A-6. Two ingest paths in one engine
- **Trigger:** the `proffer` workflows and `PackageProcessWorkflow` overlap; `approvedwalkflow` is still registered (`profferworker/approved_graph.go`).
- **Avoid:** E1 builds the one workflow first **[owner 2026-11-15 15:40]**, with `workflow.GetVersion` markers so existing histories replay. B4–B13 are built inside it. Nothing old is removed without Matt's yes.

### A-7. Format IDs differ between Container Studio and the engine
- **Trigger:** `chatgpt_native_json` vs `chatgpt_official_json`; `claude_conversations_json` vs `claude_ai_export_json`; the seven Container Studio providers have no mapping to Go IDs (A2 §3).
- **Avoid:** E1 builds one format and schema registry, kept as data, that Container Studio detectors, DuckDB templates, SBV, engine routes and extractors all read **[owner 2026-11-15 15:44]**. A format name defined anywhere else is a defect.

### A-8. SBV adapters are built but not routed
- **Trigger:** `packageprocess/routes.go:106-109` sends `imessage_html`, `imessage_txt`, `google_voice_html` and `google_chat_json` to `needs_parser`, although `adapters/sbv/sbv.go:98-103` registers them.
- **Avoid:** route them in E1.

### A-9. Platform container and package tables are empty
- **Trigger:** namespace `propria`, database `platform`, defines `container`, `package`, `conversation` and `turn` but holds no rows. The `chatgpt` data sits in schemaless `context_*` and `intermediate_*` tables. Container creation writes no PostgreSQL journal; `package_process_receipt` has no `container_id`. (A2 §4a, §5; review G §E4.)
- **Avoid:** in B4, decide where package metadata lives (GAPS Q4) and record it in `IDENTITY.md`.

### A-10. langchaingo's loaders are few
- **Trigger:** per the Context7 parity matrix only (unverified), loaders exist for CSV, HTML, Markdown, Notion, PDF and text. None for Word, email, WhatsApp, Facebook or images.
- **Avoid:** in E1, check the actual package before relying on any loader.

### A-11. Container Studio's working tree is broken
- **Trigger:** uncommitted edits in the main checkout:
  - `detectors/facebook.py`, `home.py`, `surrealfs_projection.py`, `membership_api.py`, `proposals.py`, `studio_models.py`, `workspace.py`, and tests;
  - `membership.py` was restored from HEAD and the re-apply never landed;
  - so the new rename and `link_packages` routes call `MembershipStore` methods that do not exist, and the `NeedsIdentity` / `package_label` changes are absent (review G §F).
- **Avoid:** do not build on these files. Who repairs them is Matt's call (GAPS Q23).

### A-12. SurrealDB SDK pin mismatch
- **Trigger:** the embedded 3.0.0b10 pin and the 3.0.0b8 installed in the test environment, against production 4.0.1. The Container Studio suite has 5–7 failures and 34 errors at baseline (review G §E8).
- **Avoid:** record it as the B0 baseline. Do not read "tests pass except pre-existing" as green.

### A-13. Whole-file loads in Python steps
- **Trigger:** Python parsers and Activities that read a whole export into memory. Multi-gigabyte packages exist **[owner 2026-11-09]**. `duckdb-elt/server.py` staged whole request bytes until `c5824c81d` and `9921c8b84` (review G §E3).
- **Mechanism:** a large package kills the worker or the devbox. Shared devbox memory saturation already slowed checks on 2026-11-14 (Engram `conv_X-QQmtKiywxvEYoU5v0vB` seq 9).
- **Avoid:** stream every step. Go or another memory-safe language comes first; Python only with streaming and a memory bound checked on the devbox **[owner 2026-11-15 15:44]**. Each phase exit that adds a step checks this.

### B-2. Doc drift on SurrealDB ports
- **Trigger:** `propria/RUNTIME.md` and older receipts say 8471–8473 and version 3.3.4; live is 4.0.1 on 8479 (A2).
- **Fix:** in B0.

### B-3. Overloaded words
- "candidate" has five meanings (GAPS Q12); "status" and "state" are unqualified; there are four precision lists.
- **Fix:** use `VOCABULARY.md` names in new code.

### B-4. The parenting view stays empty
- **Trigger:** `views.py` filters on topic tags no extractor writes (review D WP4).
- **Fix:** the new WP4 view in B11.
