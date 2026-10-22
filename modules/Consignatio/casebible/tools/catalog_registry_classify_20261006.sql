-- Case Bible catalog-registry classification repair.
-- Byline: Codex · GPT-6 · 2026-10-06; owner-authorized bounded repair.
-- Read-only evidence source: live casebible.raw_duck.catalog_registry on ovh-files, 2026-10-06.
-- This proposed SQL is for the parent-owned Temporal Activity; it has not been applied.
-- It snapshots complete prior rows and applies only the 19 exact reviewed row digests from the first 20.
-- analysis.human_label_gold is held unresolved; the other 13 rows are investigated in --manifest only.
-- It preserves every target row's existing as_of value; this review date is not a data-freshness assertion.
-- After this batch, 14 original unknowns remain: nine follow-up candidates plus five unresolved rows.

BEGIN;

CREATE TEMP TABLE registry_classification_20261006 (
    object_schema text NOT NULL,
    object_name text NOT NULL,
    expected_md5 text NOT NULL,
    kind text NOT NULL,
    target_status text NOT NULL,
    covers text NOT NULL,
    made_by text NOT NULL,
    evidence text NOT NULL,
    superseded_by text NOT NULL,
    PRIMARY KEY (object_schema, object_name)
) ON COMMIT DROP;

INSERT INTO registry_classification_20261006 VALUES
    ('duckdb', 'extensions', '7638bb0e126df37f6ec0ffe479346549', 'other', 'current', 'pg_duckdb-owned extension metadata; live row count 0.', 'pg_duckdb extension', 'Live relation comment identifies extension ownership; pg_duckdb 1.1.0 is installed in the target Case Bible database and modules/Probata/probata/scripts/duckdb_install_extensions.sql reads duckdb.extensions. Empty metadata is not evidence that the extension relation is retired.', ''),
    ('duckdb', 'tables', '62841fe511764c00d4991f24bcdcef5f', 'other', 'current', 'pg_duckdb-owned table metadata; live row count 0.', 'pg_duckdb extension', 'Live relation comment identifies extension ownership; pg_duckdb 1.1.0 is installed in the target Case Bible database and owns this extension catalog relation. Live row count is 0. This is not a Case Bible payload inventory.', ''),
    ('inventory', 'atomic_candidate_relation', 'abac3de12b73d94150839e036f17f748', 'analysis', 'intermediate', 'Proposed relationships among detected package candidates; live row count 0.', 'modules/Consignatio/casebible/detect_atomic_units_v2.sql', 'Live row count 0; schema_atomic_units.sql defines the relationship and detect_atomic_units_v2.sql can populate it, but no completed detection run is recorded. Keep as an intermediate workflow relation.', ''),
    ('inventory', 'atomic_copy', 'd55e7e05d83fb59552a128e4a9351d25', 'analysis', 'intermediate', 'Package-copy assessment records; live row count 0.', 'modules/Consignatio/casebible/schema_atomic_units.sql', 'Live row count 0; DDL defines package-copy assessment fields, while current detection has no completed run or copy rows. No retirement evidence found.', ''),
    ('inventory', 'atomic_detection_run', '257ba80cbf8a5b8a1d85d5ec0637f226', 'analysis', 'intermediate', 'Run ledger for atomic-unit detection; live row count 0.', 'modules/Consignatio/casebible/detect_atomic_units_v2.sql', 'Live row count 0; the detector inserts and updates this run ledger, but no run is recorded. The table is an unfinished/intermediate workflow surface, not a historical completed result.', ''),
    ('inventory', 'atomic_group', '47034074dc3d905c3f4d2f8f191d142c', 'analysis', 'intermediate', 'Reviewed logical package groups; live row count 0.', 'modules/Consignatio/casebible/schema_atomic_units.sql', 'Live row count 0; DDL defines review, reconstruction, and placement states. No group results or superseding relation are recorded.', ''),
    ('inventory', 'atomic_group_copy', '8038f775cf07b6a902decfea0e072fd2', 'analysis', 'intermediate', 'Membership of package copies in logical groups; live row count 0.', 'modules/Consignatio/casebible/schema_atomic_units.sql', 'Live row count 0; DDL defines the group-to-copy association. No completed package-grouping result is recorded.', ''),
    ('inventory', 'atomic_identity_evidence', 'b974d3c22ea876ad2248816574bcaa38', 'analysis', 'intermediate', 'Evidence linking package candidates to subject-account identities; live row count 0.', 'modules/Consignatio/casebible/detect_atomic_units_v2.sql', 'Live row count 0; DDL and detector define evidence-based identity observations, but no detections are recorded. Folder hints are not treated as identity proof.', ''),
    ('inventory', 'atomic_member', '466a98ad360ef20b4cfddc1e8bb068fa', 'analysis', 'intermediate', 'Members retained within package-copy boundaries; live row count 0.', 'modules/Consignatio/casebible/schema_atomic_units.sql', 'Live row count 0; DDL defines package membership and per-member hashes. No completed copy/member records are present.', ''),
    ('inventory', 'atomic_path_index', '423965cdeb1cc3aa13772c1dd594cf63', 'analysis', 'intermediate', 'Staged provider path and metadata variants for atomic-unit detection; 639,659 rows indexed only on 2026-09-12.', 'modules/Consignatio/casebible/stage_atomic_paths.sql', 'The 639,659 live rows have indexed_at values only from 2026-09-12 13:30:53 through 13:33:45 UTC. stage_atomic_paths.sql defines a writer and the exporter/legacy probe query this relation, but no deployed writer, refresh after that window, or current canonical-index owner was established. Detection result tables and run ledger are empty; classify as an intermediate staged workflow input, not current/fresh.', ''),
    ('inventory', 'atomic_unit_candidate', '347cdd7ebc3266c51725dc32bdc2a4c5', 'analysis', 'intermediate', 'Structurally detected package-root candidates; live row count 0.', 'modules/Consignatio/casebible/detect_atomic_units_v2.sql', 'Live row count 0; the detector defines candidate population, but the run ledger is empty. Relation size alone is not evidence of completed results.', ''),
    ('inventory', 'takeout_archive_part', '503d92f02511bd55273e00de2c05a8ce', 'analysis', 'intermediate', 'Google Takeout archive-part observations; live row count 0.', 'modules/Consignatio/casebible/detect_atomic_units_v2.sql', 'Live row count 0; the detector defines export-series and part tracking, but no detection run or archive-part records are present.', ''),
    ('inventory', 'takeout_subject_account', 'f27a0f352ff1a3d86077b5ec99009c08', 'analysis', 'intermediate', 'Six seeded subject-account reference rows for the incomplete Takeout detection workflow; live row count 6.', 'modules/Consignatio/casebible/schema_atomic_units.sql', 'Live row count 6 and schema_atomic_units.sql contains seed statements; detect_atomic_units_v2.sql joins the rows, but the run ledger and detection outputs are empty and no deployed/current reader was established. Seed provenance supports purpose, not current operational status.', ''),
    ('llm_eval', 'custom_provider', 'ebe3c7ec474f3d7d5299ebe69665385d', 'other', 'historical', 'Custom-provider configuration in the 2026-08-27 Case Bible database snapshot; live row count 0.', 'AgentOS Case Bible snapshot migration, 2026-08-27; live llm-probe writes to probata-db.casebible', 'ops.migration_log records this relation copied from agentos-db.casebible on 2026-08-27. Live Coolify llm-probe points to probata-db.casebible at host 100.91.190.107:5432; Docker maps that endpoint to probata-db, not this separate casebible-pg container. This target''s current contents/refresh are unverified.', ''),
    ('llm_eval', 'playground_run', '7b9cd8a9fd7c3c59f64b47d0325a43f2', 'other', 'historical', 'LLM playground execution records copied into the 2026-08-27 Case Bible database snapshot; live row count 86.', 'AgentOS Case Bible snapshot migration, 2026-08-27; live llm-probe writes to probata-db.casebible', 'ops.migration_log records this relation copied from agentos-db.casebible on 2026-08-27. Live Coolify llm-probe points to probata-db.casebible at host 100.91.190.107:5432; Docker maps that endpoint to probata-db, not this separate casebible-pg container. This target''s 86 rows are the retained migration snapshot; current target refresh is unverified.', ''),
    ('llm_eval', 'probe_result', 'ac6473fd4728e4b581144879577ef309', 'other', 'historical', 'LLM probe results copied into the 2026-08-27 Case Bible database snapshot; live row count 821.', 'AgentOS Case Bible snapshot migration, 2026-08-27; live llm-probe writes to probata-db.casebible', 'ops.migration_log records this relation copied from agentos-db.casebible on 2026-08-27. Live Coolify llm-probe points to probata-db.casebible at host 100.91.190.107:5432; Docker maps that endpoint to probata-db, not this separate casebible-pg container. This target''s 821 rows are the retained migration snapshot; current target refresh is unverified.', ''),
    ('llm_eval', 'probe_run', 'b3f42a9bbb677bac92edd13c6e04d95c', 'other', 'historical', 'LLM probe-run records copied into the 2026-08-27 Case Bible database snapshot; live row count 8.', 'AgentOS Case Bible snapshot migration, 2026-08-27; live llm-probe writes to probata-db.casebible', 'ops.migration_log records this relation copied from agentos-db.casebible on 2026-08-27. Live Coolify llm-probe points to probata-db.casebible at host 100.91.190.107:5432; Docker maps that endpoint to probata-db, not this separate casebible-pg container. This target''s 8 rows are the retained migration snapshot; current target refresh is unverified.', ''),
    ('llm_eval', 'tracked_model', 'c5f8b726f02984ff0e7caf0b0322e284', 'other', 'historical', 'Tracked-model rows in the 2026-08-27 Case Bible database snapshot; live row count 0.', 'AgentOS Case Bible snapshot migration, 2026-08-27; live llm-probe writes to probata-db.casebible', 'ops.migration_log records this relation copied from agentos-db.casebible on 2026-08-27. Live Coolify llm-probe points to probata-db.casebible at host 100.91.190.107:5432; Docker maps that endpoint to probata-db, not this separate casebible-pg container. This target''s row count is 0; current target refresh is unverified.', ''),
    ('working', 'context_record', '6e8f494bbcfd5dba2738700b86a76557', 'working', 'historical', '1,741 legacy context rows retained in the 2026-08-27 Case Bible migration snapshot; this does not assert a row-for-row replacement.', 'AI/AgentOS Case Bible snapshot migration, 2026-08-25 and 2026-08-27', 'ops.migration_log records count/hash-verified copies on 2026-08-25 and 2026-08-27. Later Probata decisions/ADR-0053 and 2026-08-23 ingestion readiness move new chat ingestion to the chat schema. Live probata-db.platform has context_record=0, chat_conversation=0, chat_message=0, and context_record_event=0. Older drain code still references this relation, so it is not proven safe to retire and no row-level replacement is asserted. These 1,741 rows are the verified older migration snapshot, not proof of current ingest.', '');

