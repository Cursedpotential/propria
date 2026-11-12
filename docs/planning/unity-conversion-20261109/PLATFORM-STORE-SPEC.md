# Platform store spec: containers in `propria.platform`, candidates in Container Studio

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 23:10 EST; proposal route (Matt 23:31) and the 3.3.4 changes from M1 added the same night._
>
> - **Source:** the `docstore-review` (surreal-orchestrator) read-only review, revised to Matt's ruling "The detectors suggest. THEM I select them." (22:52–22:55).
> - **Approved by Matt at 22:55 and 23:07:** "The rest of the suggestions are good. GO"; "YES". Approved: the move to `propria.platform`, Brain facts staying in `brain` with link rows, retiring legacy Accept and the duplicate flows, and the defaults below. Agent access to Studio writes: a Keycloak service-account token (option A, Matt 23:08 "IDC"; Keycloak, not Authentik, 23:17).
> - **Rulings it rests on:** `CHAT-CONTEXT.md` in this folder.
> - **Labels:** **[DOC]** = SurrealDB docs syntax, not yet run on 3.3.4; **[LIVE]** = observed 2026-11-11; **[UNVERIFIED]**.

## 0. Decisions (approved defaults)

| # | Decision |
|---|---|
| D1 | The store moves to `propria.platform` before the first real container (0 exist today [LIVE]). |
| D2 | Candidates live in Container Studio's own database (`container_studio.workspace`), renamed `candidate_container` / `candidate_package`. They are never in `propria.platform`. |
| D3 | Only Matt's approval creates and adopts. An agent may propose a create or an adopt (Matt 23:31). It takes effect only when Matt approves the snapshot he read. The database requires an approved `proposal`, `approved_by = 'matt'`, the reviewed fingerprint and `actor = 'matt'`. No agent can approve. |
| D4 | An adopted package keeps its candidate's key (`candidate_package:pkg_x` → `package:pkg_x`). |
| D5 | Release deletes the `package` row. History stays in the immutable membership revisions. |
| D6 | Candidate tags are text (`suggested_tags`). Real `tag`/`tagged` edges exist only on adoption. |
| D7 | Brain facts stay in the `brain` namespace. Platform `brain_link` rows link them. |
| D8 | Embedded members are capped at 1,000 per package; the rest go in `member` rows `[package, ordinal]` (outlier `pkg_a9ae9f59cb35225c3e2b8eee` holds 53,547 [LIVE]). |
| D9 | The batch stamp goes on the conversation row, with a package roll-up. |
| D10 | Chunk vectors stay in `propria.index`, joined by `content_hash`. |
| D11 | The engine sink tables (`conv_*`, `ctx_approved_*`) are reworked onto the derived-work tables. |
| D12 | B2 bytes become browsable through SurrealFS after the v4 upgrade, not now. |
| Open | Turn `thinking` text: store it (never extracted) or not? No default. |

## 1. Why, in short (gaps found live)

- **No working backup.** The daily backup failed on 11-11 and its retention deletes the previous run. A fix is in progress.
- **Wrong place.** The store is in `container_studio.workspace`, but the layout ruling says `propria.platform`, which is empty [LIVE].
- **Candidates in the container tables.** Detector output was copied into `container`/`package`: 58 and 1,312 rows, all candidates [LIVE]. That contradicts the 22:52 ruling.
- **An outlier package:** 53,547 members embedded in a 15.7 MB array.
- **Members held three times,** in `package.members`, `container.payload.members` and `cs_edge`, and the counts disagree by 480.
- **No derived-work tables.** Nothing extracted can be linked to its package or container.
- **Integrity can't rest on permissions.** Every writer is a system user, which PERMISSIONS don't bind [DOC permissions page]. Enforcement has to be ASSERT, REFERENCE ON DELETE REJECT, an immutability EVENT and ENFORCED relations.
- **Stale locations.** Member locators are a FUSE path or a pre-move B2 key, with no hash or version [LIVE]. File identity moves to Unity `casevault.index.files` (the Superindex is retired, Matt 22:11).

