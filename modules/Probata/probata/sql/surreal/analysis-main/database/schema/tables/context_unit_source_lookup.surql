DEFINE TABLE OVERWRITE context_unit_source_lookup TYPE ANY SCHEMALESS PERMISSIONS NONE;
DEFINE INDEX OVERWRITE context_unit_source_by_pin ON context_unit_source_lookup FIELDS scope, matter_id, source_ref, provider_version_id, active;
DEFINE INDEX OVERWRITE context_unit_source_by_unit ON context_unit_source_lookup FIELDS scope, matter_id, unit_id;
