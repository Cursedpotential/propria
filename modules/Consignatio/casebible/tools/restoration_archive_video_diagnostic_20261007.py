"""Diagnose two cached video decoder representatives without any B2 reads or weaker admission.

Inputs: hash-pinned runtime43 result, cached member bytes and original format checker.
Outputs: private decoder stderr, hashed diagnostics and a bounded repair queue.
Effects: two existing full-decode checks plus metadata probes on the VPS cache only.
Choose with existing HistoryWorkflow scope/validate Activities before retrying a held class.
Byline: Codex GPT-6 2026-10-07.
"""
import argparse
import ast
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import plistlib
import subprocess
import types
import zipfile

PRIOR=Path('/data/consignatio/restoration-audit-20261005/zero-repair-archive-runtime43-20261007-run01')
CHECKER=Path('/data/consignatio/restoration-audit-20261005/zero-repair-archive-20261007-run01/format-checker.py')
RESULT_SHA='b4c376b1b1ad5f747e166517175d49242df5b909f0d1beb46886cced3b643fb0'
CHECKER_SHA='5375cac6ac09d92b87574ff16602733d09726769ba2f4d09f0f958d14ca9c561'


def selected():
    """Pick one exact cached representative for each observed exit, rejecting result drift.

    Inputs: pinned prior result. Outputs: two rows. Effects: metadata reads only.
    Choose instead of retrying all fifteen unknown members.
    """
    raw=(PRIOR/'validation.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=RESULT_SHA:raise ValueError('prior_result_changed')
    rows=json.loads(raw)['results']; picks=[]
    for exit_code in (245,183):
        picks.append(next(x for x in rows if x['format_check'].get('decoder_exit')==exit_code))
    return picks


def scope(work):
    """Verify both cache hashes and pin tools before any full-decode diagnostic.

    Inputs: selected rows. Outputs: scope receipt. Effects: cached-byte and tool reads only.
    Choose before the separate validation Activity; no remote data access exists here.
    """
    rows=selected()
    for row in rows:
        data=(PRIOR/'member-cache'/(row['hashes']['sha256']+'.bin')).read_bytes()
        if len(data)!=row['byte_size'] or hashlib.sha256(data).hexdigest()!=row['hashes']['sha256']:raise ValueError('cache_changed')
    raw=CHECKER.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=CHECKER_SHA:raise ValueError('checker_changed')
    tool={name:hashlib.sha256(Path('/usr/bin/'+name).read_bytes()).hexdigest() for name in ('ffmpeg','ffprobe')}
    with (work/'scope.json').open('x') as f:json.dump({'byline':'Codex GPT-6 2026-10-07','rows':rows,'prior_sha256':RESULT_SHA,'checker_sha256':CHECKER_SHA,'tools':tool,'b2_reads':0},f)


def validate(work):
    """Capture the original full checker diagnostics and classify observed failure causes.

    Inputs: two pinned cached members. Outputs: exact checks and private stderr hashes.
    Effects: bounded decoder subprocesses only; successful probes never admit media.
    Choose for cause classification, not another bulk retry or source replacement.
    """
    scoped=json.loads((work/'scope.json').read_bytes())
    if scoped['rows']!=selected():raise ValueError('scope_changed')
    raw=CHECKER.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=CHECKER_SHA:raise ValueError('checker_changed')
    tree=ast.parse(raw.decode());node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='media_check')
    function=ast.get_source_segment(raw.decode(),node);results=[]
    for index,row in enumerate(scoped['rows']):
        data=(PRIOR/'member-cache'/(row['hashes']['sha256']+'.bin')).read_bytes()
        if hashlib.sha256(data).hexdigest()!=row['hashes']['sha256']:raise ValueError('cache_changed')
        observations=[]
        def traced_run(command,**kwargs):
            """Retain private diagnostics from the unchanged pinned media-check subprocess.

            Inputs: original command and limits. Outputs: unchanged CompletedProcess.
            Effects: original bounded decoder plus exclusive private log writes.
            """
            if command[0]!='ffmpeg':raise ValueError('unexpected_decoder')
            completed=subprocess.run(command,**kwargs)
            path=work/(str(index)+'-ffmpeg-stderr.bin')
            with path.open('xb') as f:f.write(completed.stderr)
            observations.append({'exit':completed.returncode,'stderr_path':str(path),'stderr_sha256':hashlib.sha256(completed.stderr).hexdigest(),'stdout_sha256':hashlib.sha256(completed.stdout).hexdigest(),'command':command})
            return completed
        namespace={'os':os,'hashlib':hashlib,'subprocess':types.SimpleNamespace(run=traced_run)}
        exec(function,namespace)
        check=namespace['media_check'](data)
        stderr=(work/(str(index)+'-ffmpeg-stderr.bin')).read_bytes().decode('utf-8','replace') if observations else ''
        lowered=stderr.lower()
        if check.get('status')=='verified_good':
            cause='passed_unchanged_full_check_prior_transient_failure'
        elif any(word in lowered for word in ('cannot allocate memory','out of memory','resource temporarily unavailable','failed to allocate','error allocating','cannot allocate')):
            cause='decoder_resource_or_memory_limit'
        elif any(word in lowered for word in ('decoder not found','unknown decoder','no decoder','not currently supported')):
            cause='codec_unavailable'
        elif any(word in lowered for word in ('moov atom not found','invalid data found when processing input','error reading header')):
            cause='container_or_stream_input_error'
        elif any(word in lowered for word in ('corrupt','invalid nal','error while decoding')):
            cause='stream_decode_error_requires_review'
        else: cause='unclassified_decode_failure'
        cache=PRIOR/'member-cache'/(row['hashes']['sha256']+'.bin')
        probe=subprocess.run(['/usr/bin/ffprobe','-v','error','-show_entries','stream=codec_name,codec_type,width,height:format=format_name,duration','-of','json',str(cache)],capture_output=True,timeout=30)
        with (work/(str(index)+'-ffprobe.json')).open('xb') as f:f.write(probe.stdout)
        results.append({'part':row['part'],'member_path':row['member_path'],'sha256':row['hashes']['sha256'],'byte_size':row['byte_size'],'cache_path':str(cache),'original_exit':row['format_check']['decoder_exit'],'same_full_check':check,'diagnostics':observations,'cause':cause,'probe_exit':probe.returncode,'probe_stderr_sha256':hashlib.sha256(probe.stderr).hexdigest(),'probe_is_admission':False})
    result={'byline':'Codex GPT-6 2026-10-07','b2_reads':0,'representatives':results,'remaining_class':15,'format_good_delta':sum(x['same_full_check'].get('status')=='verified_good' for x in results),'qualified_delta':0,'owner':'catalog coordinator existing restoration validator lane','next_action':'Review exact cached diagnostics and shared-cause evidence before changing decoder budgets or retrying class; no whole-class reread and no weaker-probe admission.'}
    with (work/'validation.json').open('x') as f:json.dump(result,f)
    print(json.dumps({'representatives':len(results),'causes':[x['cause'] for x in results],'qualified_delta':0,'b2_reads':0}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('stage',choices=['scope','validate']);parser.add_argument('--work',type=Path,required=True)
    args=parser.parse_args();{'scope':scope,'validate':validate}[args.stage](args.work)
