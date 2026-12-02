DEFINE TABLE OVERWRITE cs_package TYPE ANY SCHEMALESS PERMISSIONS NONE;
DEFINE FIELD OVERWRITE name_key ON cs_package VALUE (IF (owner_container_id ?? '') != '' AND group_key { group_key.lowercase() } ELSE { NONE }) PERMISSIONS FULL;
DEFINE INDEX OVERWRITE cs_package_container ON cs_package FIELDS container_id;
DEFINE INDEX OVERWRITE cs_package_name_key ON cs_package FIELDS name_key UNIQUE;
