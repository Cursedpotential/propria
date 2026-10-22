-- Compare every recorded D occurrence with current B2 using retained cryptographic evidence.
-- Inputs: drive_objects_current, source_occurrences, accepted bridges and full-stream hash receipts.
-- Outputs: JSON summary and unresolved occurrence rows on stdout; temporary relations only.
-- Side effects: no persistent database or source-file writes. Choose over the old name/size fallback comparison.
-- Byline: Codex · GPT-6 · 2026-10-06.
\set ON_ERROR_STOP 1
-- PostgreSQL needs a writable transaction to create session-local temporary tables.
-- Every created relation is TEMP and the final ROLLBACK discards all temporary state.
BEGIN ISOLATION LEVEL REPEATABLE READ;
SET LOCAL statement_timeout='120s';
SET LOCAL lock_timeout='5s';
SET LOCAL enable_nestloop=off;
SET LOCAL max_parallel_workers_per_gather=0;
SET LOCAL work_mem='128MB';

CREATE TEMP TABLE generations AS
SELECT (SELECT max(listed_at) FROM raw_duck.drive_objects_current WHERE drive='D:') d_generation,
       (SELECT max(listed_at) FROM raw_duck.bucket_objects_current WHERE provider='b2' AND bucket='salem-data') b2_generation;

CREATE TEMP TABLE d AS SELECT o.*,
 CASE WHEN starts_with(rel_path,'Backup/') THEN 'D-Backup'
      WHEN position('/' in rel_path)=0 THEN 'D-root' ELSE 'D-other-directories' END scope,
 CASE WHEN starts_with(rel_path,'Backup/') THEN 'local/D-Backup'
      WHEN position('/' in rel_path)=0 THEN 'local/D-root' END source,
 CASE WHEN starts_with(rel_path,'Backup/_quarantine_zero_filled/') THEN substr(rel_path,length('Backup/_quarantine_zero_filled/')+1)
      WHEN starts_with(rel_path,'Backup/') THEN substr(rel_path,length('Backup/')+1) ELSE rel_path END origin_path
FROM raw_duck.drive_objects_current o WHERE drive='D:';
ANALYZE d;

CREATE TEMP TABLE occ AS
SELECT source,path,size,
 CASE WHEN count(DISTINCT lower(md5))=1 THEN min(lower(md5)) END md5,
 CASE WHEN count(DISTINCT lower(native_hash)) FILTER(WHERE native_hash_kind='sha256')=1
      THEN min(lower(native_hash)) FILTER(WHERE native_hash_kind='sha256') END sha256,
 CASE WHEN count(DISTINCT modtime)=1 THEN min(modtime) END hash_observation_mtime,
 bool_or(integrity_status='moved_to_quarantine' AND integrity_reason='all_zero_payload') quarantined,
 CASE WHEN count(DISTINCT metadata->>'quarantined_to')=1 THEN min(metadata->>'quarantined_to') END quarantined_to,
 count(*) source_occurrence_count
FROM raw_duck.source_occurrences WHERE source IN('local/D-Backup','local/D-root')
GROUP BY source,path,size;
ANALYZE occ;

CREATE TEMP TABLE b2 AS
WITH observed AS (
 SELECT lower(sha1) sha1,size,key FROM raw_duck.bucket_objects_current
 WHERE provider='b2' AND bucket='salem-data' AND sha1 ~* '^[0-9a-f]{40}$'
 UNION ALL
 SELECT lower(p.payload->'verified'->>'sha1'),b.size,b.key
 FROM raw_duck.r2_candidate_preservation_20260920 p
 JOIN raw_duck.bucket_objects_current b ON b.provider='b2' AND b.bucket='salem-data'
   AND b.key=p.payload->>'dest_key' AND b.size=(p.payload->'verified'->>'size')::bigint
   AND b.object_version_id=p.payload->>'b2_object_version_id'
 WHERE p.preservation_action='preserved_immutable_verified'
   AND p.payload->>'hash_observation_kind'='full_stream_b2_version_bound'
   AND p.payload->'verified'->>'sha1' ~* '^[0-9a-f]{40}$'
 UNION ALL
 SELECT lower(h.sha1),b.size,b.key
 FROM raw_duck.hash_pass_20261001 h
 JOIN raw_duck.bucket_objects_current b ON b.provider='b2' AND b.bucket='salem-data'
   AND b.key=h.object_key AND b.size=h.size_read
   AND b.object_version_id=h.object_version_id
 WHERE h.status='ok' AND h.size_read=h.size_expected AND coalesce(h.err,'')=''
   AND h.version_verified_at IS NOT NULL AND coalesce(h.version_verification_ref,'')<>''
   AND h.sha1 ~* '^[0-9a-f]{40}$'
)
SELECT sha1,size,min(key) b2_key FROM observed GROUP BY sha1,size;
CREATE INDEX ON b2(sha1,size);
ANALYZE b2;

CREATE TEMP TABLE md5_bridge AS
WITH pairs AS (
 SELECT lower(md5) md5,size,lower(sha1) sha1,'raw_duck.md5_sha1_bridge_20261002' evidence FROM raw_duck.md5_sha1_bridge_20261002
 UNION ALL
 SELECT lower(md5),size_read,lower(sha1),'raw_duck.hash_pass_20261001' FROM raw_duck.hash_pass_20261001
 WHERE status='ok' AND size_read=size_expected AND coalesce(err,'')='' AND md5 ~* '^[0-9a-f]{32}$' AND sha1 ~* '^[0-9a-f]{40}$'
)
SELECT md5,size,min(sha1) sha1,string_agg(DISTINCT evidence,',') evidence FROM pairs
GROUP BY md5,size HAVING count(DISTINCT sha1)=1;
ANALYZE md5_bridge;

