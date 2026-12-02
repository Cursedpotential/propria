DEFINE TABLE OVERWRITE merge_candidate TYPE NORMAL SCHEMAFULL COMMENT 'A possible same-contact pair for the owner; id = [rule, a, b] sorted; never applied automatically' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE a ON merge_candidate TYPE record PERMISSIONS FULL;
DEFINE FIELD OVERWRITE b ON merge_candidate TYPE record PERMISSIONS FULL;
DEFINE FIELD OVERWRITE decided_at ON merge_candidate TYPE none | datetime PERMISSIONS FULL;
DEFINE FIELD OVERWRITE decided_by ON merge_candidate TYPE none | string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE decision ON merge_candidate TYPE 'pending' | 'accept' | 'reject' DEFAULT 'pending' PERMISSIONS FULL;
DEFINE FIELD OVERWRITE evidence ON merge_candidate TYPE none | string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE rule ON merge_candidate TYPE string PERMISSIONS FULL;
DEFINE INDEX OVERWRITE merge_candidate_decision ON merge_candidate FIELDS decision;
