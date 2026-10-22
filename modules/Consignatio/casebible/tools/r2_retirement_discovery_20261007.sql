-- Byline: Codex GPT-6 2026-10-07.
-- Reconcile all current R2 objects to recorded hashes and current B2 versions without reading payloads.
-- Inputs: whole-bucket current inventories, existing proof/bridge and preservation ledger.
-- Output: CSV source occurrences with hash coverage and exact historical transport candidates.
-- Side effects: none in the database; caller retains stdout as a private discovery artifact.
-- Pick this read-only discovery over migration SQL when determining remaining preservation work.
COPY (
WITH b2 AS MATERIALIZED (
 SELECT key,size,lower(sha1) sha1,object_version_id FROM raw_duck.bucket_objects_current
 WHERE provider='b2' AND bucket='salem-data'
), hashes AS MATERIALIZED (
 SELECT DISTINCT ON (sha1,size) sha1,size,key,object_version_id FROM b2
 WHERE sha1 ~ '^[0-9a-f]{40}$' ORDER BY sha1,size,key,object_version_id
), ledger AS MATERIALIZED (
 SELECT source_bucket,source_path,
 min(coalesce(payload->>'source_sha1',payload#>>'{source_hashes,sha1}')) sha1,
 min(payload->>'dest_key') dest_key,
 count(DISTINCT coalesce(payload->>'source_sha1',payload#>>'{source_hashes,sha1}')) hash_count
 FROM raw_duck.r2_candidate_preservation_20260920
 WHERE source_bucket IN ('casebible-hash-ledger','casebible-lakehouse','casebible-quarantine','casebible-raw','casebible-sorted','nexus','photos','milvus-memsearch','r2-explorer-bucket')
 GROUP BY source_bucket,source_path
), sources AS MATERIALIZED (
 SELECT r.bucket,r.key,r.size,r.md5,r.modtime,r.listed_at,r.object_version_id,
 p.status historical_status,
 (p.key IS NOT NULL AND (p.size<>r.size OR p.md5 IS DISTINCT FROM r.md5)) proof_metadata_conflict,
 CASE WHEN p.size=r.size AND p.md5 IS NOT DISTINCT FROM r.md5 THEN lower(coalesce(p.r2_sha1,p.bridged_sha1)) END proof_sha1,
 lower(l.sha1) ledger_sha1,l.hash_count,l.dest_key ledger_dest_key,
 lower(br.sha1) bridge_sha1
 FROM raw_duck.bucket_objects_current r
 LEFT JOIN raw_duck.r2_b2_proof_20261002 p ON p.bucket=r.bucket AND p.key=r.key
 LEFT JOIN raw_duck.md5_sha1_bridge_20261002 br ON br.md5=r.md5 AND br.size=r.size
 LEFT JOIN ledger l ON l.source_bucket=r.bucket AND l.source_path=r.key
 WHERE r.provider='r2'
), linked AS (
 SELECT s.*,h.key hash_b2_key,h.object_version_id hash_b2_version,
 coalesce(d.key,t.key,i.key) transport_b2_key,
 coalesce(d.object_version_id,t.object_version_id,i.object_version_id) transport_b2_version,
 coalesce(d.size,t.size,i.size) transport_size
 FROM sources s
 LEFT JOIN hashes h ON h.sha1=coalesce(s.ledger_sha1,s.proof_sha1,s.bridge_sha1) AND h.size=s.size
 LEFT JOIN b2 d ON d.key='consignatio/intake/raw-dedupe/v1/source-buckets/'||s.bucket||'/'||s.key
 LEFT JOIN b2 t ON t.key='consignatio/vault/v1/_from-r2-20261001/'||s.bucket||'/'||s.key
 LEFT JOIN b2 i ON i.key=s.ledger_dest_key
)
SELECT *,
 CASE WHEN proof_metadata_conflict OR hash_count>1 OR (ledger_sha1 IS NOT NULL AND proof_sha1 IS NOT NULL AND ledger_sha1<>proof_sha1)
 THEN 'conflicting_recorded_metadata_or_hash'
 WHEN size=0 THEN 'zero_byte_occurrence_metadata_requires_preservation'
 WHEN hash_b2_key IS NOT NULL AND hash_b2_version IS NOT NULL THEN 'recorded_source_hash_matches_current_b2_version_source_pin_unverified'
 WHEN transport_b2_key IS NOT NULL AND transport_size=size THEN 'transport_path_size_candidate_only'
 WHEN transport_b2_key IS NOT NULL THEN 'transport_path_size_conflict'
 WHEN coalesce(ledger_sha1,proof_sha1,bridge_sha1) IS NOT NULL THEN 'recorded_source_hash_no_current_b2_match'
 ELSE 'source_hash_unknown_no_transport_candidate' END discovery_class
FROM linked
) TO STDOUT WITH (FORMAT CSV,HEADER TRUE);
