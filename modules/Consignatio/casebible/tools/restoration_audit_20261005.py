"""Build a read-only restoration difference report from existing catalog and version receipts.

Inputs: one allowlisted stage and a new server receipt directory. Outputs: immutable
JSON evidence, candidate manifest and hash readback. Effects: SELECT-only PostgreSQL,
read-only SQLite and B2 metadata requests; writes derived receipts only. Choose this
report before restoration; it never selects canonical survivors or changes sources.
Byline: Codex, GPT-6, 2026-10-05.
"""
from __future__ import annotations

import argparse
import base64
import concurrent.futures
import csv
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

COURT = Path('/data/consignatio/court-ready-20261001')
CONTEXT = Path('/data/consignatio/receipts/context-files-20261004-v5')
QUERIES = {
    'generations': "SELECT provider,bucket,listed_at,count(*) AS objects FROM raw_duck.bucket_objects_current GROUP BY 1,2,3 ORDER BY 1,2",
    'restore': """WITH g AS (SELECT from_where AS file_id,count(*) AS occurrence_count,
      jsonb_agg(jsonb_build_object('item',item,'size',size,'reason',reason) ORDER BY item) AS occurrences
      FROM raw_duck.grab_plan_20260930 WHERE kind='restore_b2_version' GROUP BY from_where)
      SELECT g.*,v.object_key AS source_key,v.size,v.sha1,v.source_metadata,v.generation_id
      FROM g LEFT JOIN catalog_reconcile.object_versions v USING(file_id) ORDER BY g.file_id""",
    'historical_grab': "SELECT * FROM raw_duck.grab_plan_20260930 ORDER BY kind,status,item",
    'integrity_counts': "SELECT integrity_status,count(*) AS rows FROM raw_duck.source_occurrences GROUP BY 1",
    'hash_proof_counts': "SELECT status,count(*) AS rows,sum(size_read) AS bytes_read FROM raw_duck.hash_pass_20261001 GROUP BY 1",
    'recovery_counts': "SELECT status,detected_type,count(*) AS rows FROM raw_duck.recovery_integrity_20260916 GROUP BY 1,2",
    'affected_counts': "SELECT count(*) AS deleted_placements,count(DISTINCT (canonical_key,size)) AS affected_canonical_groups,sum(size) AS historical_deleted_bytes FROM raw_duck.vault_delete_v7",
    'residual_cleanup_counts': "SELECT count(*) AS extra_copies,count(DISTINCT (sha1,size)) AS byte_groups FROM raw_duck.vault_onecopy_extra_20260916",
    'affected_groups': """WITH affected AS (SELECT canonical_key,size,count(*) AS deleted_placements,
      min(dest_key) AS historical_deleted_key FROM raw_duck.vault_delete_v7 GROUP BY canonical_key,size),
      current_b2 AS (SELECT sha1,size,count(*) AS recorded_copies,min(key) AS recorded_key
      FROM raw_duck.bucket_objects_current WHERE provider='b2' AND bucket='salem-data' GROUP BY sha1,size)
      SELECT a.*,k.dest_key AS historic_kept_key,h.sha1,
      coalesce(c.recorded_copies,0) AS recorded_copies,c.recorded_key,
      CASE WHEN h.sha1 IS NULL THEN 'identity_unknown' WHEN c.sha1 IS NULL THEN 'no_hash_match_in_recorded_b2'
      ELSE 'bytes_recorded_reassess_source_metadata_and_unit' END AS assessment
      FROM affected a LEFT JOIN raw_duck.vault_keep_v7 k USING(canonical_key,size)
      LEFT JOIN raw_duck.vault_objects_20260916_r4 h ON h.key=k.dest_key AND h.size=a.size
      LEFT JOIN current_b2 c ON c.sha1=h.sha1 AND c.size=a.size
      ORDER BY a.canonical_key,a.size""",
    'candidate_sample': """WITH ids AS (SELECT canonical_key,size FROM raw_duck.vault_delete_v7
      GROUP BY canonical_key,size HAVING count(*)>1 ORDER BY count(*) DESC,canonical_key,size LIMIT 12)
      SELECT s.source,s.scope,s.path,s.size,s.source_id,s.native_hash_kind,s.native_hash,s.md5,s.b2_key,s.metadata,
      s.integrity_status,s.integrity_reason FROM raw_duck.source_occurrences s JOIN ids i
      ON s.b2_key=i.canonical_key AND s.size=i.size ORDER BY s.b2_key,s.source,s.path""",
    'source_counts': "SELECT source,scope,count(*) AS rows,count(*) FILTER(WHERE metadata IS NOT NULL AND metadata<>'{}'::jsonb) AS with_metadata FROM raw_duck.source_occurrences GROUP BY 1,2 ORDER BY 1,2",
}


