"""Validate frozen Takeout recovery leads through exact-version, ranged ZIP member reads.

Inputs: an isolated work directory with pinned candidate and multipart receipts.
Outputs: scope and member validation receipts; never replacement admission.
Effects: read-only B2 ranges, bounded parsing and exclusive VPS receipt writes.
Choose with the existing RestorationB2History20261007 scope/validate Activities.
Byline: Codex GPT-6 2026-10-07.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess

PACKET_SHA = '26bf6df5078fa29fe44a21234ee82ddbd86b7c1945d7b43e2115cb7ea60da799'
SET_SHA = 'be77eba96dce112a5c861085a519ae60c04d2f21539b2c0d4ff88a60f91d9f98'
CHECKER_SHA = '5375cac6ac09d92b87574ff16602733d09726769ba2f4d09f0f958d14ca9c561'
CONTAINER = 'superindex-f12skzwshwp85b1k4lbgm0pp-021334437547'


def pinned(path, expected):
    """Read one exact frozen JSON receipt or reject drift before network access.

    Inputs: path and SHA256. Outputs: parsed document. Effects: local reads only.
    Choose for all scope inputs, never unpinned mutable catalog observations.
    """
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('input_receipt_changed')
    return json.loads(raw)


def scope(work):
    """Freeze 102 candidate locators and sixteen exact archive versions without admission.

    Inputs: pinned receipts. Outputs: exclusive scope receipt. Effects: metadata reads.
    Choose before the separate body-validation Activity.
    """
    packet = pinned(work / 'candidates.json', PACKET_SHA)
    export = pinned(work / 'archive-set.json', SET_SHA)
    leads = packet['zero_folder_candidates']
    if not export['versions_stable'] or len(leads) != 102 or sum(x['byte_size'] for x in leads) != 265563763:
        raise ValueError('scope_changed')
    if any(x['byte_size'] <= 0 or x['byte_size'] > 64*1024*1024 for x in leads):
        raise ValueError('member_budget')
    pins = {r['Name']:r for r in export['before']}
    if len(pins) != 16 or any(x['part'] not in pins for x in leads):
        raise ValueError('multipart_scope')
    with (work / 'scope.json').open('x',encoding='utf-8') as handle:
        json.dump({'byline':'Codex GPT-6 2026-10-07','packet_sha256':PACKET_SHA,
                   'archive_set_sha256':SET_SHA,'leads':leads,'parts':pins,
                   'prefix':export['prefix'],'admission':'candidate_only'},handle)


def validate(work):
    """Run the existing ZIP reader and format validators against exact native file IDs.

    Inputs: frozen scope and hash-pinned sibling format checker.
    Outputs: per-member CRC, size, hashes, format and explicit source-binding limits.
    Effects: bounded VPS reads; no extraction, source writes, copying or admission.
    """
    scope_data = json.loads((work / 'scope.json').read_bytes())
    packet = pinned(work / 'candidates.json', PACKET_SHA)
    export = pinned(work / 'archive-set.json', SET_SHA)
    if scope_data['leads'] != packet['zero_folder_candidates'] or scope_data['parts'] != {r['Name']:r for r in export['before']} or scope_data['prefix'] != export['prefix']:
        raise ValueError('scope_receipt_changed')
    checker = (work / 'format-checker.py').read_bytes()
    checker_sha = hashlib.sha256(checker).hexdigest()
    if checker_sha != CHECKER_SHA:
        raise ValueError('format_checker_changed')
    tree = ast.parse(checker.decode('utf-8'))
    names = {'format_check','heif_check','html_check','media_check'}
    selected = [node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name in names]
    if len(selected) != 4:
        raise ValueError('format_checker_scope')
    functions = '\n\n'.join(ast.get_source_segment(checker.decode('utf-8'),node) for node in selected)
    code = '''import base64,collections,csv,hashlib,io,json,os,plistlib,subprocess,urllib.parse,zipfile,zlib
import httpx,PIL
from casebible_index.config import Settings
from casebible_index.archive_members import RangedObjectFile
from casebible_index.object_store import ObjectStore,ReadCounters,configured_credentials
SCOPE=__SCOPE__
__FUNCTIONS__

class ExactFileRanges(RangedObjectFile):
    """Reuse ZIP seek/range semantics with a fixed native B2 file ID.

    Inputs: existing reader state plus immutable file ID, token and download URL.
    Outputs: exact requested bytes. Effects: read-only native B2 requests.
    Choose over the unversioned S3 key reader for provenance-bound member validation.
    """
    def _get_range(self,start,length):
        """Require 206, exact Content-Range and file ID before reading a bounded body.

        Inputs: validated ZIP range. Outputs: exact range bytes. Effects: B2 read.
        Reject 200 before consuming its body; no whole-ZIP fallback is permitted.
        """
        if length > 64*1024*1024 or start < 0 or start+length > self._size:
            raise ValueError('range_budget')
        url=self.download+'/b2api/v3/b2_download_file_by_id?'+urllib.parse.urlencode({'fileId':self.file_id})
        with self._client.stream('GET',url,headers={'Authorization':self.token,'Range':f'bytes={start}-{start+length-1}'}) as response:
            if response.status_code!=206 or response.headers.get('content-range')!=f'bytes {start}-{start+length-1}/{self._size}' or response.headers.get('x-bz-file-id')!=self.file_id:
                raise ValueError('exact_version_range_rejected')
            raw=response.read()
            if len(raw)!=length:
                raise ValueError('range_length_changed')
        self._store.counters.record(self._key,len(raw))
        return raw

settings=Settings.from_env().resolved()
credentials=configured_credentials(settings.object_store_scheme)
counters=ReadCounters()
results=[]
with httpx.Client(timeout=120) as client:
    basic=base64.b64encode((credentials.access_key_id+':'+credentials.secret_access_key).encode()).decode()
    auth_response=client.get('https://api.backblazeb2.com/b2api/v3/b2_authorize_account',headers={'Authorization':'Basic '+basic})
    auth_response.raise_for_status(); auth=auth_response.json()
    store=ObjectStore(credentials,settings.vault_bucket,httpx.AsyncClient(),counters=counters)
    for part in sorted({x['part'] for x in SCOPE['leads']}):
        pin=SCOPE['parts'][part]
        ranged=ExactFileRanges(store,SCOPE['prefix']+'/'+part,pin['Size'],client)
        ranged.file_id=pin['ID'];ranged.token=auth['authorizationToken'];ranged.download=auth['apiInfo']['storageApi']['downloadUrl']
        leads=[x for x in SCOPE['leads'] if x['part']==part]
        try:
            with zipfile.ZipFile(ranged) as archive:
                by_name=collections.defaultdict(list)
                for info in archive.infolist(): by_name[info.filename].append(info)
                for lead in leads:
                    result={**lead,'archive_file_id':pin['ID'],'archive_key':SCOPE['prefix']+'/'+part,'source_identity':'unconfirmed_export_identity','replacement_admission':False}
                    try:
                        infos=by_name[lead['member_path']]
                        if len(infos)!=1: raise ValueError('ambiguous_or_missing_member')
                        info=infos[0]
                        if info.file_size!=lead['byte_size'] or info.CRC!=lead['crc32'] or info.flag_bits&1: raise ValueError('member_metadata_changed')
                        with archive.open(info) as member:
                            chunks=[];size=0
                            while True:
                                chunk=member.read(1024*1024)
                                if not chunk: break
                                size+=len(chunk)
                                if size>lead['byte_size']: raise ValueError('expanded_member_budget')
                                chunks.append(chunk)
                        data=b''.join(chunks)
                        if size!=lead['byte_size'] or zlib.crc32(data)&0xffffffff!=lead['crc32']: raise ValueError('member_integrity_failed')
                        hashes={name:hashlib.new(name,data).hexdigest() for name in ('sha256','sha1','md5')}
                        check=format_check(data,lead['member_path'])
                        result.update(status='validated',size_read=size,crc_verified=True,nonzero=any(data),hashes=hashes,format_check=check,historical_md5_matches=bool(lead.get('md5')) and hashes['md5']==lead['md5'].lower())
                    except Exception as exc:
                        result.update(status='blocked',error_type=type(exc).__name__,reason=str(exc)[:150])
                    results.append(result)
        except Exception as exc:
            results.extend({**lead,'status':'blocked','archive_file_id':pin['ID'],'error_type':type(exc).__name__,'reason':str(exc)[:150],'replacement_admission':False} for lead in leads)
print(json.dumps({'byline':'Codex GPT-6 2026-10-07','version_binding':'native_b2_download_file_by_id_and_response_header','reader':'existing_RangedObjectFile_zipfile_with_exact_ID_range_adapter','pillow_version':PIL.__version__,'format_checker_sha256':'__CHECKER_SHA__','results':results,**counters.snapshot(),'limits':'Good bytes are candidate sources only. Historical zero-folder MD5 mismatch is retained; account/export/source identity and physical replacement remain unadmitted.'}))
'''.replace('__SCOPE__',repr(scope_data)).replace('__FUNCTIONS__',functions).replace('__CHECKER_SHA__',checker_sha)
    with (work / 'member-reader-at-execution.py').open('x',encoding='utf-8') as handle:
        handle.write(code)
    run = subprocess.run(['docker','exec','-i',CONTAINER,'python','-B','-'],input=code,text=True,capture_output=True,timeout=1800)
    if run.returncode:
        with (work / 'validation-process-error.json').open('x',encoding='utf-8') as handle:
            json.dump({'exit':run.returncode,'stderr_sha256':hashlib.sha256(run.stderr.encode()).hexdigest(),'diagnostic':run.stderr[-1200:]},handle)
        raise RuntimeError('member_reader_failed_see_retained_error')
    result = json.loads(run.stdout)
    with (work / 'validation.json').open('x',encoding='utf-8') as handle:
        json.dump(result,handle)
    print(json.dumps({'validated':sum(x['status']=='validated' for x in result['results']),'good_format':sum(x.get('format_check',{}).get('status')=='verified_good' for x in result['results']),'blocked':sum(x['status']=='blocked' for x in result['results']),'b2_bytes_read':result['b2_bytes_read']}))


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['scope','validate'])
    parser.add_argument('--work',type=Path,required=True)
    args=parser.parse_args()
    {'scope':scope,'validate':validate}[args.stage](args.work)
