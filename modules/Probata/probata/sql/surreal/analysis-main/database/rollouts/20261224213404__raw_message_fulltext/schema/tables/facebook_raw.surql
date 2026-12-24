-- Add only new indexes to facebook_raw; no source row or existing definition is changed.
DEFINE INDEX IF NOT EXISTS facebook_raw_body_fts ON facebook_raw FIELDS body FULLTEXT ANALYZER case_text BM25(1.2,0.75) CONCURRENTLY;
FOR $attempt IN 0..600 { LET $state = INFO FOR INDEX facebook_raw_body_fts ON facebook_raw; IF $state.building.status = 'ready' { BREAK; }; SLEEP 2s; };
LET $state = INFO FOR INDEX facebook_raw_body_fts ON facebook_raw;
IF $state.building.status != 'ready' { THROW 'Index facebook_raw_body_fts did not become ready; inspect status before resuming' };
