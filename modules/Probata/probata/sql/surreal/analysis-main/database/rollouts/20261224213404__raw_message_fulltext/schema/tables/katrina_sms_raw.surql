DEFINE INDEX IF NOT EXISTS katrina_sms_raw_body_fts ON katrina_sms_raw FIELDS body FULLTEXT ANALYZER case_text BM25(1.2,0.75) CONCURRENTLY;
