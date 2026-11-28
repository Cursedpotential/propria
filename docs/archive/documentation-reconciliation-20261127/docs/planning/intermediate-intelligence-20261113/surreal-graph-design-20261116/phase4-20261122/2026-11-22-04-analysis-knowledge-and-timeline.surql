-- Phase 4 review draft. Separate exact-statement approval is required before live use.
-- Source: 05 §1.4–1.7, 03 §3e–3f, original handoff TemporalBindings and record contracts.
-- Cross-database references are pinned plain values. Confirm physical mappings in README.
USE NS analysis DB main;

BEGIN TRANSACTION;

DEFINE TYPE IF NOT EXISTS scoped_revision_ref AS {
  namespace: string, database: string, item_id: string, revision_id: string
};
DEFINE TYPE IF NOT EXISTS coverage_receipt AS {
  included_source_refs: array<scoped_revision_ref>, omitted_source_refs: array<scoped_revision_ref>,
  failed_source_refs: array<scoped_revision_ref>, search_or_selection_method: string, limitations: array<string>
};
DEFINE TYPE IF NOT EXISTS processing_identity AS {
  run_id: string, recipe_version: string, prompt_version: none | string, model_identifier: none | string,
  code_version: none | string, input_snapshot: scoped_revision_ref, idempotency_key: string,
  raw_output: none | scoped_revision_ref
};

DEFINE TABLE OVERWRITE claim TYPE NORMAL SCHEMAFULL COMMENT 'One attributed statement as made; id = [anchor_key, cp_start, cp_end, ordinal]; anchor_key = the anchoring record in this database (message, call, source_file), or for an AI-chat item the array [platform, account, conversation, turn]' PERMISSIONS NONE;
DEFINE TABLE OVERWRITE event TYPE NORMAL SCHEMAFULL COMMENT 'A candidate or reviewed event with separately attributed accounts' PERMISSIONS NONE;
DEFINE TABLE OVERWRITE event_reconciliation TYPE NORMAL SCHEMAFULL COMMENT 'Compare pinned event revisions and record the applied or deferred decision' PERMISSIONS NONE;
DEFINE TABLE OVERWRITE conversation_analysis_packet TYPE NORMAL SCHEMAFULL COMMENT 'Extraction snapshot with input revisions, coverage and held outputs' PERMISSIONS NONE;

DEFINE TABLE OVERWRITE item_revision TYPE NORMAL SCHEMAFULL COMMENT 'One state of one item; id = [item, rev] (rev is an int, so id order is exact); not locked; a report pin refuses deletes only' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE item          ON item_revision TYPE record;
DEFINE FIELD OVERWRITE item_table    ON item_revision TYPE string;
DEFINE FIELD OVERWRITE rev           ON item_revision TYPE int;
DEFINE FIELD OVERWRITE payload       ON item_revision TYPE object FLEXIBLE;     -- [SEEN LIVE: geo2 verified_place_revision.payload]
DEFINE FIELD OVERWRITE recorded_at   ON item_revision TYPE datetime DEFAULT time::now();
DEFINE FIELD OVERWRITE superseded_at ON item_revision TYPE none | datetime;
DEFINE FIELD OVERWRITE cause         ON item_revision TYPE 'extraction' | 'correction' | 'reprojection' | 'reconciliation' | 'review';
DEFINE FIELD OVERWRITE decision      ON item_revision TYPE none | record<review_decision>;
DEFINE INDEX OVERWRITE item_revision_unique ON item_revision FIELDS item, rev UNIQUE;          -- [SEEN LIVE: geo2 verified_place_revision_unique]
DEFINE INDEX OVERWRITE item_revision_asof   ON item_revision FIELDS item_table, recorded_at;

-- identifiers
DEFINE FIELD OVERWRITE container_id ON claim TYPE none | string;
DEFINE FIELD OVERWRITE package_id   ON claim TYPE none | string;
-- anchors: records in this database (messages, calls, documents)
DEFINE FIELD OVERWRITE anchors ON claim TYPE array<object> DEFAULT [];          -- nested house style instead of array<source_anchor> [SEEN LIVE: platform package.members.*]
DEFINE FIELD OVERWRITE anchors.*.source     ON claim TYPE record;
DEFINE FIELD OVERWRITE anchors.*.generation ON claim TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.cp_start   ON claim TYPE none | int;
DEFINE FIELD OVERWRITE anchors.*.cp_end     ON claim TYPE none | int;
DEFINE FIELD OVERWRITE anchors.*.exact_text ON claim TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.locator    ON claim TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.unit_id ON claim TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.occurrence_id ON claim TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.version_id ON claim TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.ordinal ON claim TYPE none | int;
DEFINE FIELD OVERWRITE anchors.*.conversation_id ON claim TYPE none | string;
DEFINE FIELD OVERWRITE anchor_sources ON claim TYPE array<record> VALUE anchors.*.source ?? [] REFERENCE ON DELETE REJECT;
   -- A4 [DOCUMENTED: define/field caption_objects pattern; record-references "array of records"]