## 2. DDL: `propria.platform`

The tracked file `modules/Consignatio/ContainerStudio/schema/platform_store.surql` holds this DDL and is what M2 applied; the block below is a copy of it. M1 probed it on 3.3.4 in rolled-back transactions (receipt `docs/receipts/2026-11-11-platform-store-m1-m3.md`).

**Changes from the 22:55 draft:**

- **Proposal route (Matt 23:31):** an agent may propose a create or an adopt. A `proposal` row holds the snapshot, `proposed_by`, `proposed_at`, `state` (`proposed` / `approved` / `rejected`) and the fingerprint Matt reviewed. A `container` or `package` row needs an approved proposal of the right kind for that exact record, `approved_by = 'matt'` and the reviewed fingerprint. `created_by` (container) and `adopted_by` / `adopted_at` (package) are replaced by `proposal`, `proposed_by`, `proposed_at`, `approved_by`, `approved_at` and `approved_fingerprint`. A decided proposal is final, and an approved one can't be deleted.
- **Logins:** 3.3.4 parses `PASSWORD` only as a string literal (`Unexpected token `a parameter`, expected a strand`), so the three `DEFINE USER` lines are a template. The M3 runner fills in each password from its 0600 file, in memory.
- **`member`:** the fields that the draft listed as "the same as `members.*`" are written out.

```surql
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
```

