-- Step 1 load: fill the si schema from what's already recorded, with no bucket reads. Source tables are only read.
-- Re-runnable: it empties the si tables it fills first; si.si_alias, si.si_keep and si.si_relevance aren't touched.
-- Byline: Claude Code · Opus 5.5 · 2026-11-02. Plan: docs/planning/si-reconciliation-20261102.md.
\set ON_ERROR_STOP on
\timing on
SET statement_timeout = 0;
TRUNCATE si.si_integrity, si.si_date, si.si_content, si.si_copy, si.si_unit, si.si_location, si.si_derived CASCADE;

\echo == locations: buckets
INSERT INTO si.si_location (id, kind, name, listed_at, coverage, origin)
SELECT provider||':'||bucket, 'bucket', bucket, max(listed_at), 'complete', 'raw_duck.bucket_objects_current'
FROM raw_duck.bucket_objects_current GROUP BY provider, bucket;

\echo == locations: recorded local and cloud copies
INSERT INTO si.si_location (id, kind, name, listed_at, coverage, origin, note)
SELECT CASE WHEN source LIKE 'local/%' THEN 'local:'||substr(source,7) WHEN source LIKE 'gdrive/%' THEN 'gdrive:'||substr(source,8)
            WHEN source = 'onedrive' THEN 'onedrive:' || coalesce(scope,'') ELSE 'other:'||source END,
       CASE WHEN source LIKE 'local/%' THEN 'local_disk' WHEN source LIKE 'gdrive/%' OR source='onedrive' THEN 'cloud_drive' ELSE 'other' END,
       source, max(recorded_at), 'unknown', 'raw_duck.source_occurrences', 'recorded, not relisted'
FROM raw_duck.source_occurrences
WHERE source NOT LIKE 'b2/%'
GROUP BY 1, 2, 3
ON CONFLICT (id) DO NOTHING;

\echo == locations: drive listings
INSERT INTO si.si_location (id, kind, name, listed_at, coverage, origin)
SELECT 'drive:'||drive, 'local_disk', drive, max(listed_at), 'unknown', 'raw_duck.drive_objects' FROM raw_duck.drive_objects GROUP BY drive
ON CONFLICT (id) DO NOTHING;

\echo == units: atomic units over B2
INSERT INTO si.si_unit (id, parent_id, kind, name, location_id, root_path, members, total_bytes, origin)
SELECT 'atomic:'||unit_id, CASE WHEN parent_unit_id IS NOT NULL THEN 'atomic:'||parent_unit_id END, 'atomic_unit',
       coalesce(service,'')||' '||coalesce(unit_type,''), 'b2:salem-data', coalesce(unit_root, export_root), member_count, total_bytes, 'raw_duck.atomic_units'
FROM raw_duck.atomic_units;
ALTER TABLE si.si_unit DROP CONSTRAINT IF EXISTS si_unit_location_id_fkey;

\echo == copies: every bucket object
INSERT INTO si.si_copy (location_id, path, size, sha1, md5, version_id, file_date, first_seen, last_seen, ext, origin)
SELECT provider||':'||bucket, key, size, nullif(sha1,''), nullif(md5,''), object_version_id, modtime, listed_at, listed_at,
       lower(substring(key from '\.([^./]{1,12})$')), 'raw_duck.bucket_objects_current'
FROM raw_duck.bucket_objects_current;

\echo == copies: recorded local and cloud copies
INSERT INTO si.si_copy (location_id, path, size, sha1, md5, other_hash_kind, other_hash, file_date, first_seen, last_seen, ext, linked_key, origin, origin_status)
SELECT CASE WHEN source LIKE 'local/%' THEN 'local:'||substr(source,7) WHEN source LIKE 'gdrive/%' THEN 'gdrive:'||substr(source,8)
            WHEN source = 'onedrive' THEN 'onedrive:' || coalesce(scope,'') ELSE 'other:'||source END,
       path, size,
       CASE WHEN lower(native_hash_kind)='sha1' THEN nullif(native_hash,'') END, nullif(md5,''),
       CASE WHEN lower(coalesce(native_hash_kind,''))<>'sha1' THEN native_hash_kind END,
       CASE WHEN lower(coalesce(native_hash_kind,''))<>'sha1' THEN nullif(native_hash,'') END,
       modtime::timestamptz, recorded_at, recorded_at, lower(substring(path from '\.([^./\\]{1,12})$')),
       nullif(b2_key,''), 'raw_duck.source_occurrences', concat_ws('/', nullif(disposition,''), nullif(integrity_status,''))
