DEFINE TABLE OVERWRITE issue_definition TYPE NORMAL SCHEMAFULL COMMENT 'Reference issue catalogue mirror' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE copied_at ON issue_definition TYPE datetime DEFAULT time::now() PERMISSIONS FULL;
DEFINE FIELD OVERWRITE question ON issue_definition TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE ref_rev ON issue_definition TYPE int DEFAULT 1 PERMISSIONS FULL;
DEFINE FIELD OVERWRITE reference_revision ON issue_definition TYPE scoped_revision_ref PERMISSIONS FULL;
DEFINE FIELD OVERWRITE relevance_basis ON issue_definition TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE scope ON issue_definition TYPE string PERMISSIONS FULL;
DEFINE EVENT OVERWRITE ref_rev_monotonic ON issue_definition WHEN $event = 'UPDATE' AND $after.ref_rev < $before.ref_rev THEN { THROW 'A reference copy cannot go back to an earlier revision' };
