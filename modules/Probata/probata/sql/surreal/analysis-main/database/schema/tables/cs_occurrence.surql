DEFINE TABLE OVERWRITE cs_occurrence TYPE ANY SCHEMALESS PERMISSIONS NONE;
DEFINE INDEX OVERWRITE cs_occurrence_container ON cs_occurrence FIELDS container_id;
DEFINE INDEX OVERWRITE cs_occurrence_enumeration ON cs_occurrence FIELDS enumeration_id, unit_id;