def stamp():
    """Return an observation timestamp; inputs none, effects none, choose for receipt clocks."""
    return datetime.now(timezone.utc).isoformat()


def read_json(path):
    """Read one derived receipt; input path, output JSON, read-only effect, no source-body reads."""
    return json.loads(path.read_text(encoding='utf-8'))


def write_json(path, value):
    """Write a new immutable derived receipt; refuses overwrite and leaves failures retained."""
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def digest(path):
    """Fingerprint a derived file; input path, output SHA256, read-only bounded streaming."""
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(65536), b''):
            h.update(block)
    return h.hexdigest()


def pg_rows(query):
    """Execute one fixed catalog SELECT; returns lossless JSON rows and enforces read-only SQL."""
    names = subprocess.check_output(['docker','ps','--format','{{.Names}}'], text=True).splitlines()
    matches = [name for name in names if name.startswith('casebible-pg-')]
    if len(matches) != 1:
        raise RuntimeError('expected one catalog container')
    cmd = ['docker','exec','-i','-e','PGOPTIONS=-c default_transaction_read_only=on -c statement_timeout=180000 -c lock_timeout=5000 -c enable_nestloop=off -c work_mem=128MB',
           matches[0],'psql','-X','-q','-A','-t','-U','postgres','-d','casebible','-v','ON_ERROR_STOP=1']
    sql = 'SELECT row_to_json(q)::text FROM (' + query + ') q;'
    proc = subprocess.run(cmd, input=sql, text=True, capture_output=True, timeout=200)
    if proc.returncode:
        raise RuntimeError('catalog SELECT failed: '+proc.stderr[:500])
    return [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]


def catalog(work):
    """Export fixed catalog evidence; outputs new report files, never changes catalog or ranks survivors."""
    for name, query in QUERIES.items():
        rows = pg_rows(query)
        write_json(work/(name+'.json'), rows)
        print(json.dumps({'query':name,'rows':len(rows)}), flush=True)
    write_json(work/'catalog_receipt.json', {'at':stamp(),'host':os.uname().nodename,
      'read_only':True,'queries':{name:hashlib.sha256(query.encode()).hexdigest() for name,query in QUERIES.items()}})


def ledger_rows(path):
    """Read an existing operation ledger without locks/writes; returns full rows for exact-ID comparison."""
    con = sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)
    con.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in con.execute('SELECT * FROM op ORDER BY file_id')]
    finally:
        con.close()


def ledgers(work):
    """Reconcile historical restore occurrences to exact completed version IDs; writes derived evidence only."""
    restore = read_json(work/'restore.json')
    operations = ledger_rows(COURT/'copy/restore/ledger.sqlite')
    by_id = {row['file_id']:row for row in operations if row['mode']=='restore'}
    with (COURT/'copy/restore.tsv').open(encoding='utf-8',newline='') as stream:
        listed = list(csv.DictReader(stream,delimiter='\t'))
    list_ids = {row['file_id'] for row in listed}
    expected = {row['file_id'] for row in restore}
    results=[]
    for row in restore:
        op=by_id.get(row['file_id'])
        exact=bool(op and op['src_key']==row['source_key'] and op['size']==row['size'] and op['sha1']==row['sha1'])
        complete=bool(exact and op['status'] in ('ok','skipped_same') and op['new_file_id'])
        results.append({**row,'ledger':op,'ledger_identity_matches':exact,
                        'completed_operation_recorded':complete,'current_body_integrity':'unassessed'})
    write_json(work/'restore_reconciliation.json',results)
    write_json(work/'ledger_receipt.json',{'at':stamp(),'occurrence_rows':sum(row['occurrence_count'] for row in restore),
      'distinct_versions':len(expected),'listed_versions':len(list_ids),'expected_not_listed':sorted(expected-list_ids),
      'listed_not_expected':sorted(list_ids-expected),'recorded_completed':sum(row['completed_operation_recorded'] for row in results),
      'inputs':{str(path):digest(path) for path in [COURT/'copy/restore.tsv',COURT/'copy/restore.log',COURT/'copy/restore/ledger.sqlite']}})
    for name,path in [('hash_results',COURT/'hash-pass/results.tsv'),('quickxor_results',COURT/'hash-pass/quickxor_results.tsv'),('moved_sms_results',COURT/'hash-pass/moved_sms_results.tsv')]:
        with path.open(encoding='utf-8',newline='') as stream:
            rows=list(csv.DictReader(stream,delimiter='\t'))
        write_json(work/(name+'.json'),{'path':str(path),'sha256':digest(path),'rows':rows})
    write_json(work/'stopped_context.json',read_json(CONTEXT/'stopped-v5-exact-objects.json'))


