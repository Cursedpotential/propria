-- Byline: Claude Code · Opus 5.5 · 2026-10-02
-- Is everything on drive D on B2? (owner 2026-10-02 21:01 EDT: "why aren't you checking drive D to make sure everything
-- from drive D made it to B2"; "update the catalog first"). Catalog only, no file or bucket reads.
-- One row per file in raw_duck.drive_objects_current (drive D:) -> raw_duck.d_drive_vs_b2_20261002 with a status:
--   on_b2                 the 09-14 scan's MD5 for this same path + size links to a SHA-1 (md5_sha1_bridge_20261002) that
--                         exists on B2 now (bucket_objects_current, any key)
--   on_b2_by_b2_key       no bridge, but the 09-14 occurrence's b2_key (or its vault keep/move successor) is on B2 now, same size
--   zero_byte             size 0
--   quarantined_zero      under Backup/_quarantine_zero_filled/ (all-zero payloads, moved 2026-10-02)
--   scanned_not_on_b2     scanned 09-14 with an MD5, but no B2 copy found by hash or key  <- must be examined/copied
--   not_scanned           no 09-14 row for this path+size (new, changed, or outside the scanned roots) <- needs a hash
--   unreadable            listing error
\set ON_ERROR_STOP 1
begin;
drop table if exists raw_duck.d_drive_vs_b2_20261002;
create table raw_duck.d_drive_vs_b2_20261002 as
with d as (select rel_path, size, mtime, error from raw_duck.drive_objects_current where drive = 'D:'),
occ as (  -- 09-14 scan: D:\Backup paths are relative to D:\Backup, D-root paths to D:\
  select 'Backup/' || path as rel_path, size, lower(md5) md5, b2_key, disposition from raw_duck.source_occurrences where source = 'local/D-Backup'
  union all
  select path, size, lower(md5), b2_key, disposition from raw_duck.source_occurrences where source = 'local/D-root'),
b2 as (select sha1, size from raw_duck.bucket_objects_current where provider = 'b2' and bucket = 'salem-data' and sha1 is not null),
b2k as (select key, size from raw_duck.bucket_objects_current where provider = 'b2' and bucket = 'salem-data')
select d.rel_path, d.size, d.mtime, o.md5, o.b2_key, o.disposition as disposition_0914, br.sha1 as bridged_sha1,
  case when d.error is not null then 'unreadable'
       when d.rel_path like 'Backup/_quarantine_zero_filled/%' then 'quarantined_zero'
       when d.size = 0 then 'zero_byte'
       when o.rel_path is null then 'not_scanned'
       when exists (select 1 from b2 where b2.sha1 = br.sha1 and b2.size = d.size) then 'on_b2'
       when exists (select 1 from b2k where b2k.key = o.b2_key and b2k.size = d.size)
         or exists (select 1 from raw_duck.vault_keep_v7 k join b2k on b2k.key = k.dest_key and b2k.size = d.size
                    where k.canonical_key = o.b2_key) then 'on_b2_by_b2_key'
       else 'scanned_not_on_b2' end as status
from d
left join occ o on o.rel_path = d.rel_path and o.size = d.size
left join raw_duck.md5_sha1_bridge_20261002 br on br.md5 = o.md5 and br.size = d.size;
comment on table raw_duck.d_drive_vs_b2_20261002 is
  'Drive D (listing 2026-10-02) vs B2 (listing 2026-10-02 23:07Z): one row per file with status on_b2 | on_b2_by_b2_key | zero_byte | quarantined_zero | scanned_not_on_b2 | not_scanned | unreadable. Script casebible/tools/d_drive_vs_b2_20261002.sql.';
commit;
select status, count(*), pg_size_pretty(sum(size)) from raw_duck.d_drive_vs_b2_20261002 group by 1 order by 2 desc;
select split_part(rel_path, '/', 1) as top, status, count(*), pg_size_pretty(sum(size))
from raw_duck.d_drive_vs_b2_20261002 where status in ('scanned_not_on_b2', 'not_scanned', 'unreadable')
group by 1, 2 order by sum(size) desc nulls last limit 25;
