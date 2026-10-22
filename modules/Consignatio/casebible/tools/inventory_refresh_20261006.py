#!/usr/bin/env python3
"""Refresh existing Case Bible inventory and verified lake publications through server Temporal Activities.

Inputs: server config path and CLI worker/run/schedule/status operation. Outputs: retained run,
listing, load, coverage, publication and Temporal receipts. Effects: read-only provider listings,
additive catalog writes, optional verified lake publication and native daily schedule. Choose for
automatic refresh; never for corpus transfer, integrity assessment, registry classification or D proof.
Byline: Codex GPT-6, 2026-10-06. Siblings: bucket_objects_load.py, lake_publish_20261004.sh,
and the quarantine_catalog_reconcile_20261006.py three-Activity server runner.
"""
from __future__ import annotations

import argparse
import asyncio
from collections import Counter
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from temporalio import activity, workflow
from temporalio.client import (Client, Schedule, ScheduleActionStartWorkflow, ScheduleCalendarSpec,
    ScheduleOverlapPolicy, SchedulePolicy, ScheduleRange, ScheduleSpec, ScheduleState, ScheduleUpdate)
from temporalio.common import RetryPolicy
from temporalio.worker import Worker, UnsandboxedWorkflowRunner

import bucket_objects_load as loader

QUEUE = 'casebible-inventory-refresh-v1'
SCHEDULE = 'casebible-inventory-refresh-daily-v1'
STAGES = ('export', 'schema', 'upload', 'readback', 'finalize')


def now() -> str:
    """Return UTC observation time; no inputs/effects, output ISO timestamp; use in receipts outside Workflow code."""
    return datetime.now(timezone.utc).isoformat()


def save(path: Path, value: dict) -> None:
    """Retain a new JSON receipt; inputs path/value, output file, refuses overwrite; choose for run evidence."""
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2)


def config(path: str) -> dict:
    """Read server configuration; input path, output settings, read-only; credentials remain solely in rclone remotes."""
    cfg = json.loads(Path(path).read_text())
    if not str(cfg['root']).startswith('/data/consignatio/'):
        raise ValueError('Server-only artifact root required')
    return cfg


def context(args: dict) -> tuple[dict, Path]:
    """Resolve a retained run directory; input config/run reference, output config/path, creates derived directories only."""
    cfg = config(args['config'])
    if not re.fullmatch('[a-zA-Z0-9_-]+', args['run']):
        raise ValueError('Invalid run reference')
    work = Path(cfg['root'], 'runs', args['run'])
    work.mkdir(parents=True, exist_ok=True)
    return cfg, work


async def command(argv: list[str], work: Path, stem: str, timeout: int) -> dict:
    """Run one server command with retained output and heartbeat; inputs argv/path/timeout, output exit receipt, no deletion."""
    started = now()
    interrupted = None
    with (work / (stem + '.out')).open('xb') as out, (work / (stem + '.err')).open('xb') as err:
        proc = await asyncio.create_subprocess_exec(*argv, stdout=out, stderr=err, start_new_session=True)
        waiter = asyncio.create_task(proc.wait())
        elapsed = 0
        try:
            while not waiter.done():
                activity.heartbeat({'command':stem, 'seconds':elapsed, 'artifacts':str(work)})
                await asyncio.wait([waiter], timeout=10)
                elapsed += 10
                if elapsed >= timeout and not waiter.done():
                    interrupted = 'timeout'
                    proc.terminate()
                    break
            await asyncio.wait_for(asyncio.shield(waiter), timeout=30)
        except BaseException as exc:
            interrupted = type(exc).__name__
            if proc.returncode is None:
                proc.terminate()
                try:
                    await asyncio.wait_for(asyncio.shield(waiter), timeout=15)
                except asyncio.TimeoutError:
                    proc.kill()
                    await waiter
            raise
        finally:
            result = dict(command=argv, started_at=started, ended_at=now(), exit_code=proc.returncode,
                          interrupted=interrupted, stdout=str(work / (stem + '.out')),
                          stderr=str(work / (stem + '.err')), execution_host=os.uname().nodename,
                          workflow_id=activity.info().workflow_id, workflow_run_id=activity.info().workflow_run_id,
                          activity_id=activity.info().activity_id, attempt=activity.info().attempt,
                          byline='Codex GPT-6 2026-10-06')
            save(work / (stem + '.command.json'), result)
    return result


@activity.defn(name='casebible_inventory_discover_v1')
async def discover(args: dict) -> dict:
    """Discover all account-visible R2 buckets with an explicit command receipt.

    Inputs: config and run references. Outputs: bucket names, coverage/failure state and receipt.
    Effects: read-only rclone discovery and retained derived artifacts. Choose before whole-bucket listing.
    """
    _, work = context(args)
    result = await command(['rclone', 'lsd', 'r2:', '--contimeout', '20s', '--timeout', '120s', '--retries', '2'], work, 'discovery', 300)
    buckets, error = [], None
    if result['exit_code'] == 0:
        for line in Path(result['stdout']).read_text().splitlines():
            match = re.fullmatch(r'\s*-?\d+\s+\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}\s+-?\d+\s+([^\s]+)\s*', line)
            if not match or not re.fullmatch('[a-z0-9][a-z0-9.-]*', match[1]):
                error = 'Malformed bucket discovery output'
                break
            buckets.append(match[1])
        if len(buckets) != len(set(buckets)):
            error = 'Duplicate bucket discovery rows'
        if not buckets:
            error = 'No R2 buckets discovered; account visibility unverified'
    else:
        error = 'R2 bucket discovery command failed'
    value = dict(ok=not error, buckets=sorted(set(buckets)) if not error else [], error=error,
                 command_receipt=str(work / 'discovery.command.json'), scope='r2: account-visible buckets')
    save(work / 'discovery.json', value)
    return value


