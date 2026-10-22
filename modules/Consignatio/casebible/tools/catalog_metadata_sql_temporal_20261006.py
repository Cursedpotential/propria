#!/usr/bin/env python3
"""Apply a reviewed catalog metadata transaction with hash guards and separate Temporal validation/readback.

Inputs: server job directory containing apply.sql/readback.sql, their expected SHA-256 values, workflow ID.
Outputs: validation, apply and independent readback receipts plus Temporal history.
Side effects: only the reviewed apply transaction; all files and prior receipts are retained.
Choose for bounded registry repairs, not corpus ingestion, payload transfers or destructive migrations.
Byline: Codex · GPT-6 · 2026-10-06.
"""
import asyncio
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from datetime import timedelta
from pathlib import Path
from temporalio import activity, workflow
from temporalio.client import Client
from temporalio.common import RetryPolicy
from temporalio.worker import Worker, UnsandboxedWorkflowRunner


def guarded_files(directory, hashes):
    """Check exact reviewed SQL bytes before each stage; input paths/hashes, output texts, no database effects."""
    texts={}
    for name, expected in zip(('apply.sql','readback.sql'),hashes,strict=True):
        raw=Path(directory,name).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=expected:
            raise ValueError('reviewed SQL hash changed: '+name)
        text=raw.decode('utf-8-sig')
        if re.search(r'^\s*(DELETE|TRUNCATE|DROP|ALTER\s+SYSTEM)\b',text,re.I|re.M):
            raise ValueError('destructive statement outside metadata repair scope')
        texts[name]=text
    if not re.search(r'\bBEGIN\s+READ\s+ONLY\s*;',texts['readback.sql'],re.I):
        raise ValueError('readback must be an explicit read-only transaction')
    return texts


def pg(text):
    """Execute reviewed SQL via the live container socket; input SQL, output text, effects defined by transaction."""
    names=subprocess.check_output(['docker','ps','--format','{{.Names}}'],text=True).splitlines()
    candidates=[n for n in names if n.startswith('casebible-pg-')]
    if len(candidates)!=1:
        raise ValueError('ambiguous catalog container')
    result=subprocess.run(['docker','exec','-i',candidates[0],'psql','-U','postgres','-d','casebible','-X','-At','-v','ON_ERROR_STOP=1'],input=text,text=True,capture_output=True)
    if result.returncode:
        raise RuntimeError('catalog SQL failed: '+result.stderr[-2000:])
    return result.stdout


def run_stage(args):
    """Validate, apply or independently read back one fixed metadata batch; input stage/path/hashes, output receipt."""
    stage,directory,*hashes=args
    texts=guarded_files(directory,hashes)
    if stage=='validate':
        output='Exact reviewed apply and readback SHA-256 values verified.'
    elif stage=='apply':
        output=pg(texts['apply.sql'])
    elif stage=='readback':
        output=pg(texts['readback.sql'])
    else:
        raise ValueError('unknown metadata stage')
    Path(directory,stage+'.log').write_text(output)
    result={'stage':stage,'sql_sha256':hashes,'output_sha256':hashlib.sha256(output.encode()).hexdigest(),'byline':'Codex GPT-6 2026-10-06'}
    Path(directory,stage+'.json').write_text(json.dumps(result,indent=2))
    return result


@activity.defn
async def metadata_stage(args:list[str])->dict:
    """Run one fixed SQL maintenance subprocess with heartbeat; input reviewed refs, output bounded receipt."""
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
class CatalogMetadataRepair20261006:
    """Track validation, transaction application and independent readback without hiding side effects."""
    @workflow.run
    async def run(self,args:list[str])->list[dict]:
        """Run reviewed stages; input job directory/SQL hashes, output receipts, mutate only reviewed metadata."""
        results=[]
        for stage in ('validate','apply','readback'):
            results.append(await workflow.execute_activity(metadata_stage,[stage,*args],start_to_close_timeout=timedelta(minutes=10),heartbeat_timeout=timedelta(seconds=60),retry_policy=RetryPolicy(maximum_attempts=1)))
        return results


async def main(directory, workflow_id, hashes):
    """Execute the reviewed batch and retain history; input explicit SQL hashes/ID, output proof, no source mutation."""
    client=await Client.connect('100.91.190.107:7233')
    async with Worker(client,task_queue='catalog-metadata-repair-20261006',workflows=[CatalogMetadataRepair20261006],activities=[metadata_stage],workflow_runner=UnsandboxedWorkflowRunner()):
        handle=await client.start_workflow(CatalogMetadataRepair20261006.run,[directory,*hashes],id=workflow_id,task_queue='catalog-metadata-repair-20261006')
        result=await handle.result()
        from temporalio.api.enums.v1 import EventType
        history=await handle.fetch_history()
        proof={'workflow_id':handle.id,'run_id':handle.first_execution_run_id,'events':dict(Counter(EventType.Name(e.event_type) for e in history.events)),'results':result,'byline':'Codex GPT-6 2026-10-06'}
        Path(directory,'temporal-receipt.json').write_text(json.dumps(proof,indent=2))
        print(json.dumps(proof))


if __name__=='__main__':
    if sys.argv[1]=='temporal':
        asyncio.run(main(sys.argv[2],sys.argv[3],sys.argv[4:]))
    else:
        print(json.dumps(run_stage(sys.argv[1:])))
