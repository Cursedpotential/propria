#!/usr/bin/env python3
"""Run one hash-guarded catalog pointer repair operation on the existing server catalog.

Inputs: one allowlisted stage, immutable job manifest and optional restored-table name.
Outputs: retained SQL, per-stage receipts and independent reader checks. Effects: metadata only;
no source object writes, transfers, extraction, inference, deletion or service lifecycle actions.
Choose within the one-shot Go/Temporal CatalogPointerRepair workflow, not as a pipeline runner.
Byline: Codex GPT-6, 2026-10-11; owner-authorized preservation and stale-pointer repair.
"""
from __future__ import annotations
import argparse, datetime as dt, gzip, hashlib, importlib.util, json, os, re, subprocess
from pathlib import Path


def digest(p):
    """Read an artifact and return SHA-256/length; no mutations; use for pinned repair inputs."""
    h=hashlib.sha256(); size=0
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b); size+=len(b)
    return h.hexdigest(),size


def pg(cfg, sql, readonly=False):
    """Execute one tagged metadata transaction; cancel only this job's query if the bounded client times out."""
    options='-c application_name='+cfg['repair_id']
    if readonly: options+=' -c default_transaction_read_only=on -c statement_timeout=900000'
    argv=['docker','exec','-i','--user','0','-e','PGOPTIONS='+options,cfg['container'],'psql','-U','postgres','-d',cfg['database'],'-X','-Atq','-v','ON_ERROR_STOP=1']
    try: r=subprocess.run(argv,input=sql,text=True,capture_output=True,timeout=1250)
    except subprocess.TimeoutExpired as exc:
        cancel_sql="SELECT pg_cancel_backend(pid) FROM pg_stat_activity WHERE datname="+q(cfg['database'])+" AND application_name="+q(cfg['repair_id'])+" AND pid<>pg_backend_pid();"
        cleanup=['docker','exec','-i','--user','0',cfg['container'],'psql','-U','postgres','-d',cfg['database'],'-X','-Atq','-v','ON_ERROR_STOP=1']
        try:
            canceled=subprocess.run(cleanup,input=cancel_sql,text=True,capture_output=True,timeout=30)
            Path(cfg['server_job'],'timeout-cancellation.json').write_text(json.dumps({'job':cfg['repair_id'],'query_cancel_only':True,'exit_code':canceled.returncode,'stdout':canceled.stdout,'stderr':canceled.stderr,'source_moves':0},indent=2))
        except subprocess.TimeoutExpired: pass
        raise RuntimeError('Bounded metadata client timed out; this job query cancellation attempted; verify rollback before continuation') from exc
    if r.returncode: raise RuntimeError('Catalog operation failed: '+r.stderr[-5000:])
    return r.stdout


def export_metadata(cfg,work,name,query):
    """Read retained metadata through DuckDB and stage CSV for PostgreSQL COPY; returns exact file identity."""
    target=Path(work,name+'.csv');identity_path=Path(work,name+'.csv.identity.json')
    if target.exists():
        if not identity_path.exists(): raise ValueError('Incomplete retained metadata CSV: '+name)
        prior=json.loads(identity_path.read_text())
        if prior['input_query_sha256']!=hashlib.sha256(query.encode()).hexdigest(): raise ValueError('Retained metadata query changed: '+name)
        if digest(target)!=(prior['sha256'],prior['bytes']): raise ValueError('Retained CSV changed: '+name)
        return prior
    escaped_query=query.replace("\\","\\\\").replace("\r","\\r").replace("\n","\\n")
    sql="SET duckdb.force_execution=off;\n\\copy (SELECT r['record']::text FROM duckdb.query(E"+q(escaped_query)+") r) TO STDOUT WITH (FORMAT csv)\n"
    argv=['docker','exec','-i','-e','PGOPTIONS=-c default_transaction_read_only=on -c statement_timeout=900000',cfg['container'],'psql','-U','postgres','-d',cfg['database'],'-X','-Atq','-v','ON_ERROR_STOP=1']
    with target.open('xb') as out:
        result=subprocess.run(argv,input=sql.encode(),stdout=out,stderr=subprocess.PIPE,timeout=1250)
    if result.returncode: raise RuntimeError('Read-only metadata export failed: '+result.stderr.decode()[-5000:])
    sha,size=digest(target);receipt={'sha256':sha,'bytes':size,'input_query_sha256':hashlib.sha256(query.encode()).hexdigest()}
    identity_path.write_text(json.dumps(receipt,indent=2));return receipt