-- context_anchors: pointers back into the context store for an item kept from an AI chat (Matt 2026-11-17 05:24); plain values,
--   because a link cannot cross databases [DOCUMENTED: record-links]. The chat itself is never copied here
DEFINE FIELD OVERWRITE context_anchors ON claim TYPE array<object> DEFAULT [];   -- [SEEN LIVE: platform package.members.*]
DEFINE FIELD OVERWRITE context_anchors.*.platform     ON claim TYPE string;
DEFINE FIELD OVERWRITE context_anchors.*.account      ON claim TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.export       ON claim TYPE string COMMENT 'The export file\'s catalog initial hash';
DEFINE FIELD OVERWRITE context_anchors.*.conversation ON claim TYPE string;
DEFINE FIELD OVERWRITE context_anchors.*.turn         ON claim TYPE string COMMENT 'Native node id';
DEFINE FIELD OVERWRITE context_anchors.*.generation   ON claim TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.cp_start     ON claim TYPE none | int;
DEFINE FIELD OVERWRITE context_anchors.*.cp_end       ON claim TYPE none | int;
DEFINE FIELD OVERWRITE context_anchors.*.exact_text ON claim TYPE none | string COMMENT 'Exact words only for the pinned source span';
DEFINE FIELD OVERWRITE context_anchors.*.generation_key ON claim TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.context_record_id ON claim TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.ordinal ON claim TYPE none | int;
DEFINE FIELD OVERWRITE context_anchors.*.unit_id ON claim TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.occurrence_id ON claim TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.version_id ON claim TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.conversation_id ON claim TYPE none | string;
-- times
DEFINE FIELD OVERWRITE occurred_stated ON claim TYPE time_bound;          -- named type as field type [SEEN LIVE: geo2 place.source TYPE provenance]
DEFINE FIELD OVERWRITE occurred        ON claim TYPE time_bound;
DEFINE FIELD OVERWRITE occurred_start  ON claim TYPE none | datetime VALUE occurred.start;   -- A6/C5 fallback [SEEN LIVE: platform turn.container VALUE conversation.container]
DEFINE FIELD OVERWRITE occurred_end    ON claim TYPE none | datetime VALUE occurred.end;
DEFINE FIELD OVERWRITE said_at         ON claim TYPE none | datetime;
DEFINE FIELD OVERWRITE discovered_at   ON claim TYPE none | datetime;
DEFINE FIELD OVERWRITE recorded_at     ON claim TYPE datetime DEFAULT time::now();
DEFINE FIELD OVERWRITE rev             ON claim TYPE int;
-- states
DEFINE FIELD OVERWRITE review_state  ON claim TYPE 'candidate' | 'source_checked' | 'reviewed' | 'rejected' DEFAULT 'candidate';
DEFINE FIELD OVERWRITE relevance     ON claim TYPE 'relevant' | 'irrelevant' | 'unmarked' DEFAULT 'unmarked';
DEFINE FIELD OVERWRITE kept          ON claim TYPE none | record<review_decision>;
DEFINE FIELD OVERWRITE stage         ON claim TYPE 'context' | 'analysis';
DEFINE FIELD OVERWRITE sensitivity   ON claim TYPE 'case_sensitive' | 'restricted_analysis' DEFAULT 'case_sensitive';
DEFINE FIELD OVERWRITE uncertainties ON claim TYPE array<string> DEFAULT [];
DEFINE FIELD OVERWRITE provenance    ON claim TYPE item_provenance;
DEFINE FIELD OVERWRITE provenance_brain ON claim TYPE none | object FLEXIBLE;   -- C2 [SEEN LIVE: geo2 visited.derived none | object FLEXIBLE]
DEFINE FIELD OVERWRITE knowledge_as_of  ON claim TYPE none | datetime;
DEFINE FIELD OVERWRITE unresolved_time  ON claim TYPE array<string> DEFAULT [];
-- Proposed physical binding for handoff TemporalBindings and Provenance.
DEFINE FIELD OVERWRITE matter_ref ON claim TYPE string;
DEFINE FIELD OVERWRITE parent_revision_refs ON claim TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE occurrence_time_refs ON claim TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE statement_time_refs ON claim TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE applicability_time_refs ON claim TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE knowledge_snapshot_ref ON claim TYPE scoped_revision_ref;
DEFINE FIELD OVERWRITE author_ref ON claim TYPE scoped_revision_ref;
DEFINE FIELD OVERWRITE source_span_refs ON claim TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE input_revision_refs ON claim TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE run_ref ON claim TYPE none | scoped_revision_ref;
DEFINE INDEX OVERWRITE claim_occurred   ON claim FIELDS occurred_start;         -- A6/C5
DEFINE INDEX OVERWRITE claim_discovered ON claim FIELDS discovered_at;
DEFINE INDEX OVERWRITE claim_anchor_src ON claim FIELDS anchor_sources.*;       -- A5/C4 [DOCUMENTED: define/indexes "Indexing an array field"]
DEFINE INDEX OVERWRITE claim_context_conv ON claim FIELDS context_anchors.*.conversation;   -- same form as sms_backup_sms_kept_file (kept_in.*.file)
-- payload (assertion)
DEFINE FIELD OVERWRITE statement_kind   ON claim TYPE 'assertion' | 'observation' | 'allegation' | 'admission' | 'denial';
DEFINE FIELD OVERWRITE kind_label       ON claim TYPE 'claim' | 'ai_context' | 'needs_testimony';
DEFINE FIELD OVERWRITE quote            ON claim TYPE string;
DEFINE FIELD OVERWRITE proposition      ON claim TYPE string;
DEFINE FIELD OVERWRITE stance           ON claim TYPE 'affirmed' | 'denied' | 'qualified' | 'uncertain';
DEFINE FIELD OVERWRITE hedge            ON claim TYPE none | string;
DEFINE FIELD OVERWRITE knowledge_basis  ON claim TYPE 'firsthand' | 'reported' | 'inferred' | 'unknown';
DEFINE FIELD OVERWRITE factual_status   ON claim TYPE 'unassessed' | 'disputed' | 'supported_with_limits' | 'unresolved' DEFAULT 'unassessed';
DEFINE FIELD OVERWRITE attribution_note ON claim TYPE string;
DEFINE FIELD OVERWRITE place            ON claim TYPE none | place_ref;        -- C2 [DOCUMENTED: define/type]
DEFINE INDEX OVERWRITE claim_quote ON claim FIELDS quote FULLTEXT ANALYZER case_text BM25(1.2,0.75);   -- [SEEN LIVE: platform chunk_content]

