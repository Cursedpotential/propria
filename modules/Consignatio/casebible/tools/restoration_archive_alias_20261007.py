"""Check one renamed extracted member against its exact original ZIP version and recorded MD5.

Inputs: pinned unmatched-context and original reader receipts; historical nonzero MD5.
Outputs: CRC, hashes and format proof for a candidate renamed counterpart.
Effects: one exact native-ID member read on the VPS; no merge, copy or placement.
Choose with existing HistoryWorkflow when one filename alias blocks complete unit containment.
Byline: Codex GPT-6 2026-10-07.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path('/data/consignatio/archive-pairing-20261007-run01')
PRIOR=Path('/data/consignatio/restoration-audit-20261005/zero-repair-archive-20261007-run01')
CONTEXT_SHA='fba847c72a29740dfd82e0d300118fc7ceca30a6dbc7b73070a6c3b5732e18d6'
READER_SHA='eacf4a61b94c2550c761078057b21df39a95666a98cb084628032ba226382e6b'
SET_SHA='be77eba96dce112a5c861085a519ae60c04d2f21539b2c0d4ff88a60f91d9f98'


def scope(work):
    """Freeze the exact renamed-path candidate and original native archive version.

    Inputs: hash-pinned metadata receipts. Outputs: exclusive single-member scope.
    Effects: metadata reads only; a naming resemblance alone is not admission.
    """
    raw=(ROOT/'takeout-unmatched-member-context.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=CONTEXT_SHA:raise ValueError('context_changed')
    context=json.loads(raw);raw=(ROOT/'takeout-set-members-receipt.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SET_SHA:raise ValueError('archive_pins_changed')
    archive_set=json.loads(raw)
    candidates=[x for x in context['name_context_candidates'] if x['member_path']=='Takeout/Google Photos/Photos from 2022/20221024_143854.jpg']
    if len(candidates)!=1 or context['historical_md5_is_zero_payload']:raise ValueError('alias_scope_invalid')
    member=candidates[0]
    lead={**member,'part':member['archive_key'].rsplit('/',1)[-1],'src':'gdrive/salemnet','unit_root':'Takeout/Takeout 5','source_rel':context['historical_unmatched_source'].split(':',1)[1],'md5':context['historical_md5']}
    receipt={'byline':'Codex GPT-6 2026-10-07','prefix':archive_set['prefix'],'parts':{x['Name']:x for x in archive_set['before']},'leads':[lead],'admission':'candidate_only'}
    with (work/'scope.json').open('x') as f:json.dump(receipt,f)


def validate(work):
    """Reuse the frozen native-ID reader and full checks for one historical MD5 comparison.

    Inputs: exact scope and pinned executable reader. Outputs: byte-equivalence evidence.
    Effects: bounded B2 member read only; does not approve whole-export identity or sorting.
    """
    raw=(PRIOR/'member-reader-at-execution.py').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=READER_SHA:raise ValueError('reader_changed')
    scoped=json.loads((work/'scope.json').read_bytes());lines=raw.decode().splitlines();loc=[i for i,x in enumerate(lines) if x.startswith('SCOPE=')]
    if len(loc)!=1 or len(scoped['leads'])!=1:raise ValueError('scope_or_reader_changed')
    lines[loc[0]]='SCOPE='+repr(scoped);code='\n'.join(lines)
    with (work/'member-reader-at-execution.py').open('x') as f:f.write(code)
    run=subprocess.run(['docker','exec','-i','superindex-f12skzwshwp85b1k4lbgm0pp-021334437547','python','-B','-'],input=code,text=True,capture_output=True,timeout=300,check=True)
    result=json.loads(run.stdout)
    if len(result['results'])!=1:raise ValueError('result_scope_changed')
    result['alias_confirmed_by_recorded_md5']=result['results'][0].get('historical_md5_matches',False)
    result['limits']='Recorded MD5 and exact ZIP member proof can establish this renamed-file counterpart; no export/account merge or whole-unit physical placement admission.'
    with (work/'validation.json').open('x') as f:json.dump(result,f)
    print(json.dumps({'alias_md5_matches':result['alias_confirmed_by_recorded_md5'],'format':result['results'][0].get('format_check'),'crc_verified':result['results'][0].get('crc_verified')}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('stage',choices=['scope','validate']);parser.add_argument('--work',type=Path,required=True)
    args=parser.parse_args();{'scope':scope,'validate':validate}[args.stage](args.work)
