# Typed Analysis draft — 23 November 2026

Source baseline `543796da2fbf107db0f9807de183984bd7748e5f`. The original handoff, corrected graph plan 05/07 and the later owner decisions govern this additive set. The coverage audit holds the source-to-storage evidence for each type, link and artifact. The first three files applied from the owner-approved revision faeb57e29. The current file 04 is the corrected seed awaiting its own exact-byte approval. See [live apply receipt](../../../../receipts/2026-11-23-typed-analysis-apply.md). [Coverage](../ANALYSIS-TYPED-COVERAGE-20261123.md) · [Held candidate contract](HELD-CANDIDATE-CONTRACT.md)

## Current AI-chat publication rule — 24 November 2026

The first approval stops an AI-chat run at the proposed Chonkie chunks. The approved chunks go to Brain, which uses its relevance router to choose the pack. The owner reviews the resulting typed candidates through Keep, Modify to keep, Not now and Drop. Analysis publishes the kept revision and verified links, with the actual pack ID and version as extraction provenance. Domain labels, segment lists and domain-scoped packet keys are superseded.

An AI-chat source link resolves the original export's exact version, archive member where applicable, native conversation and message identifiers, and source span. Reading message content for the preview or reopening the source uses the original export. The workflow persists no per-message context rows for AI chats.

The November 23 SQL files and receipt record the historical apply. On November 24, live `analysis/main` still had `domain` and `source_chunk_refs` fields on 54 tables. The live `source_chunk_provenance` type requires the previous domain labels. The follow-up review needs a compatible pack-provenance shape and a source anchor independent of those message rows. The Personal history and Legal pack vocabulary and exact versions must be reconciled with the typed tables and links before a new DDL set is finalized. The old `ai_chat` definition seed remains a historical candidate outside that final vocabulary decision. [Correction and live inventory](../../../../handoffs/HANDOFF-2026-11-24-analysis-pack-provenance.md)

