-- Phase 4 review draft. Separate exact-statement approval is required before live use.
-- Source: 05 §1.1, lines 114–172 and 223–233. Proposed D6 target reference/case.
-- Schema only. Runtime roles, data copies, and package execution are separate.

DEFINE NAMESPACE IF NOT EXISTS reference;
USE NS reference;
DEFINE DATABASE IF NOT EXISTS case;
USE NS reference DB case;

BEGIN TRANSACTION;

DEFINE TABLE OVERWRITE person TYPE NORMAL SCHEMAFULL COMMENT 'A real person in the case; id is the full-name key. Revised, never deleted' PERMISSIONS NONE;
DEFINE TABLE OVERWRITE identifier TYPE NORMAL SCHEMAFULL COMMENT 'The one table of Matt Salem\'s and Katrina Kinzel\'s numbers and aliases (Matt 19:42); an unknown number is just this row, with no identifies edge (Matt 19:41). id = [kind, normalized_value]' PERMISSIONS NONE;
DEFINE TABLE OVERWRITE identifies TYPE RELATION IN identifier OUT person ENFORCED SCHEMAFULL PERMISSIONS NONE;   -- [SEEN LIVE: geo2 recorded/visited RELATION … ENFORCED]
DEFINE TABLE OVERWRITE device TYPE NORMAL SCHEMAFULL COMMENT 'A phone, computer or account export; id from the casevault device folder, approved at P1' PERMISSIONS NONE;
DEFINE TABLE OVERWRITE holder_of TYPE RELATION IN person OUT device ENFORCED SCHEMAFULL PERMISSIONS NONE;
DEFINE TABLE OVERWRITE parse_key TYPE NORMAL SCHEMAFULL COMMENT 'A resource file used to parse or extract; own home, never a package member; id = the file\'s catalog initial hash' PERMISSIONS NONE;
DEFINE TABLE OVERWRITE reference_revision TYPE NORMAL SCHEMAFULL COMMENT 'Each earlier state of a reference row; id = [ref_row, ref_rev]' PERMISSIONS NONE;

DEFINE FIELD OVERWRITE name       ON person TYPE string;                  -- [SEEN LIVE: geo2 person.name]
DEFINE FIELD OVERWRITE role       ON person TYPE none | string;
DEFINE FIELD OVERWRITE ref_rev    ON person TYPE int DEFAULT 1;           -- new, empty table: plain form is fine (C3 applies only to populated tables)
DEFINE FIELD OVERWRITE changed_at ON person TYPE datetime VALUE time::now();   -- [SEEN LIVE: platform container.updated_at]
DEFINE FIELD OVERWRITE changed_by ON person TYPE none | string;
DEFINE FIELD OVERWRITE retired    ON person TYPE bool DEFAULT false;     -- [SEEN LIVE: geo2 review_flag.reviewed DEFAULT false]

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

DEFINE FIELD OVERWRITE kind          ON parse_key TYPE string;
DEFINE FIELD OVERWRITE b2_key        ON parse_key TYPE none | string;
DEFINE FIELD OVERWRITE b2_version_id ON parse_key TYPE none | string;
DEFINE FIELD OVERWRITE entries       ON parse_key TYPE array<object> FLEXIBLE COMMENT 'Every entry, every field, as read';   -- [DOCUMENTED: define/field "Flexible data types"]; FLEXIBLE object [SEEN LIVE: geo2 visited.raw]

DEFINE FIELD OVERWRITE ref_row     ON reference_revision TYPE record;        -- renamed from `row` (C7)
DEFINE FIELD OVERWRITE ref_rev     ON reference_revision TYPE int;
DEFINE FIELD OVERWRITE payload     ON reference_revision TYPE object FLEXIBLE;   -- [SEEN LIVE: geo2 verified_place_revision.payload]
DEFINE FIELD OVERWRITE recorded_at ON reference_revision TYPE datetime DEFAULT time::now();
DEFINE INDEX OVERWRITE reference_revision_unique ON reference_revision FIELDS ref_row, ref_rev UNIQUE;   -- [SEEN LIVE: geo2 verified_place_revision_unique]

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
