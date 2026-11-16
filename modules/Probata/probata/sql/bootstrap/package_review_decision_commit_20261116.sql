-- Package review decision: allow the per-file final commit pause (task gates).
-- Byline: Claude Code · Opus 5.5 · 2026-11-16 (task gates; owner 2026-11-16 11:13: "Just container creation, package
-- membership and final commit to stores stops at me.")
-- Inputs: explicit DBA execution as platform_dba / platform_migrator, on database `platform`, AFTER
-- package_review_decision_20261116.sql (that table exists live as of 2026-11-16). NOT applied by any service and NOT
-- applied to any live database by the change that adds this file.
-- Outputs: intake.package_review_decision accepts pause 'commit' with update_name 'commit_decision' (the Platform API's
-- POST /api/review/runs/{workflow_id}/commit-decision). Rows already stored are unchanged.
-- Effects: replaces three CHECK constraints in one transaction; no data change. Idempotent: the DROPs use IF EXISTS
-- and the ADDs follow them. Without it, every commit decision answers 503 "Decision not stored" (the INSERT fails the
-- old CHECK) and no file can ever be committed.
BEGIN;
ALTER TABLE intake.package_review_decision DROP CONSTRAINT IF EXISTS package_review_decision_pause_check;
ALTER TABLE intake.package_review_decision DROP CONSTRAINT IF EXISTS package_review_decision_update_name_check;
ALTER TABLE intake.package_review_decision DROP CONSTRAINT IF EXISTS package_review_decision_update_matches_pause;
ALTER TABLE intake.package_review_decision ADD CONSTRAINT package_review_decision_pause_check
 CHECK (pause IN ('metadata','chunks','candidates','commit'));
ALTER TABLE intake.package_review_decision ADD CONSTRAINT package_review_decision_update_name_check
 CHECK (update_name IN ('metadata_decision','chunk_decision','candidate_decision','commit_decision'));
ALTER TABLE intake.package_review_decision ADD CONSTRAINT package_review_decision_update_matches_pause CHECK (
  (pause = 'metadata' AND update_name = 'metadata_decision')
  OR (pause = 'chunks' AND update_name = 'chunk_decision')
  OR (pause = 'candidates' AND update_name = 'candidate_decision')
  OR (pause = 'commit' AND update_name = 'commit_decision'));
-- Self-check: the constraint names above were read from the live table on 2026-11-16 (pg_constraint). If any CHECK
-- that mentions pause or update_name still refuses 'commit', a differently named old CHECK survived: roll back.
DO $$
DECLARE stale text;
BEGIN
  SELECT string_agg(conname, ', ') INTO stale FROM pg_constraint
   WHERE conrelid = 'intake.package_review_decision'::regclass AND contype = 'c'
     AND (pg_get_constraintdef(oid) LIKE '%pause%' OR pg_get_constraintdef(oid) LIKE '%update_name%')
     AND pg_get_constraintdef(oid) NOT LIKE '%commit%';
  IF stale IS NOT NULL THEN
    RAISE EXCEPTION 'CHECK constraints still refuse the commit pause: %', stale;
  END IF;
END $$;
COMMIT;
