# AI chat context, timelines and claims: what exists today and the smallest pieces to build

> _Byline: Claude Code · Sonnet 5.5 · 2026-11-11_
> Read-only recon. Tags: [code] read in files, [live] observed on the servers today, [ruling] owner words or recorded rulings, [proposal] mine, for Matt to veto.
> Paths below are under `modules/Probata/probata/` unless they start with `docs/` or `modules/`.

## 0. Answer first

- **The Brain's AI-chat domain exists as a file and nothing else.** [code] `modules/forks/inite-brain/packs/ai-chat.pack.json` (v0.1.0, 17 predicates, one `external` source named `propria_ai_context`). [live] It is not installed: `domain_pack`, `registry_pack`, `source_document`, `episode`, `knowledge_fact` are all 0 rows in both `analysis.brain_system` and `analysis.brain_tenant_propria`. [live] The tool-runtime container on ovh-app has `BRAIN_RUNTIME_ENABLED=false`.
- **The parser exists but nothing calls it for the new path.** [code] 14 tool modules in `server/tools/parsers/ai_chat/`, all registered as `parse.transcript`; they emit one record per message, which the rulings forbid as stored rows.
- **The old extraction stack is large, partly dead.** [live] Its only live product is 1,316 ChatGPT message-part rows in `intake.context.context_native_chatgpt`. The Python worker that serves it is not running on ovh-app or ovh-files.
- **Claims exist only as a Postgres schema with 0 rows.** [live] `working.claim_candidate` = 0 in every Postgres database.
- **Timelines exist as an empty Postgres schema plus a 106k-event Surreal set from 2026-09-19** that belongs to the older message intake. [live]
- **The message corpus lookup is down.** [live] The Superindex messages search returns HTTP 503 right now, so lead-to-corpus matching has nothing live to match against today.
- **Smallest first piece (section 8, P1):** install the `ai_chat` pack on a throwaway tenant and push one whole conversation through the Brain, to see what it extracts. That is the only way to answer "does it extract the facts and entities we want" with evidence.

## 1. AI-chat parser: formats, entry points, callers

[code] Formats covered (module: input):
- ChatGPT official export `conversations.json`, mapping tree (`chatgpt_official`); ChatGPT share page (`chatgpt_share`); ChatGPT custom-GPT markdown (`chatgpt_custom_gpt_md`).
- claude.ai export `conversations.json` with `chat_messages` (`claude_ai_export`); Claude Code session `.jsonl` (`claude_code_jsonl`, text blocks only); `claude_code`, `claude_md`.
- Gemini: `gemini_json`, `gemini_chrome`, `gemini_md`.
- Perplexity: `perplexity_gdpr`, `perplexity_contexts`, `perplexity_md`, `perplexity_plugin`.
- Most are 27-line wrappers over the vendored `server/vendored/chatminer` parsers through `server/tools/_chatminer_adapter.py`; four (`claude_ai_export`, `claude_code_jsonl`, `gemini_md`, `perplexity_contexts`, `chatgpt_custom_gpt_md`) are native.

[code] Entry point: each module registers with `@register(capability="parse.transcript")`; the registry picks by file extension hint (`accept=`). Output is `NormalizedRecord(record_type=message, conversation_id, role, content, occurred_at, attrs)`. **One record per message.** The adapter also stamps a per-message SHA-256.

[code] Callers: a grep of `server/` finds no importer of `parsers.ai_chat` outside the registry's own discovery and docs. The real callers are the Go engine workflows that call tools by id through the tool gateway (`NativeChatGPTExportWorkflow`, `AIContentResumeWorkflow`, `ContextGraphWorkflow`, `modules/engine/extraction/flow/portable_ai.go`). [live] Last output: `intake.context.context_native_chatgpt` = 1,316 rows, from one ChatGPT export (`b2://salem-data/consignatio/vault/v1/transcript/mattsalem85/conversations.json`), kind `message_parts`, `context_only=true`, with native JSON pointers. `working.context_record`, `working.chat_*`, `working.claim_candidate`, `working.extraction_run` are all 0 in Postgres `platform`.

### Contradictions to record (not resolved here)

