-- Inspect native GET prerequisites using the EXISTING starter application principal.
-- Inputs: existing approved psql service, no credentials in arguments/output.
-- Outputs: role, schema, grants, RLS and canonical-ID booleans only.
-- Effects: READ ONLY transaction and transaction-local timeouts; no DDL or source-body reads.
-- Use before GET activation; this metadata check is not HTTP or real-actor RLS acceptance.
-- Prepared 2026-10-26 by Codex U01; NOT EXECUTED by this preflight.
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL statement_timeout = '5s';
SET LOCAL lock_timeout = '2s';
SELECT current_user AS principal, rolsuper, rolbypassrls, rolcreatedb, rolcreaterole,
       CASE WHEN EXISTS(SELECT 1 FROM pg_roles WHERE rolname='context_collection_writer')
       THEN pg_has_role(current_user,'context_collection_writer','USAGE') ELSE false END AS admitted_role
FROM pg_roles WHERE rolname=current_user;
WITH required(name) AS (VALUES
 ('registry.matter'),('registry.court_case'),
 ('context_review.native_unit'),('context_review.native_unit_revision'),('context_review.native_contributor'),
 ('context_review.collection'),('context_review.collection_revision'),('context_review.collection_result'),
 ('context_review.collection_native_member'),('context_review.source_unit'),('context_review.source_unit_revision'),
 ('context.source'),('context.source_version'),('context.source_metadata'),('context.activity_execution'),('context.activity_receipt'))
SELECT r.name, c.oid IS NOT NULL AS present, c.relrowsecurity, c.relforcerowsecurity,
 CASE WHEN c.oid IS NOT NULL THEN has_table_privilege(current_user,c.oid,'SELECT') ELSE false END AS can_select
FROM required r LEFT JOIN pg_class c ON c.oid=to_regclass(r.name) ORDER BY r.name;
SELECT nspname, has_schema_privilege(current_user,oid,'USAGE') AS can_use
FROM pg_namespace WHERE nspname IN ('registry','context','context_review','source_occurrence_api') ORDER BY nspname;
SELECT tablename,policyname,permissive,roles,cmd,qual,with_check
FROM pg_policies WHERE schemaname='context_review'
AND tablename IN ('native_unit','native_unit_revision','native_contributor','collection','collection_revision','collection_result','collection_native_member','source_unit','source_unit_revision')
ORDER BY tablename,policyname LIMIT 64;
SELECT p.oid::regprocedure AS signature,p.prosecdef,p.provolatile,
       has_function_privilege(current_user,p.oid,'EXECUTE') AS can_execute
FROM pg_proc p WHERE p.oid=to_regprocedure('source_occurrence_api.read_ai_context_package(text,text)');
-- Missing relations/permissions fail closed; no alternative identity or admin fallback.
SELECT EXISTS(SELECT 1 FROM registry.matter WHERE id='01a0f751-e07b-75cc-9ad5-63ad9449a8ba'::uuid) AS canonical_matter_exists,
 EXISTS(SELECT 1 FROM registry.court_case WHERE id='01a0f751-e07b-76a1-a738-eb3e3aa3e68c'::uuid
 AND matter_id='01a0f751-e07b-75cc-9ad5-63ad9449a8ba'::uuid) AS canonical_court_matches;
ROLLBACK;