FROM raw_duck.source_occurrences
WHERE source NOT LIKE 'b2/%';

\echo == copies: drive listings
INSERT INTO si.si_copy (location_id, path, size, file_date, first_seen, last_seen, ext, origin, origin_status)
SELECT 'drive:'||drive, rel_path, size, mtime, listed_at, listed_at, lower(substring(rel_path from '\.([^./\\]{1,12})$')), 'raw_duck.drive_objects', nullif(error,'')
FROM raw_duck.drive_objects;

\echo == indexes
CREATE INDEX IF NOT EXISTS si_copy_location_path ON si.si_copy (location_id, path);
CREATE INDEX IF NOT EXISTS si_copy_sha1 ON si.si_copy (sha1) WHERE sha1 IS NOT NULL;
CREATE INDEX IF NOT EXISTS si_copy_md5 ON si.si_copy (md5) WHERE md5 IS NOT NULL;
CREATE INDEX IF NOT EXISTS si_copy_unit ON si.si_copy (unit_id) WHERE unit_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS si_copy_linked ON si.si_copy (linked_key) WHERE linked_key IS NOT NULL;
ANALYZE si.si_copy;

\echo == R2 hashes from the older listing
UPDATE si.si_copy c SET md5 = r.md5, origin_status = concat_ws('/', c.origin_status, nullif(r.integrity_status,''))
FROM raw_duck.r2_files r
WHERE c.md5 IS NULL AND c.location_id = 'r2:'||r.bucket AND c.path = r.path AND nullif(r.md5,'') IS NOT NULL AND (c.size IS NULL OR c.size = r.size);

\echo == date quality, carved flag and device from the path
UPDATE si.si_copy SET
  file_date_quality = CASE WHEN file_date IS NULL THEN 'none' WHEN file_date < '1995-01-01' OR file_date > '2026-12-31' THEN 'implausible' ELSE 'plausible' END,
  carved = path ~* '(^|[/\\])(f[0-9]{4,}[^/\\]*|file[0-9]{6}[^/\\]*|\$R[A-Z0-9]{5,}[^/\\]*)$' OR path ~* 'recup_dir',
  device = substring(path from '(?:sms-backup-restore|messaging/[^/]+)/([0-9]{10})/');
UPDATE si.si_copy SET device_owner = CASE device WHEN '8102689630' THEN 'kk' WHEN '8103535467' THEN 'ms' WHEN '8102959302' THEN 'ms' WHEN '8102594380' THEN 'ms' END WHERE device IS NOT NULL;

\echo == unit membership
UPDATE si.si_copy c SET unit_id = 'atomic:'||m.unit_id FROM raw_duck.atomic_unit_members m WHERE c.location_id='b2:salem-data' AND c.path = m.key;

\echo == content
INSERT INTO si.si_content (sha1, md5, size, copies, locations)
SELECT sha1, md5, size, count(*), count(DISTINCT location_id) FROM si.si_copy WHERE sha1 IS NOT NULL OR md5 IS NOT NULL GROUP BY 1, 2, 3;
CREATE INDEX IF NOT EXISTS si_content_sha1 ON si.si_content (sha1);
CREATE INDEX IF NOT EXISTS si_content_md5 ON si.si_content (md5);

