"""Publish a shrinking damage-search list and separate verified repairs from found replacements.

Inputs: existing complete damage report and cached full-body candidate validation results.
Outputs: per-file statuses, remaining-search and replacement-found CSVs, summary and hash readback.
Effects: writes dated report artifacts in the existing B2 wiki, without changing source files.
Choose for recovery visibility; a found candidate is not falsely labeled a completed restoration.
Byline: Codex / GPT-6 / 2026-10-07.
"""
import asyncio, collections, csv, hashlib, json
from pathlib import Path
from datetime import datetime, timezone, timedelta
from temporalio import activity, workflow
from temporalio.client import Client
from temporalio.worker import Worker
import damaged_file_report_20261007 as report

OUT=report.ROOT/'recovery-progress-20261007-run01'

def key(row):
    """Return source-location identity; row in, tuple out, no effects; use for damage-row joins."""
    return row.get('source',''),row.get('path',''),int(row.get('size') or 0)

@activity.defn
async def progress():
    """Build and publish source-linked recovery statuses from cached evidence.

    Inputs: fixed retained damage register and existing candidate checkpoints. Outputs: summary and readback.
    Effects: writes report-only files and extends the wiki index after a concurrency check.
    Choose to distinguish still searching, replacement found, competing alternatives and restored files.
    Byline: Codex / GPT-6 / 2026-10-07.
    """
    OUT.mkdir(exist_ok=False)
    base=report.ROOT/'damage-report-20261007-run01/damaged-files.jsonl'
    rows=[json.loads(l) for l in base.open()]
    candidates=collections.defaultdict(dict);seen=set();proof=[]
    for p in sorted(report.WORK.glob('validation-result-*.jsonl')):
        data=p.read_bytes();proof.append({'path':str(p),'sha256':report.digest(data)})
        for line in data.splitlines():
            r=json.loads(line)
            if r.get('status')!='verified_good' or not r.get('sha256'):continue
            if r['candidate_id'] in seen:continue
            seen.add(r['candidate_id'])
            name=r['key'].replace('\\','/').rsplit('/',1)[-1]
            for d in r.get('damage_rows',[]):
                if name!=d['path'].replace('\\','/').rsplit('/',1)[-1] or int(r['size'])!=int(d['size']):continue
                candidates[key(d)][r['candidate_id']]={k:r.get(k) for k in ['candidate_id','provider','bucket','key','object_version_id','size','sha256','sha1','md5','format_status']}
    at=datetime.now(timezone.utc).isoformat();counts=collections.Counter();output=[]
    for r in rows:
        options=list(candidates[key(r)].values());distinct={x['sha256'] for x in options}
        state='RESTORED_VERIFIED' if r.get('prior_repair_evidence') else 'REPLACEMENT_FOUND' if len(distinct)==1 else 'MULTIPLE_GOOD_ALTERNATIVES' if len(distinct)>1 else 'STILL_SEARCHING'
        counts[state]+=1
        output.append({'source':r['source'],'path':r['path'],'size':r['size'],'status':state,'replacement_locations':options,'completed_repair_evidence':r.get('prior_repair_evidence'),'quarantined_to':r.get('quarantined_to'),'match_basis':'owner_authorized_exact_filename_size_and_complete_content_validation' if options else '', 'as_of_utc':at,'byline':report.BYLINE})
    assert len(output)==20017 and counts['RESTORED_VERIFIED']==91
    fields=list(output[0]);report.save_csv(OUT/'all-file-statuses.csv',output,fields)
    report.save_csv(OUT/'still-searching.csv',[r for r in output if r['status']=='STILL_SEARCHING'],fields)
    report.save_csv(OUT/'replacement-found.csv',[r for r in output if r['status']=='REPLACEMENT_FOUND'],fields)
    report.save_csv(OUT/'restored-verified.csv',[r for r in output if r['status']=='RESTORED_VERIFIED'],fields)
    report.save_csv(OUT/'multiple-good-alternatives.csv',[r for r in output if r['status']=='MULTIPLE_GOOD_ALTERNATIVES'],fields)
    report.save_jsonl(OUT/'all-file-statuses.jsonl',output)
    summary={'byline':report.BYLINE,'as_of_utc':at,'historically_damaged_locations':len(output),'statuses':dict(counts),'still_needing_restoration':len(output)-counts['RESTORED_VERIFIED'],'still_searching_for_a_good_named_copy':counts['STILL_SEARCHING'],'scope':'20,017 local damage locations only; separate 103-object B2 ledger not added. Carved/renamed files require extra identity evidence and are not admitted by size alone. This is a dated projection, not an automatic refresh service.'}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2))
    (OUT/'evidence.json').write_text(json.dumps({'byline':report.BYLINE,'base_register':str(base),'base_sha256':report.digest(base.read_bytes()),'checkpoints':proof},indent=2))
    text=f'''---
title: Recovery progress
author: "{report.BYLINE}"
---
# Recovery progress — {at}

| Status | File locations |
|---|---:|
| Restored and verified | {counts['RESTORED_VERIFIED']:,} |
| Good replacement found; restoration pending | {counts['REPLACEMENT_FOUND']:,} |
| Multiple good alternatives; choose using context | {counts['MULTIPLE_GOOD_ALTERNATIVES']:,} |
| Still searching for a good named copy | {counts['STILL_SEARCHING']:,} |
| Original recorded damaged locations (history) | 20,017 |

**The historical 20,017 is not the remaining-search count.** Proven repairs are excluded from every pending category. Found replacements are excluded from the still-searching list but remain pending restoration until copy/readback proof exists. Counts are source locations, not deduplicated original losses. Multiple healthy alternatives are available, but have different contents and are retained separately.

- [Still searching only](../assets/recovery-progress-20261007/still-searching.csv)
- [Good replacements found](../assets/recovery-progress-20261007/replacement-found.csv)
- [Restored and verified](../assets/recovery-progress-20261007/restored-verified.csv)
- [Multiple good alternatives](../assets/recovery-progress-20261007/multiple-good-alternatives.csv)
- [Every file and its status](../assets/recovery-progress-20261007/all-file-statuses.csv)
- [Exact counts](../assets/recovery-progress-20261007/summary.json)

Each row retains the original damaged location, replacement source locations and hashes, and completed repair evidence where available. Exact filename, exact size and successful complete content validation are the owner's accepted named-file recovery basis. This is an inferred replacement relationship, not proof of the original pre-damage hash. Unnamed/carved candidates do not qualify from size and type alone. Local originals and quarantine copies are unchanged. The underlying recovery job continues; this dated report does not automatically refresh.

_Byline: {report.BYLINE}._
'''
    (OUT/'recovery-progress-20261007.md').write_text(text)
    entries=[]
    for p in sorted(OUT.iterdir()):
        rel='receipts/'+p.name if p.suffix=='.md' else 'assets/recovery-progress-20261007/'+p.name
        target=report.REMOTE+'/'+rel
        report.remote('copyto',str(p),target,'--immutable')
        assert report.digest(report.remote('cat',target))==report.digest(p.read_bytes())
        entries.append({'path':rel,'sha256':report.digest(p.read_bytes()),'bytes':p.stat().st_size})
    index=report.REMOTE+'/INDEX.md';before=report.remote('cat',index)
    link=b'\n- [Recovery progress: remaining search, replacements found, verified repairs](receipts/recovery-progress-20261007.md)\n'
    if link.strip() not in before:
        assert report.remote('cat',index)==before
        (OUT/'INDEX.after.md').write_bytes(before+link)
        report.remote('copyto',str(OUT/'INDEX.after.md'),index)
        assert report.remote('cat',index)==before+link
    receipt={'byline':report.BYLINE,'summary':summary,'files':entries}
    (OUT/'publication-readback.json').write_text(json.dumps(receipt,indent=2));return receipt

@workflow.defn
class ProgressWorkflow:
    """Track the dated recovery-status projection; no inputs, verified report out, report-only effects."""
    @workflow.run
    async def run(self):
        """Publish status projection; no input, receipt out, writes report files only."""
        return await workflow.execute_activity(progress,start_to_close_timeout=timedelta(minutes=20))

async def main():
    """Run a finite recovery-progress worker on the server; outputs publication proof, no corpus mutation."""
    client=await Client.connect('100.91.190.107:7233')
    async with Worker(client,task_queue='recovery-progress-20261007-run01',workflows=[ProgressWorkflow],activities=[progress]):
        result=await client.execute_workflow(ProgressWorkflow.run,id='recovery-progress-20261007-run01',task_queue='recovery-progress-20261007-run01')
        print(json.dumps(result))

if __name__=='__main__':asyncio.run(main())
