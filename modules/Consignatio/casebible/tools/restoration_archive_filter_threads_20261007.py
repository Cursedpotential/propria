"""Validate a filter-thread correction on one cached pilot before the remaining video class.

Inputs: pinned runtime43 results, exact cached bytes, unchanged sibling full-decode checker.
Outputs: pilot or class receipts with bounded filter threads and retained diagnostics.
Effects: cached VPS decoding only; no B2 reads, source placement or global checker changes.
Choose with the existing HistoryWorkflow twice: pilot first, then class only after pilot PASS.
Byline: Codex GPT-6 2026-10-07.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import types

ROOT=Path('/data/consignatio/restoration-audit-20261005')
PRIOR=ROOT/'zero-repair-archive-runtime43-20261007-run01'
CHECKER=ROOT/'zero-repair-archive-20261007-run01/format-checker.py'
RESULT_SHA='b4c376b1b1ad5f747e166517175d49242df5b909f0d1beb46886cced3b643fb0'
CHECKER_SHA='5375cac6ac09d92b87574ff16602733d09726769ba2f4d09f0f958d14ca9c561'
PILOT_SHA='56b8e8e38dbf98bf4cc523ae743f39c5d9a819a1ea3030ecc1ee240992d461e2'
PILOT=ROOT/'zero-repair-archive-filter-pilot-20261007-run01'


def patched_checker():
    """Add only two filter-thread bounds and prove the full checker otherwise remains identical.

    Inputs: pinned sibling checker. Outputs: patched function and fixture evidence.
    Effects: local source reads. Choose over changing budgets, error policy or decode maps.
    """
    raw=CHECKER.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=CHECKER_SHA:raise ValueError('checker_changed')
    tree=ast.parse(raw.decode());node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='media_check')
    original=ast.get_source_segment(raw.decode(),node)
    old="'-err_detect','explode','-threads','1',"
    new="'-err_detect','explode','-threads','1','-filter_threads','1','-filter_complex_threads','1',"
    if original.count(old)!=1:raise ValueError('command_seam_changed')
    patched=original.replace(old,new)
    if patched.replace(new,old)!=original:raise ValueError('unexpected_checker_change')
    for literal in ["'-xerror'","'-max_alloc'","'-err_detect','explode'","'-map','0:v?'","'-map','0:a?'","'-f','null','-'","timeout=120","768*1024*1024","RLIMIT_CPU,(90,90)","progress.get('progress')!='end'","'-filter_threads','1'","'-filter_complex_threads','1'"]:
        if literal not in patched:raise ValueError('full_checker_fixture_failed')
    compile(patched,'patched-media-check','exec')
    return patched,{'flags_one_each':True,'only_filter_thread_bounds_changed':True,'full_decode_error_maps_budget_progress_unchanged':True,'checker_sha256':CHECKER_SHA,'patched_function_sha256':hashlib.sha256(patched.encode()).hexdigest()}


def chosen(work):
    """Select the pilot or remaining thirteen, requiring an independently completed successful pilot.

    Inputs: pinned prior outcomes and work lane. Outputs: exact held member rows.
    Effects: metadata reads only; the class cannot start without pilot terminal proof.
    """
    raw=(PRIOR/'validation.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=RESULT_SHA:raise ValueError('prior_changed')
    rows=[x for x in json.loads(raw)['results'] if x['format_check'].get('decoder_exit')==245]
    if len(rows)!=14:raise ValueError('held_class_changed')
    if work==PILOT:
        return [next(x for x in rows if x['hashes']['sha256']==PILOT_SHA)]
    if work!=ROOT/'zero-repair-archive-filter-class-20261007-run01':raise ValueError('work_lane_invalid')
    terminal=json.loads((PILOT/'temporal_receipt.json').read_bytes());result=json.loads((PILOT/'validation.json').read_bytes())
    if not terminal['completed'] or len(result['results'])!=1 or result['results'][0]['sha256']!=PILOT_SHA or result['results'][0]['full_check']['status']!='verified_good':raise ValueError('pilot_not_proven')
    return [x for x in rows if x['hashes']['sha256']!=PILOT_SHA]


def scope(work):
    """Freeze selected cache hashes, tools and full-check fixture evidence before decoding.

    Inputs: exact lane selection. Outputs: scope receipt. Effects: local source/cache reads.
    Choose as the first existing Activity for both pilot and gated class workflows.
    """
    rows=chosen(work);function,fixture=patched_checker()
    for row in rows:
        data=(PRIOR/'member-cache'/(row['hashes']['sha256']+'.bin')).read_bytes()
        if len(data)!=row['byte_size'] or hashlib.sha256(data).hexdigest()!=row['hashes']['sha256']:raise ValueError('cache_changed')
    version=subprocess.run(['/usr/bin/ffmpeg','-version'],capture_output=True,text=True,check=True).stdout.splitlines()[0]
    receipt={'byline':'Codex GPT-6 2026-10-07','rows':rows,'fixture':fixture,'ffmpeg_sha256':hashlib.sha256(Path('/usr/bin/ffmpeg').read_bytes()).hexdigest(),'ffmpeg_version':version,'b2_reads':0}
    if work!=PILOT:receipt['pilot_validation_sha256']=hashlib.sha256((PILOT/'validation.json').read_bytes()).hexdigest()
    with (work/'scope.json').open('x') as f:json.dump(receipt,f)


def validate(work):
    """Run the unchanged full decoder with explicit filter-thread limits on cached members only.

    Inputs: scope and pilot-gated cache. Outputs: exact full-check results and stderr hashes.
    Effects: one bounded decoder at a time; no remote data reads or weaker success criteria.
    Choose after fixture/tool/cache checks; class failures remain held without more retries.
    """
    scoped=json.loads((work/'scope.json').read_bytes());rows=chosen(work);function,fixture=patched_checker()
    if scoped['rows']!=rows or scoped['fixture']!=fixture or scoped['ffmpeg_sha256']!=hashlib.sha256(Path('/usr/bin/ffmpeg').read_bytes()).hexdigest():raise ValueError('scope_or_tool_changed')
    with (work/'patched-full-checker.py').open('x') as f:f.write(function)
    results=[]
    for index,row in enumerate(rows):
        data=(PRIOR/'member-cache'/(row['hashes']['sha256']+'.bin')).read_bytes()
        if hashlib.sha256(data).hexdigest()!=row['hashes']['sha256']:raise ValueError('cache_changed')
        def traced_run(command,**kwargs):
            """Retain private stderr while preserving every original subprocess limit and decode argument."""
            completed=subprocess.run(command,**kwargs)
            with (work/(str(index)+'-ffmpeg-stderr.bin')).open('xb') as f:f.write(completed.stderr)
            return completed
        namespace={'os':os,'hashlib':hashlib,'subprocess':types.SimpleNamespace(run=traced_run)}
        exec(function,namespace);check=namespace['media_check'](data)
        results.append({'part':row['part'],'member_path':row['member_path'],'sha256':row['hashes']['sha256'],'byte_size':row['byte_size'],'archive_file_id':row['archive_file_id'],'full_check':check,'replacement_admission':False})
    receipt={'byline':'Codex GPT-6 2026-10-07','results':results,'b2_reads':0,'fixture':fixture,'tool_sha256':scoped['ffmpeg_sha256'],'source_identity':'pending','global_checker_changed':False}
    with (work/'validation.json').open('x') as f:json.dump(receipt,f)
    print(json.dumps({'count':len(results),'good':sum(x['full_check']['status']=='verified_good' for x in results),'b2_reads':0}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('stage',choices=['scope','validate']);parser.add_argument('--work',type=Path,required=True)
    args=parser.parse_args();{'scope':scope,'validate':validate}[args.stage](args.work)
