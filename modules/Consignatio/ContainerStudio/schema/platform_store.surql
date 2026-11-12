-- Platform store schema: propria.platform on surreal-case (SurrealDB 3.3.4)
-- _Byline: Claude Code · Opus 5.5 · 2026-11-11_
--
-- Source: docs/planning/unity-conversion-20261109/PLATFORM-STORE-SPEC.md section 2
-- (approved by Matt 22:55 / 23:07; proposal route 23:31). Probed on 3.3.4 in rolled-back
-- transactions first (M1); receipt docs/receipts/2026-11-11-platform-store-m1-m3.md.
--
-- Holds only containers and packages Matt approved. Candidates never live here.
-- Every writer is a system user, which PERMISSIONS do not bind, so integrity is ASSERT,
-- REFERENCE ON DELETE REJECT, the immutability EVENTs and ENFORCED relations.
--
-- Apply: the schema part (everything above the "@@ M3 logins" marker) runs in one transaction.
-- The login block (M3) is a template: see the note there. Passwords are never in this file.
-- The database login analysis_projection (Proffer) predates this file and is not managed here.

-- proposal: the agent route with Matt in the loop (owner 2026-11-11 23:31). An agent (or Matt)
-- proposes a create or an adopt; it takes effect only when Matt approves the exact snapshot he read.
-- Approving runs the create or adopt transaction; rejecting creates nothing.
-- The database can check only the strings: who may write decided_by = 'matt' is enforced by the
-- approval route (Matt's own session), because system users are not bound by PERMISSIONS.
DEFINE TABLE IF NOT EXISTS proposal SCHEMAFULL COMMENT 'A proposed container create or package adopt; nothing exists until Matt approves it';
DEFINE FIELD OVERWRITE kind ON proposal TYPE string READONLY ASSERT $value IN ['create','adopt'];
DEFINE FIELD OVERWRITE subject ON proposal TYPE string READONLY
    ASSERT ($this.kind = 'create' AND string::starts_with($value, 'container:'))
        OR ($this.kind = 'adopt' AND string::starts_with($value, 'candidate_package:'));
DEFINE FIELD OVERWRITE target_container ON proposal TYPE option<record<container>> READONLY
    ASSERT ($this.kind = 'create' AND $value = NONE) OR ($this.kind = 'adopt' AND $value != NONE);  -- may name a container still proposed
DEFINE FIELD OVERWRITE proposed_by ON proposal TYPE string READONLY ASSERT string::len($value) > 0;
DEFINE FIELD OVERWRITE proposed_at ON proposal TYPE datetime DEFAULT time::now() READONLY;
DEFINE FIELD OVERWRITE payload ON proposal TYPE object FLEXIBLE READONLY;   -- the snapshot Matt reads
DEFINE FIELD OVERWRITE payload_fingerprint ON proposal TYPE string VALUE crypto::sha256(<string>$this.payload);
DEFINE FIELD OVERWRITE state ON proposal TYPE string DEFAULT 'proposed' ASSERT $value IN ['proposed','approved','rejected'];
DEFINE FIELD OVERWRITE reviewed_fingerprint ON proposal TYPE option<string>
    ASSERT ($this.state = 'proposed' AND $value = NONE)
        OR ($this.state = 'rejected')
        OR ($this.state = 'approved' AND $value = $this.payload_fingerprint);
DEFINE FIELD OVERWRITE decided_by ON proposal TYPE option<string>
    ASSERT ($this.state = 'proposed' AND $value = NONE) OR ($this.state != 'proposed' AND $value = 'matt');
DEFINE FIELD OVERWRITE decided_at ON proposal TYPE option<datetime>
    ASSERT ($this.state = 'proposed' AND $value = NONE) OR ($this.state != 'proposed' AND $value != NONE);
DEFINE FIELD OVERWRITE note ON proposal TYPE option<string>;
DEFINE INDEX IF NOT EXISTS proposal_state ON proposal FIELDS state, kind;
DEFINE EVENT OVERWRITE proposal_decided_final ON proposal
    WHEN ($event = 'UPDATE' AND $before.state != 'proposed') OR ($event = 'DELETE' AND $before.state = 'approved')
    THEN { THROW 'a decided proposal is final'; };

-- container: exists only once Matt approved its create proposal; never written by a detector
DEFINE TABLE IF NOT EXISTS container SCHEMAFULL COMMENT 'A container Matt approved (owner 2026-11-11 22:52, 23:31)';
DEFINE FIELD OVERWRITE schema_version ON container TYPE int DEFAULT 1;
DEFINE FIELD OVERWRITE label       ON container TYPE string ASSERT string::len($value) > 0;
DEFINE FIELD OVERWRITE provider    ON container TYPE option<string>;
DEFINE FIELD OVERWRITE proposal    ON container TYPE record<proposal> READONLY REFERENCE ON DELETE REJECT
    ASSERT $value.kind = 'create' AND $value.state = 'approved' AND $value.subject = <string>$this.id;
DEFINE FIELD OVERWRITE proposed_by ON container TYPE string READONLY ASSERT $value = $this.proposal.proposed_by;
DEFINE FIELD OVERWRITE proposed_at ON container TYPE datetime READONLY ASSERT $value = $this.proposal.proposed_at;
DEFINE FIELD OVERWRITE approved_by ON container TYPE string READONLY ASSERT $value = 'matt' AND $value = $this.proposal.decided_by;
DEFINE FIELD OVERWRITE approved_at ON container TYPE datetime READONLY;
DEFINE FIELD OVERWRITE approved_fingerprint ON container TYPE string READONLY ASSERT $value = $this.proposal.reviewed_fingerprint;
DEFINE FIELD OVERWRITE created_at  ON container TYPE datetime DEFAULT time::now() READONLY;
DEFINE FIELD OVERWRITE updated_at  ON container TYPE datetime VALUE time::now();
DEFINE FIELD OVERWRITE from_candidate ON container TYPE option<string>
    ASSERT $value = NONE OR string::starts_with($value, 'candidate_container:');
DEFINE FIELD OVERWRITE where_it_is ON container TYPE object;
DEFINE FIELD OVERWRITE where_it_is.volume ON container TYPE string ASSERT $value = 'casevault.placement.vault';
DEFINE FIELD OVERWRITE where_it_is.bucket ON container TYPE string ASSERT $value = 'salem-data';
DEFINE FIELD OVERWRITE where_it_is.prefix ON container TYPE string
    ASSERT $value = 'vault/propria-containers/' + record::id($this.id) + '/';
DEFINE FIELD OVERWRITE membership_revision ON container TYPE option<record<membership_revision>>;
DEFINE FIELD OVERWRITE packages    ON container COMPUTED <~(package FIELD owner);

-- package: exists only once Matt approved its adopt proposal into an approved container
DEFINE TABLE IF NOT EXISTS package SCHEMAFULL COMMENT 'A package Matt approved for adoption; copied from a candidate_package';
DEFINE FIELD OVERWRITE schema_version ON package TYPE int DEFAULT 1;
DEFINE FIELD OVERWRITE owner ON package TYPE record<container> REFERENCE ON DELETE REJECT ASSERT $value.exists();
DEFINE FIELD OVERWRITE accepted_revision ON package TYPE record<membership_revision> REFERENCE ON DELETE REJECT
    ASSERT $value.exists() AND $value.state = 'committed' AND $value.container = $this.owner;
DEFINE FIELD OVERWRITE proposal     ON package TYPE record<proposal> REFERENCE ON DELETE REJECT
    ASSERT $value.kind = 'adopt' AND $value.state = 'approved' AND $value.target_container = $this.owner
       AND $value.subject = 'candidate_package:' + record::id($this.id);
DEFINE FIELD OVERWRITE proposed_by  ON package TYPE string ASSERT $value = $this.proposal.proposed_by;
DEFINE FIELD OVERWRITE proposed_at  ON package TYPE datetime ASSERT $value = $this.proposal.proposed_at;
DEFINE FIELD OVERWRITE approved_by  ON package TYPE string ASSERT $value = 'matt' AND $value = $this.proposal.decided_by;
DEFINE FIELD OVERWRITE approved_at  ON package TYPE datetime;
DEFINE FIELD OVERWRITE approved_fingerprint ON package TYPE string ASSERT $value = $this.proposal.reviewed_fingerprint;
DEFINE FIELD OVERWRITE adopted_from ON package TYPE string ASSERT string::starts_with($value, 'candidate_package:');
DEFINE FIELD OVERWRITE candidate_fingerprint ON package TYPE string;
DEFINE FIELD OVERWRITE package_revision ON package TYPE int DEFAULT 1;
DEFINE FIELD OVERWRITE kind ON package TYPE string ASSERT $value IN
    ['ai_conversation','human_conversation','call_log','service_collection','snap_activity','media_collection','unresolved'];
DEFINE FIELD OVERWRITE group_key ON package TYPE option<string>;
DEFINE FIELD OVERWRITE representation ON package TYPE option<string>;
DEFINE FIELD OVERWRITE identity ON package TYPE object FLEXIBLE DEFAULT {};
DEFINE FIELD OVERWRITE stats    ON package TYPE object FLEXIBLE DEFAULT {};
DEFINE FIELD OVERWRITE first_at ON package TYPE option<datetime>;
DEFINE FIELD OVERWRITE last_at  ON package TYPE option<datetime>;
DEFINE FIELD OVERWRITE member_count ON package TYPE int;
DEFINE FIELD OVERWRITE members_overflow ON package TYPE bool DEFAULT false;
DEFINE FIELD OVERWRITE members ON package TYPE array<object> DEFAULT [] ASSERT array::len($value) <= 1000;
DEFINE FIELD OVERWRITE members.*.ordinal ON package TYPE int;
DEFINE FIELD OVERWRITE members.*.role ON package TYPE string;
DEFINE FIELD OVERWRITE members.*.path ON package TYPE option<string>;
DEFINE FIELD OVERWRITE members.*.uri  ON package TYPE string;                 -- as observed, never rewritten
DEFINE FIELD OVERWRITE members.*.record_pointer ON package TYPE option<string>;
DEFINE FIELD OVERWRITE members.*.file ON package TYPE option<object>;
DEFINE FIELD OVERWRITE members.*.file.bucket ON package TYPE string;
DEFINE FIELD OVERWRITE members.*.file.key    ON package TYPE string;
DEFINE FIELD OVERWRITE members.*.file.version_id ON package TYPE option<string>;
DEFINE FIELD OVERWRITE members.*.file.size   ON package TYPE option<int>;
DEFINE FIELD OVERWRITE members.*.file.sha1   ON package TYPE option<string>;
DEFINE FIELD OVERWRITE members.*.file.unity_file ON package TYPE option<string>;   -- casevault.index.files row
DEFINE FIELD OVERWRITE members.*.metadata ON package TYPE object FLEXIBLE DEFAULT {};
DEFINE FIELD OVERWRITE detector ON package TYPE object FLEXIBLE DEFAULT {};
DEFINE FIELD OVERWRITE extract_scope ON package TYPE option<object> FLEXIBLE;
DEFINE FIELD OVERWRITE brain_processed_at ON package TYPE option<datetime>;
DEFINE FIELD OVERWRITE processing_generation ON package TYPE option<string>;
DEFINE INDEX IF NOT EXISTS package_owner       ON package FIELDS owner, brain_processed_at;
DEFINE INDEX IF NOT EXISTS package_kind        ON package FIELDS kind;
DEFINE INDEX IF NOT EXISTS package_member_uri  ON package FIELDS members.*.uri;
DEFINE INDEX IF NOT EXISTS package_member_sha1 ON package FIELDS members.*.file.sha1;
DEFINE INDEX IF NOT EXISTS package_unprocessed ON package COUNT WHERE brain_processed_at = NONE;

-- member overflow; id member:[package:pkg_x, ordinal]
DEFINE TABLE IF NOT EXISTS member SCHEMAFULL;
DEFINE FIELD OVERWRITE package ON member TYPE record<package> REFERENCE ON DELETE CASCADE ASSERT $value.exists();
DEFINE FIELD OVERWRITE ordinal ON member TYPE int;
DEFINE FIELD OVERWRITE role ON member TYPE string;
DEFINE FIELD OVERWRITE path ON member TYPE option<string>;
DEFINE FIELD OVERWRITE uri  ON member TYPE string;                            -- as observed, never rewritten
DEFINE FIELD OVERWRITE record_pointer ON member TYPE option<string>;
DEFINE FIELD OVERWRITE file ON member TYPE option<object>;
DEFINE FIELD OVERWRITE file.bucket ON member TYPE string;
DEFINE FIELD OVERWRITE file.key    ON member TYPE string;
DEFINE FIELD OVERWRITE file.version_id ON member TYPE option<string>;
DEFINE FIELD OVERWRITE file.size   ON member TYPE option<int>;
DEFINE FIELD OVERWRITE file.sha1   ON member TYPE option<string>;
DEFINE FIELD OVERWRITE file.unity_file ON member TYPE option<string>;
DEFINE FIELD OVERWRITE metadata ON member TYPE object FLEXIBLE DEFAULT {};
DEFINE INDEX IF NOT EXISTS member_uri ON member FIELDS uri;

-- tags: only on Matt's containers and packages
DEFINE TABLE IF NOT EXISTS tag SCHEMAFULL;
DEFINE FIELD OVERWRITE label ON tag TYPE string;
DEFINE FIELD OVERWRITE facet ON tag TYPE option<string> ASSERT $value = NONE OR $value IN ['provider','platform','kind','context','owner'];
DEFINE TABLE IF NOT EXISTS tagged SCHEMAFULL TYPE RELATION IN container | package OUT tag ENFORCED;
DEFINE FIELD OVERWRITE source ON tagged TYPE string ASSERT $value IN ['creation','adoption','owner'];
DEFINE FIELD OVERWRITE at     ON tagged TYPE datetime DEFAULT time::now();
DEFINE INDEX IF NOT EXISTS tagged_pair ON tagged FIELDS in, out UNIQUE;

-- membership: immutable history
DEFINE TABLE IF NOT EXISTS membership_revision SCHEMAFULL;
DEFINE FIELD OVERWRITE container ON membership_revision TYPE record<container> REFERENCE ON DELETE REJECT ASSERT $value.exists();
DEFINE FIELD OVERWRITE revision  ON membership_revision TYPE int;
DEFINE FIELD OVERWRITE state     ON membership_revision TYPE string ASSERT $value IN ['preparing','committed'];
DEFINE FIELD OVERWRITE parent    ON membership_revision TYPE option<record<membership_revision>>;
DEFINE FIELD OVERWRITE digest    ON membership_revision TYPE string;
DEFINE FIELD OVERWRITE packages_json ON membership_revision TYPE string;
DEFINE FIELD OVERWRITE package_refs  ON membership_revision TYPE array<record<package>> DEFAULT [] REFERENCE;
DEFINE FIELD OVERWRITE entry_count ON membership_revision TYPE int;
DEFINE FIELD OVERWRITE counts   ON membership_revision TYPE object FLEXIBLE;
DEFINE FIELD OVERWRITE findings ON membership_revision TYPE array<object> FLEXIBLE DEFAULT [];
DEFINE FIELD OVERWRITE actor    ON membership_revision TYPE string ASSERT $value = 'matt';
DEFINE FIELD OVERWRITE committed_at ON membership_revision TYPE option<datetime>;
DEFINE INDEX IF NOT EXISTS membership_revision_head ON membership_revision FIELDS container, revision UNIQUE;
DEFINE EVENT OVERWRITE membership_revision_immutable ON membership_revision
    WHEN $event IN ['UPDATE','DELETE'] AND $before.state = 'committed'
    THEN { THROW 'committed membership revisions are immutable'; };
DEFINE TABLE IF NOT EXISTS membership_entry SCHEMAFULL;        -- id [membership_revision:<rev>, '<association_id>']
DEFINE FIELD OVERWRITE revision ON membership_entry TYPE record<membership_revision> REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE association_id ON membership_entry TYPE string;
DEFINE FIELD OVERWRITE package  ON membership_entry TYPE option<record<package>>;
DEFINE FIELD OVERWRITE decision ON membership_entry TYPE string ASSERT $value IN ['include','exclude'];
DEFINE FIELD OVERWRITE role     ON membership_entry TYPE string;
DEFINE FIELD OVERWRITE required ON membership_entry TYPE bool;
DEFINE FIELD OVERWRITE decision_json ON membership_entry TYPE string;
DEFINE FIELD OVERWRITE source   ON membership_entry TYPE object FLEXIBLE;
DEFINE TABLE IF NOT EXISTS command_receipt SCHEMAFULL;         -- idempotent replay of create/adopt/release/reassign
DEFINE FIELD OVERWRITE kind ON command_receipt TYPE string ASSERT $value IN ['create','adopt','release','reassign'];
DEFINE FIELD OVERWRITE proposal ON command_receipt TYPE option<record<proposal>>;
DEFINE FIELD OVERWRITE fingerprint ON command_receipt TYPE string;
DEFINE FIELD OVERWRITE result ON command_receipt TYPE object FLEXIBLE;
DEFINE FIELD OVERWRITE at ON command_receipt TYPE datetime DEFAULT time::now() READONLY;

-- derived works: every row links to its package (REJECT); container is copied from package.owner
DEFINE ANALYZER IF NOT EXISTS platform_text TOKENIZERS blank,class,punct FILTERS lowercase,ascii,snowball(english);

DEFINE TABLE IF NOT EXISTS extraction SCHEMAFULL COMMENT 'id [package, member_ordinal, extractor, generation]';
DEFINE FIELD OVERWRITE package   ON extraction TYPE record<package> REFERENCE ON DELETE REJECT ASSERT $value.exists();
DEFINE FIELD OVERWRITE container ON extraction TYPE record<container> VALUE package.owner READONLY REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE member_ordinal ON extraction TYPE int;
DEFINE FIELD OVERWRITE extractor ON extraction TYPE string;
DEFINE FIELD OVERWRITE extractor_version ON extraction TYPE string;
DEFINE FIELD OVERWRITE generation ON extraction TYPE string;
DEFINE FIELD OVERWRITE source    ON extraction TYPE object FLEXIBLE;
DEFINE FIELD OVERWRITE text      ON extraction TYPE option<string>;
DEFINE FIELD OVERWRITE content_hash ON extraction TYPE string;
DEFINE FIELD OVERWRITE created_at ON extraction TYPE datetime DEFAULT time::now() READONLY;

DEFINE TABLE IF NOT EXISTS conversation SCHEMAFULL COMMENT 'id [package, conv_ordinal]';
DEFINE FIELD OVERWRITE package   ON conversation TYPE record<package> REFERENCE ON DELETE REJECT ASSERT $value.exists();
DEFINE FIELD OVERWRITE container ON conversation TYPE record<container> VALUE package.owner READONLY REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE source    ON conversation TYPE string;
DEFINE FIELD OVERWRITE conversation_id ON conversation TYPE string;
DEFINE FIELD OVERWRITE title     ON conversation TYPE option<string>;
DEFINE FIELD OVERWRITE started_at ON conversation TYPE option<datetime>;
DEFINE FIELD OVERWRITE turn_count ON conversation TYPE int;
DEFINE FIELD OVERWRITE native_pointer ON conversation TYPE string;
DEFINE FIELD OVERWRITE source_sha256 ON conversation TYPE string;
DEFINE FIELD OVERWRITE brain_processed_at ON conversation TYPE option<datetime>;
DEFINE FIELD OVERWRITE turns     ON conversation COMPUTED <~(turn FIELD conversation);
DEFINE INDEX IF NOT EXISTS conversation_unprocessed ON conversation FIELDS container, brain_processed_at;

DEFINE TABLE IF NOT EXISTS turn SCHEMAFULL COMMENT 'id [package, conv_ordinal, message_index]';
DEFINE FIELD OVERWRITE conversation ON turn TYPE record<conversation> REFERENCE ON DELETE CASCADE ASSERT $value.exists();
DEFINE FIELD OVERWRITE package   ON turn TYPE record<package>   VALUE conversation.package READONLY;
DEFINE FIELD OVERWRITE container ON turn TYPE record<container> VALUE conversation.container READONLY;
DEFINE FIELD OVERWRITE message_index ON turn TYPE int;
DEFINE FIELD OVERWRITE role      ON turn TYPE string ASSERT $value IN ['user','assistant','system','tool'];
DEFINE FIELD OVERWRITE content   ON turn TYPE string;
DEFINE FIELD OVERWRITE at        ON turn TYPE option<datetime>;
DEFINE FIELD OVERWRITE attachments ON turn TYPE array<string> DEFAULT [];
DEFINE FIELD OVERWRITE native_json_pointer ON turn TYPE string;
DEFINE INDEX IF NOT EXISTS turn_content ON turn FIELDS content FULLTEXT ANALYZER platform_text BM25;

DEFINE TABLE IF NOT EXISTS chunk SCHEMAFULL COMMENT 'id [package, chunker_id, chunk_index]';
DEFINE FIELD OVERWRITE package   ON chunk TYPE record<package> REFERENCE ON DELETE REJECT ASSERT $value.exists();
DEFINE FIELD OVERWRITE container ON chunk TYPE record<container> VALUE package.owner READONLY REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE conversation ON chunk TYPE option<record<conversation>> REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE extraction   ON chunk TYPE option<record<extraction>> REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE chunker_id ON chunk TYPE string;
DEFINE FIELD OVERWRITE chunk_index ON chunk TYPE int;
DEFINE FIELD OVERWRITE content    ON chunk TYPE string;
DEFINE FIELD OVERWRITE content_hash ON chunk TYPE string;
DEFINE FIELD OVERWRITE message_indexes ON chunk TYPE array<int> DEFAULT [];
DEFINE FIELD OVERWRITE token_count ON chunk TYPE option<int>;
DEFINE FIELD OVERWRITE char_start ON chunk TYPE option<int>;
DEFINE FIELD OVERWRITE char_end   ON chunk TYPE option<int>;
DEFINE INDEX IF NOT EXISTS chunk_hash    ON chunk FIELDS content_hash;
DEFINE INDEX IF NOT EXISTS chunk_content ON chunk FIELDS content FULLTEXT ANALYZER platform_text BM25;

DEFINE TABLE IF NOT EXISTS created_work SCHEMAFULL COMMENT 'id [package, conv_ordinal, ordinal]';
DEFINE FIELD OVERWRITE turn      ON created_work TYPE record<turn> REFERENCE ON DELETE REJECT ASSERT $value.exists();
DEFINE FIELD OVERWRITE package   ON created_work TYPE record<package>   VALUE turn.package READONLY;
DEFINE FIELD OVERWRITE container ON created_work TYPE record<container> VALUE turn.container READONLY;
DEFINE FIELD OVERWRITE kind      ON created_work TYPE string;
DEFINE FIELD OVERWRITE title     ON created_work TYPE option<string>;
DEFINE FIELD OVERWRITE content   ON created_work TYPE string;
DEFINE INDEX IF NOT EXISTS created_work_content ON created_work FIELDS content FULLTEXT ANALYZER platform_text BM25;

DEFINE TABLE IF NOT EXISTS brain_link SCHEMAFULL COMMENT 'id [package, conv_ordinal, pack_version]; Brain facts stay in ns brain (D7)';
DEFINE FIELD OVERWRITE package   ON brain_link TYPE record<package> REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE container ON brain_link TYPE record<container> VALUE package.owner READONLY REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE conversation ON brain_link TYPE option<record<conversation>> REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE chunks    ON brain_link TYPE array<record<chunk>> DEFAULT [] REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE brain_document_id ON brain_link TYPE string;
DEFINE FIELD OVERWRITE brain_fact_ids ON brain_link TYPE array<string> DEFAULT [];
DEFINE FIELD OVERWRITE pack_version ON brain_link TYPE string;
DEFINE FIELD OVERWRITE at ON brain_link TYPE datetime DEFAULT time::now() READONLY;

-- @@ M3 logins (system users; the ASSERT/REFERENCE/EVENT rules above are the enforcement)
-- 3.3.4 parses PASSWORD only as a string literal ("Unexpected token `a parameter`, expected a
-- strand"), so these lines are a template: the M3 runner reads each <login>.pass file, puts the
-- value in place of {password} in memory and runs the statement. No password is ever written here.
--@ DEFINE USER IF NOT EXISTS container_studio ON DATABASE PASSWORD '{password}' ROLES EDITOR;
--@ DEFINE USER IF NOT EXISTS processing       ON DATABASE PASSWORD '{password}' ROLES EDITOR;
--@ DEFINE USER IF NOT EXISTS platform_reader  ON DATABASE PASSWORD '{password}' ROLES VIEWER;
