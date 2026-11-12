# Propria selected pack adaptations

The six owner-selected upstream manifests remain intact in scope: donor IDs, local predicates, fixtures, memory models (where originally present), source declarations and other features are retained. The pinned upstream is `5ee96b159f31d3830187c4e784bc5acbe763ba17`; original manifest SHA-256, versions and local IDs are recorded in `pack-mapping.json`. The separately retained upstream archive is the original-byte recovery source. No builtin TypeScript pack, shipped migration, runtime service or parser was edited here.

| Pack | Adapted version | Predicates | Adaptation |
|---|---|---:|---|
| chat_memory | 0.1.1 | 159 | Preserve six donor predicates; add applicable exact source/identity/account/time/channel/message/delivery/request/conversation family predicates and existing-parser external source. Explicit acceptance required for commitments; silence is not consent. |
| file_memory | 0.4.1 | 5 | Preserve file extraction and sources; add retained context push and provenance/review guidance. |
| legal | 0.4.1 | 5 | Preserve legal extraction; add retained context push; statements are attributed candidates, not independently verified law or deadlines. |
| mail_memory | 0.1.1 | 5 | Preserve mail extraction/connectors; add existing parser context push, original recipient roles and version provenance. |
| relationship | 0.2.1 | 118 | Preserve donor relationship predicates; add applicable identity/account/event/interaction/commitment/parent-child/child-impact/influence vocabulary with reified assertions. Upstream has no memoryModel; none was fabricated. |
| web_memory | 0.3.1 | 5 | Preserve web extraction/source features; add selected retained context push and source/version attribution. |
| ai_chat | 0.2.0 | 37 | Role-separated AI context vocabulary (17 v0.1.0 predicates on exact graph predicates) plus, from v0.2.0 (owner 2026-11-12 13:37), 20 pack-native predicates: personal recollections and events, relations between people and episode-level behaviour hypotheses. "Narcissistic abuse" is a non-assignable grouping view (memoryModel attentionHint), never a predicate. See `AI-CHAT-PACK-v0.2-DRAFT.md`. |

The 334 predicates include 287 explicit family-to-namespaced mappings (some predicates have membership in multiple selected families). The full source catalog retains all 37 families; catalog retention does not schedule extraction. These JSON-valued additions retain exact predicate strings as local IDs under valid donor namespaces, with explicit endpoint/source-attribution requirements. Existing scalar donor predicates are preserved with their own meanings; no speculative equivalence to a graph edge is imposed. Neither a catalog name nor a pack predicate registers a deployable graph endpoint. The 20 ai_chat v0.2.0 predicates have no catalog edge; they are listed under `packNative` in `pack-mapping.json` (projection `none_context_only`, assertion envelope still required), and the spec accepts exactly one of a catalog mapping or a `packNative` entry for every non-donor predicate (Claude Code · Opus 5.5 · 2026-11-12). The existing graph contract still controls registered endpoint pairs and permitted projection.

`pack-selection.json` selects these manifests as configuration. Installation/loading must use those JSON paths; the donor's unchanged builtin TypeScript pack constants do not automatically consume the changed JSON. Selection is not a corpus import or source connection. Existing native donor connectors remain selectable but are not enabled by this change. Added `external` sources describe input pushed by the existing Propria adapter, with no new parser or polling process.

`pack-mapping.json` records actual input contracts:

- `NormalizedRecord`: source, conversation_id, role, participants, sender, recipients (including recipient role), message_corpus, content, occurred_at, knowledge_time, disclosure_tier and opaque attrs. Unknown timestamps and identity remain unknown.
- Native human context Source/Manifest/Record: source_ref, provider_version_id, source_version_ref, registration_receipt_ref, explicit owner/perspective, format/size/ETag, workflow and manifest refs, ordinal/status/native, spans/offsets/records/chunks/publication refs and observed source digest. Original ordinal is not a fabricated normalized-generation ID.
- Existing AI `ChatConversation`, `ChatMessage`, `ChatChunk`: source/conversation identity, title/file, original role and message_index, content, nullable timestamp, attachments/attrs; chunk content/hash, message_indexes, chunker and offsets. Whole conversations remain retained; topic chunks remain derived retrieval projections. Thinking is excluded from fact extraction. Unknown roles never default to user.
- The source envelope requires source/version, locator/content unit, bounded support excerpt, transformation/extractor provenance, dimensional uncertainty and review state before projection. Packet ID and native-locator metadata pass through when actually supplied; they are not falsely declared universal parser fields. Missing required coordinates block projection instead of generating replacement values.

AI user assertions, assistant/system material and tool outputs retain distinct attribution. All AI conversations and derivatives remain context permanently. An assistant statement is never a verified human fact. Created works require actual retained artifact references and source locators; promises do not produce completion receipts. Sensitive/disputed relationships require supporting and contrary accounts, valid/known time, uncertainty, review state and lineage. No automatic evidence promotion, case processing, paid model calls, database changes or deployment occurs here.

Validation uses the donor `validatePack` and `assembleSeed` against CORE_PREDICATES in `test/propria-packs.unit-spec.ts`, including an intentional duplicate-pack collision check, donor predicate retention, exact family-edge mappings and source/role boundaries. Run from the fork:

```sh
pnpm exec jest --config ./test/jest-unit.json --runInBand test/propria-packs.unit-spec.ts
pnpm pack:validate packs/chat-memory.pack.json
pnpm pack:validate packs/file-memory.pack.json
pnpm pack:validate packs/legal.pack.json
pnpm pack:validate packs/mail-memory.pack.json
pnpm pack:validate packs/relationship.pack.json
pnpm pack:validate packs/web-memory.pack.json
pnpm pack:validate packs/ai-chat.pack.json
```

The Windows checkout had no local ts-node/dependencies at preparation. Parent execution in the existing Linux environment supplies actual validator/test results. Static JSON, namespace, retained-ID, catalog and mapping checks were run locally. Fixtures are declarative extraction cases; no live model evaluation is claimed. Runtime source-envelope enforcement, actual parser push, operator-selected pack installation and hosted backend acceptance remain integration work outside these configuration files.

The donor fixture scorer supports positive facts/minimum counts only, so it cannot prove absence of assistant-to-human misattribution. No empty-expectation fixture is presented as such a test. Role/provenance behavioral acceptance requires adapter/runtime tests once wired.