| # | Existing | Ruling it conflicts with |
|---|---|---|
| C1 | Parsers emit and the native lane stores per-message rows (`context_native_chatgpt` is one row per message part) | "Whole conversations + created works + topic chunks, never individual-message rows" [ruling] |
| C2 | Adapter stamps a per-message hash and the legacy lane required source hash/custody | Context-first: no hash/custody gate [ruling] |
| C3 | `ai_chat` pack guidance says "context intake is not evidence admission"; the older design had `automaticEvidencePromotion:false` and a promotion table concept | Matt 10:19: everything is context until promotion, no evidence lane. Consistent in direction; the pack text still mentions evidence |
| C4 | The Brain redacts PII (emails, phones) before hashing and storing, no switch [code: `docs/document-pipeline.md:42`, also the R1 receipt] | No redaction anywhere, full names [ruling] |
| C5 | Brain entity types are a closed list: customer, staff, asset, project, topic, location, other [code: `src/ai/extractor-internals/types.ts:158`] | The case needs person, organization, court, child, etc. See section 3 |
| C6 | `working.claim_candidate` is keyed to `chat_message_id` and `message_ordinal`; its 0052 migration FKs `chat_message` | C1 again: claims would need message rows. A claim should cite a conversation, a span, and a created work or topic chunk instead |
| C7 | The ADR-0062 note says the review column was removed (owner directive) but the 2026-09-07 schema snapshot still shows `review_state DEFAULT 'pending'` | Snapshot is older; apply no snapshot to the new design |

## 2. Brain domain packs

- [code] A pack is one JSON manifest: id, version, predicates, optional extraction guidance and few-shot fixtures, `sources`, `memoryModel` (`docs/domain-packs.md:75-106`). A pack cannot hold a parser. Predicates are stored as `<pack>__<predicate>`.
- [code] Seven manifests selected in `propria/pack-selection.json`: `chat_memory`(159 predicates), `file_memory`(5), `legal`(5), `mail_memory`(5), `relationship`(118), `web_memory`(5), `ai_chat`(17). The base JSON files do not replace the donor's built-in TypeScript packs; install is `POST /v1/admin/packs`.
- [live] Installed: none. [live] Settings: `BRAIN_SURREALDB_NAMESPACE=analysis`, `…SYSTEM_DATABASE=brain_system`, `…TENANT_PREFIX=brain_tenant_`, `BRAIN_RUNTIME_PROFILE=propria-hosted-v1`, `BRAIN_SCHEMA_BOOTSTRAP_ENABLED=true`, `BRAIN_RUNTIME_ENABLED=false`. [ruling-record] The process was stopped 2026-11-05 after it exhausted server memory (R1 receipt, S20); cause not established.
- [code] Platform wrapper `server/tools/brain.py` exposes only three calls: `brain.status` (GET /health), `brain.search` (POST /v1/search), `brain.remember` (POST /v1/ingest/mention). No document-ingest wrapper yet.

### What "small chunks" means for the Brain [code]

- `brain.remember`: `text` 1 to 16,000 characters, needs `emittedAt` and `contextRef{vertical, recorder, conversationId?, messageId?}`. That path is one mention per call and carries message-shaped coordinates, so it fits live chat and fits the per-message rows the rulings reject.
- The document route (`/v1/documents`) takes a normalized document up to `DOC_MAX_CHARS=512000`, chunks it itself at `DOC_CHUNK_TARGET_CHARS=12000` (hard max 16K, paragraph cuts, small overlap), dedupes on content hash, then extracts per chunk (`docs/document-pipeline.md:306-307`). [proposal] The batch path should use this route, one document per conversation or per topic chunk, not `/mention`. This is a real finding for Matt's "parse, chunk, load before the Brain": the Brain can chunk, but the Propria Chonkie chunking would arrive as pre-split documents of at most about 12,000 characters.
- Pack source mode: an `external` source means a Propria worker reads and `POST`s candidates (`/v1/documents/:id/candidates`). The Brain makes no model call itself in that mode. Virtual mode rides the shared extraction call. [code]

### What the Brain's AI-chat domain extracts today (for Matt's ruling)

Extraction prompt (`src/ai/extractor-internals/prompts.ts`, verbatim-ish): the extractor outputs four JSON fields in order.
1. `clauses[]`: verbatim sub-spans, one assertion each.
2. `entities[]`: `name` verbatim, `type` from the closed enum **customer, staff, asset, project, topic, location, other**, plus `canonical` name.
3. `facts[]`: `entityIndex`, `clauseIndex`, `predicate` from the closed vocabulary, `valueSpan` (must be a verbatim substring or the fact is dropped), `confidence` 0..1.
4. `edges[]`: entity to entity, `kind` snake_case (works_at, lives_at, owns, knows...), `eventTime`, `endTime`.

