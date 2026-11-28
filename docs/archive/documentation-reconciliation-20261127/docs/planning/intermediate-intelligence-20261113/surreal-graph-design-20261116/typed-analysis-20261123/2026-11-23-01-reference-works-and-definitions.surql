-- Reference is authoritative for complete works, their immutable revisions and citation text.
-- Review draft. No schema or data was applied by producing this file.
USE NS reference DB case;
BEGIN TRANSACTION;
DEFINE ANALYZER IF NOT EXISTS case_text TOKENIZERS BLANK,CLASS,PUNCT FILTERS LOWERCASE, ASCII, SNOWBALL(ENGLISH);
DEFINE TYPE IF NOT EXISTS scoped_revision_ref AS {
  namespace: string, database: string, item_id: string, revision_id: string
};
DEFINE TYPE IF NOT EXISTS source_chunk_provenance AS {
  chunk_id: string, domain: 'Personal history' | 'Legal' | 'Development', pack_id: string,
  pack_version: string, indexer_id: string, generation_key: string, taxonomy_version: string,
  segment_domain: 'development' | 'legal_strategy' | 'legal_research' | 'personal_history' | 'katrina_relationship' | 'psych_discussion' | 'unrelated' | 'other',
  secondary_segment_domain: none | 'development' | 'legal_strategy' | 'legal_research' | 'personal_history' | 'katrina_relationship' | 'psych_discussion' | 'unrelated' | 'other'
};

DEFINE TABLE IF NOT EXISTS behavior_definition TYPE NORMAL SCHEMAFULL COMMENT 'Versioned conduct definition' PERMISSIONS NONE;
DEFINE FIELD IF NOT EXISTS kind ON behavior_definition TYPE 'descriptive_category' | 'broader_hypothesis';
DEFINE FIELD IF NOT EXISTS name ON behavior_definition TYPE string;
DEFINE FIELD IF NOT EXISTS description ON behavior_definition TYPE string;
DEFINE FIELD IF NOT EXISTS inclusion_criteria ON behavior_definition TYPE array<string> DEFAULT [];
DEFINE FIELD IF NOT EXISTS exclusion_criteria ON behavior_definition TYPE array<string> DEFAULT [];
DEFINE FIELD IF NOT EXISTS examples ON behavior_definition TYPE array<string> DEFAULT [];
DEFINE FIELD IF NOT EXISTS scope ON behavior_definition TYPE string;
DEFINE FIELD IF NOT EXISTS evaluation_notes ON behavior_definition TYPE array<string> DEFAULT [];
DEFINE FIELD IF NOT EXISTS status ON behavior_definition TYPE 'draft' | 'approved' | 'retired';
DEFINE FIELD IF NOT EXISTS approved_at ON behavior_definition TYPE none | datetime;
DEFINE FIELD IF NOT EXISTS ref_rev ON behavior_definition TYPE int DEFAULT 1;
DEFINE FIELD IF NOT EXISTS source_pack_id ON behavior_definition TYPE none | string;
DEFINE FIELD IF NOT EXISTS source_pack_version ON behavior_definition TYPE none | string;
DEFINE FIELD IF NOT EXISTS source_definition_ref ON behavior_definition TYPE none | scoped_revision_ref;

DEFINE TABLE IF NOT EXISTS issue_definition TYPE NORMAL SCHEMAFULL COMMENT 'Versioned issue catalogue entry' PERMISSIONS NONE;
DEFINE FIELD IF NOT EXISTS question ON issue_definition TYPE string;
DEFINE FIELD IF NOT EXISTS scope ON issue_definition TYPE string;
DEFINE FIELD IF NOT EXISTS relevance_basis ON issue_definition TYPE string;
DEFINE FIELD IF NOT EXISTS ref_rev ON issue_definition TYPE int DEFAULT 1;

