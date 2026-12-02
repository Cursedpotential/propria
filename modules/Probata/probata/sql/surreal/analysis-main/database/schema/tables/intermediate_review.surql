DEFINE TABLE OVERWRITE intermediate_review TYPE ANY SCHEMALESS PERMISSIONS NONE;
DEFINE INDEX OVERWRITE by_container ON intermediate_review FIELDS container_ref;
DEFINE INDEX OVERWRITE review_sequence ON intermediate_review FIELDS target_key, `sequence` UNIQUE;