@activity.defn(name='casebible_inventory_retain_r2_v1')
async def retain_r2(args: dict) -> dict:
    """Reuse completed R2 receipt references while refreshing only the B2 observation.

    Inputs: retained verified coverage, current discovery and config/run references.
    Outputs: bounded R2 generation references with their original timestamps.
    Effects: retained receipt reads/writes only; coverage later rechecks live catalog counts/currentness.
    Choose after an additive B2 preservation copy when R2 observations remain applicable.
    Byline: Codex GPT-6, 2026-10-06.
    """
    _, work = context(args)
    prior = json.loads(Path(args['coverage']).read_text())
    if prior.get('verified') is not True or args['discovery'].get('ok') is not True:
        raise ValueError('Retained coverage and fresh bucket discovery must be verified')
    results = [{key:value for key,value in item.items() if key != 'readback'}
               for item in prior['results'] if item['provider'] == 'r2']
    if (len(results) != len(args['discovery']['buckets'])
            or {item['bucket'] for item in results} != set(args['discovery']['buckets'])
            or any(item['status'] not in ('complete','empty') for item in results)):
        raise ValueError('Retained complete R2 scopes do not match fresh discovery')
    receipt = {'source_coverage':args['coverage'],'source_sha256':loader.digest(Path(args['coverage']))[0],
               'results':results,'scope':'Retained R2 observations; no fresh R2 object listing',
               'byline':'Codex GPT-6 2026-10-06'}
    save(work / 'retained-r2.json',receipt)
    return {'results':results,'receipt':str(work / 'retained-r2.json')}


@activity.defn(name='casebible_inventory_list_v1')
async def list_bucket(args: dict) -> dict:
    """List one whole bucket into retained raw JSON and command evidence.

    Inputs: provider/bucket and run/config references, optional completed retained R2 run.
    Outputs: raw-listing and command-receipt references. Effects: provider reads and derived artifacts.
    Choose for inventory observation; catalog loading remains a separate Activity.
    """
    _, work = context(args)
    provider, bucket = args['provider'], args['bucket']
    if provider not in ('b2', 'r2') or not re.fullmatch('[a-z0-9][a-z0-9.-]*', bucket):
        raise ValueError('Invalid listing scope')
    target = work / (provider + '-' + bucket)
    target.mkdir(exist_ok=True)
    if args.get('reuse_run') and provider == 'r2':
        if not re.fullmatch('[a-zA-Z0-9_-]+',args['reuse_run']):
            raise ValueError('Invalid retained run reference')
        previous = Path(config(args['config'])['root'],'runs',args['reuse_run'],provider+'-'+bucket)
        retained = previous / 'listing.receipt.json'
        if retained.exists():
            prior = json.loads(retained.read_text())
            if prior.get('exit_code') == 0 and prior.get('scope') == 'whole_bucket' and prior.get('provider') == provider and prior.get('bucket') == bucket:
                save(target / 'reused-listing.json',{'receipt':str(retained),'source_run':args['reuse_run'],'reason':'Reuse a completed retained listing after catalog failure; loader revalidates hash/JSON'})
                return dict(provider=provider,bucket=bucket,listing=prior['stdout'],receipt=str(retained),artifacts=str(target / 'load'))
    remote = 'b2native-full' if provider == 'b2' else 'r2'
    argv = ['rclone', 'lsjson', '-R', '--files-only', '--hash', '--fast-list', '--no-mimetype',
            '--contimeout', '20s', '--timeout', '180s', '--retries', '2', remote + ':' + bucket]
    if provider == 'r2':
        # S3 ModTime otherwise requires a HEAD per object; no-modtime leaves it explicitly absent.
        argv.append('--no-modtime')
    result = await command(argv, target, 'listing', 7200)
    raw_hash, raw_bytes = loader.digest(Path(result['stdout']))
    result.update(provider=provider, bucket=bucket, scope='whole_bucket', raw_sha256=raw_hash, raw_bytes=raw_bytes)
    save(target / 'listing.receipt.json', result)
    return dict(provider=provider, bucket=bucket, listing=result['stdout'], receipt=str(target / 'listing.receipt.json'), artifacts=str(target / 'load'))


@activity.defn(name='casebible_inventory_load_v1')
async def load_bucket(args: dict) -> dict:
    """Load one validated observation into the existing catalog and completion ledger.

    Inputs: listing, command receipt and artifact references. Outputs: bounded generation status.
    Effects: additive catalog writes and retained load artifacts. Choose after listing, before coverage readback.
    """
    target = Path(args['artifacts']).parent
    target.mkdir(parents=True,exist_ok=True)
    result = await command([sys.executable, str(Path(__file__).with_name('bucket_objects_load.py')),
        args['provider'], args['bucket'], args['listing'], '--receipt', args['receipt'], '--artifacts', args['artifacts']], target, 'load', 1800)
    # Partial/failed listings are recorded by the loader even when its CLI returns nonzero.
    validation = Path(args['artifacts'], 'validation.json')
    if not validation.exists():
        raise RuntimeError('Loader failed before validation; see retained server log')
    receipt = json.loads(validation.read_text())
    if result['exit_code'] != 0 and receipt['status'] not in ('failed', 'partial'):
        raise RuntimeError('Catalog load failed; see retained server log')
    if result['exit_code'] != 0:
        log = Path(args['artifacts'], 'load.log')
        if not log.exists() or 'ERROR:' in log.read_text():
            raise RuntimeError('Failed receipt admission; see retained server log')
    return {k:receipt[k] for k in ('provider','bucket','listed_at','generation_id','status','object_count','object_bytes','raw_sha256','artifacts')}


