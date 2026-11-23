-- Phase 4 review draft. Separate exact-statement approval is required before live use.
-- Source: 05 §1.2, §1.6; identity-copy fields use §1.1.
-- Schema only. Runtime roles, data copies, and package execution are separate.

USE NS analysis DB main;

BEGIN TRANSACTION;

DEFINE TYPE IF NOT EXISTS time_bound AS {
  start: none | datetime, end: none | datetime,
  precision: 'exact' | 'day' | 'month' | 'year' | 'season' | 'range' | 'relative' | 'unknown',
  stated_words: none | string,
  relative_anchor: none | record,
  relative_offset: none | string,
  tz_name: none | string, tz_offset_min: none | int, tz_source: none | string,
  basis: none | string
};   -- object type with record member [DOCUMENTED: define/type]; shape like live `provenance` [SEEN LIVE: geo2 TYPE provenance]
DEFINE TYPE IF NOT EXISTS postal_address AS { street: none | string, city: none | string, region: none | string, postal_code: none | string, country: none | string };
DEFINE TYPE IF NOT EXISTS place_ref AS { name: none | string, address: none | postal_address, location: none | record, place: none | record };
   -- C2: replaces bare `object`. `record` until geo's location/place exist in this database [DOCUMENTED: define/type]
DEFINE TYPE IF NOT EXISTS item_provenance AS {
  origin: 'human_account' | 'document_extraction' | 'ai_proposal' | 'human_analysis' | 'deterministic_check',
  author: string, run: none | string, recipe_version: none | string, model_name: none | string
};   -- C2: `brain` moved out to a FLEXIBLE top-level field
DEFINE ANALYZER IF NOT EXISTS case_text TOKENIZERS BLANK,CLASS,PUNCT FILTERS LOWERCASE, ASCII, SNOWBALL(ENGLISH);   -- C14

DEFINE TABLE OVERWRITE person TYPE NORMAL SCHEMAFULL COMMENT 'Reference person copy in Analysis; keep the reference record key' PERMISSIONS NONE;
DEFINE TABLE OVERWRITE identifier TYPE NORMAL SCHEMAFULL COMMENT 'The one table of Matt Salem\'s and Katrina Kinzel\'s numbers and aliases (Matt 19:42); an unknown number is just this row, with no identifies edge (Matt 19:41). id = [kind, normalized_value]' PERMISSIONS NONE;
DEFINE TABLE OVERWRITE identifies TYPE RELATION IN identifier OUT person ENFORCED SCHEMAFULL PERMISSIONS NONE;   -- [SEEN LIVE: geo2 recorded/visited RELATION … ENFORCED]
DEFINE TABLE OVERWRITE device TYPE NORMAL SCHEMAFULL COMMENT 'A phone, computer or account export; id from the casevault device folder, approved at P1' PERMISSIONS NONE;
DEFINE TABLE OVERWRITE holder_of TYPE RELATION IN person OUT device ENFORCED SCHEMAFULL PERMISSIONS NONE;
DEFINE TABLE OVERWRITE review_decision TYPE NORMAL SCHEMAFULL COMMENT 'Matt\'s decision on one field of one target; id = [target, target_field, decided_at] using one minted timestamp; locked' PERMISSIONS NONE;

DEFINE FIELD OVERWRITE name       ON person TYPE string;                  -- [SEEN LIVE: geo2 person.name]
DEFINE FIELD OVERWRITE role       ON person TYPE none | string;
DEFINE FIELD OVERWRITE ref_rev    ON person TYPE none | int;
DEFINE FIELD OVERWRITE changed_at ON person TYPE none | datetime;
DEFINE FIELD OVERWRITE changed_by ON person TYPE none | string;
DEFINE FIELD OVERWRITE retired    ON person TYPE none | bool;

