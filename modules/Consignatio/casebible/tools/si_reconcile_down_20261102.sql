-- DOWN: removes what si_reconcile_up_20261102.sql created. Leaves si.si_alias and the schema in place, and no source table is affected.
-- Byline: Claude Code · Opus 5.5 · 2026-11-02.
BEGIN;
DROP TABLE IF EXISTS si.si_opinion;
DROP TABLE IF EXISTS si.si_b2_status;
DROP TABLE IF EXISTS si.si_keep;
DROP TABLE IF EXISTS si.si_relevance;
DROP TABLE IF EXISTS si.si_integrity;
DROP TABLE IF EXISTS si.si_date;
DROP TABLE IF EXISTS si.si_content;
DROP TABLE IF EXISTS si.si_copy;
DROP TABLE IF EXISTS si.si_hash_link;
DROP TABLE IF EXISTS si.si_unit;
DROP TABLE IF EXISTS si.si_location;
DROP TABLE IF EXISTS si.si_derived;
COMMIT;
