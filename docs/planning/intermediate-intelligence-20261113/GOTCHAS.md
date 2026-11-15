# Gotchas: intermediate intelligence

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._ Ranked by damage:
> - **S:** silent corruption, the claim/evidence barrier broken, or a security hole.
> - **A:** costs a day.
> - **B:** costs an hour.
>
> Each entry names the file it comes from, in reviews A–F (`docs/reviews/2026-11-15-vocabulary-alignment/`), the A2 follow-up, or the Brain capability map in the decision record. No item here was run; each is from reading the code or a live read in A2.

## Cross-tier (Workbench ↔ Platform API ↔ Brain)

### S-1. Legal-desktop "assertion" means an accepted source span
- **Trigger:** `modules/Legal-desktop/api/legal_workspace/contracts/source_package.py`, where `assertion_id` is a custody-located span, against the intermediate `AssertionPayload`, which is a claim.
- **Mechanism:** wiring the two field for field turns claims into evidence.
- **Avoid:** rename the Legal-desktop field to `approved_span_id` before any link (B12). WP8 cites only `primary_source` items. (Review D 4.1.)

### S-2. Citations default to "established fact"
- **Trigger:** `EvidenceCitation.epistemic_class` defaults to `ESTABLISHED_FACT` (`contracts/citations.py`).
- **Mechanism:** a cited claim reads as fact.
- **Avoid:** default it to `unassessed`, and derive it from the kind label (B12). (Review D 5.2.)

### S-3. Brain auto-commits before Matt reviews
- **Trigger:** `src/documents/external-candidates.controller.ts:46` (`commitIfSettled`).
- **Mechanism:** candidates commit as soon as runs settle.
- **Avoid:** Brain change 3 (hold-for-review) is done before any real extraction (B3). Check that the candidate count stays held after the runs finish.

### S-4. The client can set the actor or matter
- **Trigger:** review routes that accept actor or matter fields.
- **Mechanism:** a forged approval.
- **Avoid:** derive actor and matter from the host identity (`SPLIT.md`). Check that a body field is ignored.

## Time labels

### S-5. `knowledge_time` holds ingest time but is used as the hindsight filter
- **Trigger:** `server/contracts/records.py:89` and `finalize()` at `:479-496` stamp `now()`; `working.horizon_visible()` filters on it.
- **Mechanism:** every "without hindsight" query filters on load time and is silently wrong.
- **Avoid:** in B5, store `discovered_at` and stop using `knowledge_time` as a horizon. (Review C 6.1.)

### S-6. Message time is written as the fact's truth time, and undated sources can't be stored
- **Trigger:** `chunk_conversation.py:39-46` puts the chunk's first dated turn into Brain `validFrom` (`brain_extract.py:33`). Brain `knowledge_fact.validFrom` is non-optional.
- **Mechanism:** when something was said becomes when it was true.
- **Avoid:** in B3, make `validFrom` nullable. Statement time is the claim record's own `occurred_at`; event time sits on the event. (Review C 6.3–6.4.)

### S-7. Zoneless times are read as UTC
- **Trigger:** SBV `parseMessagingTime` (`internal/messaging_importer_helpers.go:25-51`), and the DuckDB Facebook HTML template hard-codes `America/Detroit`.
- **Mechanism:** times shift by 4–5 hours, silently.
- **Avoid:** in B5, carry the device timezone from package metadata; keep the original offset and `tz_source`. (A2 §2; review A.)

## People and parties

### S-8. `self` assumes the device holder is Matt
- **Trigger:** SMS, iMessage, Google Voice and CSV importers set `self` for outbound; SMS Type 2 → `self` (A2 §2).
- **Mechanism:** on Katrina Kinzel's phone backup, her messages are attributed to Matt.
- **Avoid:** in B5, resolve `self` through the package `device_holder` (ADR-0101 §8) before any extraction. Check against one second-party package.

### S-9. Assistant text becomes a person's claim
- **Trigger:** `server/analysis/intermediate/extraction.py` sets `asserted_by = assistant:<turn>` with no gate. The ai_chat pack stored "Lee was being manipulative" through `attributes_to` (review E).
- **Mechanism:** an AI characterisation becomes a fact about a person.
- **Avoid:** in B3 and B9, gate on `source_role` and add a must-not-appear fixture. A fixture with an empty expectation passes vacuously today.

### S-10. Behaviour labels attached to persons or single messages
- **Trigger:** seed categories `npd_*`, `narcissistic_*`, `parental_alienation`; jev tags-v0 label one message; `recipes.py ENTITY_NER` emits a `behavior_observation` per name mention (`recipes.py:~998`).
- **Mechanism:** these break the episode-and-symmetry rule **[owner 2026-11-11]**.
- **Avoid:** use only the `ep_*` set (B2). Treat `recipes.py` examples as invalid as evaluation evidence: one held-out expected extraction is absent from its own input (`recipes.py:1787`, review F point 6).

