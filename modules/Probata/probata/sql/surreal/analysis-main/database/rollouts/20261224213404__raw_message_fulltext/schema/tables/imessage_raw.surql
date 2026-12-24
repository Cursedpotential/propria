DEFINE INDEX IF NOT EXISTS imessage_raw_body_fts ON imessage_raw FIELDS body FULLTEXT ANALYZER case_text BM25(1.2,0.75) CONCURRENTLY;
