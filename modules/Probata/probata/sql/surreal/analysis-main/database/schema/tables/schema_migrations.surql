DEFINE TABLE OVERWRITE schema_migrations TYPE NORMAL SCHEMAFULL COMMENT 'id [part, digest]; one row per schema part version applied to this database' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE applied_at ON schema_migrations TYPE datetime DEFAULT time::now() READONLY PERMISSIONS FULL;
DEFINE FIELD OVERWRITE applied_by ON schema_migrations TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE digest ON schema_migrations TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE engine_version ON schema_migrations TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE part ON schema_migrations TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE statements ON schema_migrations TYPE array<string> PERMISSIONS FULL;
DEFINE FIELD OVERWRITE statements.* ON schema_migrations TYPE string PERMISSIONS FULL;
DEFINE INDEX OVERWRITE schema_migrations_part ON schema_migrations FIELDS part, applied_at;
