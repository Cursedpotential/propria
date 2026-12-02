DEFINE TABLE OVERWRITE created_work TYPE NORMAL SCHEMAFULL COMMENT 'id [package, conv_ordinal, ordinal]' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE container ON created_work TYPE record<container> READONLY VALUE turn.container PERMISSIONS FULL;
DEFINE FIELD OVERWRITE content ON created_work TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE kind ON created_work TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE package ON created_work TYPE record<package> READONLY VALUE turn.package PERMISSIONS FULL;
DEFINE FIELD OVERWRITE title ON created_work TYPE none | string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE turn ON created_work TYPE record<turn> ASSERT $value.exists() REFERENCE ON DELETE REJECT PERMISSIONS FULL;
DEFINE INDEX OVERWRITE created_work_content ON created_work FIELDS content FULLTEXT ANALYZER platform_text BM25(1.2,0.75);
