DEFINE TABLE OVERWRITE context_container_entry TYPE ANY SCHEMALESS PERMISSIONS NONE;
DEFINE INDEX OVERWRITE context_container_entry_by_entry ON context_container_entry FIELDS scope, matter_id, container_id, path, occurrence UNIQUE;