**What the database can't check:** it sees only the string `'matt'`. Any EDITOR login can write `decided_by = 'matt'`, so the approval route has to make sure the approval really came from Matt's own session, through the Authentik service token split (agents propose; only Matt's session approves).

## 3. DDL: candidates (`container_studio.workspace`)

```surql
DEFINE TABLE IF NOT EXISTS candidate_container SCHEMAFULL
    COMMENT 'A detector suggestion. Not a container until Matt creates one.';
DEFINE FIELD OVERWRITE label ON candidate_container TYPE string;
DEFINE FIELD OVERWRITE provider ON candidate_container TYPE option<string>;
DEFINE FIELD OVERWRITE confidence ON candidate_container TYPE option<string>;
DEFINE FIELD OVERWRITE export_key ON candidate_container TYPE option<string>;
DEFINE FIELD OVERWRITE found_at ON candidate_container TYPE option<string>;
DEFINE FIELD OVERWRITE indexed_at ON candidate_container TYPE option<datetime>;
DEFINE FIELD OVERWRITE suggested_tags ON candidate_container TYPE array<string> DEFAULT [];
DEFINE FIELD OVERWRITE payload ON candidate_container TYPE object FLEXIBLE DEFAULT {};
DEFINE FIELD OVERWRITE started_container ON candidate_container TYPE option<string>;
DEFINE FIELD OVERWRITE suggestions ON candidate_container COMPUTED <~(candidate_package FIELD found_in);

DEFINE TABLE IF NOT EXISTS candidate_package SCHEMAFULL COMMENT 'A detector suggestion. Matt adopts it, which copies it into propria.platform package.';
DEFINE FIELD OVERWRITE found_in ON candidate_package TYPE record<candidate_container> REFERENCE ON DELETE CASCADE ASSERT $value.exists();
DEFINE FIELD OVERWRITE kind ON candidate_package TYPE string;
DEFINE FIELD OVERWRITE group_key ON candidate_package TYPE option<string>;
DEFINE FIELD OVERWRITE representation ON candidate_package TYPE option<string>;
DEFINE FIELD OVERWRITE confidence ON candidate_package TYPE option<string>;
DEFINE FIELD OVERWRITE selection ON candidate_package TYPE option<string>;
DEFINE FIELD OVERWRITE member_count ON candidate_package TYPE int;
DEFINE FIELD OVERWRITE members_overflow ON candidate_package TYPE bool DEFAULT false;
DEFINE FIELD OVERWRITE members ON candidate_package TYPE array<object> FLEXIBLE DEFAULT [] ASSERT array::len($value) <= 1000;
DEFINE FIELD OVERWRITE payload ON candidate_package TYPE object FLEXIBLE DEFAULT {};
DEFINE FIELD OVERWRITE fingerprint ON candidate_package TYPE string;
DEFINE FIELD OVERWRITE suggested_tags ON candidate_package TYPE array<string> DEFAULT [];
DEFINE FIELD OVERWRITE adopted_into ON candidate_package TYPE option<string>;
DEFINE FIELD OVERWRITE adopted_at ON candidate_package TYPE option<datetime>;
DEFINE INDEX IF NOT EXISTS candidate_package_found_in ON candidate_package FIELDS found_in;
DEFINE INDEX IF NOT EXISTS candidate_package_adopted  ON candidate_package FIELDS adopted_into;
```

The detector machinery stays in Studio's database: `cs_occurrence`, `cs_edge`, `cs_finding`, `cs_alias`, `cs_audit`, `cs_outbox`, `cs_meta`. Detection runs only when Matt points Studio at a root or gives it a pattern to search for (Matt 22:59).

## 4. Proposals and the adopt transaction

**0. Propose** (an agent, or Matt saying "do it"). Write `proposal` with `kind` (`create` / `adopt`), `subject` (`container:<ctr>` or `candidate_package:<pkg>`), `target_container` for an adopt, `proposed_by` (the agent subject) and `payload`: the snapshot Matt will read (label and placement for a create; for an adopt, the candidate's fingerprint, kind, member count, embedded members, overflow members and suggested tags). `payload` is read-only and `payload_fingerprint` is computed from it. Nothing else is written.

**Review.** Matt reads the proposal: the container, the packages and their contents. He approves it with the `payload_fingerprint` he saw, or rejects it.

- **Reject:** set `state='rejected'`, `decided_by='matt'` and `decided_at`. No container, package, revision, member, tag or receipt row is written. The rejected proposal stays as a record. It can be deleted, and it can never be approved.
- **Approve create:** one transaction sets the proposal to `approved` (with `reviewed_fingerprint` equal to `payload_fingerprint`), then creates `container:<ctr>` with `proposal` and the copied `proposed_*` / `approved_*` fields.
- **Approve adopt:** runs steps 1 to 5.

**1. Read the candidate** (Studio database). Load `candidate_package:<pkg>`.
- Refuse `stale_proposal` if its fingerprint is not the one in the proposal snapshot.
- Refuse `package_adopted_elsewhere` if `adopted_into` names another container.
- Resolve the members by exact URI, as `membership.edit` does today.

**2. Stage the revision** (platform). Write `membership_revision` with `state='preparing'` and its entry pages in batches of 500. Skip this if the revision is already staged. Read the entries back and re-check the digest.

**3. Approve and commit** (platform, one transaction, keyed by the request key `adopt|<proposal>|<reviewed fingerprint>`):
- if a `command_receipt` for that key exists, compare fingerprints and return the receipt, writing nothing;
- otherwise check the container's head revision;
- set the proposal to `approved` (`decided_by='matt'` and the reviewed fingerprint);
- commit the revision;
- `CREATE package:<pkg>` with `owner`, `accepted_revision`, `proposal`, `proposed_*`, `approved_by:'matt'`, `approved_at`, `approved_fingerprint`, `adopted_from` and `candidate_fingerprint`;
- write the overflow `member` rows and the `tagged` edges (`source:'adoption'`);
- set the container head;
- write the `command_receipt` (with `proposal`).

If any ASSERT fails, nothing commits.

**4. Mark the candidate** (Studio database). Set `adopted_into` and `adopted_at`. If this step fails, retrying the same request key replays steps 1 to 3 from the receipt, writing nothing.

**5. Rebuild the copies** (outside the transaction): `.propria/` in B2 and the SurrealFS projection.

**3.3.4 notes from M1:**
- Write step 3 as an `IF … ELSE` block that ends in a value. A `RETURN` inside a nested block stopped the whole surrounding transaction.
- Parameterised ID ranges work as `member:[$pkg, 0]..=[$pkg, 9223372036854775807]` and `membership_entry:[$rev, '']..[$rev, {}]`.

**Release** is a new revision followed by deleting `package:<pkg>`. The delete is refused while derived works point at the package.

**Reassign** is one transaction that commits both containers' revisions and changes `owner`, `accepted_revision` and `proposal` (a new approved adopt proposal into the new container) together.

**A container can't be deleted once it has a revision.** `membership_revision.container` is `REFERENCE ON DELETE REJECT` and committed revisions are immutable (M1, refusal r05b).

## 5. SurrealFS

- **What's projected:** every platform container and its adopted packages. Candidates are never projected. Today `/containers/` has 0 entries.
- **Layout:** `/containers/<ctr_id>/container.json`, `/<pkg_id>/package.json`, `members.jsonl` (outlier packages, written as bytes, not full-text indexed), `conversations/<n>/turns.md`, `chunks/<chunker>/<i>.md`, `extracted/…`, `created-works/<n>-<slug>.md`.
- **The tree is a rebuildable copy.** It's rewritten on create, adopt, release and reassign, and after every derived-work write.
- **Unchanged:** SurrealFS's schema is untouched and `file.embedding` stays empty.

## 6. Backup

- **Daily logical export, streamed:** `surreal export … | rclone rcat`, with sha256 and byte counts taken in flight.
- **Credentials** come from the secret file.
- **Retention** works from the run folder's name, never the file modification time.
- **Hourly export of the doc-store tables** (`surreal export --only --tables … --records`).
- **Restore drill:** import into `restore_drill_<date>`, compare counts and revision digests, then remove it (Matt approves each drill).

## 7. Migration (non-destructive, in order)

| Step | Action | Verify |
|---|---|---|
| M0 | Fix the backup and take a fresh streamed export of `container_studio.workspace` and `propria.platform` (in progress, the `backup-fix` agent) | sha256 in flight = B2; `failed=0`; the previous run survives |
| M1 | Probe sections 2 and 3 inside a transaction that is cancelled. Required refusals: package without `owner`; a foreign or `preparing` revision; `approved_by ≠ 'matt'`; deleting a container that has packages; the immutability THROW; the proposal checks (no or unapproved proposal, wrong fingerprint, approval by an agent, re-approving a rejected proposal, a changed snapshot). Required working: `<~(… FIELD …)`, ENFORCED, the array-ID range scan, COUNT WHERE, EXPLAIN on `members.*.uri`, the full propose → approve → adopt transaction plus a replay and the step-4 retry; a reject leaves nothing | Every refusal quoted; nothing persists |
| M2 | Apply section 2 to `propria.platform` from one tracked `.surql` file | `INFO FOR DB` matches the file |
| M3 | Create the platform logins | Each signs in; a VIEWER write is refused |
| M4 | Copy nothing. The platform starts empty. The 58 / 1,312 candidate copies are not copied | count = 0 on every table |
| M5 | Build `candidate_container` (58) and `candidate_package` (1,312) from `cs_*` in Studio's database. Copy, verify, then retire the old tables, rewriting the `cs_edge` endpoints | counts and a field-by-field diff = 0 |
| M6 | Code switch: detectors write candidates; create and adopt write the platform; Studio holds two connections. Redeploy from `main` | candidate routes 58 / 1,312; containers 0; no "container" label on any candidate |
| M7 | SurrealFS schema in the platform | `ls /containers` = 0 |
| M8 | Retire the old copies in the workspace (`container`, `package`, `tag`, `tagged`, then `cs_container`/`cs_package`) after a verified B2 export. Matt signs off each one | sha256 re-checked |
| M9 | First real adoption (an agent or Matt proposes a container and one candidate; Matt approves both) | `package` row with `owner`, a committed revision, an approved proposal, `approved_by='matt'`; candidate marked; SurrealFS lists it; a second adoption elsewhere is refused |
| M10 | Docs in the same turn: CONTAINER-MODEL, AGENTS layout, docstrings | the grep is clean |

M1 uses a cancelled transaction rather than a throwaway namespace (global rule: apply in a transaction, check, roll back).
