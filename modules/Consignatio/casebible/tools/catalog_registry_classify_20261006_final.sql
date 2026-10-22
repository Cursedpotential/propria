-- Case Bible catalog-registry classification repair (five-scope-and-audit).
-- Byline: Codex · GPT-6 · 2026-10-06; owner-authorized bounded repair.
-- Read-only evidence source: live casebible.raw_duck.catalog_registry on ovh-files, 2026-10-06.
-- This proposed SQL is for the parent-owned Temporal Activity; it has not been applied.
-- It snapshots complete prior rows and applies only 5 exact reviewed row digests.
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
    ('analysis', 'human_label_gold', 'e9bbe5959c41037e4eedd0f6f6c3500c', 'reference', 'historical', '1,918 label rows preserved in the migrated Case Bible snapshot; label accuracy and canonical ground-truth authority are unverified.', 'ops.migration_log: count+md5_row_hash copy from ai on 2026-08-25 and consolidation from agentos-db:5432/casebible on 2026-08-27', 'Live ops.migration_log verifies 1,918 rows by count+md5_row_hash from ai on 2026-08-25 (note: ''labels empty; not ground truth'') and the owner-directed 2026-08-27 consolidation. The live relation comment conflicts by calling these owner ground-truth labels. D-152''s 2026-09-07 keep-set establishes preservation only. Classify this relation as a historical migrated snapshot; do not infer label accuracy, canonical status, or that the labels are actually ground truth.', ''),
    ('ops', 'secret_access', '48c0c5064c9235b5aa0a885f4d72870e', 'audit', 'unverified', 'Three rows in the relation described by its table comment as a secret-access log; origin, active writer, and operational meaning beyond that comment are unverified.', 'Live ops.secret_access relation comment and DDL; migration provenance not found', 'Read-only DDL inspection found columns id, name, by_role, at, and app; the relation comment says ''secret access log (3)''. No migration_log row proves this relation was copied, and no whole-monorepo application writer/caller was found. Row values were not read. Classify the evidenced audit-log shape while retaining uncertainty about origin, event semantics, and current writers.', ''),
    ('r2', 'nexus', '4f86ac747b867037ea0f7df6cb5d391e', 'storage', 'current', 'Whole-bucket inventory metadata: complete R2 listing recorded 2026-10-06 local time with 14 listed objects; no object content or ownership claim.', 'raw_duck.bucket_inventory_current_receipts generation d399ba745da56c7b45a3f0637b8f64d2b2a2e4c317979ab8b0f7f752535a8b97', 'The live whole_bucket receipt is complete, generation d399ba745da56c7b45a3f0637b8f64d2b2a2e4c317979ab8b0f7f752535a8b97, listed 2026-10-07 00:23:36 UTC (2026-10-06 20:23 EDT), with 14 objects. This classifies current inventory metadata only, not bytes, contents, access, or ownership.', ''),
    ('r2', 'photos', '868ba49803ed07152ce2c8d4915552a8', 'storage', 'current', 'Whole-bucket inventory metadata: complete R2 listing recorded 2026-10-06 local time with 49 listed objects; no object content or ownership claim.', 'raw_duck.bucket_inventory_current_receipts generation f136ac8a84b6b22dd174c19b2f254c4923445904cf91df35f978757070ca76b0', 'The live whole_bucket receipt is complete, generation f136ac8a84b6b22dd174c19b2f254c4923445904cf91df35f978757070ca76b0, listed 2026-10-07 00:23:36 UTC (2026-10-06 20:23 EDT), with 49 objects. This classifies current inventory metadata only, not bytes, contents, access, or ownership.', ''),
    ('r2', 'r2-explorer-bucket', 'abab22f136cb5c806148d4ed802fe927', 'storage', 'current', 'Whole-bucket inventory metadata: complete empty R2 listing recorded 2026-10-06 local time; zero listed objects in this generation, no content or ownership claim.', 'raw_duck.bucket_inventory_current_receipts generation 0e31363be115e96987623cb195554947b557bddd81f9f25d054f069bd89fb622', 'The live whole_bucket receipt is empty, generation 0e31363be115e96987623cb195554947b557bddd81f9f25d054f069bd89fb622, listed 2026-10-07 00:23:37 UTC (2026-10-06 20:23 EDT), with zero objects. This classifies the current empty inventory observation only, not bucket ownership or contents outside the completed listing scope.', '');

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
    'modules/Consignatio/casebible/tools/catalog_registry_classify_20261006_final.sql',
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
                WHERE a.batch_id='catalog-registry-classify-20261006-final-v1'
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
        'catalog-registry-classify-20261006-final-v1', object_schema, object_name, prior_payload,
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
      ON a.batch_id='catalog-registry-classify-20261006-final-v1'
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
