#!/usr/bin/env python3
"""Find hash-backed B2 coverage or preserve previously excluded R2 material without changing originals.

Inputs: existing R2 proof/catalog and configured rclone remotes on ovh-files.
Outputs: exact occurrence/hash/destination manifest and independently verified copy receipts.
Side effects: immutable copies into existing Recovered/_Incoming and append preservation receipts.
Choose for the owner's TL/TheBigOne and historical exclusion correction, not survivor selection.
Byline: Codex · GPT-6 · 2026-10-06.
"""
import asyncio
import concurrent.futures
import hashlib
import json
import subprocess
import sys
from collections import Counter
from datetime import timedelta
from pathlib import Path
from temporalio import activity, workflow
from temporalio.client import Client
from temporalio.common import RetryPolicy
from temporalio.worker import Worker, UnsandboxedWorkflowRunner

STAGES = ("prepare", "hash_sources", "copy", "verify_copies", "record")
DEST = "consignatio/casevault/Recovered/_Incoming/r2-preservation-20261006/"


def pg(sql):
    """Execute bounded catalog SQL; input SQL, output text, effects limited to the supplied transaction."""
    names = subprocess.check_output(["docker", "ps", "--format", "{{.Names}}"], text=True).splitlines()
    matches = [n for n in names if n.startswith("casebible-pg-")]
    if len(matches) != 1:
        raise ValueError("ambiguous catalog container")
    return subprocess.run(["docker","exec","-i",matches[0],"psql","-U","postgres","-d","casebible","-X","-At","-v","ON_ERROR_STOP=1"],input=sql,text=True,capture_output=True,check=True).stdout


