-- Mark every zero-byte and zero-filled copy in the Superindex and exclude it from matching and keepers.
-- Byline: Claude Code · Opus 5.5 · 2026-11-03. Owner: "Mark and exclude them."
-- Input: /tmp/zero_hashes.csv inside the casebible-pg container (size,md5,sha1 of an all-zero file of
-- each size, from si_zero_hashes_20261103.py). Rows are marked, never deleted. A copy's own sha1/md5 stay
-- as recorded; only content_id (the link to identical copies) is cleared, so a zero file never matches
-- anything (owner rule 2026-09-13: flag and exclude, keep the rows, a zero-filled file never matches a
-- good file). Copies another check proved good (verified_good) are not excluded.
\set ON_ERROR_STOP on
\pset format unaligned
\pset footer off
set max_parallel_workers_per_gather = 0;
set work_mem = '512MB';
begin;

create table if not exists si.si_zero_hash (size bigint primary key, md5 text not null, sha1 text not null);
comment on table si.si_zero_hash is 'MD5 and SHA-1 of an all-zero file of each size found in si_copy (2026-11-03, si_zero_hashes_20261103.py). A copy whose hash matches is all zeros.';
truncate si.si_zero_hash;
\copy si.si_zero_hash from '/tmp/zero_hashes.csv' with (format csv)

-- 1. Tie older zero records to their catalog copy where exactly one copy has that location and path.
with m as (
  select i.ctid as r, min(c.id) as copy_id, count(*) as n
  from si.si_integrity i
  join si.si_copy c on c.path = i.path
   and (c.location_id = i.location_hint or c.location_id like i.location_hint || ':%')
  where i.copy_id is null
  group by i.ctid
)
update si.si_integrity i set copy_id = m.copy_id from m where i.ctid = m.r and m.n = 1;

-- 2. Zero-byte copies not yet recorded.
insert into si.si_integrity (copy_id, location_hint, path, status, check_name, checked_at, origin_status, detail, origin)
select c.id, c.location_id, c.path, 'zero_byte', 'size-zero 2026-11-03', now(), null, 'zero_bytes_no_content', 'si.si_copy size=0'
from si.si_copy c
where c.size = 0
  and not exists (select 1 from si.si_integrity i where i.copy_id = c.id and i.status in ('zero_byte', 'all_zero'));

-- 3. Zero-filled copies: hash equals the all-zero hash for their size.
insert into si.si_integrity (copy_id, location_hint, path, status, check_name, checked_at, origin_status, detail, origin)
select c.id, c.location_id, c.path, 'all_zero', 'zero-hash-by-size 2026-11-03', now(), null,
       case when lower(c.sha1) = z.sha1 then 'sha1 matches all-zero hash' else 'md5 matches all-zero hash' end,
       'si.si_zero_hash'
from si.si_copy c
join si.si_zero_hash z on z.size = c.size
where (lower(c.sha1) = z.sha1 or lower(c.md5) = z.md5)
  and not exists (select 1 from si.si_integrity i where i.copy_id = c.id and i.status = 'all_zero');

-- 4. Mark and exclude.
alter table si.si_copy add column if not exists exclude_reason text;
comment on column si.si_copy.exclude_reason is 'Set when the copy must not be picked as a keeper or matched to other copies: zero_byte or all_zero (si_integrity). Its sha1/md5 stay as recorded; content_id is cleared. 2026-11-03.';
update si.si_copy c set exclude_reason = x.reason, content_id = null
from (
  select copy_id, case when bool_or(status = 'all_zero') then 'all_zero' else 'zero_byte' end as reason
  from si.si_integrity
  where copy_id is not null and status in ('zero_byte', 'all_zero')
  group by copy_id
) x
where c.id = x.copy_id
  and not exists (select 1 from si.si_integrity g where g.copy_id = c.id and g.status = 'verified_good')
  and c.exclude_reason is distinct from x.reason;

\echo --- excluded copies by reason
select exclude_reason, count(*), pg_size_pretty(sum(size)) from si.si_copy where exclude_reason is not null group by 1;
\echo --- by location
select location_id, count(*) filter (where exclude_reason = 'zero_byte') zero_byte, count(*) filter (where exclude_reason = 'all_zero') all_zero
from si.si_copy where exclude_reason is not null group by 1 order by 2 + 3 desc;
\echo --- zero records still not tied to a copy
select location_hint, count(*) from si.si_integrity where copy_id is null and status in ('zero_byte', 'all_zero') group by 1 order by 2 desc;
\echo --- Takeout matt.salemnet on D:
select exclude_reason, count(*) from si.si_copy where location_id = 'local:D-Backup' and path like 'Google takeout files/Takeout -  matt.salemnet/%' group by 1;
commit;
