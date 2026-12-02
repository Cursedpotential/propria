DEFINE TABLE OVERWRITE context_source_annotation TYPE ANY SCHEMALESS PERMISSIONS NONE;
DEFINE INDEX OVERWRITE source_annotation_revision ON context_source_annotation FIELDS source_key, revision UNIQUE;