Core predicate vocabulary (`core-seed.ts`): said, name, email, phone, dob, status, tier, address, preference, intent, complained_about, interacted_with, brand_voice and related brand/content predicates, rate_limit, service_port, naming_prefix, identifier, http_status, duration_limit, state_change, instruction. This is a customer-support and brand-memory vocabulary, not a legal one.

AI-chat pack adds 17 predicates, all `datatype json`, `append_only`, `piiClass sensitive`: asserts, reports, quotes, attributes_to, supported_by, conflicted_by, qualified_by, contains, derived_from, located_at, belongs_to_thread, turn_in_episode, addresses_topic, responds_to_turn, continues_topic, changes_topic, transformed_by. Their text is one repeated sentence; none is specific to an event, date, or created work. Guidance: keep conversations whole with original turn order and roles; never promote assistant, tool or system text to a human assertion; created works need an actual retained artifact reference ("a promise to create something is not a completed work"); thinking is not extracted; sensitive or disputed relations become `ctx_relationship_assertion` records, never bare accusatory edges. One fixture: "I report that the meeting was postponed" expects an `asserts` fact. The pack's own notes say the fixture scorer cannot test the no-misattribution rule.

**Gap against Matt's goal (leads from recollection):** nothing in the pack names an event with date and actors, a strategy statement, a legal draft, or a "recollection to corroborate" lead. Events would come from the generic `state_change`/`said` predicates and edges with `eventTime`. This needs Matt's ruling on which predicates and entity types to add (section 6).

## 3. Expected data against what exists (reconciliation)

Reading key: **Brain** = Brain AI-chat domain or another pack; **Legacy** = DuckDB/Python/Go/JS tooling; **Missing**.

| Target | Brain | Legacy | Verdict |
|---|---|---|---|
| Legal documents (drafts, filings among created works) | Pack mentions created works (`derived_from`, `transformed_by`, `contains`), requires a retained artifact reference. `legal` pack has 5 predicates, statements as attributed candidates [code]. No extractor that carves a draft out of a chat | [code] `server/analysis/ai_content.py` KINDS = artifact, entity, event, fact, strategy, history, document, work_product; `full_work_product_spans` and `explicit_draft_candidate`/`fenced_content` find drafts and fenced blocks in chats; `work_product/atoms.py` (Codex 2026-09-23) defines source-bound atoms with record classes EVENT, CONDITION, STATEMENT, ARTIFACT, AUTHORITY, STRATEGY, DECISION, EXPOSURE, PERSON, OPEN. | Legacy has the carving logic (code only, 0 live output). Brain has the lineage vocabulary, no carver. Gap: where created works get stored (section 5) |
| Events (dated, with actors) | Generic only: `state_change`, `said`, edges with `eventTime/endTime`. Verbatim-span rule favours explicit dates | [code] Temporal `entity_event_activities.py`: extractors `semantica` (pattern, no model) and `langextract` (Google LangExtract over kimi-k3 on NIM, which NIM retired 2026-10-15), event types appointment, court, medical, school, custody_exchange, travel, incident, communication, financial, residence, work, other; only full stated dates kept. Plus `ai_content.py` kind `event` with `occurred_at` | Legacy has a good event type list and the stated-date rule; langextract's model is dead. Brain would be the home. Gap: event type list not in the pack |
| Relations | Edges `kind` (snake_case), `relationship` pack 118 predicates, `ctx_relationship_assertion` for sensitive ones [code] | `ai_content.py` kind `history`/`fact`; `vendored/semantica` Relationship types (present-but-dead per owner 10:26, a donor of shapes) | Brain covers shape; entity type list (C5) blocks it for people and organizations |
| Timelines | Brain stores `validFrom`/`validUntil` and `occurredAt`; Matt's 10:27 ruling: timeline module consumes extracted events | `server/timeline/` builds sealed projection generations from `timeline.timeline_member` (0 rows) [live]; Timesketch fork and Rust timeline module are viewer donors [ruling] | Timeline stays downstream. The missing piece is the event record the Brain produces |
| Strategy | No predicate. | `ai_content.py` kind `strategy` mapped to source class `ai_chat_account`; atoms class STRATEGY | Legacy only, no live output; not in pack. Decision-needed |
| Claims | Pack has `asserts`, `reports`, `quotes`, `conflicted_by`, `qualified_by` | `working.claim_candidate` (0 rows): speaker_role, claim_class (SELF_ACCOUNT, SELF_ALLEGATION, REPORTED_SPEECH, DOCUMENT_QUOTE, AI_PROPOSAL, ...), hedge_terms, fingerprint, content hash, append-only trigger, assistant-is-proposal check; ADR-0062; `claim_assertion` generations | Rich legacy schema, never populated. Contradiction C6 |
| Entities (NER) | Closed 7-type list (C5) | `semantica` NER; DuckDB text extraction feeding it; `tools/extractors/` (docling, html_text, extract_text, twelvelabs) | Legacy broader; Brain list too narrow |
| Created works ("artifacts") | `derived_from`/`transformed_by`/`contains` lineage; refuses promises as completed works | `ai_content` fenced/explicit-draft carver; `work_product/atoms` | Both partial; storage is the open question |
| Leads from recollection to be matched against message corpus | Nothing | Nothing | **Missing entirely** |

