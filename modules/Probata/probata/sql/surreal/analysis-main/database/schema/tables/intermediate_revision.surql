DEFINE TABLE OVERWRITE intermediate_revision TYPE ANY SCHEMALESS PERMISSIONS NONE;
DEFINE INDEX OVERWRITE by_container ON intermediate_revision FIELDS container_ref;
