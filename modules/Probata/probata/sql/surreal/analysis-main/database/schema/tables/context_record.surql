DEFINE TABLE OVERWRITE context_record TYPE ANY SCHEMALESS PERMISSIONS NONE;
DEFINE FIELD OVERWRITE generation_key ON context_record TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE ordinal ON context_record TYPE int PERMISSIONS FULL;
DEFINE INDEX OVERWRITE context_record_ordinal ON context_record FIELDS generation_key, ordinal UNIQUE;