### Legacy lane status (owner asked live or dead)

- **Temporal `server/temporal/entity_event_activities.py` + `tests/test_entity_event_extractors.py`**: [code] Registered on the Python worker for task queue `evidence-pipeline` (`deploy/temporal-worker.yaml`), scheduled by Go `extraction_request_workflow` in windows of up to 200 messages of a normalized generation. It reads Postgres read-only and writes nothing; staging is Go-side, to `working.extraction_run`. [live] No Python temporal worker container is running on ovh-app (only `tool-runtime`, which is up and healthy) or ovh-files (an old `proffer-evidence` is Exited 6 days). Other hosts not checked, and the queue pollers could not be read (the temporal CLI flags differ in the image). **Verdict: dead in practice today; as a home for the new batch workflow it is a donor only.** It is message-window shaped (200 messages of one normalized generation), which conflicts with C1; its worker deployment file, bind-mounted secrets pattern and the heartbeat helper are reusable for a worker. Matt's 10:29 "everything wrapped in Temporal" means a new worker or an extended `evidence-pipeline` worker gets redeployed regardless.
- **`server/vendored/semantica/`**: present but dead per owner 10:26, never configured; donor for relationship types, provenance and temporal versioning shapes. Not examined further.
- **Timesketch fork, Rust timeline module**: viewer donors downstream of extraction per owner 10:27.
- **`modules/Legal-desktop/web/src/components/ClaimsWorkspace.tsx:9`**: defines Relationship = supports | partial | contradicts | context. [code] This is the existing corroboration vocabulary a lead-to-message match result should reuse. Not live-verified.

## 4. Where the message corpus lives and lead-to-corpus matching

- [live] Superindex messages lane (`superindex-messages-search`: SMS/MMS, iMessage, calls, WhatsApp, Google Voice, record_kind message/call/ai_chat, with sender, platform, direction, time filters) returned `HTTP 503 Message search unavailable` today. [live] `working.context_record` = 0 in Postgres `platform`; no message tables with rows in the `casebible` Postgres database.
- [ruling] SurrealDB is to hold normalized messages (`AGENTS.md` line 233: records carry container, package, source version and generation IDs). Matt 11-09: nothing is normalized before intake; for search "just search the vectors" [ruling]. [live] Migration state: `consignatio.intake` has `tl_event_20260919` 106,496 events, `tl_conversation_20260919` 171, `tl_source_20260919` 125 (an earlier message-timeline build, kept in Surreal), but no normalized message table in `propria.platform` (0 tables). `propria.index` holds 1 table (vectors); the platform search function (Find-5/6/7, `search_core.py`, done and live) searches vectors and names.
- Lead-to-corpus matching: [code] nothing exists that takes an event/date/actor lead and returns candidate messages. The nearest live thing is the Find-5 search (`search(words, kind)`, one call, both kinds). [proposal] A lead becomes a search plus a date window; hits are candidates stored as edges (section 7).

## 5. Created works and work products

