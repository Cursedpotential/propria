-- Independently report the catalog generations and D occurrence denominator after comparison.
-- Inputs: current recorded drive/B2 inventories; output: bounded JSON; side effects: none.
-- Choose beside the retained comparison artifact, not as source-payload hash verification.
-- Byline: Codex · GPT-6 · 2026-10-06.
BEGIN READ ONLY;
SET LOCAL statement_timeout='60s';
SELECT json_build_object('record_type','readback_counts','drive_occurrences',count(*),'drive_generation',max(listed_at),
 'b2_generation',(SELECT max(listed_at) FROM raw_duck.bucket_objects_current WHERE provider='b2' AND bucket='salem-data'))
FROM raw_duck.drive_objects_current WHERE drive='D:';
ROLLBACK;
