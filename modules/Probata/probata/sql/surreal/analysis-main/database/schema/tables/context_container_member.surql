DEFINE TABLE OVERWRITE context_container_member TYPE ANY SCHEMALESS PERMISSIONS NONE;
DEFINE INDEX OVERWRITE context_container_member_by_path ON context_container_member FIELDS scope, matter_id, container_id, path UNIQUE;
DEFINE INDEX OVERWRITE context_container_member_by_root_path ON context_container_member FIELDS scope, matter_id, root, path;