def q(text):
    """Quote a SQL literal; no side effects; use only for pinned artifact paths and values."""
    return "'"+text.replace("'","''")+"'"


def checked_job(work):
    """Verify immutable job files before every stage; return config; read-only with fail-closed hashes."""
    work=Path(work)
    if work.resolve().parent != Path('/data/probata/volumes/catalog-recovery-20261008'):
        raise ValueError('Job path outside retained catalog-recovery directory')
    manifest=json.loads((work/'job-manifest.json').read_text())
    for x in manifest['files']:
        if digest(work/x['name']) != (x['sha256'],x['bytes']): raise ValueError('Job artifact changed: '+x['name'])
    cfg=json.loads((work/'config.json').read_text())
    if str(work)!=cfg['server_job']: raise ValueError('Job identity/path mismatch')
    return cfg


def fingerprints(cfg):
    """Read stable hashes/counts of protected catalog records; no mutations; use before/after maintenance."""
    objects={
      'atomic_units':('unit_id',608),
      'atomic_unit_members':('unit_id,key',128834),
      'casevault_placement':('plan_id,dst_key',606),
      'export_units_v1':('src,unit_root',542)}
    fields=[]
    for name,(order,count) in objects.items():
        fields.append(q(name)+",(SELECT json_build_object('rows',count(*),'md5',md5(string_agg(row_to_json(t)::text,E'\\n' ORDER BY "+order+"))) FROM raw_duck."+name+' t)')
    return json.loads(pg(cfg,'SELECT json_build_object('+','.join(fields)+');',True))


def save_sql(work,name,sql):
    """Retain exact SQL once and refuse collisions; output SHA-256; no database effects."""
    p=Path(work,name+'.sql')
    if p.exists():
        if p.read_text()!=sql: raise ValueError('Retained SQL differs: '+name)
    else: p.write_text(sql)
    return digest(p)[0]


def table_ddl(table):
    """Render the retained published columns and keys; output additive DDL; no database side effects."""
    columns=[]
    for c in table['columns']:
        if not re.fullmatch('[a-z0-9_]+',c['name']): raise ValueError('Unexpected column identifier')
        typ=c['pg_data_type']
        if typ not in ('text','bigint','integer','boolean','timestamp with time zone','numeric','double precision','jsonb'):
            raise ValueError('Unhandled retained column type: '+typ)
        columns.append('"'+c['name']+'" '+typ+(' NOT NULL' if not c['nullable'] else ''))
    for k in table['keys']:
        if k['type'] in ('PRIMARY KEY','UNIQUE'):
            columns.append(k['type']+' ('+','.join('"'+c+'"' for c in k['columns'])+')')
    if table['target']=='bucket_objects': columns.append('PRIMARY KEY(provider,bucket,listed_at,key)')
    return 'CREATE TABLE IF NOT EXISTS raw_duck.'+table['target']+' ('+','.join(columns)+');\n'


def restore_sql(table):
    """Build an additive exact-snapshot restore transaction; output SQL; retains conflicting existing rows by refusing apply."""
    name=table['target']; source=table['pg_path']; expected=table['rows']
    return ("SET statement_timeout='20min'; SET lock_timeout='20s'; SET duckdb.force_execution=off;\nBEGIN;\n"
      'SELECT pg_advisory_xact_lock(81020261011);\n'+table_ddl(table)+
      'CREATE TEMP TABLE restore_input (LIKE raw_duck.'+name+') ON COMMIT DROP;\n'+
      'CREATE TEMP TABLE restore_json(record text) ON COMMIT DROP;\n'+
      '\\copy restore_json FROM '+q(table['staged_csv'])+' WITH (FORMAT csv)\n'+
      'INSERT INTO restore_input SELECT p.* FROM restore_json j CROSS JOIN LATERAL jsonb_populate_record(NULL::raw_duck.'+name+',j.record::jsonb) p;\n'+
      'DO $$ BEGIN IF (SELECT count(*) FROM restore_input)<>'+str(expected)+" THEN RAISE EXCEPTION 'Snapshot count changed'; END IF; "
      'IF (SELECT count(*) FROM raw_duck.'+name+') NOT IN(0,'+str(expected)+") THEN RAISE EXCEPTION 'Existing catalog has concurrent rows; refusing overwrite'; END IF; END $$;\n"+
      'INSERT INTO raw_duck.'+name+' SELECT * FROM restore_input WHERE NOT EXISTS(SELECT 1 FROM raw_duck.'+name+');\n'+
      'DO $$ BEGIN IF EXISTS(SELECT * FROM restore_input EXCEPT ALL SELECT * FROM raw_duck.'+name+') '
      'OR EXISTS(SELECT * FROM raw_duck.'+name+" EXCEPT ALL SELECT * FROM restore_input) THEN RAISE EXCEPTION 'Exact restored history differs'; END IF; END $$;\nCOMMIT;\n"+
      "SELECT json_build_object('table',"+q(name)+",'rows',count(*),'snapshot_exact',true) FROM raw_duck."+name+';\n')


