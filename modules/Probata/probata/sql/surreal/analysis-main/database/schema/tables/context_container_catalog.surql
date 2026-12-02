DEFINE TABLE OVERWRITE context_container_catalog TYPE ANY SCHEMALESS PERMISSIONS NONE;
DEFINE INDEX OVERWRITE context_container_catalog_by_id ON context_container_catalog FIELDS scope, matter_id, container_id UNIQUE;
DEFINE INDEX OVERWRITE context_container_catalog_by_root ON context_container_catalog FIELDS scope, matter_id, root;