-- identifiers
DEFINE FIELD OVERWRITE container_id ON event TYPE none | string;
DEFINE FIELD OVERWRITE package_id   ON event TYPE none | string;
-- anchors: records in this database (messages, calls, documents)
DEFINE FIELD OVERWRITE anchors ON event TYPE array<object> DEFAULT [];          -- nested house style instead of array<source_anchor> [SEEN LIVE: platform package.members.*]
DEFINE FIELD OVERWRITE anchors.*.source     ON event TYPE record;
DEFINE FIELD OVERWRITE anchors.*.generation ON event TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.cp_start   ON event TYPE none | int;
DEFINE FIELD OVERWRITE anchors.*.cp_end     ON event TYPE none | int;
DEFINE FIELD OVERWRITE anchors.*.exact_text ON event TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.locator    ON event TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.unit_id ON event TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.occurrence_id ON event TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.version_id ON event TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.ordinal ON event TYPE none | int;
DEFINE FIELD OVERWRITE anchors.*.conversation_id ON event TYPE none | string;
DEFINE FIELD OVERWRITE anchor_sources ON event TYPE array<record> VALUE anchors.*.source ?? [] REFERENCE ON DELETE REJECT;
   -- A4 [DOCUMENTED: define/field caption_objects pattern; record-references "array of records"]
-- context_anchors: pointers back into the context store for an item kept from an AI chat (Matt 2026-11-17 05:24); plain values,
--   because a link cannot cross databases [DOCUMENTED: record-links]. The chat itself is never copied here
DEFINE FIELD OVERWRITE context_anchors ON event TYPE array<object> DEFAULT [];   -- [SEEN LIVE: platform package.members.*]
DEFINE FIELD OVERWRITE context_anchors.*.platform     ON event TYPE string;
DEFINE FIELD OVERWRITE context_anchors.*.account      ON event TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.export       ON event TYPE string COMMENT 'The export file\'s catalog initial hash';
DEFINE FIELD OVERWRITE context_anchors.*.conversation ON event TYPE string;
DEFINE FIELD OVERWRITE context_anchors.*.turn         ON event TYPE string COMMENT 'Native node id';
DEFINE FIELD OVERWRITE context_anchors.*.generation   ON event TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.cp_start     ON event TYPE none | int;
DEFINE FIELD OVERWRITE context_anchors.*.cp_end       ON event TYPE none | int;
DEFINE FIELD OVERWRITE context_anchors.*.exact_text ON event TYPE none | string COMMENT 'Exact words only for the pinned source span';
DEFINE FIELD OVERWRITE context_anchors.*.generation_key ON event TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.context_record_id ON event TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.ordinal ON event TYPE none | int;
DEFINE FIELD OVERWRITE context_anchors.*.unit_id ON event TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.occurrence_id ON event TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.version_id ON event TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.conversation_id ON event TYPE none | string;
-- times
DEFINE FIELD OVERWRITE occurred_stated ON event TYPE time_bound;          -- named type as field type [SEEN LIVE: geo2 place.source TYPE provenance]
DEFINE FIELD OVERWRITE occurred        ON event TYPE time_bound;
DEFINE FIELD OVERWRITE occurred_start  ON event TYPE none | datetime VALUE occurred.start;   -- A6/C5 fallback [SEEN LIVE: platform turn.container VALUE conversation.container]
DEFINE FIELD OVERWRITE occurred_end    ON event TYPE none | datetime VALUE occurred.end;
DEFINE FIELD OVERWRITE said_at         ON event TYPE none | datetime;
DEFINE FIELD OVERWRITE discovered_at   ON event TYPE none | datetime;
DEFINE FIELD OVERWRITE recorded_at     ON event TYPE datetime DEFAULT time::now();
DEFINE FIELD OVERWRITE rev             ON event TYPE int;
-- states
DEFINE FIELD OVERWRITE review_state  ON event TYPE 'candidate' | 'source_checked' | 'reviewed' | 'rejected' DEFAULT 'candidate';
DEFINE FIELD OVERWRITE relevance     ON event TYPE 'relevant' | 'irrelevant' | 'unmarked' DEFAULT 'unmarked';
DEFINE FIELD OVERWRITE kept          ON event TYPE none | record<review_decision>;
DEFINE FIELD OVERWRITE stage         ON event TYPE 'context' | 'analysis';
DEFINE FIELD OVERWRITE sensitivity   ON event TYPE 'case_sensitive' | 'restricted_analysis' DEFAULT 'case_sensitive';
DEFINE FIELD OVERWRITE uncertainties ON event TYPE array<string> DEFAULT [];
DEFINE FIELD OVERWRITE provenance    ON event TYPE item_provenance;
DEFINE FIELD OVERWRITE provenance_brain ON event TYPE none | object FLEXIBLE;   -- C2 [SEEN LIVE: geo2 visited.derived none | object FLEXIBLE]
DEFINE FIELD OVERWRITE knowledge_as_of  ON event TYPE none | datetime;
DEFINE FIELD OVERWRITE unresolved_time  ON event TYPE array<string> DEFAULT [];
-- Proposed physical binding for handoff TemporalBindings and Provenance.
DEFINE FIELD OVERWRITE matter_ref ON event TYPE string;
DEFINE FIELD OVERWRITE parent_revision_refs ON event TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE occurrence_time_refs ON event TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE statement_time_refs ON event TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE applicability_time_refs ON event TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE knowledge_snapshot_ref ON event TYPE scoped_revision_ref;
DEFINE FIELD OVERWRITE author_ref ON event TYPE scoped_revision_ref;
DEFINE FIELD OVERWRITE source_span_refs ON event TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE input_revision_refs ON event TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE run_ref ON event TYPE none | scoped_revision_ref;
DEFINE INDEX OVERWRITE event_occurred   ON event FIELDS occurred_start;         -- A6/C5
DEFINE INDEX OVERWRITE event_discovered ON event FIELDS discovered_at;
DEFINE INDEX OVERWRITE event_anchor_src ON event FIELDS anchor_sources.*;       -- A5/C4 [DOCUMENTED: define/indexes "Indexing an array field"]
DEFINE INDEX OVERWRITE event_context_conv ON event FIELDS context_anchors.*.conversation;   -- same form as sms_backup_sms_kept_file (kept_in.*.file)
DEFINE FIELD OVERWRITE description ON event TYPE string;
DEFINE FIELD OVERWRITE disputed_attributes ON event TYPE array<string> DEFAULT [];
DEFINE FIELD OVERWRITE resolution_state ON event TYPE 'candidate' | 'reviewed_identity' | 'unresolved' DEFAULT 'candidate';
DEFINE FIELD OVERWRITE chronology ON event TYPE 'proposed' | 'committed' DEFAULT 'proposed';
DEFINE FIELD OVERWRITE participants ON event TYPE array<record<person | identifier>> DEFAULT [];
DEFINE FIELD OVERWRITE account_refs ON event TYPE array<record<item_revision>> DEFAULT [] REFERENCE ON DELETE REJECT;

