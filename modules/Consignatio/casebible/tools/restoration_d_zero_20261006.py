"""Validate thirty-six source-bound D replacements and register independently verified local restoration.

Inputs: pinned thirty-six-row candidate manifest, server work directory and desktop
readback SHA256. Outputs: complete format evidence and additive source/audit
catalog receipts. Effects: bounded VPS B2 reads and existing-table inserts only;
the separate native Temporal worker restores absent local paths. Choose for
receipted D quarantine repairs; never canonical oldest/richest selection.
Byline: Codex, GPT-6, 2026-10-06.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path, PureWindowsPath

import restoration_audit_20261005 as prior
import restoration_zero_repair_20261006 as repair

ROOT=Path('/data/consignatio/restoration-audit-20261005')
MANIFEST=ROOT/'d-zero-additional-candidates-20261006-adapted.json'
MANIFEST_SHA='dd5093b1c5f638a23eeb40a8da4a4920539685be0a1f2cdd556ac96b5717240f'
WORKFLOW='restoration-d-zero-20261006-run03'


def candidates():
    """Verify the fixed source/ledger-bound manifest; return thirty-six observations without effects.

    Inputs: exact SHA-pinned server metadata. Output: validated candidate rows.
    Effects: reads only. Choose before B2 validation or catalog admission so
    alternate sources, damaged originals and quarantine paths stay distinct.
    """
    if prior.digest(MANIFEST)!=MANIFEST_SHA:
        raise ValueError('candidate_manifest_changed')
    rows=prior.read_json(MANIFEST)['rows']
    if len(rows)!=36 or sum(r['damaged']['size'] for r in rows)!=29401381:
        raise ValueError('candidate_scope_changed')
    root=PureWindowsPath('D:/Backup')
    for r in rows:
        d=r['damaged'];rel=PureWindowsPath(d['original_relative_path'])
        if rel.is_absolute() or '..' in rel.parts or len(rel.parts)<3 or rel.parts[0].lower() in ('_quarantine_zero_filled','to_be_deleted'):
            raise ValueError('unsafe_original_relative_path')
        if PureWindowsPath(d['original_path'])!=root/rel or PureWindowsPath(d['quarantine_path'])!=root/'_quarantine_zero_filled'/rel:
            raise ValueError('original_quarantine_ledger_identity_mismatch')
        ledger=r['original_move_ledger_row']
        if ledger['verified_zero']!='yes' or ledger['result']!='moved' or ledger['post_check']!='ok' or PureWindowsPath(ledger['source'])!=root/rel or PureWindowsPath(ledger['dest'])!=root/'_quarantine_zero_filled'/rel:
            raise ValueError('unverified_original_move')
        if d['store']!='local/D-Backup' or not 0<d['size']<=repair.MAX_BODY or r['expected_good_sha256']==d['computed_zero_sha256']:
            raise ValueError('invalid_damaged_source_scope')
        bindings=r['source_bindings']
        if not bindings or any(b['native_hash_kind']!='sha256' or b['native_hash']!=r['expected_good_sha256'] or b['size']!=d['size'] or not repair.context_matches(d['original_relative_path'],b['path']) for b in bindings):
            raise ValueError('good_source_identity_not_bound')
    return rows


def validate(work):
    """Freshly read and fully validate twenty-four pinned B2 versions before any local source write.

    Input: thirty-six bound source candidates. Output: VPS validation JSON with exact
    file IDs, complete SHA256/format evidence and native metadata. Effects: at
    most 32 MiB of unique B2 reads; originals and catalogs remain unchanged.
    Choose before the Windows preflight/download/write Activities.
    """
    rows=candidates();b2=repair.RepairB2();observed={};total=0
    for r in rows:
        c=r['candidate'];fid=c['current_file_id']
        if fid in observed:
            continue
        current=b2.visible(c['key'])
        if not current or current['fileId']!=fid:
            raise ValueError('candidate_current_version_changed')
        version=b2.call('b2_get_file_info',{'fileId':fid})
        if version['fileName']!=c['key'] or version['contentLength']!=r['damaged']['size'] or version['contentSha1']!=c['provider_sha1']:
            raise ValueError('candidate_provider_identity_changed')
        body=b2.body(version);total+=len(body)
        if total>32*1024*1024 or hashlib.sha256(body).hexdigest()!=r['expected_good_sha256']:
            raise ValueError('candidate_full_body_hash_or_budget')
        check=repair.format_check(body,c['key'])
        if check['status']!='verified_good':
            raise ValueError('candidate_format_not_verified:'+check.get('reason','unknown'))
        observed[fid]={'candidate':{'current_file_id':fid,'key':c['key']},'file_id':fid,
          'sha256':r['expected_good_sha256'],'size':len(body),'status':'verified_good',
          'format_evidence':check,'version_metadata':version}
    prior.write_json(work/'vps_validation.json',{'byline':'Codex GPT-6 2026-10-06',
      'at':prior.stamp(),'manifest_sha256':MANIFEST_SHA,'total_bytes_read':total,
      'rows':list(observed.values()),'local_sources_changed':0,'catalog_changed':False})


def expected(work,readback_sha):
    """Bind local native readbacks to the original ledger and independently validated cloud sources.

    Inputs: workflow-returned local receipt SHA and thirty-six candidate identities.
    Output: thirty-six new versioned source observations; no effects. Choose for
    current D repair observations while retaining former quarantined occurrences.
    """
    rows=candidates();p=work/'desktop_readback.json'
    if prior.digest(p)!=readback_sha:
        raise ValueError('desktop_readback_transport_mismatch')
    receipt=prior.read_json(p)
    if receipt['manifest_sha256']!=MANIFEST_SHA or receipt['vps_validation_sha256']!=prior.digest(work/'vps_validation.json') or receipt['workflow_id']!=WORKFLOW:
        raise ValueError('desktop_readback_provenance_mismatch')
    actual={r['path']:r for r in receipt['rows']}
    if len(actual)!=36:
        raise ValueError('desktop_readback_count_mismatch')
    output=[]
    for item in rows:
        d=item['damaged'];r=actual[d['original_relative_path']]
        if r['sha256']!=item['expected_good_sha256'] or r['size']!=d['size'] or r['source_file_id']!=item['candidate']['current_file_id'] or r['b2_key']!=item['candidate']['key'] or PureWindowsPath(r['original_path'])!=PureWindowsPath(d['original_path']) or PureWindowsPath(r['quarantine_path'])!=PureWindowsPath(d['quarantine_path']) or r['quarantine_zero_sha256']!=d['computed_zero_sha256'] or not r['quarantine_retained_all_zero'] or not r['quarantine_unchanged']:
            raise ValueError('desktop_restoration_identity_mismatch')
        metadata={'kind':'source_bound_zero_replacement','original_path':r['original_path'],
          'quarantine_path':r['quarantine_path'],'quarantine_zero_sha256':r['quarantine_zero_sha256'],
          'damaged_original_occurrence_retained':True,'source_bindings':item['source_bindings'],
          'source_b2_version':item['candidate'],'restored_mtime':r['restored_mtime'],
          'desktop_readback_path':str(p),'desktop_readback_sha256':readback_sha,
          'vps_validation_sha256':receipt['vps_validation_sha256'],'workflow_id':WORKFLOW,
          'manifest_sha256':MANIFEST_SHA,'canonical_selection':'unassessed','package_completeness':'unassessed'}
        output.append({'source':'local/D-Backup','scope':'','path':d['original_relative_path'],
          'source_id':WORKFLOW,'size':r['size'],'native_hash_kind':'sha256','native_hash':r['sha256'],
          'md5':r['md5'],'b2_key':r['b2_key'],'disposition':'copied',
          'matched_origin':'source_bound_zero_replacement','metadata':metadata,
          'integrity_status':'verified_good','integrity_reason':'full_local_readback_and_retained_zero_quarantine;native_source_SHA256_and_complete_format_validation'})
    return output


def catalog(work,readback_sha):
    """Append thirty-six current D observations and audit records in existing catalog tables.

    Inputs: exact admitted local receipt hash. Outputs: SQL transaction proof.
    Effects: bounded additive inserts only; original source records, quarantine
    metadata, whole-bucket generations and search indexes remain intact.
    Choose after independently verified native restoration, never before it.
    """
    rows=expected(work,readback_sha);prior.write_json(work/'catalog_expected.json',rows)
    sql="""BEGIN; SET LOCAL lock_timeout='5s'; SET LOCAL statement_timeout='60s';
