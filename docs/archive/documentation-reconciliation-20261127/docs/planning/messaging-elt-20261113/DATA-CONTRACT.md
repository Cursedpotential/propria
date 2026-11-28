# Messaging identity, normalization and affect contract

Status: integration requirements/proposed delta, not installed schema. Reuse current `SourceVersion`, `Generation`, `ContextRecord`, `BehaviorObservation`, `BehaviorAnnotation`, `PatternHypothesis` and captured-input contracts. Confirm owning store bindings with the current integration owner before DDL. No new namespace or migration is authorized by this document.

## Original bytes, attachment payloads and normalized messages

Matt's 2026-11-14 00:12–00:13 EST questions asked whether normalized phone messages must be in the database, and whether originals plus extracted images/attachments stay in object storage. The confirmed interpretation is consistent with the existing owner storage rule: **the complete original file bytes and extracted binary attachment/image payloads stay in B2; each normalized phone message, including its full message text, is stored as a native structured SurrealDB record.** Store sender/recipient, conversation/thread, clocks, native locators, attachment metadata/references and processing identity with that record. Entities, events, tags, sentiment, graph relationships and vectors also remain structured SurrealDB data. The database is not limited to a plain extracted-text blob.

An MMS image therefore lives in B2; its message body and message record live in SurrealDB, with the source-linked attachment reference. Additional object-backed chunk/file payloads may supplement these records but cannot replace normalized phone-message bodies with locator-only rows. SurrealFS presents both together. Preserve original file bytes even when the source format is textual XML/JSON. No file or case-data migration was performed to record this clarification, and this paragraph does not assert current runtime compliance.

Matt additionally confirmed DuckDB's extraction role at 00:14 EST and asked for database deduplication at 00:15 EST. Unity supplies catalog references to B2 bytes; DuckDB handles initial extraction, native parsers retain format semantics, and Go/Temporal orchestrates. Store shared normalized text once in SurrealDB, with canonical message identity distinct from each phone/export observation. See [DEDUPLICATION.md](DEDUPLICATION.md) for the concrete model, current writer gap and acceptance scenarios.

## Identity and index

| Object | Identity and retained fields | Meaning |
|---|---|---|
| Discovery file/copy | Unity `file_id`, provider, bucket/key, object version, size, original/current locations, observed time; existing hashes when available | Discovery and source resolution only. A nullable hash is not a context-intake refusal. Current Unity schema has no container/package/generation columns. Membership must resolve through Studio; this document does not invent a second catalog. |
| Candidate package | Detector/provider version, deterministic candidate ID, full member URIs, dependency roles, observation metadata, proposal revision/fingerprint | A suggestion. Internal archive paths and conversation pointers are observations/selectors, not independently adopted source fragments. |
| Working container | Stable Studio ID, label/home, committed membership revision and approver | Exists after owner creation. Creation itself has no members. |
| Adopted package | Owner container, candidate provenance, accepted revision, whole-file members and saved source identities | Exists after owner adoption. File relocation must not replace provenance. |
| Loaded source/generation | Source occurrence/version/provider version, attribution, parser ID/version, generation, membership snapshot and current read locator | Exact reproducible processing input. `SourceVersion` already distinguishes `first_party`, `second_party`, `owner_ai`, `unknown`; do not collapse these. |
| Message/native record | Native ID and ordinal, source locator, raw/native payload, body, role, parent/reply/branch, native clock and known time when supplied | Preserve the source before deriving a searchable normal form. Sender account/phone/display name and resolved person are distinct. |
| Derived record/work | Container/package/source/generation refs, exact input revisions, source spans, operation/recipe/model version, output revision and publication receipt | Searchable post-intake result, linked through SurrealFS. File payloads stay in B2. |

The live file-table metadata is valid, but index correctness still needs a bounded selected-scope audit: enumerate all selected whole-file members; join every source/copy to its Unity row; verify current object version/size/location; report missing/ambiguous/extra rows; preserve original identity across consolidation; reconcile derived-record registration after processing. Do not run the full-bucket refresh writer as an incidental test. Delta on B2 has one authorized writer per table.

