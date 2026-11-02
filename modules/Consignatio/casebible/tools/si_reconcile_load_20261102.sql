-- Step 1 load: fill the si schema from what's already recorded, with no bucket reads. Source tables are only read.
-- Re-runnable until decisions exist: it refuses to run once si_keep or si_relevance hold rows.
-- Byline: Claude Code · Opus 5.5 · 2026-11-02. Plan: docs/planning/si-reconciliation-20261102.md.
\set ON_ERROR_STOP on
\timing on
SET statement_timeout = 0;
SET work_mem = '512MB';
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM si.si_keep) OR EXISTS (SELECT 1 FROM si.si_relevance) THEN
    RAISE EXCEPTION 'si_keep or si_relevance holds decisions; this load would erase what they point at';
  END IF;
END $$;
DO $$ BEGIN IF to_regclass('si.si_opinion') IS NOT NULL THEN EXECUTE 'TRUNCATE si.si_opinion, si.si_b2_status'; END IF; END $$;
TRUNCATE si.si_keep, si.si_relevance, si.si_integrity, si.si_date, si.si_content, si.si_copy, si.si_unit, si.si_location, si.si_derived, si.si_hash_link;

\echo == locations: buckets, coverage from the listing receipts
INSERT INTO si.si_location (id, kind, name, listed_at, coverage, origin)
SELECT DISTINCT ON (provider, bucket) provider||':'||bucket, 'bucket', bucket, listed_at, CASE status WHEN 'complete' THEN 'complete' WHEN 'empty' THEN 'empty' ELSE 'partial' END, 'raw_duck.bucket_listing_receipts'
FROM raw_duck.bucket_listing_receipts ORDER BY provider, bucket, listed_at DESC;

\echo == locations: recorded local and cloud copies
INSERT INTO si.si_location (id, kind, name, listed_at, coverage, origin, note)
SELECT CASE WHEN source LIKE 'local/%' THEN 'local:'||substr(source,7) WHEN source LIKE 'gdrive/%' THEN 'gdrive:'||substr(source,8)
            WHEN source = 'onedrive' THEN 'onedrive:' || coalesce(scope,'') ELSE 'other:'||source END,
       CASE WHEN source LIKE 'local/%' THEN 'local_disk' WHEN source LIKE 'gdrive/%' OR source='onedrive' THEN 'cloud_drive' ELSE 'other' END,
       source, max(recorded_at), 'unknown', 'raw_duck.source_occurrences', 'recorded, not relisted'
FROM raw_duck.source_occurrences WHERE source NOT LIKE 'b2/%' GROUP BY 1, 2, 3 ON CONFLICT (id) DO NOTHING;

\echo == locations: drive listings
INSERT INTO si.si_location (id, kind, name, listed_at, coverage, origin)
SELECT 'drive:'||drive, 'local_disk', drive, max(listed_at), 'unknown', 'raw_duck.drive_objects' FROM raw_duck.drive_objects GROUP BY drive ON CONFLICT (id) DO NOTHING;

\echo == units
INSERT INTO si.si_unit (id, parent_id, kind, name, location_id, root_path, members, total_bytes, origin)
SELECT 'atomic:'||unit_id, CASE WHEN parent_unit_id IS NOT NULL THEN 'atomic:'||parent_unit_id END, 'atomic_unit',
       trim(coalesce(service,'')||' '||coalesce(unit_type,'')), 'b2:salem-data', coalesce(unit_root, export_root), member_count, total_bytes, 'raw_duck.atomic_units'
FROM raw_duck.atomic_units;

