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
COMMIT;