## Normalized messaging

Preserve multiline text, Unicode, emojis, quoted/forwarded text, message edits/deletions/reactions where the format supplies them, attachments and missing bodies. Normalize timestamps with explicit source units/zone/precision and retain the original value. Distinguish message-send time, event time stated in the text, actual acquisition/knowledge time, and processing time. Unknown values remain unknown. Eastern display must not replace stored native clocks.

Keep each export occurrence even when another export contains a matching message. Native IDs plus source/version determine occurrence identity. Dedupe is a linked comparison result; same text/name/phone alone does not prove same person or message. Retain chronological order and reply/thread order. Do not fabricate missing records from counts.

Extraction separates a person mention from a resolved identity and an event claim from an event found to have occurred. Store exact source spans and the author of the statement. For an appointment mentioned as "next Friday", preserve that phrase and its anchor/uncertainty rather than inventing a date. Timeline views can show stated events before adjudicating them.

## Tags, sentiment, behavior and moods

Use different records for the following tasks; a single positive/negative score cannot represent all of them:

| Task | Output | Interpretation |
|---|---|---|
| Topics | Versioned multi-label tags with source spans | What the passage discusses. |
| Sentiment | Polarity toward an identified target, mixed/uncertain allowed | Evaluative language, not the author's internal state. |
| Expressed affect | Multi-label joy, sadness, anger, fear, relief, etc.; self-report versus model-observed wording distinguished | What is stated or expressed in a bounded passage. |
| Behavior observation | Described conduct, actor/recipient refs, source account and event refs | A source-grounded observation, including negative/contrary examples. |
| Behavioral annotation | Definition/version, candidate match/no match/insufficient context, criteria and alternatives | Classification of the observation; do not turn a keyword into a finding. |
| Mood over an interval | Explicit interval/coverage, speaker-specific baseline, missingness, contrary segments and method | A separate analysis hypothesis. One message does not establish a sustained mood. |
| Possibly performed happiness | Positive-expression cues plus linked contextual discrepancy, alternative explanations and disconfirmation tests | An analysis hypothesis about presentation; it is not a truth/lie or hidden-emotion detector. |

For "happiness or fake happiness", retain the distinction between (1) a person saying they are happy, (2) wording a model labels joyful, and (3) a later interpretation that the presentation may be performed, sarcastic or inconsistent with other material. All three can coexist. Do not overwrite the quotation with a boolean `fake_happiness=true`. Text-only deception results do not establish another person's beliefs: a 2026 cross-linguistic study found strong dataset dependence and near-chance results on its controlled DeFaBel corpora. This supports keeping such interpretations contestable. [Primary research](https://aclanthology.org/2026.cl-3.6/).

Minimum proposed annotation fields: container/package/source/generation and message IDs; exact span and full episode references; target/actor; label and taxonomy version; basis (`self_report`, `expressed_language`, `contextual_hypothesis`); model/recipe/prompt version; raw score plus calibration status; abstention reason; alternative readings; supporting/contrary refs; review/correction revision. A model probability is not factual confidence. Preserve undecided and unselected material for missed-content review.

Apply the same recipe to every speaker. Test negation, quotation, sarcasm, politeness, apologies, mixed affect, celebratory words in hostile contexts, forwarded text, language differences and attachment-only messages. Evaluate per label and speaker/format, including abstentions and false positives on neutral passages. Human labels used for evaluation remain attributed and correctable. Model/threshold selection remains open; no new downloads or calls were made.

Early literal extraction and clearly labelled preclassification can populate context. New inferences about behavior, mood, honesty or motive use the existing `phase=analysis`, `intent=new_analysis` contract and the appropriate owner-directed stage transition. AI-derived interpretations stay context and never become evidence by indexing them.