\echo == hash links: MD5 and SHA-1 recorded together, kept only where an MD5 has one SHA-1
CREATE TEMP TABLE pairs AS
  SELECT lower(md5) md5, lower(sha1) sha1, 'raw_duck.intake_catalog_fs_20260917' src FROM raw_duck.intake_catalog_fs_20260917 WHERE nullif(md5,'') IS NOT NULL AND nullif(sha1,'') IS NOT NULL
  UNION ALL SELECT lower(md5), lower(sha1), 'inventory.atomic_path_index' FROM inventory.atomic_path_index WHERE nullif(md5,'') IS NOT NULL AND nullif(sha1,'') IS NOT NULL
  UNION ALL SELECT lower(md5), lower(sha1), 'inventory.atomic_member' FROM inventory.atomic_member WHERE nullif(md5,'') IS NOT NULL AND nullif(sha1,'') IS NOT NULL
  UNION ALL SELECT lower(md5), lower(sha1), 'gdrive.gd_net_rw' FROM gdrive.gd_net_rw WHERE nullif(md5,'') IS NOT NULL AND nullif(sha1,'') IS NOT NULL;
INSERT INTO si.si_hash_link (md5, sha1, sources)
SELECT md5, min(sha1), array_agg(DISTINCT src) FROM pairs GROUP BY md5 HAVING count(DISTINCT sha1) = 1;
\echo MD5s with more than one SHA-1, left out:
SELECT count(*) FROM (SELECT md5 FROM pairs GROUP BY md5 HAVING count(DISTINCT sha1) > 1) x;
DROP TABLE pairs;
ANALYZE si.si_hash_link;

\echo == copies: one row per location, path and version; repeated listings become first and last seen
CREATE TEMP TABLE stage AS
  SELECT provider||':'||bucket location_id, key path, object_version_id version_id, size, lower(nullif(sha1,'')) sha1, lower(nullif(md5,'')) md5, NULL::text other_hash_kind, NULL::text other_hash, modtime file_date, listed_at seen, NULL::text linked_key, 'raw_duck.bucket_objects_current' origin, NULL::text origin_status
  FROM raw_duck.bucket_objects_current
  UNION ALL
  SELECT CASE WHEN source LIKE 'local/%' THEN 'local:'||substr(source,7) WHEN source LIKE 'gdrive/%' THEN 'gdrive:'||substr(source,8) WHEN source = 'onedrive' THEN 'onedrive:' || coalesce(scope,'') ELSE 'other:'||source END,
    path, NULL, size, CASE WHEN lower(native_hash_kind)='sha1' THEN lower(nullif(native_hash,'')) END, lower(nullif(md5,'')),
    CASE WHEN lower(coalesce(native_hash_kind,''))<>'sha1' THEN native_hash_kind END, CASE WHEN lower(coalesce(native_hash_kind,''))<>'sha1' THEN nullif(native_hash,'') END,
    modtime::timestamptz, recorded_at, nullif(b2_key,''), 'raw_duck.source_occurrences', nullif(concat_ws('/', nullif(disposition,''), nullif(integrity_status,'')),'')
  FROM raw_duck.source_occurrences WHERE source NOT LIKE 'b2/%'
  UNION ALL
  SELECT 'drive:'||drive, rel_path, NULL, size, NULL, NULL, NULL, NULL, mtime, listed_at, NULL, 'raw_duck.drive_objects', nullif(error,'') FROM raw_duck.drive_objects;

INSERT INTO si.si_copy (id, location_id, path, version_id, size, sha1, md5, other_hash_kind, other_hash, content_id, file_date, file_date_quality, first_seen, last_seen, ext, carved, device, device_owner, linked_key, origin, origin_status)
SELECT md5(s.location_id||'|'||s.path||'|'||coalesce(s.version_id,'')), s.location_id, s.path, s.version_id, s.size, coalesce(s.sha1, h.sha1), s.md5, s.other_hash_kind, s.other_hash,
  CASE WHEN coalesce(s.sha1, h.sha1) IS NOT NULL THEN 'sha1:'||coalesce(s.sha1, h.sha1) WHEN s.md5 IS NOT NULL THEN 'md5:'||s.md5 END,
  s.file_date,
  CASE WHEN s.file_date IS NULL THEN 'none' WHEN s.file_date < '1995-01-01' OR s.file_date > '2026-12-31' THEN 'implausible' ELSE 'plausible' END,
  s.first_seen, s.seen, lower(substring(s.path from '\.([^./\\]{1,12})$')),
  s.path ~* '(^|[/\\])(f[0-9]{4,}[^/\\]*|file[0-9]{6}[^/\\]*|\$R[A-Z0-9]{5,}[^/\\]*)$' OR s.path ~* 'recup_dir',
  d.device, CASE d.device WHEN '8102689630' THEN 'kk' WHEN '8103535467' THEN 'ms' WHEN '8102959302' THEN 'ms' WHEN '8102594380' THEN 'ms' END,
  s.linked_key, s.origin, s.origin_status