CREATE TEMP TABLE sha256_bridge AS
WITH pairs AS (
 SELECT lower(sha256) sha256,size_read size,lower(sha1) sha1,'raw_duck.hash_pass_20261001' evidence FROM raw_duck.hash_pass_20261001
 WHERE status='ok' AND size_read=size_expected AND coalesce(err,'')='' AND sha256 ~* '^[0-9a-f]{64}$' AND sha1 ~* '^[0-9a-f]{40}$'
 UNION ALL
 SELECT lower(r2_sha256),size,lower(r2_sha1),'raw_duck.r2_b2_proof_20261002 full-stream hashes' FROM raw_duck.r2_b2_proof_20261002
 WHERE r2_sha256 ~* '^[0-9a-f]{64}$' AND r2_sha1 ~* '^[0-9a-f]{40}$'
 UNION ALL
 SELECT payload->'verified'->>'sha256',(payload->'verified'->>'size')::bigint,payload->'verified'->>'sha1',
        'raw_duck.r2_candidate_preservation_20260920:'||occurrence_id
 FROM raw_duck.r2_candidate_preservation_20260920
 WHERE preservation_action='preserved_immutable_verified' AND occurrence_id LIKE 'r2-preservation-20261006:%'
)
SELECT sha256,size,min(sha1) sha1,string_agg(DISTINCT evidence,',') evidence FROM pairs
GROUP BY sha256,size HAVING count(DISTINCT sha1)=1;
ANALYZE sha256_bridge;

CREATE TEMP TABLE result AS
SELECT d.rel_path,d.size,d.scope,d.mtime,d.error,o.md5,o.sha256,o.hash_observation_mtime,
 o.source_occurrence_count,m.sha1 md5_bridged_sha1,s.sha1 sha256_bridged_sha1,
 coalesce(bs.b2_key,bm.b2_key) b2_key,coalesce(s.evidence,m.evidence) hash_evidence,
 CASE WHEN d.error IS NOT NULL THEN 'unreadable'
 WHEN starts_with(d.rel_path,'Backup/_quarantine_zero_filled/') THEN
   CASE WHEN o.quarantined AND replace(o.quarantined_to,chr(92),'/')='D:/'||d.rel_path THEN 'quarantined_all_zero' ELSE 'quarantine_mapping_unverified' END
 WHEN d.size=0 THEN 'zero_byte'
 WHEN m.sha1 IS NOT NULL AND s.sha1 IS NOT NULL AND m.sha1<>s.sha1 THEN 'hash_evidence_conflict'
 WHEN bm.sha1 IS NOT NULL OR bs.sha1 IS NOT NULL THEN
   CASE WHEN o.hash_observation_mtime IS DISTINCT FROM d.mtime THEN 'recorded_hash_on_b2_metadata_changed_or_unknown' ELSE 'recorded_hash_on_b2' END
 WHEN o.md5 IS NULL AND o.sha256 IS NULL THEN 'source_hash_missing'
 WHEN m.sha1 IS NULL AND s.sha1 IS NULL THEN 'source_hash_without_sha1_bridge'
 ELSE 'source_hash_not_on_current_b2' END status
FROM d LEFT JOIN occ o ON o.source=d.source AND o.path=d.origin_path AND o.size=d.size
LEFT JOIN md5_bridge m ON m.md5=o.md5 AND m.size=d.size
LEFT JOIN sha256_bridge s ON s.sha256=o.sha256 AND s.size=d.size
LEFT JOIN b2 bm ON bm.sha1=m.sha1 AND bm.size=d.size
LEFT JOIN b2 bs ON bs.sha1=s.sha1 AND bs.size=d.size;
ANALYZE result;

DO $$ BEGIN
 IF (SELECT count(*) FROM result)<>(SELECT count(*) FROM d) THEN RAISE EXCEPTION 'comparison changed occurrence count'; END IF;
 IF EXISTS(SELECT 1 FROM result WHERE status IN('hash_evidence_conflict','quarantine_mapping_unverified')) THEN
   RAISE NOTICE 'Comparison contains explicit evidence conflicts; inspect retained unresolved rows'; END IF;
END $$;

SELECT json_build_object('record_type','generation','drive','D:','source_generation',d_generation,'b2_generation',b2_generation,
 'scope','whole recorded D inventory; prior copy scope Backup and loose root files',
 'hash_limit','retained historical source hashes; metadata unchanged is not a new source byte scan',
 'byline','Codex GPT-6 2026-10-06') FROM generations;
SELECT json_build_object('record_type','summary','scope',scope,'status',status,'occurrences',count(*),'bytes',sum(size))
FROM result GROUP BY scope,status ORDER BY scope,status;
SELECT json_build_object('record_type','unresolved','occurrence',to_jsonb(r)) FROM result r
WHERE status NOT IN('recorded_hash_on_b2','quarantined_all_zero','zero_byte') ORDER BY scope,rel_path;
ROLLBACK;
