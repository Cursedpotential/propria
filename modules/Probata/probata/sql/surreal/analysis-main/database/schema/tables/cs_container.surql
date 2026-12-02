DEFINE TABLE OVERWRITE cs_container TYPE ANY SCHEMALESS PERMISSIONS NONE;
DEFINE FIELD OVERWRITE name_key ON cs_container VALUE (IF record_kind = 'working' AND label { label.lowercase() } ELSE { NONE }) PERMISSIONS FULL;
DEFINE INDEX OVERWRITE cs_container_name_key ON cs_container FIELDS name_key UNIQUE;