FROM (
  SELECT DISTINCT ON (location_id, path, coalesce(version_id,'')) *, min(seen) OVER (PARTITION BY location_id, path, coalesce(version_id,'')) first_seen
  FROM stage ORDER BY location_id, path, coalesce(version_id,''), seen DESC
) s
LEFT JOIN si.si_hash_link h ON h.md5 = s.md5
LEFT JOIN LATERAL (SELECT substring(s.path from '(?:sms-backup-restore|messaging/[^/]+)/([0-9]{10})/') device) d ON true;
\echo rows staged, for comparison:
SELECT count(*) FROM stage;
DROP TABLE stage;
ANALYZE si.si_copy;

\echo == units: exact keys first, then moved files with one current key for the same SHA-1
UPDATE si.si_copy c SET unit_id = 'atomic:'||m.unit_id, unit_basis = 'exact_key' FROM raw_duck.atomic_unit_members m WHERE c.location_id='b2:salem-data' AND c.path = m.key;
CREATE TEMP TABLE member_sha AS
  SELECT DISTINCT m.unit_id, lower(k.sha1) sha1
  FROM raw_duck.atomic_unit_members m
  JOIN (SELECT key, sha1 FROM raw_duck.vault_objects_20260916_r4 UNION SELECT key, sha1 FROM raw_duck.vault_index_source_20260918 UNION SELECT b2_key_recorded, sha1 FROM raw_duck.intake_catalog_fs_20260917 WHERE sha1 IS NOT NULL) k ON k.key = m.key
  WHERE nullif(k.sha1,'') IS NOT NULL;
UPDATE si.si_copy c SET unit_id = 'atomic:'||x.unit_id, unit_basis = 'same_sha1'
FROM (SELECT b.id, min(ms.unit_id) unit_id FROM member_sha ms JOIN si.si_copy b ON b.location_id='b2:salem-data' AND b.sha1 = ms.sha1 AND b.unit_id IS NULL GROUP BY b.id HAVING count(DISTINCT ms.unit_id)=1) x
WHERE c.id = x.id;
DROP TABLE member_sha;
UPDATE si.si_unit u SET members_linked = x.n FROM (SELECT unit_id, count(*) n FROM si.si_copy WHERE unit_id IS NOT NULL GROUP BY 1) x WHERE u.id = x.unit_id;

\echo == content: one row per set of bytes
INSERT INTO si.si_content (id, sha1, md5, size, sizes_seen, copies, locations)
SELECT content_id, min(sha1), min(md5), max(size), count(DISTINCT size), count(*), count(DISTINCT location_id) FROM si.si_copy WHERE content_id IS NOT NULL GROUP BY content_id;

\echo == integrity: earlier findings, linked by location and path
INSERT INTO si.si_integrity (copy_id, location_hint, path, status, check_name, checked_at, origin_status, detail, origin)
SELECT c.id, l.loc, h.path,
  CASE WHEN h.status = 'replacement_verified' THEN 'verified_good' WHEN h.reason = 'zero_bytes_no_content' THEN 'zero_byte' WHEN h.reason = 'all_zero_payload' THEN 'all_zero' ELSE 'unknown' END,
  h.detector, h.detected_at, h.status, h.reason, 'raw_duck.integrity_hold'
