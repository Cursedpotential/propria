-- Phase 5 companion to file 04. Exact live apply is pending owner authorization.
-- Sources: typed-objects-20261121 DESIGN.md X2 and X4, original Graph_Semantics §Temporal binding.
USE NS analysis DB main;

BEGIN TRANSACTION;

DEFINE TABLE OVERWRITE processing_run TYPE NORMAL SCHEMAFULL PERMISSIONS NONE;
DEFINE FIELD OVERWRITE processing_identity ON processing_run TYPE processing_identity;
DEFINE FIELD OVERWRITE started_at ON processing_run TYPE datetime;
DEFINE FIELD OVERWRITE completed_at ON processing_run TYPE none | datetime;
DEFINE FIELD OVERWRITE outcome ON processing_run TYPE string;
DEFINE FIELD OVERWRITE errors ON processing_run TYPE array<string> DEFAULT [];
DEFINE FIELD OVERWRITE skipped_inputs ON processing_run TYPE array<scoped_revision_ref> DEFAULT [];
DEFINE FIELD OVERWRITE coverage ON processing_run TYPE coverage_receipt;
DEFINE FIELD OVERWRITE raw_output_pointer ON processing_run TYPE none | string;
DEFINE INDEX OVERWRITE processing_run_idempotency ON processing_run FIELDS processing_identity.idempotency_key UNIQUE;

DEFINE TABLE OVERWRITE knowledge_snapshot TYPE NORMAL SCHEMAFULL PERMISSIONS NONE;
DEFINE FIELD OVERWRITE as_of ON knowledge_snapshot TYPE datetime;
DEFINE FIELD OVERWRITE generations ON knowledge_snapshot TYPE array<string>;
DEFINE FIELD OVERWRITE catalog_revision ON knowledge_snapshot TYPE none | string;
DEFINE FIELD OVERWRITE included ON knowledge_snapshot TYPE array<string>;
DEFINE FIELD OVERWRITE limitations ON knowledge_snapshot TYPE array<string> DEFAULT [];

COMMIT TRANSACTION;
