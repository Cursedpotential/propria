-- Reconcile recorded cloud occurrences through retained migration mappings to current B2 objects.
-- Inputs: source_occurrences, vault_copy_manifest_v6, current complete B2 inventory.
-- Output: bounded summary and all unresolved recorded positive-size cloud identities.
-- Effects: read-only SQL; this is mapping/presence proof, not source-body or format validation.
-- Choose for renamed historical B2 paths, rather than treating stale source b2_key values as losses.
-- Byline: Codex GPT-6 2026-10-07.
WITH scope AS MATERIALIZED (
 SELECT s.* FROM raw_duck.source_occurrences s
 WHERE (source='onedrive' OR source LIKE 'gdrive/%') AND size>0
 AND path !~* '(^|/)(site-packages|node_modules|installer_files|flet_env|venv|[.]venv|__pycache__|[.]git)(/|$)'
 AND path !~* '[.]dll$'
), wanted AS MATERIALIZED (
 SELECT DISTINCT b2_key,size FROM scope WHERE b2_key IS NOT NULL
), mapped AS MATERIALIZED (
 SELECT c.canonical_key,c.size,count(*) AS mapping_count,
 count(*) FILTER(WHERE b.key IS NOT NULL AND b.size=c.size) AS current_size_matches,
 min(b.key) FILTER(WHERE b.key IS NOT NULL AND b.size=c.size) AS current_example_key
 FROM raw_duck.vault_copy_manifest_v6 c JOIN wanted w ON c.canonical_key=w.b2_key AND c.size=w.size
 LEFT JOIN raw_duck.bucket_objects_current b ON b.provider='b2' AND b.bucket='salem-data' AND b.key=c.dest_key
 GROUP BY c.canonical_key,c.size
), compared AS MATERIALIZED (
 SELECT s.source,s.scope,s.path,s.size,s.source_id,s.native_hash_kind,s.native_hash,s.md5,s.b2_key,s.integrity_status,
 m.mapping_count,m.current_size_matches,m.current_example_key,
 CASE WHEN coalesce(s.integrity_status,'') IN('moved_to_quarantine','zero_filled','all_zero') THEN 'damaged_source_needs_recovery'
 WHEN d.key IS NOT NULL AND d.size=s.size THEN 'original_mapping_present_size'
 WHEN m.current_size_matches>0 THEN 'migrated_mapping_present_size'
 WHEN m.mapping_count>0 THEN 'migration_target_unresolved'
 ELSE 'no_current_mapping_proof' END AS coverage_state
 FROM scope s LEFT JOIN mapped m ON m.canonical_key=s.b2_key AND m.size=s.size
 LEFT JOIN raw_duck.bucket_objects_current d ON d.provider='b2' AND d.bucket='salem-data' AND d.key=s.b2_key
)
SELECT json_build_object('byline','Codex GPT-6 2026-10-07','observed_at',now(),
 'limits','Recorded cloud occurrences only; historical migration identity and current destination size; no fresh cloud source read or body/format proof.',
 'summary',(SELECT json_agg(z) FROM(SELECT source,coverage_state,count(*) AS count,sum(size) AS bytes FROM compared GROUP BY source,coverage_state ORDER BY 1,2)z),
 'pending_count',(SELECT count(*) FROM compared WHERE coverage_state NOT IN('original_mapping_present_size','migrated_mapping_present_size')),
 'pending_rows',(SELECT json_agg(z) FROM(SELECT * FROM compared WHERE coverage_state NOT IN('original_mapping_present_size','migrated_mapping_present_size') ORDER BY source,path)z),
 'B2_receipt',(SELECT row_to_json(z) FROM(SELECT provider,bucket,listed_at,generation_id,status,object_count,object_bytes,raw_sha256 FROM raw_duck.bucket_inventory_current_receipts WHERE provider='b2' AND bucket='salem-data')z));