def validate_resume(cfg,work):
    """Reuse pinned committed stages; verify exact inputs, current inventory and protected native memberships."""
    resume=cfg['resume_from'];prior=Path(resume['work'])
    if prior.resolve().parent!=Path('/data/probata/volumes/catalog-recovery-20261008'): raise ValueError('Invalid predecessor job')
    for item in resume['files']:
        if digest(prior/item['name'])!=(item['sha256'],item['bytes']): raise ValueError('Predecessor proof changed: '+item['name'])
    for table in cfg['tables']:
        if digest(table['path'])!=(table['sha256'],table['bytes']): raise ValueError('Snapshot changed')
        r=json.loads((prior/('restore-'+table['target']+'.receipt.json')).read_text())
        if r['rows']!=table['rows'] or r['exact_snapshot_difference']!=0: raise ValueError('Restore proof is not complete')
    if digest(cfg['listing']['path'])!=(cfg['listing']['sha256'],cfg['listing']['bytes']): raise ValueError('Listing changed')
    invresume=cfg.get('resume_after_inventory')
    if not invresume: raise ValueError('This continuation requires a pinned completed inventory')
    invprior=Path(invresume['work'])
    if invprior.resolve().parent!=prior.parent: raise ValueError('Invalid inventory predecessor')
    for item in invresume['files']:
        if digest(invprior/item['name'])!=(item['sha256'],item['bytes']): raise ValueError('Inventory predecessor changed: '+item['name'])
    receipt=json.loads((invprior/'inventory.receipt.json').read_text())
    if receipt!=invresume['inventory_receipt'] or receipt['inventory']['status']!='complete' or not receipt['no_source_object_writes']: raise ValueError('Inventory receipt mismatch')
    state=json.loads(pg(cfg,"SELECT json_build_object('rows',count(*),'october11_rows',count(*) FILTER(WHERE listed_at='2026-10-11T05:59:57Z'::timestamptz),'pointer_relation',to_regclass('raw_duck.catalog_pointer_payloads')) FROM raw_duck.bucket_objects;",True))
    if state!={'rows':invresume['required_bucket_rows'],'october11_rows':invresume['required_fresh_rows'],'pointer_relation':None}: raise ValueError('Rolled-back alias/current inventory state differs: '+str(state))
    pointer=invresume['pointer_csv']
    if digest(pointer['path'])!=(pointer['sha256'],pointer['bytes']): raise ValueError('Prepared pointer CSV changed')
    query=json.loads((Path(work)/'aliases-query.json').read_text())['query']
    if hashlib.sha256(query.encode()).hexdigest()!=pointer['input_query_sha256']: raise ValueError('Prepared pointer query differs')
    before=fingerprints(cfg)
    if before!=json.loads((prior/'protected-before.json').read_text()): raise ValueError('Protected native memberships changed')
    Path(work,'protected-before.json').write_text(json.dumps(before,indent=2))
    prepared=json.loads((invprior/'inventory-prepared.json').read_text())
    for name,identity in prepared.items():
        location=Path(identity.get('path',str(invprior/'inventory'/name)))
        if digest(location)!=(identity['sha256'],identity['bytes']): raise ValueError('Prepared inventory artifact changed: '+name)
    Path(work,'inventory-prepared.json').write_text(json.dumps(prepared,indent=2))
    backup=prior/'catalog-before.sql.gz'
    result={'dry_run':'validated_continuation','predecessor':str(prior),'inventory_predecessor':str(invprior),'completed_restores_reused':10,'completed_inventory_reused':True,'starting_inventory':state,'protected_before':before,'metadata_backup':{'path':str(backup),'sha256':digest(backup)[0],'bytes':backup.stat().st_size},'source_files_to_move':0,'source_files_to_delete':0,'package_memberships_to_change':0,'home_changes_authorized':False,'pointer_input':pointer,'locator_batch_id':cfg['locator_batch_id']}
    Path(work,'dry-run.json').write_text(json.dumps(result,indent=2));return result