DEFINE FIELD OVERWRITE kind             ON identifier TYPE 'phone' | 'email' | 'account' | 'handle' | 'short_code' | 'device_line' | 'ai_assistant';
DEFINE FIELD OVERWRITE normalized_value ON identifier TYPE string;     -- renamed from `value` (C7)
DEFINE FIELD OVERWRITE platform         ON identifier TYPE none | string;
DEFINE FIELD OVERWRITE created_by       ON identifier TYPE 'registry_import' | 'contacts_file' | 'message_projection' | 'matt';
DEFINE FIELD OVERWRITE first_seen       ON identifier TYPE none | string COMMENT 'source_file key where first seen';
DEFINE FIELD OVERWRITE ref_rev          ON identifier TYPE int DEFAULT 1;

DEFINE FIELD OVERWRITE valid_from ON identifies TYPE none | datetime;
DEFINE FIELD OVERWRITE valid_to   ON identifies TYPE none | datetime;
DEFINE FIELD OVERWRITE state      ON identifies TYPE 'confirmed' | 'from_contacts' | 'proposed';
DEFINE FIELD OVERWRITE basis      ON identifies TYPE string;
DEFINE FIELD OVERWRITE source     ON identifies TYPE none | record;      -- untyped record [SEEN LIVE: geo2 review_flag.about TYPE record]
DEFINE FIELD OVERWRITE ref_rev    ON identifies TYPE int DEFAULT 1;
DEFINE INDEX OVERWRITE identifies_person ON identifies FIELDS out, valid_from;   -- index on relation out [SEEN LIVE: geo2 visited_place (out, start)]

DEFINE FIELD OVERWRITE kind       ON device TYPE 'phone' | 'computer' | 'account_export';
DEFINE FIELD OVERWRITE native_key ON device TYPE string;
DEFINE FIELD OVERWRITE line       ON device TYPE none | record<identifier>;     -- [SEEN LIVE: geo2 export.person TYPE none | record<person>]
DEFINE FIELD OVERWRITE model_name ON device TYPE none | string;
DEFINE FIELD OVERWRITE third_party_device ON device TYPE bool DEFAULT false
  COMMENT 'True when the device or account did not belong to Matt Salem and he now has it (Katrina Kinzel\'s devices); unflagged = his own (Matt 2026-11-17 00:00-00:02). [Claude] name';   -- same form as person.retired [SEEN LIVE: geo2 review_flag.reviewed DEFAULT false]
DEFINE FIELD OVERWRITE ref_rev    ON device TYPE int DEFAULT 1;

DEFINE FIELD OVERWRITE valid_from ON holder_of TYPE none | datetime;
DEFINE FIELD OVERWRITE valid_to   ON holder_of TYPE none | datetime;
DEFINE FIELD OVERWRITE basis      ON holder_of TYPE string;
DEFINE FIELD OVERWRITE decision   ON holder_of TYPE none | record;
DEFINE FIELD OVERWRITE ref_rev    ON holder_of TYPE int DEFAULT 1;
DEFINE INDEX OVERWRITE holder_of_device ON holder_of FIELDS out, valid_from;   -- C13: query (f) reads holder_of by out