def stream_hash(remote):
    """Hash every byte from one remote object; input locator, output size/SHA1/SHA256/MD5, no source writes."""
    proc = subprocess.Popen(["rclone","cat",remote],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    hashes = {name:hashlib.new(name) for name in ("sha1","sha256","md5")}
    size = 0
    while chunk := proc.stdout.read(4*1024*1024):
        size += len(chunk)
        for h in hashes.values():
            h.update(chunk)
    error = proc.stderr.read().decode(errors="replace")
    if proc.wait():
        raise RuntimeError(error[-1000:])
    return {"size":size,**{name:h.hexdigest() for name,h in hashes.items()}}


def prepare(work):
    """Export exact source and B2 hash links for named folders and historically excluded R2 candidates.

    Input: job directory; output manifest; effects: retained job artifact only.
    Choose cryptographic links rather than old names, sizes, statuses or junk assertions.
    """
    sql = r"""BEGIN READ ONLY; SET LOCAL statement_timeout='180s'; SET LOCAL enable_nestloop=off;
WITH excluded AS (
 SELECT DISTINCT from_where FROM raw_duck.grab_plan_20260930 WHERE status='grab_from_r2'
 AND (from_where ~* '(/|^)(site-packages|node_modules|__pycache__|flet_env|\.venv|venv|\.git|\.obsidian/plugins|_transcript_python|_system_backup)/'
 OR from_where ~* '\.(py|pyc|pyd|pyi|js|mjs|cjs|ts|map|dll|exe|so|dylib|class|jar|whl|lib|a|o|h|c|cpp|pdb)$')
), b AS (
 SELECT sha1,size,min(key) key,max(listed_at) listed_at FROM raw_duck.bucket_objects_current
 WHERE provider='b2' AND bucket='salem-data' AND sha1 ~ '^[0-9a-f]{40}$' GROUP BY sha1,size
), scoped AS (
 SELECT p.* FROM raw_duck.r2_b2_proof_20261002 p LEFT JOIN excluded e ON e.from_where=p.bucket||':'||p.key
 WHERE p.bucket IN('casebible-raw','casebible-sorted','casebible-quarantine') AND
 (p.key ILIKE '%TheBigOne%' OR p.key ILIKE '%TL (copy 1)%' OR p.key LIKE '%.obsidian/%' OR e.from_where IS NOT NULL)
)
SELECT json_build_object('bucket',p.bucket,'key',p.key,'size',p.size,'md5',p.md5,
 'source_sha1',coalesce(p.r2_sha1,p.bridged_sha1),'source_sha256',p.r2_sha256,
 'hash_basis',CASE WHEN p.r2_sha1 IS NOT NULL THEN 'R2 streamed SHA1' ELSE 'unambiguous MD5/SHA1 bridge' END,
 'b2_key',b.key,'b2_listing',b.listed_at,'historical_status',p.status)
FROM scoped p LEFT JOIN b ON b.sha1=coalesce(p.r2_sha1,p.bridged_sha1) AND b.size=p.size ORDER BY p.bucket,p.key;
ROLLBACK;"""
    rows = [json.loads(line) for line in pg(sql).splitlines() if line.startswith('{')]
    if not rows or len({(r['bucket'],r['key']) for r in rows}) != len(rows):
        raise ValueError("empty or ambiguous scope")
    for r in rows:
        if '..' in r['key'].split('/') or r['key'].startswith('/'):
            raise ValueError("unsafe source path")
        if not r['b2_key']:
            r['dest_key'] = DEST+r['bucket']+'/'+r['key']
    (work/'manifest.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    return {"occurrences":len(rows),"hash_linked":sum(bool(r['b2_key']) for r in rows),"copy_required":sum(not r['b2_key'] for r in rows),"copy_bytes":sum(r['size'] for r in rows if not r['b2_key'])}


def run_stage(stage,directory):
    """Run one fixed preservation operation; input stage/path, output receipt, only copy/record mutate remote state."""
    work=Path(directory)
    if stage=='prepare':
        result=prepare(work)
    else:
        rows=json.loads((work/'manifest.json').read_text())
        needed=[r for r in rows if not r['b2_key']]
        if stage=='hash_sources':
            cache_path=work/'source-hashes.json'
            cache={(r['bucket'],r['key']):r for r in json.loads(cache_path.read_text())} if cache_path.exists() else {}
            reused=[]
            def source(r):
                """Validate current source bytes; input occurrence, output hashes, no remote mutation."""
                prior=cache.get((r['bucket'],r['key']))
                if (prior and prior['size']==r['size'] and prior.get('md5')==r.get('md5') and prior.get('source_sha1')==r.get('source_sha1')
                    and prior['observed']['size']==r['size']
                    and (not r['md5'] or prior['observed']['md5']==r['md5'])
                    and (not r['source_sha1'] or prior['observed']['sha1']==r['source_sha1'])
                    and (not r['source_sha256'] or prior['observed']['sha256']==r['source_sha256'])):
                    reused.append((r['bucket'],r['key']))
                    return {**r,'observed':prior['observed'],'hash_observation_basis':'reused completed full-stream source hash receipt; exact identity unchanged'}
                observed=stream_hash('r2:'+r['bucket']+'/'+r['key'])
                if observed['size']!=r['size'] or (r['source_sha1'] and observed['sha1']!=r['source_sha1']) or (r['md5'] and observed['md5']!=r['md5']) or (r['source_sha256'] and observed['sha256']!=r['source_sha256']):
                    raise ValueError('source changed since retained hash proof')
                return {**r,'observed':observed}
            with concurrent.futures.ThreadPoolExecutor(16) as pool:
                needed=list(pool.map(source,needed))
            (work/'source-hashes.json').write_text(json.dumps(needed,ensure_ascii=False,indent=2))
            result={'source_hashes':len(needed),'new_streams':len(needed)-len(reused),'reused_completed_receipts':len(reused),'bytes':sum(r['size'] for r in needed)}
        elif stage=='copy':
            needed=json.loads((work/'source-hashes.json').read_text())
            for r in needed:
                r['dest_key']=DEST+r['bucket']+'/'+r['key']
            (work/'copy-manifest.json').write_text(json.dumps(needed,ensure_ascii=False,indent=2))
            def copy_bucket(bucket):
                """Batch immutable transfers for one bucket; input bucket, output count, source bytes stay unchanged."""
                items=[r for r in needed if r['bucket']==bucket]
                if any('\n' in r['key'] or '\r' in r['key'] for r in items):
                    raise ValueError('line-breaking key requires separately encoded transfer manifest')
                files=work/('copy-'+bucket+'.files')
                files.write_text(''.join(r['key']+'\n' for r in items))
                with (work/('copy-'+bucket+'.log')).open('a') as log:
                    subprocess.run(['rclone','copy','r2:'+bucket,'b2native-full:salem-data/'+DEST+bucket,'--files-from-raw',str(files),'--no-traverse','--immutable','--transfers','4','--checkers','8','--retries','2','--stats','30s'],stdout=log,stderr=log,check=True)
                return len(items)
            with concurrent.futures.ThreadPoolExecutor(3) as pool:
                counts=list(pool.map(copy_bucket,sorted({r['bucket'] for r in needed})))
            result={'copied_or_preexisting':sum(counts)}
        elif stage=='verify_copies':
            needed=json.loads((work/'copy-manifest.json').read_text())
            def download_bucket(bucket):
                """Download independent B2 readbacks in a reused session; input bucket, output retained files, no cloud writes."""
                target=work/'readback'/bucket
                target.mkdir(parents=True,exist_ok=True)
                with (work/('readback-'+bucket+'.log')).open('a') as log:
                    subprocess.run(['rclone','copy','b2native-full:salem-data/'+DEST+bucket,str(target),'--files-from-raw',str(work/('copy-'+bucket+'.files')),'--no-traverse','--immutable','--transfers','4','--checkers','8','--retries','2','--stats','30s'],stdout=log,stderr=log,check=True)
            with concurrent.futures.ThreadPoolExecutor(3) as pool:
                list(pool.map(download_bucket,sorted({r['bucket'] for r in needed})))
            def verify(r):
                """Independently hash destination bytes; input copy receipt, output verified receipt, no remote writes."""
                root=(work/'readback'/r['bucket']).resolve()
                file=(root/r['key']).resolve()
                if not file.is_relative_to(root):
                    raise ValueError('readback path escapes job directory')
                hashes={name:hashlib.new(name) for name in ('sha1','sha256','md5')}
                size=0
                with file.open('rb') as fh:
                    while chunk:=fh.read(4*1024*1024):
                        size+=len(chunk)
                        for h in hashes.values():
                            h.update(chunk)
                observed={'size':size,**{name:h.hexdigest() for name,h in hashes.items()}}
                if observed!=r['observed']:
                    raise ValueError('destination byte mismatch')
                return {**r,'verified':observed,'integrity':'bytes_preserved; format and package usability not assessed'}
            with concurrent.futures.ThreadPoolExecutor(16) as pool:
                verified=list(pool.map(verify,needed))
            (work/'verified-copies.json').write_text(json.dumps(verified,ensure_ascii=False,indent=2))
            result={'verified':len(verified),'bytes':sum(r['size'] for r in verified)}
        elif stage=='verify_b2_version':
            verified=json.loads((work/'verified-copies.json').read_text())
            versioned=[]
            for r in verified:
                remote='b2native-full:salem-data/'+r['dest_key']
                before=json.loads(subprocess.check_output(['rclone','lsjson','--stat','--hash','--metadata',remote],text=True))
                if not before.get('ID') or before['Size']!=r['verified']['size']:
                    raise ValueError('destination version identity unavailable')
                observed=stream_hash(remote)
                after=json.loads(subprocess.check_output(['rclone','lsjson','--stat','--hash','--metadata',remote],text=True))
                if before['ID']!=after.get('ID') or observed!=r['verified']:
                    raise ValueError('destination version or bytes changed')
                versioned.append({**r,'b2_object_version_id':before['ID'],
                                  'b2_version_before':before,'b2_version_after':after,
                                  'verified':observed,'hash_observation_kind':'full_stream_b2_version_bound'})
            (work/'versioned-copies.json').write_text(json.dumps(versioned,ensure_ascii=False,indent=2))
            result={'version_verified':len(versioned),'bytes':sum(r['size'] for r in versioned)}
        elif stage=='record_hash_pass_versions':
            verified=json.loads((work/'versioned-copies.json').read_text())
            def quoted(value):
                """Quote reviewed metadata literals; input text, output SQL literal, no effects; choose fixed hash-pass updates."""
                return "'"+value.replace("'","''")+"'"
            keys=','.join(quoted(r['dest_key']) for r in verified)
            (work/'hash-pass-before.jsonl').write_text(pg('SELECT row_to_json(h) FROM raw_duck.hash_pass_20261001 h WHERE object_key IN ('+keys+');'))
            sql="BEGIN; SET LOCAL lock_timeout='15s'; SET LOCAL statement_timeout='120s';\n"
            for column,kind in [('object_version_id','text'),('version_verified_at','timestamptz'),('version_verification_ref','text')]:
                sql+='ALTER TABLE raw_duck.hash_pass_20261001 ADD COLUMN IF NOT EXISTS '+column+' '+kind+';\n'
            reference=(work/'workflow-id.txt').read_text().strip()+'; '+str(work/'versioned-copies.json')+'; sha256:'+hashlib.sha256((work/'versioned-copies.json').read_bytes()).hexdigest()
            for r in verified:
                h=r['verified']
                sql+='UPDATE raw_duck.hash_pass_20261001 SET object_version_id='+quoted(r['b2_object_version_id'])+',version_verified_at=clock_timestamp(),version_verification_ref='+quoted(reference)+' WHERE object_key='+quoted(r['dest_key'])+' AND size_read='+str(h['size'])+' AND size_expected='+str(h['size'])+" AND status='ok' AND coalesce(err,'')='' AND sha1="+quoted(h['sha1'])+' AND sha256='+quoted(h['sha256'])+' AND md5='+quoted(h['md5'])+';\n'
            sql+='DO $guard$ BEGIN IF (SELECT count(*) FROM raw_duck.hash_pass_20261001 WHERE object_key IN ('+keys+') AND version_verification_ref='+quoted(reference)+')<>'+str(len(verified))+" THEN RAISE EXCEPTION 'version metadata update count mismatch'; END IF; END $guard$;\nCOMMIT;"
            (work/'record-hash-pass-versions.sql').write_text(sql)
            pg(sql)
            raw=pg('SELECT row_to_json(h) FROM raw_duck.hash_pass_20261001 h WHERE object_key IN ('+keys+');')
            rows=[json.loads(line) for line in raw.splitlines() if line.startswith('{')]
            actual={r['object_key']:(r['object_version_id'],r['size_read'],r['sha1'],r['sha256'],r['md5']) for r in rows}
            expected={r['dest_key']:(r['b2_object_version_id'],r['verified']['size'],r['verified']['sha1'],r['verified']['sha256'],r['verified']['md5']) for r in verified}
            if actual!=expected:
                raise ValueError('versioned hash-pass readback mismatch')
            (work/'hash-pass-after.jsonl').write_text(raw)
            result={'version_bound_hash_pass_rows':len(rows)}
        elif stage in ('record','record_version'):
            verified=json.loads((work/('versioned-copies.json' if stage=='record_version' else 'verified-copies.json')).read_text())
            def quote(value):
                """Quote a SQL text literal; input string, output escaped literal, no side effects."""
                return "'"+value.replace("'","''")+"'"
            sql="BEGIN; SET LOCAL lock_timeout='15s';\n"
            for r in verified:
                oid='r2-preservation-20261006:'+hashlib.sha256((r['bucket']+'\n'+r['key']).encode()).hexdigest()
                if stage=='record_version':
                    oid+=':b2-version:'+hashlib.sha256(r['b2_object_version_id'].encode()).hexdigest()
                r['receipt_occurrence_id']=oid
                payload=json.dumps({**r,'byline':'Codex GPT-6 2026-10-06','workflow_id':(work/'workflow-id.txt').read_text().strip()},ensure_ascii=False)
                vals=[oid,r['bucket'],r['key'],'preserved_immutable_verified',payload]
                sql+='INSERT INTO raw_duck.r2_candidate_preservation_20260920(occurrence_id,source_bucket,source_path,preservation_action,payload) VALUES('+','.join(quote(v) for v in vals[:-1])+','+quote(payload)+'::jsonb) ON CONFLICT DO NOTHING;\n'
            sql+='COMMIT;\n'
            (work/'record.sql').write_text(sql)
            pg(sql)
            ids=[r['receipt_occurrence_id'] for r in verified]
            selection='occurrence_id IN ('+','.join(quote(oid) for oid in ids)+')'
            count=pg('SELECT count(*) FROM raw_duck.r2_candidate_preservation_20260920 WHERE '+selection+';')
            if int(count.strip())!=len(verified):
                raise ValueError('catalog receipt count differs')
            readback=pg("SELECT json_build_object('bucket',source_bucket,'key',source_path,'dest_key',payload->>'dest_key','observed',payload->'verified') FROM raw_duck.r2_candidate_preservation_20260920 WHERE "+selection+";")
            actual={(r['bucket'],r['key']):(r['dest_key'],r['observed']) for r in (json.loads(line) for line in readback.splitlines() if line.startswith('{'))}
            expected={(r['bucket'],r['key']):(r['dest_key'],r['verified']) for r in verified}
            if actual!=expected:
                raise ValueError('catalog hash or destination readback differs')
            (work/'catalog-readback.json').write_text(json.dumps(list(actual.keys()),ensure_ascii=False))
            result={'catalog_verified':len(verified)}
        else:
            raise ValueError('unknown stage')
    result.update(stage=stage,byline='Codex GPT-6 2026-10-06')
    (work/(stage+'.json')).write_text(json.dumps(result,indent=2))
    return result


@activity.defn
async def preservation_stage(args:list[str])->dict:
    """Track one fixed server operation; input stage/path, output receipt, remote effects declared by stage."""
    proc=await asyncio.create_subprocess_exec(sys.executable,__file__,*args,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
    task=asyncio.create_task(proc.communicate())
    while not task.done():
        activity.heartbeat(args[0])
        await asyncio.wait([task],timeout=10)
    out,err=await task
    if proc.returncode:
        raise RuntimeError(err.decode()[-3000:])
    return json.loads(out)


@workflow.defn
class R2PreservationReconcile20261006:
    """Track evidence, hashing, copying, independent verification and catalog receipts as separate Activities."""
    @workflow.run
    async def run(self,directory:str)->list[dict]:
        """Run bounded fixed stages; input job path, output receipts, preserve originals and record copy results."""
        result=[]
        for name in STAGES:
            result.append(await workflow.execute_activity(preservation_stage,[name,directory],start_to_close_timeout=timedelta(hours=3),heartbeat_timeout=timedelta(seconds=60),retry_policy=RetryPolicy(maximum_attempts=1)))
        return result


async def main(directory,workflow_id):
    """Run a one-shot tracked preservation pass; input job path, output history receipt, no host lifecycle actions."""
    client=await Client.connect('100.91.190.107:7233')
    async with Worker(client,task_queue='r2-preservation-20261006',workflows=[R2PreservationReconcile20261006],activities=[preservation_stage],workflow_runner=UnsandboxedWorkflowRunner()):
        Path(directory,'workflow-id.txt').write_text(workflow_id)
        handle=await client.start_workflow(R2PreservationReconcile20261006.run,directory,id=workflow_id,task_queue='r2-preservation-20261006')
        result=await handle.result()
        from temporalio.api.enums.v1 import EventType
        history=await handle.fetch_history()
        receipt={'workflow_id':handle.id,'run_id':handle.first_execution_run_id,'results':result,'events':dict(Counter(EventType.Name(e.event_type) for e in history.events))}
        Path(directory,'temporal-receipt.json').write_text(json.dumps(receipt,indent=2))
        print(json.dumps(receipt))


if __name__=='__main__':
    if sys.argv[1]=='temporal-hashpass-version':
        STAGES=('verify_b2_version','record_hash_pass_versions')
        asyncio.run(main(sys.argv[2],sys.argv[3]))
    elif sys.argv[1]=='temporal-version':
        # Bind a fresh full B2 stream to the provider's immutable version identity.
        STAGES=('verify_b2_version','record_version')
        asyncio.run(main(sys.argv[2],sys.argv[3]))
    elif sys.argv[1]=='temporal-manifest':
        # An explicit reviewed source manifest replaces broad catalog preparation.
        STAGES=('hash_sources','copy','verify_copies','record')
        entries=json.loads(Path(sys.argv[2],'manifest.json').read_text())
        if not entries or any('..' in r['key'].split('/') or r['key'].startswith('/') for r in entries):
            raise ValueError('invalid explicit source manifest')
        asyncio.run(main(sys.argv[2],sys.argv[3]))
    elif sys.argv[1]=='temporal-resume':
        # Resume frozen completed copy inputs; never rerun prepare against a newer inventory.
        STAGES=('verify_copies','record')
        frozen=Path(sys.argv[2])
        copies=json.loads((frozen/'copy-manifest.json').read_text())
        if len(copies)!=3683 or len({(r['bucket'],r['key']) for r in copies})!=3683:
            raise ValueError('frozen copy manifest count or identity mismatch')
        if json.loads((frozen/'copy.json').read_text())['copied_or_preexisting']!=len(copies):
            raise ValueError('completed copy receipt mismatch')
        asyncio.run(main(sys.argv[2],sys.argv[3]))
    elif sys.argv[1]=='temporal':
        asyncio.run(main(sys.argv[2],sys.argv[3]))
    else:
        print(json.dumps(run_stage(*sys.argv[1:])))
