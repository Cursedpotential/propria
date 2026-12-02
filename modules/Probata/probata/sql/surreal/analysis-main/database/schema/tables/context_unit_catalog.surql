DEFINE TABLE OVERWRITE context_unit_catalog TYPE ANY SCHEMALESS PERMISSIONS NONE;
DEFINE INDEX OVERWRITE context_unit_catalog_by_matter ON context_unit_catalog FIELDS scope, matter_id, unit_id UNIQUE;