-- identifiers
DEFINE FIELD OVERWRITE container_id ON event_reconciliation TYPE none | string;
DEFINE FIELD OVERWRITE package_id   ON event_reconciliation TYPE none | string;
-- anchors: records in this database (messages, calls, documents)
DEFINE FIELD OVERWRITE anchors ON event_reconciliation TYPE array<object> DEFAULT [];          -- nested house style instead of array<source_anchor> [SEEN LIVE: platform package.members.*]
DEFINE FIELD OVERWRITE anchors.*.source     ON event_reconciliation TYPE record;
DEFINE FIELD OVERWRITE anchors.*.generation ON event_reconciliation TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.cp_start   ON event_reconciliation TYPE none | int;
DEFINE FIELD OVERWRITE anchors.*.cp_end     ON event_reconciliation TYPE none | int;
DEFINE FIELD OVERWRITE anchors.*.exact_text ON event_reconciliation TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.locator    ON event_reconciliation TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.unit_id ON event_reconciliation TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.occurrence_id ON event_reconciliation TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.version_id ON event_reconciliation TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.ordinal ON event_reconciliation TYPE none | int;
DEFINE FIELD OVERWRITE anchors.*.conversation_id ON event_reconciliation TYPE none | string;
DEFINE FIELD OVERWRITE anchor_sources ON event_reconciliation TYPE array<record> VALUE anchors.*.source ?? [] REFERENCE ON DELETE REJECT;
   -- A4 [DOCUMENTED: define/field caption_objects pattern; record-references "array of records"]