def pg(sql: str) -> str:
    """Run bounded catalog SQL locally on VPS; input SQL, output text, effects depend on caller; choose established catalog container."""
    try:
        info=activity.info()
        tag='cbinv:'+info.workflow_run_id+':'+info.activity_id
    except RuntimeError:
        tag='cbinv:diagnostic'
    bounded="SET statement_timeout='15min'; SET max_parallel_workers_per_gather=0; SET work_mem='16MB';\n"+sql
    return subprocess.check_output(['docker','exec','-i','-e','PGAPPNAME='+tag,loader.catalog_container(),
        'psql','-X','-U','postgres','-d','casebible','-Atq','-v','ON_ERROR_STOP=1'], input=bounded, text=True)


async def threaded_io(function, *arguments, heartbeat_seconds: float = 10):
    """Heartbeat while awaiting bounded server catalog work and cancel owned queries on interruption.

    Inputs: blocking catalog function/arguments and heartbeat interval. Outputs: function result.
    Effects: function effects plus Temporal heartbeats; cancellation targets this Activity's database sessions.
    Choose for catalog reads/fingerprints outside the subprocess command heartbeat loop.
    Byline: Codex GPT-6, 2026-10-06.
    """
    task=asyncio.create_task(asyncio.to_thread(function,*arguments))
    activity.heartbeat('catalog operation started')
    try:
        while True:
            done,_=await asyncio.wait({task},timeout=heartbeat_seconds)
            if done:
                return await task
            activity.heartbeat('catalog operation running')
    except asyncio.CancelledError:
        info=activity.info()
        tag='cbinv:'+info.workflow_run_id+':'+info.activity_id
        await asyncio.to_thread(pg,"SELECT pg_cancel_backend(pid) FROM pg_stat_activity WHERE pid<>pg_backend_pid() AND application_name="+loader.literal(tag)+";")
        try:
            await asyncio.shield(task)
        except Exception:
            pass
        raise


@activity.defn(name='casebible_inventory_coverage_v1')
async def coverage(args: dict) -> dict:
    """Read back every expected generation and certify the explicit inventory coverage.

    Inputs: discovery and load results plus run/config references. Outputs: coverage receipt or failure.
    Effects: catalog reads and derived receipt writes. Choose after all loads to gate publication.
    """
    cfg, work = context(args)
    expected = {('b2','salem-data')} | {('r2',b) for b in args['discovery']['buckets']}
    got = {(r['provider'],r['bucket']) for r in args['results']}
    verified = args['discovery']['ok'] and expected == got
    existing = json.loads(await threaded_io(pg,"SELECT coalesce(json_agg(json_build_array(provider,bucket)),'[]'::json) FROM raw_duck.bucket_inventory_current_receipts WHERE provider IN ('b2','r2');"))
    unobserved = sorted(set(map(tuple,existing)) - expected)
    verified = verified and not unobserved
    for result in args['results']:
        sql = "SELECT json_build_object('status',r.status,'objects',r.object_count,'bytes',r.object_bytes,'actual_objects',(SELECT count(*) FROM raw_duck.bucket_objects o WHERE o.provider=r.provider AND o.bucket=r.bucket AND o.listed_at=r.listed_at),'actual_bytes',(SELECT coalesce(sum(size),0) FROM raw_duck.bucket_objects o WHERE o.provider=r.provider AND o.bucket=r.bucket AND o.listed_at=r.listed_at),'is_current',EXISTS(SELECT 1 FROM raw_duck.bucket_inventory_current_receipts c WHERE c.generation_id=r.generation_id)) FROM raw_duck.bucket_listing_receipts r WHERE generation_id=" + loader.literal(result['generation_id']) + ';'
        readback = json.loads(await threaded_io(pg, sql))
        verified = verified and readback['status'] in ('complete','empty') and readback['is_current']
        verified = verified and readback['objects'] == readback['actual_objects'] and readback['bytes'] == readback['actual_bytes']
        result['readback'] = readback
    receipt = dict(verified=bool(verified), discovered=args['discovery'], results=args['results'],
                   previously_known_but_not_discovered=unobserved,
                   observed_at=now(), scope='B2 salem-data and all account-visible R2 buckets',
                   byline='Codex GPT-6 2026-10-06')
    save(work / 'coverage.json', receipt)
    if not verified:
        raise RuntimeError('Incomplete inventory coverage; prior verified generations/LATEST retained; see coverage.json')
    if cfg.get('registry_refresh_enabled',True):
        metadata = await threaded_io(refresh_registry_metadata)
        save(work / 'registry-freshness.json',metadata)
    return dict(verified=True, receipt=str(work / 'coverage.json'), buckets=len(expected))


