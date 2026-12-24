DEFINE INDEX IF NOT EXISTS google_voice_raw_body_fts ON google_voice_raw FIELDS body FULLTEXT ANALYZER case_text BM25(1.2,0.75) CONCURRENTLY;