-- context_anchors: pointers back into the context store for an item kept from an AI chat (Matt 2026-11-17 05:24); plain values,
--   because a link cannot cross databases [DOCUMENTED: record-links]. The chat itself is never copied here
DEFINE FIELD OVERWRITE context_anchors ON event_reconciliation TYPE array<object> DEFAULT [];   -- [SEEN LIVE: platform package.members.*]
DEFINE FIELD OVERWRITE context_anchors.*.platform     ON event_reconciliation TYPE string;
DEFINE FIELD OVERWRITE context_anchors.*.account      ON event_reconciliation TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.export       ON event_reconciliation TYPE string COMMENT 'The export file\'s catalog initial hash';
DEFINE FIELD OVERWRITE context_anchors.*.conversation ON event_reconciliation TYPE string;
DEFINE FIELD OVERWRITE context_anchors.*.turn         ON event_reconciliation TYPE string COMMENT 'Native node id';
DEFINE FIELD OVERWRITE context_anchors.*.generation   ON event_reconciliation TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.cp_start     ON event_reconciliation TYPE none | int;
DEFINE FIELD OVERWRITE context_anchors.*.cp_end       ON event_reconciliation TYPE none | int;
DEFINE FIELD OVERWRITE context_anchors.*.exact_text ON event_reconciliation TYPE none | string COMMENT 'Exact words only for the pinned source span';
DEFINE FIELD OVERWRITE context_anchors.*.generation_key ON event_reconciliation TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.context_record_id ON event_reconciliation TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.ordinal ON event_reconciliation TYPE none | int;
DEFINE FIELD OVERWRITE context_anchors.*.unit_id ON event_reconciliation TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.occurrence_id ON event_reconciliation TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.version_id ON event_reconciliation TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.conversation_id ON event_reconciliation TYPE none | string;
-- times
DEFINE FIELD OVERWRITE occurred_stated ON event_reconciliation TYPE time_bound;          -- named type as field type [SEEN LIVE: geo2 place.source TYPE provenance]
DEFINE FIELD OVERWRITE occurred        ON event_reconciliation TYPE time_bound;
DEFINE FIELD OVERWRITE occurred_start  ON event_reconciliation TYPE none | datetime VALUE occurred.start;   -- A6/C5 fallback [SEEN LIVE: platform turn.container VALUE conversation.container]
DEFINE FIELD OVERWRITE occurred_end    ON event_reconciliation TYPE none | datetime VALUE occurred.end;
DEFINE FIELD OVERWRITE said_at         ON event_reconciliation TYPE none | datetime;
DEFINE FIELD OVERWRITE discovered_at   ON event_reconciliation TYPE none | datetime;
DEFINE FIELD OVERWRITE recorded_at     ON event_reconciliation TYPE datetime DEFAULT time::now();
DEFINE FIELD OVERWRITE rev             ON event_reconciliation TYPE int;
-- states
DEFINE FIELD OVERWRITE review_state  ON event_reconciliation TYPE 'candidate' | 'source_checked' | 'reviewed' | 'rejected' DEFAULT 'candidate';
DEFINE FIELD OVERWRITE relevance     ON event_reconciliation TYPE 'relevant' | 'irrelevant' | 'unmarked' DEFAULT 'unmarked';
DEFINE FIELD OVERWRITE kept          ON event_reconciliation TYPE none | record<review_decision>;
DEFINE FIELD OVERWRITE stage         ON event_reconciliation TYPE 'context' | 'analysis';
DEFINE FIELD OVERWRITE sensitivity   ON event_reconciliation TYPE 'case_sensitive' | 'restricted_analysis' DEFAULT 'case_sensitive';
DEFINE FIELD OVERWRITE uncertainties ON event_reconciliation TYPE array<string> DEFAULT [];
DEFINE FIELD OVERWRITE provenance    ON event_reconciliation TYPE item_provenance;
DEFINE FIELD OVERWRITE provenance_brain ON event_reconciliation TYPE none | object FLEXIBLE;   -- C2 [SEEN LIVE: geo2 visited.derived none | object FLEXIBLE]
DEFINE FIELD OVERWRITE knowledge_as_of  ON event_reconciliation TYPE none | datetime;
DEFINE FIELD OVERWRITE unresolved_time  ON event_reconciliation TYPE array<string> DEFAULT [];
-- Proposed physical binding for handoff TemporalBindings and Provenance.
DEFINE FIELD OVERWRITE matter_ref ON event_reconciliation TYPE string;
DEFINE FIELD OVERWRITE parent_revision_refs ON event_reconciliation TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE occurrence_time_refs ON event_reconciliation TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE statement_time_refs ON event_reconciliation TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE applicability_time_refs ON event_reconciliation TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE knowledge_snapshot_ref ON event_reconciliation TYPE scoped_revision_ref;
DEFINE FIELD OVERWRITE author_ref ON event_reconciliation TYPE scoped_revision_ref;
DEFINE FIELD OVERWRITE source_span_refs ON event_reconciliation TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE input_revision_refs ON event_reconciliation TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE run_ref ON event_reconciliation TYPE none | scoped_revision_ref;
DEFINE INDEX OVERWRITE event_reconciliation_occurred   ON event_reconciliation FIELDS occurred_start;         -- A6/C5
DEFINE INDEX OVERWRITE event_reconciliation_discovered ON event_reconciliation FIELDS discovered_at;
DEFINE INDEX OVERWRITE event_reconciliation_anchor_src ON event_reconciliation FIELDS anchor_sources.*;       -- A5/C4 [DOCUMENTED: define/indexes "Indexing an array field"]
DEFINE INDEX OVERWRITE event_reconciliation_context_conv ON event_reconciliation FIELDS context_anchors.*.conversation;   -- same form as sms_backup_sms_kept_file (kept_in.*.file)
-- Stable record IDs support 05 query (a); corresponding revision links retain the exact inputs.
DEFINE FIELD OVERWRITE candidate ON event_reconciliation TYPE record<event>;
DEFINE FIELD OVERWRITE candidate_revision ON event_reconciliation TYPE record<item_revision> REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE compared_event_refs ON event_reconciliation TYPE array<record<event>> DEFAULT [];
DEFINE FIELD OVERWRITE compared_event_revisions ON event_reconciliation TYPE array<record<item_revision>> DEFAULT [] REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE match_evidence_refs ON event_reconciliation TYPE array<scoped_revision_ref> DEFAULT [] COMMENT 'Source or analytical revisions considered for matching';
DEFINE FIELD OVERWRITE conflict_evidence_refs ON event_reconciliation TYPE array<scoped_revision_ref> DEFAULT [] COMMENT 'Source or analytical revisions considered for conflicts';
DEFINE FIELD OVERWRITE proposed_resolution ON event_reconciliation TYPE 'new' | 'same_event' | 'related_distinct' | 'split' | 'defer';
DEFINE FIELD OVERWRITE selected_event_refs ON event_reconciliation TYPE array<record<event>> DEFAULT [];
DEFINE FIELD OVERWRITE selected_event_revisions ON event_reconciliation TYPE array<record<item_revision>> DEFAULT [] REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE rationale ON event_reconciliation TYPE string;
DEFINE FIELD OVERWRITE application_decision ON event_reconciliation TYPE none | record<review_decision> REFERENCE ON DELETE REJECT;
DEFINE INDEX OVERWRITE event_reconciliation_compared ON event_reconciliation FIELDS compared_event_refs.*;   -- C4
DEFINE INDEX OVERWRITE event_reconciliation_candidate ON event_reconciliation FIELDS candidate;

-- identifiers
DEFINE FIELD OVERWRITE container_id ON conversation_analysis_packet TYPE none | string;
DEFINE FIELD OVERWRITE package_id   ON conversation_analysis_packet TYPE none | string;
-- anchors: records in this database (messages, calls, documents)
DEFINE FIELD OVERWRITE anchors ON conversation_analysis_packet TYPE array<object> DEFAULT [];          -- nested house style instead of array<source_anchor> [SEEN LIVE: platform package.members.*]
DEFINE FIELD OVERWRITE anchors.*.source     ON conversation_analysis_packet TYPE record;
DEFINE FIELD OVERWRITE anchors.*.generation ON conversation_analysis_packet TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.cp_start   ON conversation_analysis_packet TYPE none | int;
DEFINE FIELD OVERWRITE anchors.*.cp_end     ON conversation_analysis_packet TYPE none | int;
DEFINE FIELD OVERWRITE anchors.*.exact_text ON conversation_analysis_packet TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.locator    ON conversation_analysis_packet TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.unit_id ON conversation_analysis_packet TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.occurrence_id ON conversation_analysis_packet TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.version_id ON conversation_analysis_packet TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.ordinal ON conversation_analysis_packet TYPE none | int;
DEFINE FIELD OVERWRITE anchors.*.conversation_id ON conversation_analysis_packet TYPE none | string;
DEFINE FIELD OVERWRITE anchor_sources ON conversation_analysis_packet TYPE array<record> VALUE anchors.*.source ?? [] REFERENCE ON DELETE REJECT;
   -- A4 [DOCUMENTED: define/field caption_objects pattern; record-references "array of records"]