def refresh_registry_metadata() -> dict:
    """Update already-classified inventory routing rows from verified current receipts.

    Inputs: adjacent guarded SQL and live receipts. Outputs: affected-row metadata.
    Effects: bounded registry metadata UPDATE; preserves classification and other agent fields.
    Choose after parent bootstrap; daily coverage uses it by default; an explicit false config can disable it.
    Byline: Codex GPT-6, 2026-10-06.
    """
    output = pg(Path(__file__).with_name('inventory_registry_refresh_v1.sql').read_text())
    return json.loads(next(line for line in output.splitlines() if line.startswith('{')))


@activity.defn(name='casebible_inventory_registry_freshness_v1')
async def registry_freshness(args: dict) -> dict:
    """Refresh existing current registry dates from verified receipt generations.

    Inputs: server config/run references. Outputs: retained update/readback receipt.
    Effects: updates only current registry as_of/provenance through guarded SQL.
    Choose for a standalone freshness repair; normal daily coverage uses the same writer.
    Byline: Codex GPT-6, 2026-10-06.
    """
    cfg, work = context(args)
    receipt = await threaded_io(refresh_registry_metadata)
    save(work / 'registry-freshness.json', receipt)
    return receipt

def local_drive_coverage() -> dict:
    """Read optional native-drive completion evidence without inferring completeness from row dates.

    Inputs: existing receipt/current views in the server catalog. Outputs: deterministic
    metadata-only coverage, selected generations, counts, timestamps and root receipts.
    Effects: catalog SELECTs only; no DDL, filesystem access or scheduling. Choose during
    publication preparation/finalization; the parent release controls receipt-table exports.
    Byline: Codex GPT-6, 2026-10-06.
    """
    available = json.loads(pg("SELECT json_build_object('receipts',to_regclass('raw_duck.drive_listing_receipts') IS NOT NULL,'selected',to_regclass('raw_duck.drive_inventory_current_receipts') IS NOT NULL,'objects',to_regclass('raw_duck.drive_objects_current') IS NOT NULL);"))
    if available['selected'] and not (available['receipts'] and available['objects']):
        raise ValueError('Drive receipt projection exists without its contracted ledger/current view')
    if not available['objects']:
        return {'status':'unavailable','metadata_only':True,'receipt_view_available':False,
                'generations':[], 'reason':'No current drive metadata view is installed'}
    if not available['selected']:
        rows = json.loads(pg("""SELECT coalesce(json_agg(json_build_object(
          'drive',drive,'listed_at',listed_at,'generation_id',NULL,'status','legacy_unverified',
          'scope','whole_drive_metadata','object_count',objects,'object_bytes',bytes,
          'error_count',errors) ORDER BY drive,listed_at),'[]'::json)
          FROM (SELECT drive,listed_at,count(*) objects,coalesce(sum(size),0) bytes,
            count(*) FILTER(WHERE error IS NOT NULL) errors
            FROM raw_duck.drive_objects_current GROUP BY drive,listed_at) legacy;"""))
        return {'status':'legacy_unverified','metadata_only':True,'receipt_view_available':False,
                'generations':rows,'reason':'Row timestamps are unverified observations, not completion receipts'}
    rows = json.loads(pg("""SELECT coalesce(json_agg(json_build_object(
      'drive',r.drive,'listed_at',r.listed_at,'generation_id',r.generation_id,
      'status',r.status,'scope',r.scope,'object_count',r.object_count,'object_bytes',r.object_bytes,
      'raw_sha256',r.raw_sha256,'raw_bytes',r.raw_bytes,'receipt',r.receipt,
      'actual_objects',s.objects,'actual_bytes',s.bytes,'error_count',s.errors)
      ORDER BY r.drive),'[]'::json)
      FROM raw_duck.drive_inventory_current_receipts r CROSS JOIN LATERAL
       (SELECT count(*) objects,coalesce(sum(o.size),0) bytes,
          count(*) FILTER(WHERE o.error IS NOT NULL) errors
        FROM raw_duck.drive_objects_current o WHERE o.drive=r.drive AND o.listed_at=r.listed_at) s;"""))
    for row in rows:
        if row['status'] not in ('complete','empty','legacy_unverified') or row['scope'] != 'whole_drive_metadata':
            raise ValueError('Drive selected receipt violates completion/scope contract')
        if row['object_count'] != row['actual_objects'] or row['object_bytes'] != row['actual_bytes']:
            raise ValueError('Drive current metadata disagrees with its selected generation receipt')
        if row['status'] in ('complete','empty'):
            if (not row['generation_id'] or not row['listed_at'] or row['error_count'] or
                not re.fullmatch('[a-f0-9]{64}',row['raw_sha256'] or '') or
                type(row['raw_bytes']) is not int or row['raw_bytes'] < 0 or
                not isinstance(row['receipt'],dict) or
                (row['status']=='empty') != (row['object_count']==0) or
                (row['status']=='empty' and row['object_bytes']!=0)):
                raise ValueError('Drive completion claim lacks valid raw identity or empty/count evidence')
    unmatched = int(pg("""SELECT count(*) FROM raw_duck.drive_objects_current o
      WHERE NOT EXISTS(SELECT 1 FROM raw_duck.drive_inventory_current_receipts r
        WHERE r.drive=o.drive AND r.listed_at=o.listed_at);""").strip())
    if unmatched:
        raise ValueError('Drive current view contains metadata outside selected receipt generations')
    return {'status':('unavailable' if not rows else 'legacy_unverified' if any(
                r['status']=='legacy_unverified' for r in rows) else 'verified'),
            'metadata_only':True,'receipt_view_available':True,'generations':rows,
            'scope':'whole_drive_metadata'}


