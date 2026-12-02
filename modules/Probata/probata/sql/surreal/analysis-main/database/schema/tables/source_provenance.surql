DEFINE TABLE OVERWRITE source_provenance TYPE NORMAL SCHEMAFULL COMMENT 'Matt 19:38 provenance table; id = [subject, aspect, rev]; ordinary data' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE aspect ON source_provenance TYPE 'device' | 'device_holder' | 'third_party_device' | 'discovered_at' | 'device_timezone' | 'platform' | 'account' | 'acquired_at' | 'acquisition_method' | 'thread_counterparts' | 'message_sender' | 'message_recipients' | 'message_thread' PERMISSIONS FULL;
DEFINE FIELD OVERWRITE basis ON source_provenance TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE decision ON source_provenance TYPE none | record<review_decision> PERMISSIONS FULL;
DEFINE FIELD OVERWRITE fact ON source_provenance TYPE object FLEXIBLE COMMENT '{ v: <the value> }; renamed from `value`, wrapped because an object in `any` on SCHEMAFULL is unproven (C2, C7)' PERMISSIONS FULL;
DEFINE FIELD OVERWRITE proposed_by ON source_provenance TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE recorded_at ON source_provenance TYPE datetime DEFAULT time::now() PERMISSIONS FULL;
DEFINE FIELD OVERWRITE state ON source_provenance TYPE 'proposed' | 'decided' PERMISSIONS FULL;
DEFINE FIELD OVERWRITE subject ON source_provenance TYPE record PERMISSIONS FULL;