-- context_anchors: pointers back into the context store for an item kept from an AI chat (Matt 2026-11-17 05:24); plain values,
--   because a link cannot cross databases [DOCUMENTED: record-links]. The chat itself is never copied here
DEFINE FIELD OVERWRITE context_anchors ON conversation_analysis_packet TYPE array<object> DEFAULT [];   -- [SEEN LIVE: platform package.members.*]
DEFINE FIELD OVERWRITE context_anchors.*.platform     ON conversation_analysis_packet TYPE string;
DEFINE FIELD OVERWRITE context_anchors.*.account      ON conversation_analysis_packet TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.export       ON conversation_analysis_packet TYPE string COMMENT 'The export file\'s catalog initial hash';
DEFINE FIELD OVERWRITE context_anchors.*.conversation ON conversation_analysis_packet TYPE string;
DEFINE FIELD OVERWRITE context_anchors.*.turn         ON conversation_analysis_packet TYPE string COMMENT 'Native node id';
DEFINE FIELD OVERWRITE context_anchors.*.generation   ON conversation_analysis_packet TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.cp_start     ON conversation_analysis_packet TYPE none | int;
DEFINE FIELD OVERWRITE context_anchors.*.cp_end       ON conversation_analysis_packet TYPE none | int;
DEFINE FIELD OVERWRITE context_anchors.*.exact_text ON conversation_analysis_packet TYPE none | string COMMENT 'Exact words only for the pinned source span';
DEFINE FIELD OVERWRITE context_anchors.*.generation_key ON conversation_analysis_packet TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.context_record_id ON conversation_analysis_packet TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.ordinal ON conversation_analysis_packet TYPE none | int;
DEFINE FIELD OVERWRITE context_anchors.*.unit_id ON conversation_analysis_packet TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.occurrence_id ON conversation_analysis_packet TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.version_id ON conversation_analysis_packet TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.conversation_id ON conversation_analysis_packet TYPE none | string;
-- times
DEFINE FIELD OVERWRITE occurred_stated ON conversation_analysis_packet TYPE time_bound;          -- named type as field type [SEEN LIVE: geo2 place.source TYPE provenance]
DEFINE FIELD OVERWRITE occurred        ON conversation_analysis_packet TYPE time_bound;
DEFINE FIELD OVERWRITE occurred_start  ON conversation_analysis_packet TYPE none | datetime VALUE occurred.start;   -- A6/C5 fallback [SEEN LIVE: platform turn.container VALUE conversation.container]
DEFINE FIELD OVERWRITE occurred_end    ON conversation_analysis_packet TYPE none | datetime VALUE occurred.end;
DEFINE FIELD OVERWRITE said_at         ON conversation_analysis_packet TYPE none | datetime;
DEFINE FIELD OVERWRITE discovered_at   ON conversation_analysis_packet TYPE none | datetime;
DEFINE FIELD OVERWRITE recorded_at     ON conversation_analysis_packet TYPE datetime DEFAULT time::now();
DEFINE FIELD OVERWRITE rev             ON conversation_analysis_packet TYPE int;
-- states
DEFINE FIELD OVERWRITE review_state  ON conversation_analysis_packet TYPE 'candidate' | 'source_checked' | 'reviewed' | 'rejected' DEFAULT 'candidate';
DEFINE FIELD OVERWRITE relevance     ON conversation_analysis_packet TYPE 'relevant' | 'irrelevant' | 'unmarked' DEFAULT 'unmarked';
DEFINE FIELD OVERWRITE kept          ON conversation_analysis_packet TYPE none | record<review_decision>;
DEFINE FIELD OVERWRITE stage         ON conversation_analysis_packet TYPE 'context' | 'analysis';
DEFINE FIELD OVERWRITE sensitivity   ON conversation_analysis_packet TYPE 'case_sensitive' | 'restricted_analysis' DEFAULT 'case_sensitive';
DEFINE FIELD OVERWRITE uncertainties ON conversation_analysis_packet TYPE array<string> DEFAULT [];
DEFINE FIELD OVERWRITE provenance    ON conversation_analysis_packet TYPE item_provenance;
DEFINE FIELD OVERWRITE provenance_brain ON conversation_analysis_packet TYPE none | object FLEXIBLE;   -- C2 [SEEN LIVE: geo2 visited.derived none | object FLEXIBLE]
DEFINE FIELD OVERWRITE knowledge_as_of  ON conversation_analysis_packet TYPE none | datetime;
DEFINE FIELD OVERWRITE unresolved_time  ON conversation_analysis_packet TYPE array<string> DEFAULT [];
-- Proposed physical binding for handoff TemporalBindings and Provenance.
DEFINE FIELD OVERWRITE matter_ref ON conversation_analysis_packet TYPE string;
DEFINE FIELD OVERWRITE parent_revision_refs ON conversation_analysis_packet TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE occurrence_time_refs ON conversation_analysis_packet TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE statement_time_refs ON conversation_analysis_packet TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE applicability_time_refs ON conversation_analysis_packet TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE knowledge_snapshot_ref ON conversation_analysis_packet TYPE scoped_revision_ref;
DEFINE FIELD OVERWRITE author_ref ON conversation_analysis_packet TYPE scoped_revision_ref;
DEFINE FIELD OVERWRITE source_span_refs ON conversation_analysis_packet TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE input_revision_refs ON conversation_analysis_packet TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE run_ref ON conversation_analysis_packet TYPE none | scoped_revision_ref;
DEFINE INDEX OVERWRITE conversation_analysis_packet_occurred   ON conversation_analysis_packet FIELDS occurred_start;         -- A6/C5
DEFINE INDEX OVERWRITE conversation_analysis_packet_discovered ON conversation_analysis_packet FIELDS discovered_at;
DEFINE INDEX OVERWRITE conversation_analysis_packet_anchor_src ON conversation_analysis_packet FIELDS anchor_sources.*;       -- A5/C4 [DOCUMENTED: define/indexes "Indexing an array field"]
DEFINE INDEX OVERWRITE conversation_analysis_packet_context_conv ON conversation_analysis_packet FIELDS context_anchors.*.conversation;   -- same form as sms_backup_sms_kept_file (kept_in.*.file)
DEFINE FIELD OVERWRITE processing ON conversation_analysis_packet TYPE processing_identity;
DEFINE FIELD OVERWRITE conversation ON conversation_analysis_packet TYPE scoped_revision_ref;
DEFINE FIELD OVERWRITE context_span_refs ON conversation_analysis_packet TYPE array<scoped_revision_ref> ASSERT array::len($value) > 0;
DEFINE FIELD OVERWRITE extracted_record_refs ON conversation_analysis_packet TYPE array<record<item_revision>> REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE proposed_link_refs ON conversation_analysis_packet TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE retained_prior_review_refs ON conversation_analysis_packet TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE coverage ON conversation_analysis_packet TYPE coverage_receipt;
DEFINE FIELD OVERWRITE errors ON conversation_analysis_packet TYPE array<string> DEFAULT [];
DEFINE FIELD OVERWRITE unresolved_questions ON conversation_analysis_packet TYPE array<string> DEFAULT [];
DEFINE FIELD OVERWRITE outcome ON conversation_analysis_packet TYPE 'candidate_output' | 'no_supported_extractions' | 'partial' | 'failed';