def fingerprint(tables: Path) -> dict:
    """Fingerprint publication source relations; input explicit table list, output count/checksum map, catalog reads only; detects concurrent writes."""
    result = {}
    for line in tables.read_text().splitlines()[1:]:
        fields = line.split('\t')
        if len(fields) < 2 or fields[1] != 'publish':
            continue
        table = fields[0]
        if not re.fullmatch('[a-z0-9_]+', table):
            raise ValueError('Invalid publication table')
        result[table] = pg("SELECT count(*)::text||'|'||coalesce(sum(('x'||substr(h,1,16))::bit(64)::bigint::numeric),0)::text||'|'||coalesce(sum(('x'||substr(h,17,16))::bit(64)::bigint::numeric),0)::text FROM raw_duck.\""+table+'" t CROSS JOIN LATERAL (SELECT md5(row_to_json(t)::text) h OFFSET 0) digest;').strip()
    return result


@activity.defn(name='casebible_inventory_publication_prepare_v1')
async def publication_prepare(args: dict) -> dict:
    """Prepare a publication generation after parent release and verified current coverage.

    Inputs: run/config and verified coverage references. Outputs: held status or publication references.
    Effects: catalog fingerprint reads and derived files. Choose before export; never bypass the parent release.
    """
    cfg, work = context(args)
    coverage_path = Path(args['coverage']['receipt'])
    source_coverage = json.loads(coverage_path.read_text())
    if not args['coverage'].get('verified') or not source_coverage.get('verified'):
        raise ValueError('Publication requires verified source coverage')
    observed = {r['generation_id'] for r in source_coverage['results']}
    current = set(json.loads(await threaded_io(pg,"SELECT coalesce(json_agg(generation_id),'[]'::json) FROM raw_duck.bucket_inventory_current_receipts WHERE provider IN ('b2','r2');")))
    if current != observed:
        raise RuntimeError('Inventory source changed since coverage readback; publication held')
    release = Path(cfg['publication_release'])
    if not release.exists():
        save(work / 'publication-held.json', {'status':'held','reason':'Parent R2 preservation/registry release absent','coverage':args['coverage']})
        return {'held':True,'receipt':str(work / 'publication-held.json')}
    approval = json.loads(release.read_text())
    if approval.get('ready') is not True:
        return {'held':True,'receipt':str(release)}
    # Bootstrap the owned additive ledger before fingerprinting the registry for this generation.
    await threaded_io(pg,Path(__file__).with_name('lake_publish_refresh_v1.sql').read_text())
    # Parent release includes registry readiness; fail closed if bucket classification is incomplete.
    save(work / 'registry-freshness.json',await threaded_io(refresh_registry_metadata))
    pub = work / 'publication'
    pub.mkdir(exist_ok=True)
    src = Path(cfg['publisher_root'])
    # Keep the reviewed publisher unchanged; per-run paths isolate its retained artifacts.
    for name in ('lake_publish_20261004.sh','lake_publish_refresh_v1.sql'):
        shutil.copyfile(Path(__file__).with_name(name),pub / name)
    shutil.copyfile(src / 'lake_publish_20261004.tables.txt',pub / 'lake_publish_20261004.tables.txt')
    # The original historical receipt remains a non-table publication artifact required by the existing publisher.
    historic = src / '2026-10-04' / 'corrupt_missing.csv'
    output = pub / ('refresh-'+args['run'])
    output.mkdir(exist_ok=True)
    shutil.copyfile(historic,output / 'corrupt_missing.csv')
    tables = pub / 'lake_publish_20261004.tables.txt'
    text = tables.read_text()
    # Parent supplies any additional current scope in the release; no relation is silently invented.
    extra = approval.get('additional_tables',[])
    for name in ('bucket_listing_receipts','bucket_inventory_current_receipts',*extra):
        if not re.fullmatch('[a-z0-9_]+',name):
            raise ValueError('Invalid parent publication table')
        if not any(line.startswith(name+'\t') for line in text.splitlines()):
            text += '\n' + name + '\tpublish\tcurrent\tVerified inventory completion receipts\n'
    tables.write_text(text)
    source = await threaded_io(fingerprint, tables)
    drive_coverage = await threaded_io(local_drive_coverage)
    save(pub / 'source.json', {'relations':source, 'fingerprint_algorithm':'count and numeric sums of both signed 64-bit halves of per-row MD5; bounded memory; change guard, not content integrity proof', 'coverage':source_coverage,
         'local_drive_coverage':drive_coverage,
         'coverage_sha256':loader.digest(coverage_path)[0],
         'publisher_sha256':loader.digest(pub / 'lake_publish_20261004.sh')[0], 'release':approval})
    return dict(held=False, path=str(pub), generation='refresh-'+args['run'], config=args['config'])


