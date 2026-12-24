DEFINE INDEX IF NOT EXISTS katrina_sms_raw_parts_fts ON katrina_sms_raw FIELDS parts.text FULLTEXT ANALYZER case_text BM25(1.2,0.75) CONCURRENTLY;