DEFINE TABLE OVERWRITE review TYPE NORMAL SCHEMAFULL COMMENT 'Revision-pinned check results from the original ReviewPayload' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE target ON review TYPE scoped_revision_ref;
DEFINE FIELD OVERWRITE review_kind ON review TYPE 'source_extraction' | 'factual_cite' | 'legal_cite' | 'schema' | 'artifact';
DEFINE FIELD OVERWRITE checks ON review TYPE array<object>;
DEFINE FIELD OVERWRITE checks.*.check ON review TYPE string;
DEFINE FIELD OVERWRITE checks.*.result ON review TYPE 'pass' | 'fail' | 'unresolved' | 'not_applicable';
DEFINE FIELD OVERWRITE checks.*.reason ON review TYPE string;
DEFINE FIELD OVERWRITE remaining_issues ON review TYPE array<string> DEFAULT [];
DEFINE EVENT OVERWRITE review_locked ON review WHEN $event = 'UPDATE' OR $event = 'DELETE'
  THEN { THROW 'Create a new review instead of changing a recorded review' };

DEFINE TABLE OVERWRITE said_by TYPE RELATION IN claim | recollection | interpretation | behavior_observation OUT person | identifier ENFORCED SCHEMAFULL PERMISSIONS NONE;
   -- IN union [SEEN LIVE: geo2 flagged IN visited|trip|track]; OUT union [DOCUMENTED: define/table OUT post|video]
DEFINE FIELD OVERWRITE speaker_role ON said_by TYPE string;
DEFINE FIELD OVERWRITE basis        ON said_by TYPE string;
DEFINE FIELD OVERWRITE status       ON said_by TYPE 'proposed' | 'reviewed' | 'rejected';
DEFINE FIELD OVERWRITE decision     ON said_by TYPE none | record<review_decision>;
DEFINE INDEX OVERWRITE said_by_pair ON said_by FIELDS in, out UNIQUE;

DEFINE TABLE OVERWRITE mentions TYPE RELATION IN claim | recollection | interpretation | behavior_observation OUT person | identifier ENFORCED SCHEMAFULL PERMISSIONS NONE;
DEFINE FIELD OVERWRITE basis        ON mentions TYPE string;
DEFINE FIELD OVERWRITE status       ON mentions TYPE 'proposed' | 'reviewed' | 'rejected';
DEFINE FIELD OVERWRITE decision     ON mentions TYPE none | record<review_decision>;
DEFINE INDEX OVERWRITE mentions_pair ON mentions FIELDS in, out UNIQUE;

DEFINE TABLE OVERWRITE describes TYPE RELATION IN claim | recollection OUT event ENFORCED SCHEMAFULL PERMISSIONS NONE;
DEFINE FIELD OVERWRITE basis        ON describes TYPE string;
DEFINE FIELD OVERWRITE status       ON describes TYPE 'proposed' | 'reviewed' | 'rejected';
DEFINE FIELD OVERWRITE decision     ON describes TYPE none | record<review_decision>;
DEFINE INDEX OVERWRITE describes_pair ON describes FIELDS in, out UNIQUE;

DEFINE TABLE OVERWRITE participated_in TYPE RELATION IN person | identifier OUT event ENFORCED SCHEMAFULL PERMISSIONS NONE;
DEFINE FIELD OVERWRITE basis        ON participated_in TYPE string;
DEFINE FIELD OVERWRITE status       ON participated_in TYPE 'proposed' | 'reviewed' | 'rejected';
DEFINE FIELD OVERWRITE decision     ON participated_in TYPE none | record<review_decision>;
DEFINE INDEX OVERWRITE participated_in_pair ON participated_in FIELDS in, out UNIQUE;
DEFINE FIELD OVERWRITE role ON participated_in TYPE string;

DEFINE TABLE OVERWRITE occurred_before TYPE RELATION IN event OUT event ENFORCED SCHEMAFULL PERMISSIONS NONE;
DEFINE FIELD OVERWRITE basis        ON occurred_before TYPE string;
DEFINE FIELD OVERWRITE status       ON occurred_before TYPE 'proposed' | 'reviewed' | 'rejected';
DEFINE FIELD OVERWRITE decision     ON occurred_before TYPE none | record<review_decision>;
DEFINE INDEX OVERWRITE occurred_before_pair ON occurred_before FIELDS in, out UNIQUE;