async def lake_stage(args: dict, stage: str) -> dict:
    """Execute one existing publisher stage; inputs prepared generation/stage, output marker receipt, publication effects scoped by stage."""
    cfg = config(args['config'])
    pub = Path(args['path'])
    if stage == 'finalize':
        current = await threaded_io(fingerprint, pub / 'lake_publish_20261004.tables.txt')
        prepared = json.loads((pub / 'source.json').read_text())
        if current != prepared['relations']:
            raise RuntimeError('Catalog changed during publication; previous LATEST retained')
        if 'local_drive_coverage' in prepared and await threaded_io(local_drive_coverage) != prepared['local_drive_coverage']:
            raise RuntimeError('Drive receipt generation changed during publication; previous LATEST retained')
        if not Path(cfg['publication_release']).exists() or json.loads(Path(cfg['publication_release']).read_text()).get('ready') is not True:
            raise RuntimeError('Parent publication release withdrawn; previous LATEST retained')
    env = dict(os.environ, LAKE_GENERATION=args['generation'], PGC=loader.catalog_container(),
               WORK=str(pub), VOL=cfg['catalog_volume'], TABLES=str(pub / 'lake_publish_20261004.tables.txt'),
               SQLFILE=str(pub / 'lake_publish_refresh_v1.sql'),LAKE_TAG='lake-refresh-'+args['generation'],
               LEDGER_TABLE='lake_publication_objects')
    # Environment is passed to the child without rendering credentials or inherited environment.
    old = {k:os.environ.get(k) for k in ('LAKE_GENERATION','PGC','WORK','VOL','TABLES','SQLFILE','LAKE_TAG','LEDGER_TABLE')}
    try:
        for key in old:
            os.environ[key] = env[key]
        result = await command(['bash',str(pub / 'lake_publish_20261004.sh'),stage],pub,stage,7200)
    finally:
        for key, value in old.items():
            if value is None:
                os.environ.pop(key,None)
            else:
                os.environ[key] = value
    if result['exit_code'] or not (pub / 'markers' / (stage+'.done')).exists():
        raise RuntimeError('Publisher stage failed: '+stage+'; retained artifacts at '+str(pub))
    if stage == 'schema':
        schema = pub / args['generation'] / 'schema.json'
        data = json.loads(schema.read_text())
        data['inventory_source'] = json.loads((pub / 'source.json').read_text())
        schema.write_text(json.dumps(data,indent=2))
    return dict(stage=stage, generation=args['generation'], artifacts=str(pub))


@activity.defn(name='casebible_lake_export_v1')
async def lake_export(args: dict) -> dict:
    """Export the explicitly scoped catalog relations as Parquet.

    Inputs: prepared publication references. Outputs: export marker and receipt.
    Effects: server-derived writes and catalog reads. Choose as the first publication stage.
    """
    return await lake_stage(args,'export')


@activity.defn(name='casebible_lake_schema_v1')
async def lake_schema(args: dict) -> dict:
    """Generate schema and source-coverage provenance for an exported generation.

    Inputs: prepared publication references. Outputs: schema marker and receipt.
    Effects: derived writes and catalog reads. Choose after export and before upload.
    """
    return await lake_stage(args,'schema')


@activity.defn(name='casebible_lake_upload_v1')
async def lake_upload(args: dict) -> dict:
    """Upload immutable derived lake objects for one generation.

    Inputs: publication references. Outputs: upload marker and receipt.
    Effects: add-only B2 lake writes. Choose after schema; source corpus objects are never changed.
    """
    return await lake_stage(args,'upload')


@activity.defn(name='casebible_lake_readback_v1')
async def lake_readback(args: dict) -> dict:
    """Read back the uploaded generation and compare hashes and counts.

    Inputs: publication references. Outputs: verification marker and receipt.
    Effects: retained derived downloads and catalog reads. Choose after upload and before finalize.
    """
    return await lake_stage(args,'readback')


@activity.defn(name='casebible_lake_finalize_v1')
async def lake_finalize(args: dict) -> dict:
    """Admit a verified manifest and advance LATEST only for unchanged verified sources.

    Inputs: publication references. Outputs: finalization or pointer-recovery receipt.
    Effects: additive artifact-ledger writes and derived lake pointer update. Choose only after verified readback.
    """
    return await lake_stage(args,'finalize')


@workflow.defn(name='CaseBibleInventoryRefreshV1')
class Refresh:
    """Orchestrate server inventory observation, catalog loading and optional verified publication.

    Inputs: configuration and mode references. Outputs: bounded coverage/publication references.
    Effects: delegates all I/O to Activities. Choose for scheduled refresh or an explicitly coordinated initial run.
    """
    def __init__(self):
        """Initialize the durable initial-copy gate; no inputs, output workflow state, no I/O; use only in refresh orchestration."""
        self.b2_released = False

    @workflow.signal(name='allow_b2_listing')
    async def allow_b2_listing(self) -> None:
        """Release the initial B2 listing after the parent preservation copy completes.

        Inputs/outputs: none. Effects: updates durable Workflow gate state.
        Choose only for the coordinated initial run; it does not release lake publication.
        """
        self.b2_released = True

    @workflow.run
    async def run(self, args: dict) -> dict:
        """Refresh all discovered buckets and gate publication on current verified coverage.

        Inputs: settings references and optional retained run/B2 release gate. Outputs: coverage/publication references.
        Effects: orchestrated catalog/provider operations via Activities. Choose for the complete refresh lifecycle.
        """
        base = {'config':args['config'], 'run':workflow.info().run_id}
        options = dict(start_to_close_timeout=timedelta(hours=3), heartbeat_timeout=timedelta(seconds=90), retry_policy=RetryPolicy(maximum_attempts=1))
        if args.get('registry_only'):
            return {'registry':await workflow.execute_activity('casebible_inventory_registry_freshness_v1',base,**options)}
        if args.get('replay_listing'):
            replay=dict(args['replay_listing'])
            replay['artifacts']=args['artifacts_root']+'/runs/'+workflow.info().run_id+'/b2-salem-data/load'
            return {'replay':await workflow.execute_activity('casebible_inventory_load_v1',replay,**options)}
        discovery = await workflow.execute_activity('casebible_inventory_discover_v1',base,**options)
        results = []
        raw_refs = []
        scopes = [('r2',b) for b in discovery['buckets']] + [('b2','salem-data')]
        if args.get('reuse_coverage'):
            retained = await workflow.execute_activity('casebible_inventory_retain_r2_v1',
                dict(base,coverage=args['reuse_coverage'],discovery=discovery),**options)
            results.extend(retained['results'])
            scopes = [('b2','salem-data')]
        for provider,bucket in scopes:
            if provider == 'b2' and args.get('wait_for_b2_release',False):
                await workflow.wait_condition(lambda:self.b2_released)
            listing_args = dict(base,provider=provider,bucket=bucket)
            if args.get('reuse_run'):
                listing_args['reuse_run'] = args['reuse_run']
            raw = await workflow.execute_activity('casebible_inventory_list_v1',listing_args,**options)
            if args.get('capture_first',False):
                raw_refs.append(raw)
            else:
                # Preserve the original branch for deterministic replay of earlier executions.
                results.append(await workflow.execute_activity('casebible_inventory_load_v1',raw,**options))
        for raw in raw_refs:
            results.append(await workflow.execute_activity('casebible_inventory_load_v1',raw,**options))
        verified = await workflow.execute_activity('casebible_inventory_coverage_v1',dict(base,discovery=discovery,results=results),**options)
        if not args.get('publish',True):
            return {'coverage':verified,'publication':'not_requested'}
        publication = await workflow.execute_activity('casebible_inventory_publication_prepare_v1',dict(base,coverage=verified),**options)
        if publication.get('held'):
            return {'coverage':verified,'publication':publication}
        stages = []
        for stage in STAGES:
            stages.append(await workflow.execute_activity('casebible_lake_'+stage+'_v1',publication,**options))
        return {'coverage':verified,'publication':stages}