def validate(cfg,work):
    """Validate retained listing/snapshots and preserve catalog metadata before writes; output dry-run/backup refs; writes receipts only."""
    if cfg.get('resume_from'): return validate_resume(cfg,work)
    for t in cfg['tables']:
        if digest(t['path'])!=(t['sha256'],t['bytes']): raise ValueError('Snapshot hash/size mismatch: '+t['name'])
        save_sql(work,'restore-'+t['target'],restore_sql(t))
    listing=cfg['listing']
    if digest(listing['path'])!=(listing['sha256'],listing['bytes']): raise ValueError('B2 listing hash/size mismatch')
    # The original set -e wrapper completed finish/hash/count, then exited on a stray CR-only line.
    # Preserve the inference and actual argv; do not relabel wrapper exit 1 as a directly captured command code.
    command={'command':['rclone','--config','/data/probata/secrets/rclone.conf','lsjson','b2:salem-data','--recursive','--files-only','--hash','--no-mimetype','--fast-list','--contimeout','10s','--timeout','45s','--retries','1','--low-level-retries','2'],
      'started_at':listing['started_at'],'ended_at':listing['ended_at'],'exit_code':0,'exit_code_basis':'inferred from original set -e wrapper reaching finish, sha256sum and wc',
      'wrapper_exit_code':1,'wrapper_note':'stray CR-only trailing command after successful listing; original transcript and command retained',
      'provider':'b2','bucket':'salem-data','scope':'whole_bucket','raw_sha256':listing['sha256'],'raw_bytes':listing['bytes']}
    spec=importlib.util.spec_from_file_location('retained_loader',Path(work,'bucket_objects_load.py'))
    loader=importlib.util.module_from_spec(spec); spec.loader.exec_module(loader)
    inv=Path(work,'inventory'); inv.mkdir(exist_ok=True)
    if (inv/'validation.json').exists():
        r=json.loads((inv/'validation.json').read_text())
        if r['raw_sha256']!=listing['sha256'] or r['status']!='complete': raise ValueError('Existing inventory preparation differs')
    else:
        r=loader.prepare('b2','salem-data',Path(listing['path']),command,inv)
        if r['status']!='complete' or r['object_count']!=listing['objects'] or r['object_bytes']!=listing['object_bytes']:
            raise ValueError('Whole-bucket generation validation failed')
        (inv/'load.sql').write_text(loader.load_sql(r,inv/'objects.tsv'))
    prepared={name:{'sha256':digest(inv/name)[0],'bytes':digest(inv/name)[1]} for name in ('validation.json','objects.tsv','load.sql')}
    prepared_path=work/'inventory-prepared.json'
    if prepared_path.exists() and json.loads(prepared_path.read_text())!=prepared: raise ValueError('Prepared inventory changed')
    if not prepared_path.exists(): prepared_path.write_text(json.dumps(prepared,indent=2))
    before=fingerprints(cfg)
    p=Path(work,'protected-before.json')
    if p.exists():
        if json.loads(p.read_text())!=before: raise ValueError('Protected metadata changed since preflight')
    else: p.write_text(json.dumps(before,indent=2))
    backup=Path(work,'catalog-before.sql.gz')
    if not backup.exists():
        argv=['docker','exec',cfg['container'],'pg_dump','-U','postgres','-d',cfg['database'],'--no-owner','--no-privileges']
        for name in ('catalog_registry','source_occurrences','atomic_units','atomic_unit_members','casevault_placement','export_units_v1'):
            argv += ['--table','raw_duck.'+name]
        with gzip.open(backup,'xb') as out:
            p=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60)
            if p.returncode: raise RuntimeError('Metadata backup failed')
            out.write(p.stdout)
    result={'dry_run':'validated','input_snapshots':len(cfg['tables']),'listing':r,'protected_before':before,
       'metadata_backup':{'path':str(backup),'sha256':digest(backup)[0],'bytes':backup.stat().st_size},
       'source_files_to_move':0,'source_files_to_delete':0,'package_memberships_to_change':0,
       'home_changes_authorized':False,'locator_matches_are_final_homes':False}
    Path(work,'dry-run.json').write_text(json.dumps(result,indent=2))
    return {'dry_run':'validated','backup_sha256':digest(backup)[0],'listing_objects':r['object_count']}


