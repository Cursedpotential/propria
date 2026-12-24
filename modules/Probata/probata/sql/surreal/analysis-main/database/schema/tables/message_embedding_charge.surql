DEFINE TABLE OVERWRITE message_embedding_charge SCHEMAFULL COMMENT 'Idempotent per-request conservative reservation and verified provider usage; uncertain requests stay reserved.' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE budget_ref ON message_embedding_charge TYPE record<message_embedding_budget>;
DEFINE FIELD OVERWRITE upper ON message_embedding_charge TYPE int ASSERT $value > 0;
DEFINE FIELD OVERWRITE used ON message_embedding_charge TYPE int ASSERT $value >= 0 AND $value <= upper;
DEFINE FIELD OVERWRITE state ON message_embedding_charge TYPE string ASSERT $value INSIDE ['reserved','settled'];
DEFINE FIELD OVERWRITE created_at ON message_embedding_charge TYPE datetime;
DEFINE FIELD OVERWRITE settled_at ON message_embedding_charge TYPE option<datetime>;