CREATE TABLE IF NOT EXISTS raw_duck.catalog_registry_classification_audit_20261006 (
    batch_id text NOT NULL,
    object_schema text NOT NULL,
    object_name text NOT NULL,
    prior_payload jsonb NOT NULL,
    proposed_payload jsonb NOT NULL,
    source_evidence text NOT NULL,
    applied_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (batch_id, object_schema, object_name)
);

INSERT INTO raw_duck.catalog_registry (
    object_schema, object_name, object_type, kind, covers, as_of, status,
    superseded_by, made_by, evidence, est_rows, size, moved_from
)
SELECT
    'raw_duck', 'catalog_registry_classification_audit_20261006', 'table', 'audit',
    'Before/after JSON snapshots and source evidence for the 2026-10-06 registry-classification repair.',
    '2026-10-06', 'current', '',
    'modules/Consignatio/casebible/tools/catalog_registry_classify_20261006.sql',
    'Created by the guarded registry-classification repair; no rows are written outside its reviewed batch.',
    0, NULL, ''
WHERE NOT EXISTS (
    SELECT 1 FROM raw_duck.catalog_registry
    WHERE object_schema='raw_duck' AND object_name='catalog_registry_classification_audit_20261006'
);

DO $$
DECLARE
    bad_rows integer;