def execute(stage,work,table=None):
    """Execute one allowlisted stage, retain output/receipt and refuse unreviewed SQL changes; output bounded status."""
    cfg=checked_job(work); work=Path(work)
    if stage=='validate': result=validate(cfg,work)
    elif stage=='restore':
        t=next(t for t in cfg['tables'] if t['target']==table)
        csv_identity=export_metadata(cfg,work,'restore-'+table,'SELECT to_json(t) AS record FROM read_parquet('+q(t['pg_path'])+') t')
        sql=restore_sql(t); sha=save_sql(work,'restore-'+table,sql)
        output=pg(cfg,sql); Path(work,'restore-'+table+'.log').write_text(output)
        result={'restored_table':table,'rows':t['rows'],'sql_sha256':sha,'staged_metadata':csv_identity,'exact_snapshot_difference':0}
    elif stage=='inventory':
        prepared=json.loads((work/'inventory-prepared.json').read_text())
        for name,identity in prepared.items():
            if digest(Path(identity.get('path',str(work/'inventory'/name))))!=(identity['sha256'],identity['bytes']): raise ValueError('Prepared inventory changed: '+name)
        sql=(work/'inventory/load.sql').read_text()
        # The loader generated this exact transaction from the pinned complete listing.
        output=pg(cfg,sql); (work/'inventory/load.log').write_text(output)
        result={'inventory':json.loads(output.strip().splitlines()[-1]),'sql_sha256':digest(work/'inventory/load.sql')[0]}
    elif stage in ('aliases','views'):
        sql=(work/(stage+'.sql')).read_text()
        if stage=='aliases':
            query=json.loads((work/'aliases-query.json').read_text())['query']
            if cfg.get('resume_after_inventory'):
                pointer=cfg['resume_after_inventory']['pointer_csv']
                if digest(pointer['path'])!=(pointer['sha256'],pointer['bytes']) or hashlib.sha256(query.encode()).hexdigest()!=pointer['input_query_sha256']: raise ValueError('Reused pointer metadata changed')
                (work/'pointer-input.csv.identity.json').write_text(json.dumps(pointer,indent=2))
            else: export_metadata(cfg,work,'pointer-input',query)
        output=pg(cfg,sql)
        (work/(stage+'.log')).write_text(output)
        result={'stage':stage,'sql_sha256':digest(work/(stage+'.sql'))[0],'output':output[-2500:]}
    elif stage=='readback':
        before=json.loads((work/'protected-before.json').read_text()); after=fingerprints(cfg)
        if before!=after: raise ValueError('Protected IDs, memberships, placement/history changed')
        sql=(work/'readback.sql').read_text(); output=pg(cfg,sql,True)
        (work/'readback.log').write_text(output)
        result={'protected_before_equals_after':True,'sql_sha256':digest(work/'readback.sql')[0],'reader_readback_log':str(work/'readback.log')}
    else: raise ValueError('Unknown metadata repair stage')
    result.update(repair_id=cfg['repair_id'],stage=stage,table=table,execution_host=os.uname().nodename,
      observed_at=dt.datetime.now(dt.timezone.utc).isoformat(),no_source_object_writes=True)
    (work/(stage+('-'+table if table else '')+'.receipt.json')).write_text(json.dumps(result,indent=2))
    return result


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('stage',choices=['validate','restore','inventory','aliases','views','readback'])
    ap.add_argument('--work',required=True); ap.add_argument('--table')
    a=ap.parse_args(); print(json.dumps(execute(a.stage,a.work,a.table)))