- [code] Today's flow for created works: `ai_content.py` finds fenced blocks and explicit drafts → candidate with kind `work_product`/`document`/`artifact` → results saved as JSON stages on a claim-directory path (`_save`, `_root`) under pinned source/version IDs, not in a database table. `work_product/atoms.py` is a pure unit with no storage.
- [ruling] "up till now DuckDB extracted text and Python/Go/JS tools extracted docs, NER, artifacts" (Matt). [code] The DuckDB-era text extraction is `tools/extractors/extract_text.py`, `docling_extract.py`, `html_text`.
- [ruling] Where they should land: derived works are SurrealFS files carrying container identity; packages are documents in the container model (Doc-1 live: `container`, `package` in `container_studio.workspace`; `cs_package` = 1,312 packages, `cs_container` = 58 [live]; the new `container`/`package` tables are 0 [live]). AI-chat containers: `containers/ai-chats/<platform>/`, one package per conversation, context never evidence.
- [live] `intake.context.file` has 5 rows, a SurrealFS table with permission functions `sfs_*`; no created-work files yet.
- [proposal] Never name tables `artifact_*`; use `created_work`. [ruling] Naming per owner.

## 6. Chunking: options for discussion (no decision)

Facts [code]: Chonkie is wired as registry tools `chunking.chonkie-{token,fast,sentence,recursive}` (model-free) with `server/context_chunks/chunker.py` also supporting a windowed neural (distilbert) engine as the pipeline default; `context_chunks/portable_ai.py` maps portable AI units to topic projections with `MAX_CHARS=2 MiB`, `MAX_CHUNKS=256`; the Brain re-chunks documents at about 12,000 characters.

