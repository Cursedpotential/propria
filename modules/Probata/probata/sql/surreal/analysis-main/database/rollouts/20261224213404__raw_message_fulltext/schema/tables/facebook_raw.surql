DEFINE INDEX IF NOT EXISTS facebook_raw_body_fts ON facebook_raw FIELDS body FULLTEXT ANALYZER case_text BM25(1.2,0.75) CONCURRENTLY;