DEFINE TABLE IF NOT EXISTS draft_work TYPE NORMAL SCHEMAFULL COMMENT 'Created work identity and retained source pins' PERMISSIONS NONE;
DEFINE FIELD IF NOT EXISTS title ON draft_work TYPE string;
DEFINE FIELD IF NOT EXISTS purpose ON draft_work TYPE string;
DEFINE FIELD IF NOT EXISTS audience ON draft_work TYPE string;
DEFINE FIELD IF NOT EXISTS work_kind ON draft_work TYPE string;
DEFINE FIELD IF NOT EXISTS branch_names ON draft_work TYPE array<string> DEFAULT [];
DEFINE FIELD IF NOT EXISTS ref_rev ON draft_work TYPE int DEFAULT 1;
DEFINE FIELD IF NOT EXISTS recovered_from ON draft_work TYPE array<object> DEFAULT [];
DEFINE FIELD IF NOT EXISTS recovered_from.*.platform ON draft_work TYPE string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.account ON draft_work TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.export ON draft_work TYPE string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.conversation ON draft_work TYPE string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.turn ON draft_work TYPE string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.generation ON draft_work TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.cp_start ON draft_work TYPE none | int;
DEFINE FIELD IF NOT EXISTS recovered_from.*.cp_end ON draft_work TYPE none | int;
DEFINE FIELD IF NOT EXISTS recovered_from.*.unit_id ON draft_work TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.occurrence_id ON draft_work TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.version_id ON draft_work TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.ordinal ON draft_work TYPE none | int;
DEFINE FIELD IF NOT EXISTS recovered_from.*.generation_key ON draft_work TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.context_record_id ON draft_work TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.source_role ON draft_work TYPE none | 'user' | 'assistant' | 'system' | 'tool' | 'human' | 'unknown';

DEFINE TABLE IF NOT EXISTS draft_revision TYPE NORMAL SCHEMAFULL COMMENT 'Exact immutable work revision and parent branches' PERMISSIONS NONE;
DEFINE FIELD IF NOT EXISTS work ON draft_revision TYPE record<draft_work> REFERENCE ON DELETE REJECT;
DEFINE FIELD IF NOT EXISTS branch ON draft_revision TYPE string;
DEFINE FIELD IF NOT EXISTS parent_draft_revisions ON draft_revision TYPE array<record<draft_revision>> DEFAULT [] REFERENCE ON DELETE REJECT;
DEFINE FIELD IF NOT EXISTS status ON draft_revision TYPE 'rough' | 'working' | 'reviewed' | 'approved_for_scope' | 'abandoned' | 'issued';
DEFINE FIELD IF NOT EXISTS strategy_basis ON draft_revision TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD IF NOT EXISTS approval_refs ON draft_revision TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD IF NOT EXISTS recorded_at ON draft_revision TYPE datetime DEFAULT time::now();
DEFINE FIELD IF NOT EXISTS ref_rev ON draft_revision TYPE int DEFAULT 1;
DEFINE FIELD IF NOT EXISTS recovered_from ON draft_revision TYPE array<object> DEFAULT [];
DEFINE FIELD IF NOT EXISTS recovered_from.*.platform ON draft_revision TYPE string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.account ON draft_revision TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.export ON draft_revision TYPE string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.conversation ON draft_revision TYPE string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.turn ON draft_revision TYPE string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.generation ON draft_revision TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.cp_start ON draft_revision TYPE none | int;
DEFINE FIELD IF NOT EXISTS recovered_from.*.cp_end ON draft_revision TYPE none | int;
DEFINE FIELD IF NOT EXISTS recovered_from.*.unit_id ON draft_revision TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.occurrence_id ON draft_revision TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.version_id ON draft_revision TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.ordinal ON draft_revision TYPE none | int;
DEFINE FIELD IF NOT EXISTS recovered_from.*.generation_key ON draft_revision TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.context_record_id ON draft_revision TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.source_role ON draft_revision TYPE none | 'user' | 'assistant' | 'system' | 'tool' | 'human' | 'unknown';
DEFINE FIELD IF NOT EXISTS content ON draft_revision TYPE string;
DEFINE FIELD IF NOT EXISTS content_ref ON draft_revision TYPE none | scoped_revision_ref;
DEFINE FIELD IF NOT EXISTS source_chunk_refs ON draft_revision TYPE array<source_chunk_provenance> DEFAULT [];

