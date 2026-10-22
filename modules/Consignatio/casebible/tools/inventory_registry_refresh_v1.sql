-- Refresh existing current inventory registry dates from verified selected receipts.
-- Inputs: bucket_listing_receipts and already-classified catalog_registry rows.
-- Outputs: before/after routing receipt. Effects: UPDATE as_of/made_by/evidence only;
-- transaction-local snapshots, no relation registration, raw/history changes or rebuild.
-- Choose after verified inventory loading; daily coverage invokes this same producer.
-- Byline: Codex GPT-6, 2026-10-06.
\set ON_ERROR_STOP 1
BEGIN;
SET LOCAL statement_timeout='30s';
SET LOCAL lock_timeout='10s';
SELECT pg_advisory_xact_lock(81020261006);
CREATE TEMP TABLE inventory_freshness_selected ON COMMIT DROP AS
 SELECT DISTINCT ON(provider,bucket) * FROM raw_duck.bucket_listing_receipts
 WHERE scope='whole_bucket' AND status IN ('complete','empty','legacy_unverified')
 ORDER BY provider,bucket,(status IN ('complete','empty')) DESC,listed_at DESC;
DO $guard$ BEGIN
 IF NOT EXISTS(SELECT 1 FROM inventory_freshness_selected)
 OR EXISTS(SELECT 1 FROM inventory_freshness_selected WHERE status NOT IN ('complete','empty')
           OR raw_sha256 IS NULL OR raw_bytes IS NULL) THEN
  RAISE EXCEPTION 'Registry freshness requires verified complete/empty current whole-bucket receipts';
 END IF;
 IF EXISTS(SELECT 1 FROM raw_duck.bucket_objects_current o
           WHERE NOT EXISTS(SELECT 1 FROM inventory_freshness_selected r
             WHERE r.provider=o.provider AND r.bucket=o.bucket AND r.listed_at=o.listed_at)) THEN
  RAISE EXCEPTION 'Current object view disagrees with selected receipt generation';
 END IF;
END $guard$;
CREATE TEMP TABLE inventory_freshness_before ON COMMIT DROP AS
 SELECT * FROM raw_duck.catalog_registry;
WITH observations AS (
 SELECT provider,bucket,listed_at,
  jsonb_build_object('generation_id',generation_id,'status',status,'scope',scope,
   'listed_at',listed_at,'objects',object_count,'bytes',object_bytes,
   'raw_sha256',raw_sha256,'raw_bytes',raw_bytes) proof
 FROM inventory_freshness_selected
), summary AS (
 SELECT to_char(min(listed_at) AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"') || ' .. ' ||
        to_char(max(listed_at) AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"') AS as_of,
        jsonb_build_object('observation_range_only',true,'scopes',
          jsonb_agg(jsonb_build_object('provider',provider,'bucket',bucket,'receipt',proof)
                    ORDER BY provider,bucket)) proof FROM observations
), sources AS (
 SELECT provider object_schema,bucket object_name,
        to_char(listed_at AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"') as_of,proof FROM observations
 UNION ALL
 SELECT 'raw_duck',name,s.as_of,s.proof FROM summary s
 CROSS JOIN unnest(ARRAY['bucket_objects','bucket_objects_current',
                        'bucket_listing_receipts','bucket_inventory_current_receipts']) name
)
UPDATE raw_duck.catalog_registry g SET as_of=s.as_of,
 made_by=CASE WHEN position('inventory_refresh_20261006.py' IN coalesce(g.made_by,''))>0 THEN g.made_by
   ELSE concat_ws(' | ',nullif(g.made_by,''),'inventory_refresh_20261006.py') END,
 evidence=regexp_replace(coalesce(g.evidence,''),chr(10)||'\[inventory-refresh-v1\] [^\n]*','','g') ||
   chr(10)||'[inventory-refresh-v1] '||s.proof::text
FROM sources s WHERE g.status='current' AND g.object_schema=s.object_schema AND g.object_name=s.object_name;
DO $guard$ BEGIN
 IF EXISTS(
  (SELECT to_jsonb(g)-ARRAY['as_of','made_by','evidence'] FROM raw_duck.catalog_registry g
   EXCEPT SELECT to_jsonb(g)-ARRAY['as_of','made_by','evidence'] FROM inventory_freshness_before g)
  UNION ALL
  (SELECT to_jsonb(g)-ARRAY['as_of','made_by','evidence'] FROM inventory_freshness_before g
   EXCEPT SELECT to_jsonb(g)-ARRAY['as_of','made_by','evidence'] FROM raw_duck.catalog_registry g)
 ) OR EXISTS(SELECT 1 FROM inventory_freshness_before b JOIN raw_duck.catalog_registry g
  USING(object_schema,object_name) WHERE b.status<>'current' AND to_jsonb(b) IS DISTINCT FROM to_jsonb(g)) THEN
  RAISE EXCEPTION 'Freshness update changed protected registry metadata/history';
 END IF;
END $guard$;
SELECT json_build_object('as_of_basis','actual selected listing observation timestamps',
 'selected_scopes',(SELECT count(*) FROM inventory_freshness_selected),
 'changed_rows',count(*),'rows',coalesce(json_agg(json_build_object('schema',g.object_schema,
 'name',g.object_name,'before_as_of',b.as_of,'after_as_of',g.as_of,'status',g.status)
 ORDER BY g.object_schema,g.object_name),'[]'::json))
FROM raw_duck.catalog_registry g JOIN inventory_freshness_before b USING(object_schema,object_name)
WHERE to_jsonb(g) IS DISTINCT FROM to_jsonb(b);
COMMIT;
