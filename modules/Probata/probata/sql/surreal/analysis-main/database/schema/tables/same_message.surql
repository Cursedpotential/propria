DEFINE TABLE OVERWRITE same_message TYPE RELATION IN message OUT message ENFORCED SCHEMAFULL COMMENT 'Same communication from the other side or another form; in = lower id; Matt decides' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE basis ON same_message TYPE object FLEXIBLE PERMISSIONS FULL;
DEFINE FIELD OVERWRITE decision ON same_message TYPE none | record<review_decision> PERMISSIONS FULL;
DEFINE FIELD OVERWRITE in ON same_message TYPE record<message> PERMISSIONS FULL;
DEFINE FIELD OVERWRITE method ON same_message TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE method_version ON same_message TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE out ON same_message TYPE record<message> PERMISSIONS FULL;
DEFINE FIELD OVERWRITE state ON same_message TYPE 'proposed' | 'confirmed' | 'rejected' DEFAULT 'proposed' PERMISSIONS FULL;
DEFINE INDEX OVERWRITE same_message_pair ON same_message FIELDS in, out UNIQUE;