CREATE TEMP TABLE repair_in AS SELECT * FROM jsonb_to_recordset("""+repair.literal(json.dumps(rows))+"""::jsonb)
AS r(source text,scope text,path text,source_id text,size bigint,native_hash_kind text,native_hash text,
md5 text,b2_key text,disposition text,matched_origin text,metadata jsonb,integrity_status text,integrity_reason text);
DO $$ BEGIN IF (SELECT count(*) FROM repair_in)<>36 OR EXISTS(SELECT 1 FROM repair_in
WHERE source<>'local/D-Backup' OR scope<>'' OR source_id<>'restoration-d-zero-20261006-run03'
OR size<=0 OR native_hash_kind<>'sha256' OR native_hash !~ '^[a-f0-9]{64}$')
THEN RAISE EXCEPTION 'D repair admission failed'; END IF; END $$;
INSERT INTO raw_duck.source_occurrences
(source,scope,path,source_id,size,native_hash_kind,native_hash,md5,b2_key,disposition,matched_origin,metadata,integrity_status,integrity_reason)
SELECT source,scope,path,source_id,size,native_hash_kind,native_hash,md5,b2_key,disposition,matched_origin,metadata,integrity_status,integrity_reason
FROM repair_in ON CONFLICT(source,scope,path,source_id) DO NOTHING;
DO $$ BEGIN IF EXISTS(SELECT 1 FROM repair_in r JOIN raw_duck.source_occurrences o USING(source,scope,path,source_id)
WHERE (o.native_hash,o.size,o.b2_key,o.metadata,o.integrity_status) IS DISTINCT FROM
(r.native_hash,r.size,r.b2_key,r.metadata,r.integrity_status)) THEN RAISE EXCEPTION 'D repair conflicts'; END IF; END $$;
INSERT INTO raw_duck.integrity_hold(catalog,bucket,path,size,hash_kind,original_hash,status,reason,detector)
SELECT 'raw_duck.source_occurrences',source,path,size,'sha256',native_hash,'replacement_verified',integrity_reason,metadata::text
FROM repair_in r WHERE NOT EXISTS(SELECT 1 FROM raw_duck.integrity_hold h
WHERE h.catalog='raw_duck.source_occurrences' AND h.bucket=r.source AND h.path=r.path AND h.detector=r.metadata::text);
COMMIT;
"""
    names=subprocess.check_output(['docker','ps','--format','{{.Names}}'],text=True).splitlines()
    pg=[n for n in names if n.startswith('casebible-pg-')]
    if len(pg)!=1:
        raise ValueError('catalog_container_ambiguous')
    p=subprocess.run(['docker','exec','-i',pg[0],'psql','-X','-q','-U','postgres','-d','casebible','-v','ON_ERROR_STOP=1'],input=sql,text=True,capture_output=True,timeout=90)
    prior.write_json(work/'catalog_write.json',{'byline':'Codex GPT-6 2026-10-06','at':prior.stamp(),
      'exit_code':p.returncode,'rows_expected':36,'sql_sha256':hashlib.sha256(sql.encode()).hexdigest(),
      'stdout':p.stdout[-1000:],'stderr':p.stderr[-1000:],'original_source_rows_changed':0})
    if p.returncode:
        raise RuntimeError('D_catalog_write_failed')


def catalog_readback(work,readback_sha):
    """Independently SELECT and compare thirty-six admitted D source observations and audit rows.

    Input: expected readback hash. Output: catalog readback proof. Effects:
    SELECT-only reads and derived receipt; no source or index mutations.
    Choose as a separate Activity after catalog transaction completion.
    """
    rows=expected(work,readback_sha)
    got=prior.pg_rows("SELECT * FROM raw_duck.source_occurrences WHERE source='local/D-Backup' AND scope='' AND source_id="+repair.literal(WORKFLOW))
    by_path={r['path']:r for r in got}
    if len(got)!=36 or any(any(by_path[r['path']][k]!=v for k,v in r.items()) for r in rows):
        raise ValueError('D_source_catalog_readback_mismatch')
    holds=prior.pg_rows("SELECT path,size,original_hash,detector FROM raw_duck.integrity_hold WHERE catalog='raw_duck.source_occurrences' AND bucket='local/D-Backup' AND status='replacement_verified' AND detector LIKE "+repair.literal('%'+readback_sha+'%'))
    matched=[h for h in holds if json.loads(h['detector']).get('desktop_readback_sha256')==readback_sha]
    if len(matched)!=36 or any(by_path[h['path']]['metadata']!=json.loads(h['detector']) or by_path[h['path']]['native_hash']!=h['original_hash'] for h in matched):
        raise ValueError('D_audit_catalog_readback_mismatch')
    prior.write_json(work/'catalog_readback.json',{'byline':'Codex GPT-6 2026-10-06','at':prior.stamp(),
      'verified_source_observations':36,'verified_integrity_receipts':36,'source_rows':got,
      'audit_rows':matched,'original_source_occurrences_preserved':True,'search_refresh':'not_run'})


def main():
    """Dispatch one pinned VPS validation/catalog Activity; input CLI, output exclusive receipts."""
    parser=argparse.ArgumentParser()
    parser.add_argument('stage',choices=['validate','catalog','catalog_readback'])
    parser.add_argument('--work',required=True)
    parser.add_argument('--desktop-readback-sha256',default='')
    args=parser.parse_args();work=Path(args.work).resolve()
    if work!=ROOT/'d-restore-20261006-run03':
        raise ValueError('D_restore_work_scope_not_allowed')
    if args.stage=='validate':
        validate(work)
    else:
        if not re.fullmatch('[a-f0-9]{64}',args.desktop_readback_sha256):
            raise ValueError('desktop_readback_hash_required')
        {'catalog':catalog,'catalog_readback':catalog_readback}[args.stage](work,args.desktop_readback_sha256)


if __name__=='__main__':
    main()