DEFINE FIELD OVERWRITE target         ON review_decision TYPE record;
DEFINE FIELD OVERWRITE target_field   ON review_decision TYPE string;          -- renamed from `field` (C7)
DEFINE FIELD OVERWRITE verdict        ON review_decision TYPE 'keep' | 'noise' | 'tick' | 'correct' | 'reject' | 'approve' | 'select' | 'apply';   -- renamed from `action` (C7)
DEFINE FIELD OVERWRITE decided_value  ON review_decision TYPE none | object FLEXIBLE COMMENT '{ v: <value> }';   -- renamed from `value`, wrapped (C2, C7)
DEFINE FIELD OVERWRITE previous_value ON review_decision TYPE none | object FLEXIBLE COMMENT '{ v: <value> }';
DEFINE FIELD OVERWRITE anchor ON review_decision TYPE none | object;              -- nested (C1)
DEFINE FIELD OVERWRITE anchor.package_id   ON review_decision TYPE none | string;
DEFINE FIELD OVERWRITE anchor.generation   ON review_decision TYPE none | string;
DEFINE FIELD OVERWRITE anchor.conversation ON review_decision TYPE none | string;
DEFINE FIELD OVERWRITE anchor.generation_key ON review_decision TYPE none | string COMMENT 'Exact Intake context generation key';
DEFINE FIELD OVERWRITE anchor.b2_version_id ON review_decision TYPE none | string COMMENT 'Original file version pinned at selection';
DEFINE FIELD OVERWRITE anchor.source       ON review_decision TYPE none | record;
DEFINE FIELD OVERWRITE anchor.cp_start     ON review_decision TYPE none | int;
DEFINE FIELD OVERWRITE anchor.cp_end       ON review_decision TYPE none | int;
DEFINE FIELD OVERWRITE basis            ON review_decision TYPE array<record> DEFAULT [];
DEFINE FIELD OVERWRITE reason           ON review_decision TYPE none | string;
DEFINE FIELD OVERWRITE decision_scope   ON review_decision TYPE none | string;
DEFINE FIELD OVERWRITE correction_group ON review_decision TYPE none | string;
DEFINE FIELD OVERWRITE surface          ON review_decision TYPE 'P1' | 'P2' | 'P3' | 'sbv_preview' | 'association_check' | 'workbench';
DEFINE FIELD OVERWRITE request_key      ON review_decision TYPE string;
DEFINE FIELD OVERWRITE decided_by ON review_decision TYPE string READONLY ASSERT $value = 'matt';   -- [SEEN LIVE: platform container.approved_by READONLY ASSERT $value = 'matt']
DEFINE FIELD OVERWRITE decided_at ON review_decision TYPE datetime READONLY;
   -- no DEFAULT: the writer mints one $at for both id and field (C10b) [SEEN LIVE form: platform container.approved_at datetime READONLY]
DEFINE INDEX OVERWRITE review_decision_request ON review_decision FIELDS request_key UNIQUE;
DEFINE INDEX OVERWRITE review_decision_latest  ON review_decision FIELDS target, target_field, decided_at;   -- ORDER BY decided_at, never id order (A13)
DEFINE EVENT OVERWRITE review_decision_locked ON review_decision
  WHEN $event = 'UPDATE' OR $event = 'DELETE'
  THEN { THROW 'review_decision is an audit trail' };


DEFINE FIELD OVERWRITE copied_at ON person TYPE none | datetime VALUE time::now();
DEFINE FIELD OVERWRITE copied_at ON identifier TYPE datetime VALUE time::now();
DEFINE FIELD OVERWRITE copied_at ON identifies TYPE datetime VALUE time::now();
DEFINE FIELD OVERWRITE copied_at ON device TYPE datetime VALUE time::now();
DEFINE FIELD OVERWRITE copied_at ON holder_of TYPE datetime VALUE time::now();

DEFINE EVENT OVERWRITE ref_rev_monotonic ON person
  WHEN $event = 'UPDATE' AND $after.ref_rev < $before.ref_rev
  THEN { THROW 'stale ref_rev' };
DEFINE EVENT OVERWRITE ref_rev_monotonic ON identifier
  WHEN $event = 'UPDATE' AND $after.ref_rev < $before.ref_rev
  THEN { THROW 'stale ref_rev' };
DEFINE EVENT OVERWRITE ref_rev_monotonic ON identifies
  WHEN $event = 'UPDATE' AND $after.ref_rev < $before.ref_rev
  THEN { THROW 'stale ref_rev' };
DEFINE EVENT OVERWRITE ref_rev_monotonic ON device
  WHEN $event = 'UPDATE' AND $after.ref_rev < $before.ref_rev
  THEN { THROW 'stale ref_rev' };
DEFINE EVENT OVERWRITE ref_rev_monotonic ON holder_of
  WHEN $event = 'UPDATE' AND $after.ref_rev < $before.ref_rev
  THEN { THROW 'stale ref_rev' };

COMMIT TRANSACTION;