FROM raw_duck.integrity_hold h
CROSS JOIN LATERAL (SELECT CASE WHEN h.bucket LIKE 'b2:%' OR h.catalog LIKE '%casevault%' THEN 'b2:salem-data' WHEN h.bucket LIKE 'local/%' THEN 'local:'||substr(h.bucket,7) WHEN h.catalog IN ('raw_duck.r2_files','raw_duck.final_survivors') THEN 'r2:'||h.bucket ELSE h.bucket END loc) l
LEFT JOIN LATERAL (SELECT x.id FROM si.si_copy x WHERE x.location_id = l.loc AND x.path = h.path LIMIT 1) c ON true;
INSERT INTO si.si_integrity (copy_id, location_hint, path, status, check_name, detail, origin)
SELECT c.id, l.loc, r.path, 'all_zero', 'corrupt_recovery', concat('good_on_b2=',r.good_on_b2,' good_in_catalog=',r.good_in_catalog), 'raw_duck.corrupt_recovery'
FROM raw_duck.corrupt_recovery r
CROSS JOIN LATERAL (SELECT CASE WHEN r.store='r2' THEN 'r2:'||r.container WHEN r.store='b2' THEN 'b2:salem-data' WHEN r.store LIKE 'local/%' THEN 'local:'||substr(r.store,7) ELSE r.store END loc) l
LEFT JOIN LATERAL (SELECT x.id FROM si.si_copy x WHERE x.location_id = l.loc AND x.path = r.path LIMIT 1) c ON true;

\echo == processed work already out there
INSERT INTO si.si_derived (id, what, location, rows_count, made_at, made_by, covers, note) VALUES
 ('timeline_20260918', 'Message timeline, raw plus deduplicated', 'ovh-files:/data/probata/volumes/timeline-mvp/timeline_build.duckdb', 1080505, '2026-09-18', 'Claude Code', 'SMS, Messenger, calls, WhatsApp, Google Chat', '551,877 deduplicated; predates the device-aware key'),
 ('comm_events_20260918', 'Same timeline in the catalog', 'casebible:raw_duck.comm_events_20260918', 551877, '2026-09-18', 'Claude Code', 'Messages, calls, AI chats', NULL),
 ('elt_attempts_20260924', 'Extraction attempts a1 to a7', 'ovh-files:/data/probata/volumes/devbox/home/work/elt-msg-a*/proposal', 377652, '2026-09-24', 'Claude Code', 'iMessage, Google Voice, her phone, salvaged 2026 backups', 'Device-aware; a5 holds 12 truncated backups'),
 ('codex_reconcile_20260920', 'Codex reconciliation', 'casebible:raw_duck.reconcile_*_20260920', NULL, '2026-09-20', 'Codex', 'Occurrences, objects, packages, work items', 'Not yet folded in'),
 ('sort_decisions', 'Earlier keep and junk decisions', 'casebible:raw_duck.sort_decisions', 5153245, NULL, 'Several', 'Per-file decisions', 'Not yet folded in'),
 ('faces_20260619', 'Faces with names and clusters', 'casebible:si_backup_probata.media_faces', 6911, '2026-06-19', 'Earlier agent', 'Photos', 'Desktop paths'),
 ('screenshots_20260619', 'Screenshot classification', 'casebible:si_backup_probata.media_screenshots', 3113, '2026-06-19', 'Earlier agent', 'Screenshots', 'Desktop paths'),
 ('enrichment_2026', 'File enrichment', 'casebible:si_backup_probata.media_enrichment', 15252, '2026-06-19', 'Earlier agent', 'Mixed files', 'Desktop paths; raw_duck.enrichment holds 15,106 similar rows'),
 ('labels_gold', 'Human labels', 'casebible:si_backup_probata.analysis_human_label', 1918, NULL, 'Matt', 'Messages', NULL),
 ('msg_bouts_20260924', 'Message bouts and labels', 'casebible:raw_duck.msg_bouts_20260924', 8283, '2026-09-24', 'Claude Code', 'Conversations', NULL),
 ('fb_pilot_20261101', 'Facebook packages', 'ovh-files:/data/consignatio/volumes/superindex/output/si_pilot_20261101/si_facebook', 101365, '2026-11-01', 'Claude Code', 'Facebook export 2025-08-18', 'Keep rules applied'),
 ('superindex_parquet', 'Chunks and vectors', 'ovh-files:/data/consignatio/volumes/superindex/output/si_datasets', 482261, '2026-10-15', 'Superindex app', '6,051 documents', '447,730 vectors'),
 ('contacts_20261101', 'Contact lists', 'ovh-files:/data/consignatio/volumes/superindex/output/si_pilot_20261101/si_contacts', 7758, '2026-11-01', 'Claude Code', '91 lists', 'Folded into si_alias'),
 ('alias_20261102', 'Alias table', 'casebible:si.si_alias', 5795, '2026-11-02', 'Claude Code', 'People, numbers, handles', 'Projected to Surreal as alias');

