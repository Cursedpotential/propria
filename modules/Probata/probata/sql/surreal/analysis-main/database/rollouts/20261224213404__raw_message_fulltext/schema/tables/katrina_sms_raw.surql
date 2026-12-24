-- Add only new indexes to katrina_sms_raw; no source row or existing definition is changed.
DEFINE INDEX IF NOT EXISTS katrina_sms_raw_body_fts ON katrina_sms_raw FIELDS body FULLTEXT ANALYZER case_text BM25(1.2,0.75) CONCURRENTLY;
FOR $attempt IN 0..600 { LET $state = INFO FOR INDEX katrina_sms_raw_body_fts ON katrina_sms_raw; IF $state.building.status = 'ready' { BREAK; }; SLEEP 2s; };
LET $state = INFO FOR INDEX katrina_sms_raw_body_fts ON katrina_sms_raw;
IF $state.building.status != 'ready' { THROW 'Index katrina_sms_raw_body_fts did not become ready; inspect status before resuming' };
DEFINE INDEX IF NOT EXISTS katrina_sms_raw_parts_fts ON katrina_sms_raw FIELDS parts.text FULLTEXT ANALYZER case_text BM25(1.2,0.75) CONCURRENTLY;
FOR $attempt IN 0..600 { LET $state = INFO FOR INDEX katrina_sms_raw_parts_fts ON katrina_sms_raw; IF $state.building.status = 'ready' { BREAK; }; SLEEP 2s; };
LET $state = INFO FOR INDEX katrina_sms_raw_parts_fts ON katrina_sms_raw;
IF $state.building.status != 'ready' { THROW 'Index katrina_sms_raw_parts_fts did not become ready; inspect status before resuming' };
