"""Complete only the 43 decoder-held ZIP member checks using the existing VPS runtimes.

Inputs: hash-pinned 102-member result, exact-version reader and sibling format checker.
Outputs: additive delta with decoded formats and retained exact member-byte cache.
Effects: exact native-version ranged reads of 43 members only; no copies to B2 or sorting.
Choose with existing HistoryWorkflow scope/validate Activities; reuse the 59 completed checks.
Byline: Codex GPT-6 2026-10-07.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess

PRIOR=Path('/data/consignatio/restoration-audit-20261005/zero-repair-archive-20261007-run01')
PACKET_SHA='cd41b485876aa26408ea8a38c093c6aac5f63cb7093050c321ed776ef663a37c'
READER_SHA='eacf4a61b94c2550c761078057b21df39a95666a98cb084628032ba226382e6b'
CHECKER_SHA='5375cac6ac09d92b87574ff16602733d09726769ba2f4d09f0f958d14ca9c561'
CONTAINER='superindex-f12skzwshwp85b1k4lbgm0pp-021334437547'
CACHE='/tmp/restoration-archive-runtime43-20261007-run01'


def raw_pinned(path,sha):
    """Reject a changed prior receipt or source before any member-byte reads.

    Inputs: exact path/hash. Outputs: bytes. Effects: local reads only.
    Choose for every reused source and result, preserving the 59 completed outcomes.
    """
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError('prior_input_changed')
    return raw


def runtime_env():
    """Select the existing working HEIF and Temporal dependency roots without installing packages.

    Inputs: existing VPS runtime paths. Outputs: child environment. Effects: none.
    Choose for the format-check subprocess, never a provider fallback.
    """
    env=os.environ.copy()
    env['PYTHONPATH']='/data/consignatio/restoration-audit-20261005/heif-runtime-20261007:/data/consignatio/quarantine-catalog-20261006/python-deps'
    return env


def scope(work):
    """Freeze exactly the decoder-held 43 and prove required tools exist before reading bodies.

    Inputs: pinned prior results. Outputs: scope and tool preflight receipts.
    Effects: local metadata and bounded tool-version reads; no corpus reads.
    """
    packet=json.loads(raw_pinned(PRIOR/'additive-recovery-leads.json',PACKET_SHA))
    leads=[x for x in packet['results'] if x['format_check']['status']!='verified_good']
    if len(leads)!=43 or sum(x['byte_size'] for x in leads)!=205856104:raise ValueError('delta_scope_changed')
    probe=subprocess.run(['python3','-B','-c','import PIL,pillow_heif,json; print(json.dumps({"Pillow":PIL.__version__,"pillow_heif":pillow_heif.__version__}))'],env=runtime_env(),capture_output=True,text=True,check=True)
    ffmpeg=subprocess.run(['/usr/bin/ffmpeg','-version'],capture_output=True,text=True,check=True)
    proof={'byline':'Codex GPT-6 2026-10-07','parent_packet_sha256':PACKET_SHA,'leads':leads,'reused_good_members':59,'tool_versions':json.loads(probe.stdout),'ffmpeg_version':ffmpeg.stdout.splitlines()[0],'ffmpeg_sha256':hashlib.sha256(Path('/usr/bin/ffmpeg').read_bytes()).hexdigest()}
    with (work/'scope.json').open('x') as f:json.dump(proof,f)


def validate(work):
    """Read only the held members, cache exact bytes, then decode with hash-pinned existing checkers.

    Inputs: frozen source and runtime scope. Outputs: 43-row delta and byte-cache hashes.
    Effects: read-only native B2 ranges, private VPS cache and bounded decoder subprocesses.
    Choose after successful runtime preflight; no source replacement is performed.
    """
    packet=json.loads(raw_pinned(PRIOR/'additive-recovery-leads.json',PACKET_SHA))
    selected=[x for x in packet['results'] if x['format_check']['status']!='verified_good']
    scope_data=json.loads((work/'scope.json').read_bytes())
    if scope_data['leads']!=selected:raise ValueError('scope_changed')
    source=raw_pinned(PRIOR/'member-reader-at-execution.py',READER_SHA).decode()
    original_scope=json.loads((PRIOR/'scope.json').read_bytes())
    selected_keys={(x['part'],x['member_path']) for x in selected}
    original_scope['leads']=[x for x in original_scope['leads'] if (x['part'],x['member_path']) in selected_keys]
    if len(original_scope['leads'])!=43:raise ValueError('reader_scope_changed')
    lines=source.splitlines()
    scope_lines=[i for i,line in enumerate(lines) if line.startswith('SCOPE=')]
    if len(scope_lines)!=1:raise ValueError('reader_template_changed')
    lines[scope_lines[0]]='SCOPE='+repr(original_scope)
    source='\n'.join(lines)
    needle="check=format_check(data,lead['member_path'])"
    if source.count(needle)!=1:raise ValueError('format_call_seam_changed')
    replacement="check={'status':'pending_host_runtime'}; cache_path=__import__('pathlib').Path("+repr(CACHE)+")/(hashes['sha256']+'.bin'); cache_path.parent.mkdir(parents=True,exist_ok=True); cache_path.write_bytes(data)"
    source=source.replace(needle,replacement)
    with (work/'member-reader-at-execution.py').open('x') as f:f.write(source)
    body_run=subprocess.run(['docker','exec','-i',CONTAINER,'python','-B','-'],input=source,text=True,capture_output=True,timeout=1800,check=True)
    result=json.loads(body_run.stdout)
    if len(result['results'])!=43 or any(x['status']!='validated' for x in result['results']):raise ValueError('delta_body_validation_failed')
    subprocess.run(['docker','cp',CONTAINER+':'+CACHE,str(work/'member-cache')],capture_output=True,text=True,check=True)
    checker=raw_pinned(PRIOR/'format-checker.py',CHECKER_SHA).decode()
    tree=ast.parse(checker);names={'format_check','heif_check','html_check','media_check'}
    functions=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name in names]
    if len(functions)!=4:raise ValueError('format_checker_seam_changed')
    code='import csv,hashlib,io,json,os,plistlib,subprocess,zipfile\nfrom pathlib import Path\n'+'\n\n'.join(ast.get_source_segment(checker,node) for node in functions)
    code+="\nrows=json.loads(Path("+repr(str(work/'body-results.json'))+").read_bytes())['results']\n"
    code+="for row in rows:\n data=(Path("+repr(str(work/'member-cache'))+")/(row['hashes']['sha256']+'.bin')).read_bytes()\n if len(data)!=row['size_read'] or hashlib.sha256(data).hexdigest()!=row['hashes']['sha256']:raise ValueError('cache_integrity_failed')\n row['format_check']=format_check(data,row['member_path'])\nprint(json.dumps(rows))\n"
    with (work/'body-results.json').open('x') as f:json.dump(result,f)
    with (work/'format-reader-at-execution.py').open('x') as f:f.write(code)
    decoded=subprocess.run(['python3','-B',str(work/'format-reader-at-execution.py')],env=runtime_env(),capture_output=True,text=True,timeout=2400,check=True)
    rows=json.loads(decoded.stdout)
    result['results']=rows;result['parent_packet_sha256']=PACKET_SHA;result['reused_good_members']=59;result['tool_preflight']=scope_data
    result['limits']='Format-validation delta only. Same source/account/export identity and physical replacement remain unadmitted; reuse prior59outcomes.'
    with (work/'validation.json').open('x') as f:json.dump(result,f)
    print(json.dumps({'delta':len(rows),'format_good':sum(x['format_check']['status']=='verified_good' for x in rows),'held':sum(x['format_check']['status']!='verified_good' for x in rows),'reused':59}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['scope','validate']);parser.add_argument('--work',type=Path,required=True)
    args=parser.parse_args();{'scope':scope,'validate':validate}[args.stage](args.work)
