-- Run clear: lets the platform runtime delete a cleared package run's receipt (task runclear).
-- Byline: Claude Code · Opus 5.5 · 2026-11-21. Matt, 2026-11-21 01:21: "Clear failed runs on each fail ... Once we go
-- live, then it needs to be a clean slate."
-- Inputs: explicit DBA execution as platform_dba / platform_migrator. NOT applied by any service at startup and NOT
-- applied to any live database by the change that adds this file.
-- Outputs: DELETE on intake.package_process_receipt for platform_runtime. Until it is applied, package_run_clear_step
-- (server/temporal/package_run_clear.py) keeps the receipt and names this file in its answer.
-- Effects: one grant. intake.package_review_decision (Matt's stored decisions) gets no DELETE: the clear keeps them.
BEGIN;
GRANT DELETE ON intake.package_process_receipt TO platform_runtime;
COMMIT;
