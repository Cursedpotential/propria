SELECT current_database(),version();
SELECT id,review_state,summary,confidence,encode(content_sha256,'hex') AS content_sha256,
       attrs->>'graph_promotion' AS graph_promotion,
       coalesce(evidence_quote,'')='' AS empty_quote_column,
       coalesce(attrs->'candidate'->>'evidence_quote','')='' AS empty_quote_json,
       attrs->>'package_review_item_id' AS original_item,
       attrs->>'supersedes_candidate_id' AS supersedes
FROM working.candidate_event ORDER BY created_at,id;
SELECT source_version_id,count(*) AS correction_count,max(revision) AS last_revision
FROM context.source_metadata_correction GROUP BY source_version_id ORDER BY source_version_id;
SELECT count(*) AS decision_count FROM analysis.review_decision;
SELECT id,stats,status FROM working.extraction_run;
