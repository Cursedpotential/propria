-- Add only new indexes to sms_raw; no source row or existing definition is changed.
DEFINE INDEX IF NOT EXISTS sms_raw_body_fts ON sms_raw FIELDS body FULLTEXT ANALYZER case_text BM25(1.2,0.75) CONCURRENTLY;
FOR $attempt IN 0..600 { LET $state = INFO FOR INDEX sms_raw_body_fts ON sms_raw; IF $state.building.status = 'ready' { BREAK; }; SLEEP 2s; };
LET $state = INFO FOR INDEX sms_raw_body_fts ON sms_raw;
IF $state.building.status != 'ready' { THROW 'Index sms_raw_body_fts did not become ready; inspect status before resuming' };
DEFINE INDEX IF NOT EXISTS sms_raw_parts_fts ON sms_raw FIELDS parts.text FULLTEXT ANALYZER case_text BM25(1.2,0.75) CONCURRENTLY;
FOR $attempt IN 0..600 { LET $state = INFO FOR INDEX sms_raw_parts_fts ON sms_raw; IF $state.building.status = 'ready' { BREAK; }; SLEEP 2s; };
LET $state = INFO FOR INDEX sms_raw_parts_fts ON sms_raw;
IF $state.building.status != 'ready' { THROW 'Index sms_raw_parts_fts did not become ready; inspect status before resuming' };
