DEFINE TABLE OVERWRITE sms_thread_decision TYPE NORMAL SCHEMAFULL COMMENT 'Owner-reviewed exact thread decisions for Matt’s sms_raw workflow.' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE thread_key ON sms_thread_decision TYPE string ASSERT $value != '';
DEFINE FIELD OVERWRITE decision ON sms_thread_decision TYPE 'keep' | 'always_remove';
DEFINE INDEX OVERWRITE sms_thread_decision_key ON sms_thread_decision FIELDS thread_key UNIQUE;
