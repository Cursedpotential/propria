DEFINE TABLE OVERWRITE parse_key TYPE NORMAL SCHEMAFULL COMMENT "A resource file used to parse or extract; own home, never a package member; id = the file's catalog initial hash" PERMISSIONS NONE;
DEFINE FIELD OVERWRITE b2_key ON parse_key TYPE none | string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE b2_version_id ON parse_key TYPE none | string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE entries ON parse_key TYPE array<object> FLEXIBLE COMMENT 'Every entry, every field, as read' PERMISSIONS FULL;
DEFINE FIELD OVERWRITE entries.* ON parse_key TYPE object FLEXIBLE PERMISSIONS FULL;
DEFINE FIELD OVERWRITE kind ON parse_key TYPE string PERMISSIONS FULL;