The 07:17 follow-up defines publishing as a single output filter. The predicate mapping is versioned data. Each kept item must satisfy the existing handoff contract for its mapped record type and links. Missing mappings, invalid payloads and unresolved source spans stay held with an exact review reason. A successful keep records pack ID/version, mapping version and contract version so the stored candidate can be re-evaluated after a mapping change. [Provisional predicate inventory](../ANALYSIS-TYPED-COVERAGE-20261123.md#provisional-predicate-coverage--24-november)

## Exact files for review

| File | Target | SHA-256 |
| --- | --- | --- |
| [2026-11-23-01-reference-works-and-definitions.surql](2026-11-23-01-reference-works-and-definitions.surql) | `reference/case` | `144b319320c40a97838129406b84f15f22c53eee89b75d37a88b8ca98081fead` |
| [2026-11-23-02-analysis-typed-records.surql](2026-11-23-02-analysis-typed-records.surql) | `analysis/main` | `625e1f8bb85d6bd2dd5c3c8af46bb5d4c4e6c94555ed220cfbe01ee9e8368b58` |
| [2026-11-23-03-analysis-relationships.surql](2026-11-23-03-analysis-relationships.surql) | `analysis/main` | `48f0c733bc57188e82d3d4f87d9ee16d30830338bc143c46a6ec11bf39f51fb2` |
| [2026-11-23-04-reference-existing-episode-definitions.surql](2026-11-23-04-reference-existing-episode-definitions.surql) | `reference/case` | `d2f4798c1503ca68750122b98f6cb84e8bf41df25b59bac00f8c4b8b7ad9a094` (2026-11-24: six definitions moved to `broader_hypothesis` per Matt 23:48; was `b77f01a0…`) |

The installed SurrealDB **4.0.1** executable validated these four streams using `validate --stdin --json`. The VPS computed the same SHA-256 on each stream. This ran the parser without sending a query to the database. DDL evaluation, field constraints, reference behavior and live record writes still need readback.

## Messenger candidate pending consolidated review

The revised [Messenger native schema candidate at `5cc2eb6c4`](https://github.com/Cursedpotential/propria/blob/5cc2eb6c4bf42622f7a32a03bb3b54d1090b34db/docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/selected-messaging-20261123/2026-11-23-01-facebook-messenger-native.surql) is the current candidate for `analysis/main`. SHA-256 `681cdd70b1787d51e8385939b20c819a720382c6c383f0fd43f7637f92b01a7c`. SurrealDB 4.0.1 validated the exact bytes in parser-only mode. It adds the B2 source locator/version, half-open byte ranges, exact bytes, parser status and unique occurrence indexes to the native rows. It also makes `thread.is_group` optional when the selected source cannot establish the participant roster. These bytes remain pending review and explicit approval.

The Go SBV parser and selected-thread writer are implemented in the same source commit. The parser matched every raw record to its original byte slice across four retained Messenger exports. The writer binds the owner selection to the verified adopted transcript parts, and gates SBV readback on completion of that set. The open live check is the owner-selected multipart thread through publication and exact record source links under the applied candidate. The stage remains raw that can be linked to normalized messages in the later normalization step.

### Exact current Messenger DDL and preflight

The candidate runs in one transaction on `analysis/main`. It has the following definitions.

| Destination | Statement inventory |
| --- | --- |
| New `facebook_messenger_json` and `facebook_messenger_html` | Both are `TYPE NORMAL SCHEMAFULL PERMISSIONS NONE`. Each defines `source_file: record<source_file>`, `thread: record<thread>`, and optional `message: none \| record<message>`, all with `REFERENCE ON DELETE REJECT`. Each has string `package_id`, `occurrence_id`, `version_id`, `generation`, `generation_key`, `context_record_id`, `source_pos`, `source_ref`, `b2_version_id`, `record_kind`, `source_raw_base64` and `record_sha256`, plus integer `context_ordinal`, `byte_start`, `byte_end`, and `record_status: 'parsed' \| 'rejected'`. The byte assertions are `$value >= 0` for the start and `$value > $this.byte_start` for the exclusive end. |
| Format-specific fields | JSON adds `source_row: none \| object FLEXIBLE`. HTML adds `source_block: none \| string`. |
| Six indexes | Each table has its own `_thread`, `_message` and `_generation` index with the table name as prefix. The first two index `thread` and `message` respectively. Both `_generation` indexes are `FIELDS generation_key, context_ordinal UNIQUE`. |
| Existing tables | `source_file` gains `facebook_messenger_json_envelope` and `facebook_messenger_html_envelope`, each `none \| object FLEXIBLE`. `message` gains computed reverse fields `facebook_messenger_json_records` and `facebook_messenger_html_records`, each using `<~(… FIELD message)` on its native table. The one overwrite is `thread.is_group`, from live `bool` to `none \| bool`. |

On 24 November 2026, `propria_admin` authenticated to live SurrealDB 4.0.1 and `INFO FOR USER propria_admin ON ROOT` confirmed `OWNER`. The live Analysis schema had 72 tables, no Messenger native table or backlink, and `thread.is_group TYPE bool`.

The previously verified backup preceded the current Analysis schema. A fresh `analysis.main.surql` and SHA-256 sidecar were written under the existing private B2 backup prefix at `20261124T120039Z/`. Its 380,014 bytes matched both independent B2 readback and the live export after upload. SHA-256 `58e64a2855f0bea72efef16c9d8a1b7ff51f9c992928e2c57d1a9236ad3cf8c9`. [Preflight receipt](../../../../handoffs/HANDOFF-2026-11-24-messenger-schema-preflight.md)

Studio returned one adopted package, a ChatGPT export. There is no adopted Messenger package or verified multipart thread ready for SBV selection. Candidate detail reads found eight Messenger thread packages among the multi-file JSON and HTML candidates checked. Each held one transcript plus attachments. No Studio adoption or processing operation ran. The candidate remains unapplied.

### Historical candidate and acceptance criteria

The Messages into Analysis lane proposed a [Messenger JSON and HTML native schema](https://github.com/Cursedpotential/propria/blob/14dadecf5/docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/selected-messaging-20261123/2026-11-23-01-facebook-messenger-native.surql) for `analysis/main`. Candidate commit `14dadecf5`, SHA-256 `584f709dad00b6293f2cebc2935602a975bd8668f6aa1b976501e4abfca86a03`. The Messages lane verified the exact bytes with SurrealDB 4.0.1's parser. The follow-up SBV parser commit `42db9c7bb` preserves the same schema blob. The candidate has its own file and review state. The previously approved schema and corrected Reference seed retain their existing approval scope.

The candidate reuses the applied `source_file`, `thread` and `message` tables and adds two native tables and corresponding backlinks on `message`. These are distinct from the definitions in the typed Analysis files above. For review, verify that the parser and writer can supply the required pins and preserve the selection. After an approved apply and deployment, use a real export to verify the full writer-to-reader path:

- Verify the accepted generation and an owner selection against the exact native conversation key. In a multi-page or multi-file conversation, retain every selected occurrence across those sources and keep neighboring conversations outside Analysis.
- Round-trip the original source member, occurrence and version, record position and exact byte digest, and retain the complete native envelope for the pinned source. The current DuckDB route reserializes records and cannot supply the complete envelope or exact record byte slices. Verify envelope lookup when a `source_file` hash is reused across occurrences or versions.
- Show that the writer enforces one native row per `[generation_key, context_ordinal]` on retry. The candidate declares both fields and documents the record ID convention. Its secondary indexes cover thread and message. Verify deterministic IDs in the writer and prove that identical record text at distinct source positions produces distinct raw rows.
- Verify the normalized `message` can navigate to every contributing native occurrence through the new backlinks. Resolve device, holder and sender through the existing identity model. Preserve call and system record types and surface unresolved identity without assigning a guessed person.

The candidate remains review material. The [parser audit](https://github.com/Cursedpotential/propria/blob/42db9c7bb/docs/planning/messaging-elt-20261113/MESSAGES-INTO-ANALYSIS-2026-11-23.md) records the remaining transport, parser and live verification work. Any proposed Messenger apply belongs in this consolidated Analysis review with its own verified bytes and explicit approval.

## Tables and expected scope

| Target | New definitions |
| --- | --- |
| Reference | `behavior_definition`, `issue_definition`, `draft_work`, `draft_revision`, `draft_revision_disposition`, `case_law_reference` |
| Analysis reference projections | `behavior_definition`, `issue_definition`, `draft_work`, `draft_revision` |
| Analysis knowledge | `recollection`, `issue`, `interest`, `lead`, `question`, `interpretation`, `theory`, `condition`, `assessment`, `strategy`, `decision`, `task`, `report`, `behavior_observation`, `behavior_annotation`, `association_candidate`, `pattern_hypothesis`, `evidence_assessment`, `issue_analysis`, `investigation_gap`, `change_impact`, `proposition` |
| Analysis relations | `evidence_relation`, `supports`, `repeats`, `elaborates`, `narrows`, `broadens`, `competes_with`, `replaces`, `forks_from`, `depends_on`, `reopens`, `expresses`, `assesses`, `records_decision_about`, `corrects` |

The existing Phase 4 claim, event, reconciliation, packet, review, run, snapshot and relation tables receive additive fields. The existing `contradicts_candidate` relation is extended alongside the other fourteen foundation predicates and the separate reified `evidence_relation`. Keep exact source, record and revision references on links. Keep statement, occurrence, applicability and system time distinct, with the knowledge snapshot pinned. The separately scoped decision and the workflow review decision each retain their own meaning.

The historical apply added a three-value domain field and a source chunk type containing segment labels. The November 24 rule above supersedes that publication contract. The existing definitions and receipts remain the live migration baseline.

Reference owns full created-work content and existing exact revisions. The Analysis copies hold identity, version and source pins. A separate disposition history permits latest, reviewed, approved-for-purpose, sent and filed to be queried independently while the revision is immutable. Reference also owns exact quoted citations with an unverified status. Neither the legal verification flow nor the historically reported 61-work transfer is included.

File 04 stages definitions copied from the existing `ai_chat` pack v0.3.0, including `ep_parental_blocking`. These twelve reference rows are marked draft and retain exact pack provenance. An episode label can only become an Analysis annotation linked to a separately grounded observation and the exact definition version. A cross-episode pattern needs separate membership and basis. No detector, case finding, or evidence admission is part of file 04.

## Historical production apply checklist

The original scope, checksums, apply results and seed rollback are documented in the [November 23 receipt](../../../../receipts/2026-11-23-typed-analysis-apply.md). Any follow-up reviewed DDL needs the intended applying account readback, fresh checksum-verified exports for the affected databases and table/field/count verification. Workbench proof follows on the actual owner-reviewed conversation, with typed publish readback and original-export source links.