## Brain

### S-11. Brain re-extraction can lose Matt's corrections
- **Trigger:** `DocumentReindexService` re-reads documents on a pack upgrade (`documents-ingest.controller.ts:61-73`).
- **Mechanism:** approved or corrected facts are replaced by new candidates.
- **Avoid:** Brain change 4 (B3). Store corrections keyed to the source span and the target identity, and reapply them after a reindex. Check this in ACCEPTANCE A6.

### A-1. The Brain's door is closed and its workers paused
- **Trigger:** `DOCUMENT_INGEST_ENABLED` off; no `indexer:write` key; `WORKER_LOOP_ENABLED=0`; 20 pending `job_run` rows and zero documents in tenant `context` (A2 §4b).
- **Avoid:** in B3, enable ingest, mint the key, and wrap the Brain's workers in Temporal (do not just switch them on).

### A-2. Grounding drops structured values; the 2,000-character cap
- **Trigger:** `src/documents/candidate-grounding.ts` keeps only verbatim objects. `MAX_OBJECT=2_000` (`external-candidates.service.ts:67`). `objectMeta` cannot be set through the DTO.
- **Mechanism:** speaker, hedge and knowledge basis vanish silently.
- **Avoid:** Brain change 2 (`objectMeta` on the DTO). Long items go in full records (`RELATIONSHIPS.md`).

### A-3. Offsets don't line up
- **Trigger:** the Brain chunker slices UTF-16 over normalized text (`src/documents/chunker.ts`); LangExtract and the canonical turns use code points over raw text.
- **Avoid:** in B3 and B7, store both units and a map from normalized back to canonical. Test with emoji and combining characters.

### A-4. The Brain re-chunks whatever it gets
- **Trigger:** `ingest-document.dto.ts` takes one `text`, re-chunked at 12,000 characters, hard limit 16,000.
- **Avoid:** in B7, send one Brain document per chunk of 16,000 characters or fewer.

### A-5. Throttles and batch limits
- **Trigger:** 10 per minute on ingest and on candidates; 200 items per kind; Brain shared at about 8 calls at a time; 3 GiB memory (`propria/RUNTIME.md`).
- **Avoid:** in B9, a Temporal rate limit on the Activity queue, and batch splitting.

### B-1. Entity type and edge names
- `place` becomes `other`. `source_passage` is outside the enum. `contradicted_by` and `conflicted_by` name the same relation. `before` has two meanings. `interacted_with` has two meanings. (Reviews B C5–C7, C 5b.)
- **Fix:** one registry in B2.

## Engine, parsers and intake

### A-6. Two ingest paths in one engine
- **Trigger:** the `proffer` workflows and `PackageProcessWorkflow` overlap; `approvedwalkflow` is still registered (`profferworker/approved_graph.go`).
- **Avoid:** the engine refactor (B4) comes before new stages are wired. Use `workflow.GetVersion` markers so the existing histories replay.

### A-7. Format IDs differ between Container Studio and the engine
- **Trigger:** `chatgpt_native_json` vs `chatgpt_official_json`; `claude_conversations_json` vs `claude_ai_export_json`; the seven CS providers have no mapping to Go IDs (A2 §3).
- **Avoid:** one format registry, in B2 and B4.

### A-8. SBV adapters are built but not routed
- **Trigger:** `packageprocess/routes.go:106-109` sends `imessage_html`, `imessage_txt`, `google_voice_html` and `google_chat_json` to `needs_parser`, although `adapters/sbv/sbv.go:98-103` registers them.
- **Avoid:** route them in B4.

### A-9. Platform container and package tables are empty
- **Trigger:** `propria.platform` defines `container`, `package`, `conversation` and `turn` but holds no rows. The `chatgpt` data sits in schemaless `context_*` and `intermediate_*` tables (A2 §4a, §5).
- **Avoid:** in B4 and B5, decide where package metadata lives (container_studio workspace or `propria.platform`) once, and record it in `IDENTITY.md`.

### A-10. langchaingo's loaders are few
- **Trigger:** the parity matrix lists CSV, HTML, Markdown, Notion, PDF and text; no Word, email, WhatsApp, Facebook or images.
- **Avoid:** plan langchaingo for the front door and these formats only (B4).

### B-2. Doc drift on SurrealDB ports
- **Trigger:** `propria/RUNTIME.md` and older receipts say 8471–8473 and version 3.3.4. Live is 4.0.1 on 8479 (A2).
- **Fix:** correct in B0.

### B-3. Overloaded words
- "candidate" has five meanings; "status" and "state" are unqualified; four precision lists exist (reviews B C11, C 5d).
- **Fix:** use `VOCABULARY.md` names in all new code.

### B-4. The parenting view stays empty
- **Trigger:** `views.py` filters on topic tags that no extractor writes (review D WP4).
- **Fix:** replace it in B11 with the WP4 specification.