DEFINE TABLE OVERWRITE same_event_as TYPE RELATION IN event OUT event ENFORCED SCHEMAFULL COMMENT 'Projection of an applied event_reconciliation' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE reconciliation ON same_event_as TYPE record<event_reconciliation> REFERENCE ON DELETE REJECT;

DEFINE TABLE OVERWRITE contradicts_candidate TYPE RELATION IN claim | recollection | event | theory | interpretation OUT claim | recollection | event | theory | interpretation ENFORCED SCHEMAFULL PERMISSIONS NONE;
DEFINE FIELD OVERWRITE subject_rev ON contradicts_candidate TYPE int;
DEFINE FIELD OVERWRITE object_rev  ON contradicts_candidate TYPE int;
DEFINE FIELD OVERWRITE basis       ON contradicts_candidate TYPE array<record> DEFAULT [];
DEFINE FIELD OVERWRITE reason      ON contradicts_candidate TYPE string;
DEFINE FIELD OVERWRITE status      ON contradicts_candidate TYPE 'proposed' | 'reviewed' | 'rejected' DEFAULT 'proposed';
DEFINE FIELD OVERWRITE created_at  ON contradicts_candidate TYPE datetime DEFAULT time::now();
DEFINE FIELD OVERWRITE decision    ON contradicts_candidate TYPE none | record<review_decision>;
DEFINE INDEX OVERWRITE contradicts_candidate_pair ON contradicts_candidate FIELDS in, out UNIQUE;

DEFINE TABLE OVERWRITE timeline_entry TYPE NORMAL SCHEMAFULL COMMENT 'One believed or literal place entry for one person; GPS lane = visited/position, never copied; id = [subject, lane, basis]' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE subject       ON timeline_entry TYPE record<person>;
DEFINE FIELD OVERWRITE lane          ON timeline_entry TYPE 'believed' | 'literal';
DEFINE FIELD OVERWRITE basis         ON timeline_entry TYPE record<claim | message | call | behavior_observation | recollection | source_file>;   -- [SEEN LIVE: geo2 position.source record<a | b | c>]
DEFINE FIELD OVERWRITE start         ON timeline_entry TYPE none | datetime;    -- `start`, `end` seen unquoted live
DEFINE FIELD OVERWRITE end           ON timeline_entry TYPE none | datetime;
DEFINE FIELD OVERWRITE when_stated   ON timeline_entry TYPE time_bound;          -- renamed from `when` (C7)
DEFINE FIELD OVERWRITE discovered_at ON timeline_entry TYPE none | datetime;
DEFINE FIELD OVERWRITE place_name    ON timeline_entry TYPE none | string;
DEFINE FIELD OVERWRITE address       ON timeline_entry TYPE none | postal_address;   -- [SEEN LIVE: user type as field type, geo2 place.source]
DEFINE FIELD OVERWRITE point         ON timeline_entry TYPE none | geometry<point>;   -- kept for reading; not indexed (A24)
DEFINE FIELD OVERWRITE location      ON timeline_entry TYPE none | record;      -- narrow to record<location> after the geo move
DEFINE FIELD OVERWRITE place         ON timeline_entry TYPE none | record;      -- narrow to record<place>
DEFINE FIELD OVERWRITE review_state  ON timeline_entry TYPE 'candidate' | 'source_checked' | 'reviewed' | 'rejected' DEFAULT 'candidate';
DEFINE FIELD OVERWRITE chronology    ON timeline_entry TYPE 'proposed' | 'committed' DEFAULT 'proposed';
DEFINE INDEX OVERWRITE timeline_subject_start ON timeline_entry FIELDS subject, start;
DEFINE INDEX OVERWRITE timeline_basis         ON timeline_entry FIELDS basis;    -- C13

-- SPATIAL only on a required geometry (A24): side row that exists only when a point is known
DEFINE TABLE OVERWRITE timeline_entry_point TYPE NORMAL SCHEMAFULL COMMENT 'id = [timeline_entry]; exists only when the entry has a point' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE entry ON timeline_entry_point TYPE record<timeline_entry> REFERENCE ON DELETE CASCADE;   -- [SEEN LIVE: platform turn.conversation REFERENCE ON DELETE CASCADE]
DEFINE FIELD OVERWRITE point ON timeline_entry_point TYPE geometry<point>;        -- required [SEEN LIVE: geo2 track_point.point]
DEFINE INDEX OVERWRITE timeline_entry_point_spatial ON timeline_entry_point FIELDS point SPATIAL;   -- [SEEN LIVE: geo2 track_point_point SPATIAL]

-- lane_mismatch: OUT avoids relation tables (A9). Default form, no untested parts:
DEFINE TABLE OVERWRITE lane_mismatch TYPE RELATION IN timeline_entry OUT timeline_entry ENFORCED SCHEMAFULL PERMISSIONS NONE;
-- after the geo move: OUT timeline_entry | position   (position is a NORMAL table; each visit has 'arrived' and 'left' rows, and position.source names the visit)
-- optional widening to OUT … | visited: [UNTESTED: relation table as OUT; define, then INFO FOR TABLE lane_mismatch, then one fixture RELATE]
DEFINE FIELD OVERWRITE basis        ON lane_mismatch TYPE string;
DEFINE FIELD OVERWRITE review_state ON lane_mismatch TYPE 'candidate' | 'source_checked' | 'reviewed' | 'rejected' DEFAULT 'candidate';
DEFINE FIELD OVERWRITE decision     ON lane_mismatch TYPE none | record<review_decision>;
DEFINE INDEX OVERWRITE lane_mismatch_pair ON lane_mismatch FIELDS in, out UNIQUE;

COMMIT TRANSACTION;
