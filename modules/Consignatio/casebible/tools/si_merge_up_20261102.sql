\set ON_ERROR_STOP on
\pset format unaligned
\pset footer off
-- Byline: Claude Code · Opus 5.5 · 2026-11-02. Owner: one catalog. Moves raw_duck into si with the si_ prefix. Renames only; no rows change.
begin;
create table si.si_merge_map(old_schema text, old_name text, new_name text, relkind "char", moved_at timestamptz default now(), primary key(old_schema,old_name));
grant usage,create on schema si to cb_agent;
grant usage on schema si to metabase_ro, casebible_toolkit_working_owner, casebible_toolkit_working_service, source_placement_migrator;
grant all on all tables in schema si to cb_agent;
grant select on all tables in schema si to metabase_ro;
do $$
declare r record; nn text;
begin
  for r in select c.relname, c.relkind from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='raw_duck' and c.relkind in ('r','p','v','m') order by c.relkind, c.relname loop
    nn := 'si_'||r.relname;
    if r.relkind in ('r','p') then
      execute format('alter table raw_duck.%I set schema si', r.relname);
      execute format('alter table si.%I rename to %I', r.relname, nn);
    elsif r.relkind='v' then
      execute format('alter view raw_duck.%I set schema si', r.relname);
      execute format('alter view si.%I rename to %I', r.relname, nn);
    else
      execute format('alter materialized view raw_duck.%I set schema si', r.relname);
      execute format('alter materialized view si.%I rename to %I', r.relname, nn);
    end if;
    insert into si.si_merge_map(old_schema,old_name,new_name,relkind) values('raw_duck',r.relname,nn,r.relkind);
  end loop;
end $$;
do $$
declare r record; d text;
begin
  for r in select p.oid from pg_proc p where p.prosrc ~ '\mraw_duck\M' or array_to_string(p.proconfig,',') ~ '\mraw_duck\M' loop
    d := pg_get_functiondef(r.oid);
    d := regexp_replace(d,'\mraw_duck\."','si."si_','g');
    d := regexp_replace(d,'\mraw_duck\.','si.si_','g');
    d := regexp_replace(d,'\mraw_duck\M','si','g');
    execute d;
  end loop;
end $$;
\echo --- left in raw_duck (must be empty)
select c.relname, c.relkind from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='raw_duck';
\echo --- functions with a search_path
select n.nspname||'.'||p.proname, p.proconfig from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname in ('source_placement_api','source_occurrence_api','library_catalog') and p.proconfig is not null limit 30;
\echo --- bare moved names inside functions (should be none without si.)
select n.nspname||'.'||p.proname, m.old_name from pg_proc p join pg_namespace n on n.oid=p.pronamespace join si.si_merge_map m on p.prosrc ~ ('[^_.a-z]'||m.old_name||'\M') where n.nspname in ('source_placement_api','source_occurrence_api','library_catalog') limit 30;
\echo --- check
select (select count(*) from si.si_merge_map) moved, (select count(*) from si.si_bucket_objects_current) bucket_current, (select count(*) from catalog_reconcile.occurrences) reconcile_view;
commit;

\set ON_ERROR_STOP on
\pset format unaligned
\pset footer off
-- Byline: Claude Code · Opus 5.5 · 2026-11-02. Second merge pass: raw_duck functions, then the other catalog schemas. Renames only.
begin;
alter table si.si_merge_map add column if not exists objtype text default 'relation';
do $$
declare r record; d text; nn text; s text; m record;
begin
  -- raw_duck functions
  for r in select p.oid, p.proname, pg_get_function_identity_arguments(p.oid) a from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname='raw_duck' loop
    nn:='si_'||r.proname;
    execute format('alter function raw_duck.%I(%s) set schema si', r.proname, r.a);
    execute format('alter function si.%I(%s) rename to %I', r.proname, r.a, nn);
    insert into si.si_merge_map(old_schema,old_name,new_name,relkind,objtype) values('raw_duck',r.proname,nn,'f','function') on conflict do nothing;
  end loop;
  -- other catalog schemas
  foreach s in array array['raw_duck_d','catalog','rootcsv','legacy_hashes','gdrive','recovery','media','raw_misc','raw_sqlite','exports','backups','inventory','catalog_reconcile'] loop
    for r in select distinct a.rolname from pg_namespace n cross join lateral aclexplode(n.nspacl) e join pg_roles a on a.oid=e.grantee where n.nspname=s and e.privilege_type='USAGE' loop
      execute format('grant usage on schema si to %I', r.rolname);
    end loop;
    for r in select c.relname, c.relkind from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname=s and c.relkind in ('r','p','v','m','f') order by c.relkind, c.relname loop
      nn:='si_'||s||'_'||r.relname;
      if length(nn)>63 then raise exception 'name too long %', nn; end if;
      if r.relkind='v' then
        execute format('alter view %I.%I set schema si',s,r.relname); execute format('alter view si.%I rename to %I',r.relname,nn);
      elsif r.relkind='m' then
        execute format('alter materialized view %I.%I set schema si',s,r.relname); execute format('alter materialized view si.%I rename to %I',r.relname,nn);
      elsif r.relkind='f' then
        execute format('alter foreign table %I.%I set schema si',s,r.relname); execute format('alter foreign table si.%I rename to %I',r.relname,nn);
      else
        execute format('alter table %I.%I set schema si',s,r.relname); execute format('alter table si.%I rename to %I',r.relname,nn);
      end if;
      insert into si.si_merge_map(old_schema,old_name,new_name,relkind) values(s,r.relname,nn,r.relkind);
    end loop;
    for r in select p.proname, pg_get_function_identity_arguments(p.oid) a from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname=s loop
      nn:='si_'||s||'_'||r.proname;
      execute format('alter function %I.%I(%s) set schema si',s,r.proname,r.a);
      execute format('alter function si.%I(%s) rename to %I',r.proname,r.a,nn);
      insert into si.si_merge_map(old_schema,old_name,new_name,relkind,objtype) values(s,r.proname,nn,'f','function');
    end loop;
  end loop;
  -- function bodies: exact names only, plus any raw_duck left
  for r in select p.oid from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname !~ '^(pg_|information_schema|duckdb)' and p.prokind in ('f','p') and p.prosrc ~ '\m(raw_duck|raw_duck_d|catalog|rootcsv|legacy_hashes|gdrive|recovery|media|raw_misc|raw_sqlite|exports|backups|inventory|catalog_reconcile)\.' loop
    d:=pg_get_functiondef(r.oid);
    for m in select * from si.si_merge_map where old_schema<>'raw_duck' loop
      d:=regexp_replace(d,'\m'||m.old_schema||'\.'||m.old_name||'\M','si.'||m.new_name,'g');
    end loop;
    d:=regexp_replace(d,'\mraw_duck\.','si.si_','g');
    execute d;
  end loop;
end $$;
\echo --- what's still in each old schema
select n.nspname, c.relkind, count(*) from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname in ('raw_duck','raw_duck_d','catalog','rootcsv','legacy_hashes','gdrive','recovery','media','raw_misc','raw_sqlite','exports','backups','inventory','catalog_reconcile') group by 1,2 order by 1;
commit;

drop schema if exists raw_duck;
drop schema if exists raw_duck_d;
drop schema if exists catalog;
drop schema if exists rootcsv;
drop schema if exists legacy_hashes;
drop schema if exists gdrive;
drop schema if exists recovery;
drop schema if exists media;
drop schema if exists raw_misc;
drop schema if exists raw_sqlite;
drop schema if exists exports;
drop schema if exists backups;
drop schema if exists inventory;
drop schema if exists catalog_reconcile;