class MetadataB2:
    """Read exact B2 version and current-key metadata; no upload, copy, hide or delete APIs exist here.

    Inputs: existing server credential file. Outputs: bounded provider records.
    Effects: authorization and allowlisted read requests only. Choose for current
    placement evidence; these metadata reads do not prove payload integrity.
    """
    def __init__(self):
        """Load existing credentials in memory and authorize metadata reads without logging secrets."""
        values={}
        for line in Path('/data/consignatio/secrets/rclone-b2-intake.env').read_text().splitlines():
            match=re.match(r'^\s*(?:export\s+)?(RCLONE_CONFIG_B2_(?:ACCOUNT|KEY))\s*=\s*(.*?)\s*$',line)
            if match:
                values[match[1]]=match[2].strip('\"\'')
        credential=values['RCLONE_CONFIG_B2_ACCOUNT']+':'+values['RCLONE_CONFIG_B2_KEY']
        request=urllib.request.Request('https://api.backblazeb2.com/b2api/v3/b2_authorize_account',
          headers={'Authorization':'Basic '+base64.b64encode(credential.encode()).decode()})
        with urllib.request.urlopen(request,timeout=60) as response:
            auth=json.load(response)
        self.api=auth['apiInfo']['storageApi']['apiUrl']; self.token=auth['authorizationToken']
        buckets=self.call('b2_list_buckets',{'accountId':auth['accountId'],'bucketName':'salem-data'})
        self.bucket=buckets['buckets'][0]['bucketId']

    def call(self,name,body):
        """Run one strictly allowlisted metadata API; errors remain failures and cannot trigger writes."""
        if name not in ('b2_list_buckets','b2_get_file_info','b2_list_file_names'):
            raise ValueError('metadata-only API')
        request=urllib.request.Request(self.api+'/b2api/v3/'+name,data=json.dumps(body).encode(),
          headers={'Authorization':self.token,'Content-Type':'application/json'})
        with urllib.request.urlopen(request,timeout=60) as response:
            return json.load(response)

    def check(self,row):
        """Compare recorded restore version and current destination; output metadata evidence, never source bytes."""
        op=row['ledger']
        result={'source_file_id':row['file_id'],'checked_at':stamp(),'status':'unknown'}
        if not row['completed_operation_recorded']:
            result['reason']='completion_not_proven'; return result
        try:
            original=self.call('b2_get_file_info',{'fileId':row['file_id']})
            restored=self.call('b2_get_file_info',{'fileId':op['new_file_id']})
            listed=self.call('b2_list_file_names',{'bucketId':self.bucket,'startFileName':op['dest_key'],'prefix':op['dest_key'],'maxFileCount':1})
            visible=next((f for f in listed.get('files',[]) if f['fileName']==op['dest_key'] and f.get('action')=='upload'),None)
            result.update({'original':original,'restored':restored,'visible':visible})
            sha=lambda f:f.get('contentSha1') or f.get('fileInfo',{}).get('large_file_sha1')
            identity=all(f['contentLength']==row['size'] and sha(f)==row['sha1'] for f in (original,restored))
            metadata=original.get('fileInfo',{})==restored.get('fileInfo',{})
            current=bool(visible and visible['fileId']==op['new_file_id'])
            result.update({'version_identity_matches':identity,'original_metadata_preserved':metadata,'current_is_restored_version':current,
              'status':'restore_operation_verified_no_repeat' if identity and metadata and current else 'restore_needs_review',
              'body_integrity':'unassessed','unit_completeness':'unassessed'})
        except Exception as exc:
            result.update({'status':'provider_check_failed','error_type':type(exc).__name__})
        return result


def provider(work):
    """Validate the finite restore set using current B2 metadata; outputs per-version results, no transfers."""
    rows=read_json(work/'restore_reconciliation.json')
    reuse=os.environ.get('RESTORATION_AUDIT_REUSE_PROVIDER')
    if reuse:
        source=Path(reuse).resolve()
        if source!=Path('/data/consignatio/restoration-audit-20261005/run01/provider_readback.json'):
            raise ValueError('unapproved metadata receipt reuse')
        prior=read_json(source)
        checks={r['source_file_id']:r for r in prior}
        if len(checks)!=len(rows):
            raise RuntimeError('provider receipt scope mismatch')
        for row in rows:
            check=checks[row['file_id']]
            if row['completed_operation_recorded'] and (check.get('restored',{}).get('fileId')!=row['ledger']['new_file_id']
              or check.get('original',{}).get('contentLength')!=row['size']):
                raise RuntimeError('provider receipt identity changed')
        write_json(work/'provider_readback.json',prior)
        write_json(work/'provider_reuse_receipt.json',{'source':str(source),'sha256':digest(source),'readback_at':stamp(),
          'reason':'same exact source/restored version set checked earlier in this run session; no duplicate metadata requests'})
        return
    reader=MetadataB2()
    results=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(reader.check,rows):
            results.append(result)
            if len(results)%25==0:
                print(json.dumps({'checked':len(results),'total':len(rows)}),flush=True)
    write_json(work/'provider_readback.json',results)