DEFINE EVENT IF NOT EXISTS draft_revision_immutable ON TABLE draft_revision WHEN $event IN ['UPDATE','DELETE'] THEN { THROW 'This retained revision is immutable'; };
DEFINE INDEX IF NOT EXISTS draft_revision_work_branch ON draft_revision FIELDS work, branch;
DEFINE INDEX IF NOT EXISTS draft_revision_content ON draft_revision FIELDS content FULLTEXT ANALYZER case_text BM25(1.2,0.75);

DEFINE TABLE IF NOT EXISTS draft_revision_disposition TYPE NORMAL SCHEMAFULL COMMENT 'Independent work status actions on an immutable revision' PERMISSIONS NONE;
DEFINE FIELD IF NOT EXISTS target ON draft_revision_disposition TYPE record<draft_revision> REFERENCE ON DELETE REJECT;
DEFINE FIELD IF NOT EXISTS kind ON draft_revision_disposition TYPE 'latest' | 'reviewed' | 'approved_for_scope' | 'sent' | 'filed';
DEFINE FIELD IF NOT EXISTS scope ON draft_revision_disposition TYPE none | string ASSERT kind != 'approved_for_scope' OR $value != NONE;
DEFINE FIELD IF NOT EXISTS state ON draft_revision_disposition TYPE 'recorded' | 'revoked';
DEFINE FIELD IF NOT EXISTS basis ON draft_revision_disposition TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD IF NOT EXISTS actor ON draft_revision_disposition TYPE string;
DEFINE FIELD IF NOT EXISTS acted_at ON draft_revision_disposition TYPE datetime;
DEFINE FIELD IF NOT EXISTS recorded_at ON draft_revision_disposition TYPE datetime DEFAULT time::now();

DEFINE EVENT IF NOT EXISTS draft_revision_disposition_immutable ON TABLE draft_revision_disposition WHEN $event IN ['UPDATE','DELETE'] THEN { THROW 'This retained revision is immutable'; };
DEFINE INDEX IF NOT EXISTS draft_revision_disposition_target ON draft_revision_disposition FIELDS target,kind,acted_at;

DEFINE TABLE IF NOT EXISTS case_law_reference TYPE NORMAL SCHEMAFULL COMMENT 'Exact citation as written in the source with no authority determination' PERMISSIONS NONE;
DEFINE FIELD IF NOT EXISTS citation_as_written ON case_law_reference TYPE string;
DEFINE FIELD IF NOT EXISTS verification_status ON case_law_reference TYPE 'unverified' DEFAULT 'unverified';
DEFINE FIELD IF NOT EXISTS source_span_refs ON case_law_reference TYPE array<scoped_revision_ref> ASSERT array::len($value) > 0;
DEFINE FIELD IF NOT EXISTS source_chunk_refs ON case_law_reference TYPE array<source_chunk_provenance> DEFAULT [];
DEFINE FIELD IF NOT EXISTS recorded_at ON case_law_reference TYPE datetime DEFAULT time::now();
DEFINE FIELD IF NOT EXISTS ref_rev ON case_law_reference TYPE int DEFAULT 1;
DEFINE FIELD IF NOT EXISTS recovered_from ON case_law_reference TYPE array<object> DEFAULT [];
DEFINE FIELD IF NOT EXISTS recovered_from.*.platform ON case_law_reference TYPE string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.account ON case_law_reference TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.export ON case_law_reference TYPE string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.conversation ON case_law_reference TYPE string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.turn ON case_law_reference TYPE string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.generation ON case_law_reference TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.cp_start ON case_law_reference TYPE none | int;
DEFINE FIELD IF NOT EXISTS recovered_from.*.cp_end ON case_law_reference TYPE none | int;
DEFINE FIELD IF NOT EXISTS recovered_from.*.unit_id ON case_law_reference TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.occurrence_id ON case_law_reference TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.version_id ON case_law_reference TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.ordinal ON case_law_reference TYPE none | int;
DEFINE FIELD IF NOT EXISTS recovered_from.*.generation_key ON case_law_reference TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.context_record_id ON case_law_reference TYPE none | string;
DEFINE FIELD IF NOT EXISTS recovered_from.*.source_role ON case_law_reference TYPE none | 'user' | 'assistant' | 'system' | 'tool' | 'human' | 'unknown';

COMMIT TRANSACTION;