Options:
- **A. Topic chunks by neural chunker, then post to the Brain as documents.** Pros: coherent topics, matches "topic chunks" ruling; neural chunking is task-specific per standing rule. Con: needs the distilbert model, which the tool-runtime image does not have; it lives in the temporal-worker image.
- **B. Conversation as one document, let the Brain chunk (about 12K characters).** Pros: zero new code; Brain handles overlap and hash dedupe. Con: Brain cuts at paragraphs, not topics; a long conversation (the owner's are very long) yields many chunks without topic labels.
- **C. Hybrid: whole conversation kept as the record, Chonkie recursive or sentence produce topic chunks sized under 12K, posted per chunk with `meta` carrying `container_id`, `package_id` (the conversation), `chunk_ordinal`.** Pros: model-free, runs in tool-runtime; traceable.
- Open question for Matt: whether topic chunks need neural quality or whether recursive is enough for the first batch.

## 7. LangChain versus the existing engine for ingest

- [proposal] **LangChain SurrealDB path** (`langchain-community` `SurrealDBStore` + document loader, cited by Matt as references): good for a quick load of text chunks with embeddings into a Surreal table. It carries no container identity, no Temporal durability, and no pack governance; it would also bypass the Brain (the Brain owns its own chunks, vectors and entities). Its store schema (flat table with vector and metadata) would not give record links or edges.
- **Existing engine path**: Go Temporal workflows (parse, extract) plus Python tools via the tool gateway; matches "every process wrapped in Temporal". Heavier to change, but the only one that can satisfy retry, receipts and human waits.
- **Smallest hybrid [proposal]:** use the engine for orchestration (Temporal), Chonkie tools for chunking, and either the Brain documents route (extraction) or a LangChain `SurrealDBStore` only for the plain chunk and vector table if Matt wants a quick search surface before the Brain is running. The decision belongs to Matt; the Docstore refactor already cites the LangChain loader and store as references [ruling per compact summary].

## 8. Smallest live-verifiable pieces (Find-N style)

Pipeline order [ruling]: parse → chunk → load, then the Brain on small chunks, per-row `brain_processed_at` stamp for batch state (no watermark or cursor).

- **P1 (decision-needed + build, smallest): The Brain reads one whole conversation.** Install the `ai_chat` pack on a throwaway tenant, set `BRAIN_RUNTIME_ENABLED` true only after the memory cause is understood, post one conversation through the documents route, then read back the facts and entities. Done when: the extracted entity and fact list for that conversation is shown to Matt in the order of section 2 so he can rule on predicates and types. The throwaway tenant and rows are purged after (testing policy).
- **P2 (build): Whole-conversation records from one export.** One parser run on the already-stored ChatGPT export producing one record per conversation (not per message) with `container_id`, `package_id`, `source_version`, `generation_id`, and a `brain_processed_at` column unset. Done when: conversation count equals the export's conversation count and the record is visible in `containers/ai-chats/chatgpt/`. Uses the existing `chatgpt_official` tool, grouped by conversation id (the parser already has `conversation_id`).
- **P3 (build): Batch drain with the stamp.** A Temporal workflow (new worker on a task queue, not the dead one) reads records where `brain_processed_at IS NONE`, chunks per option C, posts to the Brain, sets the stamp. Done when: after a run, count with stamp equals count posted, and re-running posts nothing. The existing `ingest.context-drain` tool (PG-first, `<sink>_synced_at IS NULL`) is the same pattern and is the precedent.
- **P4 (exists + extend): Created works carver output stored as SurrealFS files.** Run `ai_content.full_work_product_spans` on P2's conversations; write each draft as a file under the conversation's package with container identity, and a `derived_from` edge back to the conversation. Done when: a draft opened through SurrealFS shows its source conversation link.
- **P5 (build): Lead record.** One `lead` document (event, date or window, actors, relation, strategy note, source conversation link) produced by the Brain's extraction, plus a search that returns candidate messages from the corpus. Blocked on the message lane being up (currently 503). Done when: one known recollection returns a plausible candidate message, labelled candidate, with the conversation link intact.
- **P6 (decision-needed): Claims.** Decide whether `claim_candidate` (Postgres, message-keyed) is retired in favor of Brain facts plus a claim edge, or rebuilt in Surreal keyed by conversation span. No build until Matt rules (C6).

## 9. Graph shapes recommended, with doc citations

Sources read: SurrealDB docs `learn/data-models/document/nested-objects-and-arrays.md` (nested objects and arrays, record links), `reference/query-language/statements/relate.md`, and the local skill `C:\Users\matts\.claude\skills\surrealdb\rules\data-modeling.md` lines 272-326 ("When to Use Graph Relationships vs Record Links"). The skill's rule: record links for purely structural references without metadata; RELATE edges when the relationship has attributes, multiplicity or needs `->`/`<-` traversal; edge tables carry their own fields; unique edges via `DEFINE INDEX ... FIELDS in, out UNIQUE`; RELATE errors if an edge id exists.

| Shape | Pattern | Why |
|---|---|---|
| conversation → container, package → container | **Record link** with `REFERENCE ON DELETE REJECT` and a COMPUTED back-reference (Doc-1, already live) | Structural, no metadata; matches CONTAINER-MODEL.md |
| conversation content, role-ordered turns | **Embedded nested array of objects inside the conversation document**, NOT rows | Turns have no independent identity; this is what keeps "no individual-message rows" (C1) and follows the nested-objects pattern |
| topic chunk → conversation, with offsets | **Record link** from chunk to conversation plus embedded `{start,end}` offsets | No metadata beyond offsets, which are intrinsic to the chunk |
| chunk embedding | **Embedding on the chunk record** (HNSW index, B4) | The vector belongs to the chunk, not a relationship |
| created work → conversation | **RELATE edge `derived_from`** with fields (turn index, span, extractor, generation_id) | The relationship has metadata and one conversation can yield many works |
| lead → source conversation | **RELATE edge `recalled_in`** with span | Needs its own attributes |
| candidate message → lead | **RELATE edge `corroborates`** with `relation` = supports/partial/contradicts/context (the ClaimsWorkspace vocabulary), score, matched_by, created_at; unique on (in, out) | Many-to-many with attributes; nothing becomes evidence until promotion, so the edge stays a candidate |
| claim → conversation span | **RELATE edge** `claimed_in` carrying role, hedge terms, content hash; append-only (ADR-0052: claims accumulate) | Preserves the claim_candidate semantics without message rows |
| Brain facts and entities | **Leave in the Brain tenant database**, linked from Propria records by `meta` ids (`container_id`, `package_id`, `source_version`, `generation_id`) | Two stores cannot be joined in one SurrealQL query (R1 receipt row 16), so keep the link as an id convention |

## 10. What I made up (veto any)

- The option lists in sections 6 and 7, and the pieces P1 to P6, are my proposals, not rulings.
- Edge names (`recalled_in`, `corroborates`, `claimed_in`) and the table name `created_work` are mine.
- My use of the documents route instead of `/mention` for the batch path is my reading of the Brain code, not tested live.
- Classifying the Temporal entity-event lane as dead is inferred from containers not running on two hosts; the queue pollers were not read, and the other hosts (ovh1, ovh2) were not checked.

## 11. Not verified

- Whether the Brain starts and extracts at all (runtime disabled, never run on Propria data).
- Whether `ai_content.py` and the Go portable-AI workflows run today (only code and the 1,316-row output seen).
- Whether the 1,316 rows are one conversation file's worth or a sample; distinct conversation count not queried.
- The message corpus size and where its normalized form sits in SurrealDB (the lane was down).