BEGIN
    SELECT count(*) INTO bad_rows
    FROM registry_classification_20261006 d
    LEFT JOIN raw_duck.catalog_registry g
      ON g.object_schema=d.object_schema AND g.object_name=d.object_name
    WHERE g.object_name IS NULL
       OR NOT (
            (g.status='unknown' AND md5(to_jsonb(g)::text)=d.expected_md5)
            OR EXISTS (
                SELECT 1
                FROM raw_duck.catalog_registry_classification_audit_20261006 a
                WHERE a.batch_id='catalog-registry-classify-20261006-v2'
                  AND a.object_schema=d.object_schema
                  AND a.object_name=d.object_name
                  AND a.proposed_payload=to_jsonb(g)
            )
       );
    IF bad_rows <> 0 THEN
        RAISE EXCEPTION 'registry classification precondition failed for % reviewed rows; no repair applied', bad_rows;
    END IF;
END
$$;

WITH locked_rows AS MATERIALIZED (
    SELECT g.ctid AS row_tid, to_jsonb(g) AS prior_payload, d.*
    FROM raw_duck.catalog_registry g
    JOIN registry_classification_20261006 d
      ON d.object_schema=g.object_schema AND d.object_name=g.object_name
    WHERE g.status='unknown'
      AND md5(to_jsonb(g)::text)=d.expected_md5
    FOR UPDATE OF g
), saved AS (
    INSERT INTO raw_duck.catalog_registry_classification_audit_20261006 (
        batch_id, object_schema, object_name, prior_payload, proposed_payload, source_evidence
    )
    SELECT
        'catalog-registry-classify-20261006-v2', object_schema, object_name, prior_payload,
        prior_payload || jsonb_build_object(
            'kind', kind, 'status', target_status,
            'covers', covers, 'made_by', made_by, 'evidence', evidence,
            'superseded_by', superseded_by
        ), evidence
    FROM locked_rows
    ON CONFLICT (batch_id, object_schema, object_name) DO NOTHING
    RETURNING object_schema, object_name, prior_payload
)
UPDATE raw_duck.catalog_registry g
SET kind=d.kind,
    status=d.target_status,
    covers=d.covers,
    made_by=d.made_by,
    evidence=d.evidence,
    superseded_by=d.superseded_by
FROM registry_classification_20261006 d
JOIN saved s USING (object_schema, object_name)
WHERE g.object_schema=d.object_schema
  AND g.object_name=d.object_name
  AND to_jsonb(g)=s.prior_payload;

DO $$
DECLARE
    missing_audit integer;
BEGIN
    SELECT count(*) INTO missing_audit
    FROM registry_classification_20261006 d
    LEFT JOIN raw_duck.catalog_registry_classification_audit_20261006 a
      ON a.batch_id='catalog-registry-classify-20261006-v2'
     AND a.object_schema=d.object_schema
     AND a.object_name=d.object_name
    LEFT JOIN raw_duck.catalog_registry g
      ON g.object_schema=d.object_schema
     AND g.object_name=d.object_name
    WHERE a.object_name IS NULL
       OR g.object_name IS NULL
       OR a.proposed_payload<>to_jsonb(g);
    IF missing_audit <> 0 THEN
        RAISE EXCEPTION 'registry classification audit is incomplete for % rows; transaction rolled back', missing_audit;
    END IF;
END
$$;

SELECT status, count(*) AS registry_rows
FROM raw_duck.catalog_registry
GROUP BY status
ORDER BY status;

COMMIT;