@workflow.defn(name='CaseBibleInventoryPublishV1')
class Publish:
    """Publish an already verified inventory after the parent releases the publication gate.

    Inputs: config and retained coverage references. Outputs: held status or five stage receipts.
    Effects: all catalog and provider operations occur in Activities. Choose after initial inventory
    completion to avoid repeating listings; use Refresh for the scheduled inventory lifecycle.
    Byline: Codex GPT-6, 2026-10-06.
    """
    @workflow.run
    async def run(self, args: dict) -> dict:
        """Prepare and publish the retained verified coverage through five serial Activities.

        Inputs: server config and coverage receipt path. Outputs: publication stage references.
        Effects: delegates I/O to Activities and preserves the parent gate. Choose for coordinated publication.
        """
        base = {'config':args['config'], 'run':workflow.info().run_id,
                'coverage':{'verified':True, 'receipt':args['coverage']}}
        options = dict(start_to_close_timeout=timedelta(hours=3), heartbeat_timeout=timedelta(seconds=90),
                       retry_policy=RetryPolicy(maximum_attempts=1))
        publication = await workflow.execute_activity('casebible_inventory_publication_prepare_v1',base,**options)
        if publication.get('held'):
            return {'publication':publication}
        stages = []
        for stage in STAGES:
            stages.append(await workflow.execute_activity('casebible_lake_'+stage+'_v1',publication,**options))
        return {'coverage':args['coverage'],'publication':stages}


ACTIVITIES = [registry_freshness,discover,retain_r2,list_bucket,load_bucket,coverage,publication_prepare,lake_export,lake_schema,lake_upload,lake_readback,lake_finalize]