\echo == integrity findings
INSERT INTO si.si_integrity (copy_id, location_hint, path, status, check_name, checked_at, detail, origin)
SELECT c.id, h.catalog||':'||h.bucket, h.path, h.status, h.detector, h.detected_at, h.reason, 'raw_duck.integrity_hold'
FROM raw_duck.integrity_hold h LEFT JOIN LATERAL (SELECT id FROM si.si_copy x WHERE x.location_id = h.catalog||':'||h.bucket AND x.path = h.path LIMIT 1) c ON true;
INSERT INTO si.si_integrity (copy_id, location_hint, path, status, check_name, detail, origin)
SELECT NULL, r.store||':'||coalesce(r.container,''), r.path, 'all_zero', 'corrupt_recovery', concat('good_on_b2=',r.good_on_b2,' good_in_catalog=',r.good_in_catalog), 'raw_duck.corrupt_recovery' FROM raw_duck.corrupt_recovery r;
INSERT INTO si.si_integrity (copy_id, status, check_name, detail, origin)
SELECT id, 'unknown', 'r2_files.integrity_status', origin_status, 'raw_duck.r2_files' FROM si.si_copy WHERE location_id LIKE 'r2:%' AND origin_status IS NOT NULL AND origin_status <> '';

\echo == processed work already out there
INSERT INTO si.si_derived (id, what, location, rows_count, made_at, made_by, covers, note) VALUES
 ('timeline_20260918', 'Message timeline, raw plus deduplicated', 'ovh-files:/data/probata/volumes/timeline-mvp/timeline_build.duckdb', 1080505, '2026-09-18', 'Claude Code', 'SMS, Messenger, calls, WhatsApp, Google Chat', '551,877 deduplicated; predates the device-aware key'),
 ('comm_events_20260918', 'Same timeline in the catalog', 'casebible:raw_duck.comm_events_20260918', 551877, '2026-09-18', 'Claude Code', 'Messages, calls, AI chats', NULL),
 ('elt_attempts_20260924', 'Extraction attempts a1 to a7', 'ovh-files:/data/probata/volumes/devbox/home/work/elt-msg-a*/proposal', 377652, '2026-09-24', 'Claude Code', 'iMessage, Google Voice, her phone, salvaged 2026 backups', 'Device-aware; a5 holds 12 truncated backups'),
 ('codex_reconcile_20260920', 'Codex reconciliation', 'casebible:raw_duck.reconcile_*_20260920', NULL, '2026-09-20', 'Codex', 'Occurrences, objects, packages, work items', 'Not yet folded in'),
 ('sort_decisions', 'Earlier keep and junk decisions', 'casebible:raw_duck.sort_decisions', 5153245, '2026-09-01', 'Several', 'Per-file decisions', 'Not yet folded in; date approximate'),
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
SELECT location_id, count(*), count(sha1) sha1s, count(md5) md5s, round(sum(size)/1e12,2) tb, min(first_seen)::date, max(last_seen)::date FROM si.si_copy GROUP BY 1 ORDER BY 2 DESC LIMIT 22;
SELECT 'copies', count(*) FROM si.si_copy UNION ALL SELECT 'carved', count(*) FROM si.si_copy WHERE carved UNION ALL SELECT 'in units', count(*) FROM si.si_copy WHERE unit_id IS NOT NULL UNION ALL SELECT 'content rows', count(*) FROM si.si_content UNION ALL SELECT 'integrity rows', count(*) FROM si.si_integrity UNION ALL SELECT 'integrity linked', count(copy_id) FROM si.si_integrity;
SELECT file_date_quality, count(*) FROM si.si_copy GROUP BY 1 ORDER BY 2 DESC;
SELECT device, device_owner, count(*) FROM si.si_copy WHERE device IS NOT NULL GROUP BY 1,2 ORDER BY 3 DESC LIMIT 8;
SELECT 'content on several locations', count(*) FROM si.si_content WHERE locations>1 UNION ALL SELECT 'content on one location', count(*) FROM si.si_content WHERE locations=1;
SELECT pg_size_pretty(sum(pg_total_relation_size(c.oid))) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='si' AND c.relkind='r';
\echo LOAD_DONE
