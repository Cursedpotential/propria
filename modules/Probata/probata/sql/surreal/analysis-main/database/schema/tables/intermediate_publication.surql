DEFINE TABLE OVERWRITE intermediate_publication TYPE ANY SCHEMALESS PERMISSIONS NONE;
DEFINE INDEX OVERWRITE by_container ON intermediate_publication FIELDS container_ref;
