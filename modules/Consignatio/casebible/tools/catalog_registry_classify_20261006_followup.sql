-- Case Bible catalog-registry classification repair (nine-historical-snapshots).
-- Byline: Codex · GPT-6 · 2026-10-06; owner-authorized bounded repair.
-- Read-only evidence source: live casebible.raw_duck.catalog_registry on ovh-files, 2026-10-06.
-- This proposed SQL is for the parent-owned Temporal Activity; it has not been applied.
-- It snapshots complete prior rows and applies only 9 exact reviewed row digests.
-- It preserves every target row's existing as_of value; review date is not a data-freshness assertion.

BEGIN;
SET LOCAL lock_timeout = '15s';
SET LOCAL statement_timeout = '120s';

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
    ('knowledge', 'evidence_contents', '0ef2070b66321441eb936f24933e273b', 'other', 'historical', 'Evidence knowledge-content rows retained in the 2026-08-27 Case Bible snapshot; 24-row source set, latest row updated_at 2026-06-25 UTC.', 'AgentOS Case Bible migration, 2026-08-27; later copied to Probata platform', 'ops.migration_log documents the 24-row AgentOS Case Bible source copy on 2026-08-27. The live row max(updated_at) is 2026-06-25 18:57:23 UTC. Probata''s 2026-09-06 live-change register records knowledge.* in platform and the 2026-09-07 rebuild record preserves its count. Whole-monorepo code search found no current direct reader of this relation. This labels the retained migration snapshot; timestamps may not be maintained by every writer.', ''),
    ('knowledge', 'legal_contents', '54ae6ef28ed81bcee76e4f050dc82c2b', 'other', 'historical', 'Legal knowledge-content rows retained in the 2026-08-27 Case Bible snapshot; 2-row source set, latest row updated_at 2026-08-11 UTC.', 'AgentOS Case Bible migration, 2026-08-27; later copied to Probata platform', 'ops.migration_log records the 2-row AgentOS Case Bible source copy on 2026-08-27; live row max(updated_at) is 2026-08-11 07:57:31 UTC. Probata''s 2026-09-06 live-change register records knowledge.* in platform. Whole-monorepo source search found no current direct reader of this relation. This describes the retained snapshot, not authority or current refresh; timestamps may not be maintained by every writer.', ''),
    ('knowledge', 'personal_history_contents', '7fb78f00842a60cb95794c2222a20845', 'other', 'historical', 'Personal-history knowledge-content row retained in the 2026-08-27 Case Bible snapshot; updated_at 2026-08-11 UTC.', 'AgentOS Case Bible migration, 2026-08-27; later copied to Probata platform', 'ops.migration_log records the one-row AgentOS Case Bible source copy on 2026-08-27; row updated_at is 2026-08-11 07:57:38 UTC. Probata''s 2026-09-06 live-change register records knowledge.* in platform. Whole-monorepo code search found no current direct reader of this relation. This describes the retained snapshot, not authority or current refresh; timestamps may not be maintained by every writer.', ''),
    ('knowledge', 'relationship_timeline_contents', 'e5f68cedfb1bbdfdb2f34c7b75ebe21a', 'other', 'historical', 'Relationship-timeline knowledge-content row retained in the 2026-08-27 Case Bible snapshot.', 'AgentOS Case Bible migration, 2026-08-27; later copied to Probata platform', 'ops.migration_log records the one-row AgentOS Case Bible source copy on 2026-08-27; row updated_at is 2026-08-11 07:57:46 UTC. Probata''s 2026-09-06 live-change register records knowledge.* in platform. Whole-monorepo source search found no current direct reader of this relation. This describes the retained snapshot, not authority or current refresh; timestamps may not be maintained by every writer.', ''),
    ('media', 'enrichment', '657ebc0be7b8357836d76328eeacb223', 'other', 'historical', '15,252 model-derived media metadata rows retained in the 2026-08-27 Case Bible snapshot; latest row ts 2026-06-25 UTC.', 'PG16-origin/AgentOS Case Bible migration; later copied to Probata platform', 'ops.migration_log records the 2026-08-27 source copy; max(ts) is 2026-06-25 15:24:58 UTC. Probata''s 2026-09-06 live-change register includes media.enrichment in platform, and D-152 records count preservation through the 2026-09-07 rebuild. The Case Bible exporter queries this table, but no deployed/current refresh writer was found. Historical snapshot status does not establish validity or freshness; ts may not be maintained by all writers.', ''),
    ('media', 'faces', '9782722ba314eaa3aa121f8885cf15dc', 'other', 'historical', '6,911 derived face rows retained in the 2026-08-27 Case Bible snapshot; latest row ts 2026-06-19 UTC.', 'PG16-origin/AgentOS Case Bible migration; later copied to Probata platform', 'ops.migration_log records the 2026-08-27 source copy; max(ts) is 2026-06-19 15:26:16 UTC. Probata''s 2026-09-06 live-change register includes media.faces in platform, and D-152 records the media keep-set through the 2026-09-07 rebuild. Whole-monorepo source search found no current direct reader of this relation. Current refresh and derived-row accuracy are unverified; ts may not be maintained by all writers.', ''),
    ('media', 'faces_scanned', '3d2b86fffe4b2360ff5c76b8ad864803', 'other', 'historical', '7,121 face-scan tracking rows retained in the 2026-08-27 Case Bible snapshot; latest row ts 2026-06-19 UTC.', 'PG16-origin/AgentOS Case Bible migration; later copied to Probata platform', 'ops.migration_log records the 2026-08-27 source copy; max(ts) is 2026-06-19 15:26:17 UTC. Probata''s 2026-09-06 live-change register includes media.faces_scanned in platform, and D-152 records the media keep-set through the 2026-09-07 rebuild. The Case Bible exporter queries this table, but no deployed/current refresh writer was found; scan completeness is unverified and ts may not be maintained by all writers.', ''),
    ('media', 'photos', '93882993aae89d0c17a009ae7f5a45f4', 'other', 'historical', '7,121 photo metadata rows retained in the 2026-08-27 Case Bible snapshot; latest row ts 2026-06-19 UTC.', 'PG16-origin/AgentOS Case Bible migration; later copied to Probata platform', 'ops.migration_log records the 2026-08-27 source copy; max(ts) is 2026-06-19 10:55:32 UTC. Probata''s 2026-09-06 live-change register includes media.photos in platform, and D-152 records the media keep-set through the 2026-09-07 rebuild. The Case Bible exporter queries this table, but no deployed/current refresh writer was found. This does not establish whole-library coverage or source-object availability; ts may not be maintained by all writers.', ''),
    ('media', 'screenshots', 'd597e5acbaceceeeb4982c3736efe7fc', 'other', 'historical', '3,113 screenshot metadata rows retained in the 2026-08-27 Case Bible snapshot; latest row ts 2026-06-20 UTC.', 'PG16-origin/AgentOS Case Bible migration; later copied to Probata platform', 'ops.migration_log records the 2026-08-27 source copy; max(ts) is 2026-06-20 07:12:11 UTC. Probata''s 2026-09-06 live-change register includes media.screenshots in platform, and D-152 records the media keep-set through the 2026-09-07 rebuild. The Case Bible exporter queries this table, but no deployed/current refresh writer was found. This does not establish whole-library coverage or source-object availability; ts may not be maintained by all writers.', '');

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
    'modules/Consignatio/casebible/tools/catalog_registry_classify_20261006_followup.sql',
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
                WHERE a.batch_id='catalog-registry-classify-20261006-followup-v1'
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
        'catalog-registry-classify-20261006-followup-v1', object_schema, object_name, prior_payload,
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
      ON a.batch_id='catalog-registry-classify-20261006-followup-v1'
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