ANALYZE si.si_copy; ANALYZE si.si_content; ANALYZE si.si_integrity;

\echo == report
\pset format unaligned
\pset fieldsep ' | '
\pset footer off
SELECT 'copies', count(*) FROM si.si_copy UNION ALL SELECT 'hash links', count(*) FROM si.si_hash_link UNION ALL SELECT 'content rows', count(*) FROM si.si_content UNION ALL SELECT 'content with more than one size', count(*) FROM si.si_content WHERE sizes_seen>1 UNION ALL SELECT 'copies with content', count(content_id) FROM si.si_copy UNION ALL SELECT 'copies with a linked sha1 from md5', count(*) FROM si.si_copy WHERE sha1 IS NOT NULL AND md5 IS NOT NULL AND location_id NOT LIKE 'b2:%';
SELECT location_id, count(*), count(content_id) has_content, count(*) FILTER (WHERE content_id LIKE 'sha1:%') on_sha1, round(sum(size)/1e12,2) tb FROM si.si_copy GROUP BY 1 ORDER BY 2 DESC LIMIT 14;
\echo == B2 content also found elsewhere, and elsewhere content not on B2
WITH b AS (SELECT DISTINCT content_id FROM si.si_copy WHERE location_id='b2:salem-data' AND content_id IS NOT NULL),
     o AS (SELECT content_id, min(location_id) loc, max(size) size FROM si.si_copy WHERE location_id<>'b2:salem-data' AND content_id IS NOT NULL GROUP BY 1)
SELECT (SELECT count(*) FROM b) b2_contents, (SELECT count(*) FROM b JOIN o USING (content_id)) b2_also_elsewhere, (SELECT count(*) FROM o) other_contents, (SELECT count(*) FROM o LEFT JOIN b USING (content_id) WHERE b.content_id IS NULL) other_not_on_b2, (SELECT round(sum(size)/1e12,2) FROM o LEFT JOIN b USING (content_id) WHERE b.content_id IS NULL) other_not_on_b2_tb;
\echo == units
SELECT count(*) units, sum(members) members, sum(members_linked) linked FROM si.si_unit;
SELECT unit_basis, count(*) FROM si.si_copy WHERE unit_id IS NOT NULL GROUP BY 1;
\echo == integrity
SELECT origin, status, count(*), count(copy_id) linked FROM si.si_integrity GROUP BY 1,2 ORDER BY 3 DESC;
SELECT file_date_quality, count(*) FROM si.si_copy GROUP BY 1 ORDER BY 2 DESC;
SELECT pg_size_pretty(sum(pg_total_relation_size(c.oid))) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='si' AND c.relkind='r';
\echo LOAD_DONE