def manifest(work):
    """Produce candidate actions and exact no-repeat restore rows; writes private report, no survivor promotion."""
    rows=[]
    checks={row['source_file_id']:row for row in read_json(work/'provider_readback.json')}
    for candidate in read_json(work/'restore_reconciliation.json'):
        check=checks[candidate['file_id']]
        rows.append({'kind':'restore_operation','identity':candidate['file_id'],'source':candidate,'provider_check':check,
          'action':'no_repeat_restore' if check['status']=='restore_operation_verified_no_repeat' else 'hold_for_review',
          'transfer_bytes':0,'canonical_selection':'unassessed','body_integrity':'unassessed','unit_completeness':'unassessed'})
    for candidate in read_json(work/'affected_groups.json'):
        rows.append({'kind':'historic_folder_selection','identity':{'canonical_key':candidate['canonical_key'],'sha1':candidate['sha1'],'size':candidate['size']},
          'source':candidate,'action':'assess_original_date_metadata_and_unit','transfer_bytes':None,
          'candidate_equivalence':'unassessed','date_winner':None,'metadata_winner':None,'integrity':'unassessed'})
    for candidate in read_json(work/'historical_grab.json'):
        if candidate['kind']=='restore_b2_version': continue
        rows.append({'kind':'historical_gap_candidate','source':candidate,'action':'reconcile_completed_and_current_evidence',
                     'transfer_bytes':None,'old_status_is_not_current_authority':True})
    path=work/'change_manifest.jsonl'
    with path.open('x',encoding='utf-8') as stream:
        for row in rows:
            stream.write(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n')
    summary={'at':stamp(),'host':os.uname().nodename,'stage':'first_report_slice','source_bytes_changed':0,
      'source_transfers':0,'catalog_writes':0,'manifest_rows':len(rows),'actions':dict(Counter(row['action'] for row in rows)),
      'restore':read_json(work/'ledger_receipt.json'),'provider_status':dict(Counter(row['status'] for row in checks.values())),
      'affected':read_json(work/'affected_counts.json'),'hash_proof_counts':read_json(work/'hash_proof_counts.json'),
      'generations':read_json(work/'generations.json'),
      'scope_limits':['Historical byte groups are assessment candidates, not equivalent source units.',
        'No canonical date/metadata winners or format/package completeness claimed.',
        'Current provider readback covers the 324 historical restore versions only.',
        'Stopped Context_Files readback is retained historical evidence, not a fresh provider check.',
        'Historical gap rows still need exact completed/current reconciliation.']}
    write_json(work/'summary.json',summary)
    write_json(work/'manifest_receipt.json',{'at':stamp(),'files':{p.name:{'sha256':digest(p),'bytes':p.stat().st_size}
      for p in sorted(work.iterdir()) if p.is_file() and p.suffix in ('.json','.jsonl')}})
    print(json.dumps({'manifest_rows':len(rows),'actions':summary['actions'],'provider_status':summary['provider_status']}),flush=True)


def readback(work):
    """Independently verify every derived manifest artifact and conservation count; produces terminal receipt."""
    receipt=read_json(work/'manifest_receipt.json')
    for name,expected in receipt['files'].items():
        path=work/name
        if path.stat().st_size!=expected['bytes'] or digest(path)!=expected['sha256']:
            raise RuntimeError('derived artifact mismatch: '+name)
    with (work/'change_manifest.jsonl').open(encoding='utf-8') as stream:
        count=sum(1 for line in stream if json.loads(line))
    summary=read_json(work/'summary.json')
    if count!=summary['manifest_rows']:
        raise RuntimeError('manifest count mismatch')
    write_json(work/'readback.json',{'verified_at':stamp(),'files':len(receipt['files']),'manifest_rows':count,
      'summary_sha256':digest(work/'summary.json'),'manifest_sha256':digest(work/'change_manifest.jsonl'),
      'receipt_sha256':digest(work/'manifest_receipt.json'),'source_bytes_changed':0})


def main():
    """Run one fixed report stage; inputs CLI, outputs receipt, effects limited to the named stage."""
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['catalog','ledgers','provider','manifest','readback'])
    parser.add_argument('--work',required=True)
    args=parser.parse_args()
    work=Path(args.work).resolve()
    if not str(work).startswith('/data/consignatio/restoration-audit-20261005/') or '..' in Path(args.work).parts:
        raise ValueError('dedicated server receipt path required')
    work.mkdir(parents=True,exist_ok=True)
    globals()[args.stage](work)


if __name__=='__main__':
    main()
