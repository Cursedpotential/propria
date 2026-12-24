DEFINE TABLE OVERWRITE message_embedding_budget SCHEMAFULL COMMENT 'Explicit owner-approved shared cumulative Jina human-message allowance; never reset on workflow start.' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE embedding_space ON message_embedding_budget TYPE string;
DEFINE FIELD OVERWRITE limit ON message_embedding_budget TYPE int ASSERT $value > 0 AND $value <= 8000000;
DEFINE FIELD OVERWRITE used ON message_embedding_budget TYPE int ASSERT $value >= 0;
DEFINE FIELD OVERWRITE reserved ON message_embedding_budget TYPE int ASSERT $value >= 0;
DEFINE FIELD OVERWRITE automatic_enabled ON message_embedding_budget TYPE bool DEFAULT false;