async def cli(args) -> None:
    """Manage the server worker, initial run and durable daily schedule.

    Inputs: parsed CLI and server config reference. Outputs: bounded operational receipts.
    Effects: starts authorized Temporal work or updates its schedule. Choose for lifecycle operations, not corpus manipulation.
    """
    cfg = config(args.config)
    client = await Client.connect(cfg.get('temporal_address','100.91.190.107:7233'))
    if args.operation == 'worker':
        async with Worker(client,task_queue=QUEUE,workflows=[Refresh,Publish],activities=ACTIVITIES,
                          max_concurrent_activities=1,workflow_runner=UnsandboxedWorkflowRunner()):
            print(json.dumps({'status':'polling','task_queue':QUEUE,'workflow':'CaseBibleInventoryRefreshV1',
                  'workflows':['CaseBibleInventoryRefreshV1','CaseBibleInventoryPublishV1'],
                  'activities':[activity._Definition.must_from_callable(fn).name for fn in ACTIVITIES],
                  'source_sha256':loader.digest(Path(__file__))[0],'execution_host':os.uname().nodename}),flush=True)
            await asyncio.Event().wait()
    elif args.operation == 'schedule':
        # America/New_York anchors 03:15 local (EDT now, EST after DST); SKIP prevents overlapping daily runs.
        handle = await client.create_schedule(SCHEDULE,Schedule(
            action=ScheduleActionStartWorkflow(Refresh.run,{'config':args.config,'publish':True,'capture_first':True},id='casebible-inventory-daily',task_queue=QUEUE,execution_timeout=timedelta(hours=23)),
            spec=ScheduleSpec(calendars=[ScheduleCalendarSpec(hour=[ScheduleRange(3)],minute=[ScheduleRange(15)])],time_zone_name='America/New_York'),
            policy=SchedulePolicy(overlap=ScheduleOverlapPolicy.SKIP,catchup_window=timedelta(hours=6)),
            state=ScheduleState(note='Owner authorized 2026-10-06; inventory daily; publication requires parent release')))
        description = await handle.describe()
        result = {'schedule_id':SCHEDULE,'overlap':description.schedule.policy.overlap.name,
                  'timezone':description.schedule.spec.time_zone_name,'next_actions':[str(v) for v in description.info.next_action_times]}
        save(Path(cfg['root'],'schedule-created.json'),result)
        print(json.dumps(result))
    elif args.operation == 'update-schedule':
        handle = client.get_schedule_handle(SCHEDULE)
        def update_action(value):
            """Update only the owned refresh action; input schedule description, output native update, preserves calendar/policy/pause settings."""
            existing = value.description.schedule
            if existing.action.task_queue != QUEUE:
                raise ValueError('Existing schedule belongs to another worker queue')
            existing.action = ScheduleActionStartWorkflow(Refresh.run,{'config':args.config,'publish':True,'capture_first':True},id='casebible-inventory-daily',task_queue=QUEUE,execution_timeout=timedelta(hours=23))
            return ScheduleUpdate(schedule=existing)
        await handle.update(update_action)
        print(json.dumps({'schedule_id':SCHEDULE,'updated':'action captures all raw observations before catalog loading; existing calendar/policy/state preserved'}))
    elif args.operation in ('run','publish','replay'):
        settings = {'config':args.config,'publish':args.publish,'wait_for_b2_release':args.wait_for_b2_release,'capture_first':True}
        entry = Refresh.run
        if args.operation == 'publish':
            if not args.coverage:
                raise ValueError('Publication requires --coverage pointing to the retained verified coverage receipt')
            settings = {'config':args.config,'coverage':args.coverage}
            entry = Publish.run
        if args.operation == 'replay':
            if not args.replay_listing or not args.replay_receipt:
                raise ValueError('Replay requires --replay-listing and --replay-receipt')
            settings={'config':args.config,'artifacts_root':cfg['root'],
                      'replay_listing':{'provider':'b2','bucket':'salem-data','listing':args.replay_listing,'receipt':args.replay_receipt}}
        if args.reuse_run:
            settings['reuse_run'] = args.reuse_run
        if args.reuse_coverage:
            if args.operation != 'run' or args.reuse_run:
                raise ValueError('--reuse-coverage requires run and cannot be combined with --reuse-run')
            settings['reuse_coverage'] = args.reuse_coverage
        handle = await client.start_workflow(entry,settings,id=args.workflow_id,task_queue=QUEUE,execution_timeout=timedelta(hours=23))
        print(json.dumps({'workflow_id':handle.id,'run_id':handle.first_execution_run_id}),flush=True)
        result = await handle.result()
        history = await handle.fetch_history()
        from temporalio.api.enums.v1 import EventType
        receipt = {'workflow_id':handle.id,'run_id':handle.first_execution_run_id,
                   'events':dict(Counter(EventType.Name(e.event_type) for e in history.events)), 'result':result,
                   'byline':'Codex GPT-6 2026-10-06'}
        work = Path(cfg['root'],'runs',handle.first_execution_run_id)
        save(work / 'temporal-receipt.json',receipt)
        print(json.dumps(receipt))
    elif args.operation == 'release-b2':
        await client.get_workflow_handle(args.workflow_id).signal('allow_b2_listing')
        print(json.dumps({'workflow_id':args.workflow_id,'signal':'allow_b2_listing'}))
    else:
        description = await client.get_schedule_handle(SCHEDULE).describe()
        from temporalio.api.workflowservice.v1 import DescribeTaskQueueRequest
        from temporalio.api.taskqueue.v1 import TaskQueue
        pollers = {}
        for task_type,name in ((1,'workflow'),(2,'activity')):
            response = await client.workflow_service.describe_task_queue(DescribeTaskQueueRequest(namespace='default',task_queue=TaskQueue(name=QUEUE),task_queue_type=task_type))
            pollers[name] = [{'identity':p.identity,'last_access':p.last_access_time.ToJsonString()} for p in response.pollers]
        print(json.dumps({'schedule_id':SCHEDULE,'paused':description.schedule.state.paused,
            'overlap':description.schedule.policy.overlap.name,'pollers':pollers,'next_actions':[str(v) for v in description.info.next_action_times]}))


def main() -> None:
    """Parse and dispatch the server refresh command-line operation.

    Inputs: CLI arguments. Outputs: bounded receipts. Effects: delegates authorized lifecycle operations.
    Choose worker/run/schedule/status or explicit B2 release; corpus mutation is outside this tool.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation',choices=['worker','run','publish','replay','schedule','update-schedule','status','release-b2'])
    parser.add_argument('--config',required=True)
    parser.add_argument('--workflow-id',default='casebible-inventory-initial-20261006')
    parser.add_argument('--publish',action='store_true')
    parser.add_argument('--wait-for-b2-release',action='store_true')
    parser.add_argument('--reuse-run',help='Retained R2 listing run reference after a catalog/worker failure')
    parser.add_argument('--coverage',help='Verified server coverage receipt for publication without relisting')
    parser.add_argument('--reuse-coverage',help='Verified prior coverage: retain R2 observations and refresh only B2')
    parser.add_argument('--replay-listing',help='Retained B2 raw listing for same-generation provider version replay')
    parser.add_argument('--replay-receipt',help='Original hash-validated whole-bucket command receipt for replay')
    asyncio.run(cli(parser.parse_args()))


if __name__ == '__main__':
    main()
