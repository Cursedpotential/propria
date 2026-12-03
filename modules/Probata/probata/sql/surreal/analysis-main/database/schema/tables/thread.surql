DEFINE TABLE OVERWRITE thread TYPE NORMAL SCHEMAFULL COMMENT 'One conversation thread, every platform; id = [platform, conversation_key]. The device is not part of the id (Matt 2026-12-02, Q12)' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE conversation_key ON thread TYPE string COMMENT "The thread key SBV computes; the second part of the id ['sms', conversation_key]" PERMISSIONS FULL;
DEFINE FIELD OVERWRITE counterparts ON thread TYPE array<record<person | identifier>> DEFAULT [] PERMISSIONS FULL;
DEFINE FIELD OVERWRITE counterparts.* ON thread TYPE record<person | identifier> PERMISSIONS FULL;
DEFINE FIELD OVERWRITE device ON thread TYPE none | record<device> COMMENT 'Set when normalize knows the device; never required' PERMISSIONS FULL;
DEFINE FIELD OVERWRITE is_group ON thread TYPE bool PERMISSIONS FULL;
DEFINE FIELD OVERWRITE platform ON thread TYPE string PERMISSIONS FULL;
DEFINE INDEX OVERWRITE thread_counterparts ON thread FIELDS counterparts.*;
