DEFINE TABLE OVERWRITE device TYPE NORMAL SCHEMAFULL COMMENT 'A phone, computer or account export; id from the casevault device folder, approved at P1' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE copied_at ON device TYPE datetime VALUE time::now() PERMISSIONS FULL;
DEFINE FIELD OVERWRITE kind ON device TYPE 'phone' | 'computer' | 'account_export' PERMISSIONS FULL;
DEFINE FIELD OVERWRITE line ON device TYPE none | record<identifier> PERMISSIONS FULL;
DEFINE FIELD OVERWRITE model_name ON device TYPE none | string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE native_key ON device TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE ref_rev ON device TYPE int DEFAULT 1 PERMISSIONS FULL;
DEFINE FIELD OVERWRITE third_party_device ON device TYPE bool DEFAULT false COMMENT "True when the device or account did not belong to Matt Salem and he now has it (Katrina Kinzel's devices); unflagged = his own (Matt 2026-11-17 00:00-00:02). [Claude] name" PERMISSIONS FULL;
DEFINE EVENT OVERWRITE ref_rev_monotonic ON device WHEN $event = 'UPDATE' AND $after.ref_rev < $before.ref_rev THEN { THROW 'stale ref_rev' };
