DEFINE TABLE OVERWRITE context_package_member TYPE ANY SCHEMALESS PERMISSIONS NONE;
DEFINE INDEX OVERWRITE context_package_member_by_container ON context_package_member FIELDS scope, matter_id, container_id, package_id;
DEFINE INDEX OVERWRITE context_package_member_by_path ON context_package_member FIELDS scope, matter_id, package_id, path UNIQUE;
DEFINE INDEX OVERWRITE context_package_member_by_root_path ON context_package_member FIELDS scope, matter_id, root, path;
