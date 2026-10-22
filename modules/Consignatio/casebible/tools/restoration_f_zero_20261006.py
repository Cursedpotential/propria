"""Validate thirty-five source-bound F replacements and register independently verified local restoration.

Inputs: pinned thirty-five-row candidate manifest, server work directory and desktop
readback SHA256. Outputs: complete format evidence and additive source/audit
catalog receipts. Effects: bounded VPS B2 reads and existing-table inserts only;
the separate native Temporal worker restores absent local paths. Choose for
receipted F quarantine repairs; never canonical oldest/richest selection.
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
MANIFEST=ROOT/'f-zero-next-candidates-20261006-normalized.json'
MANIFEST_SHA='2629704220840958a5983c80393744627354c2d1dd3637cf1f1d90d200f4e8d6'
WORKFLOW='restoration-f-zero-20261006-run01'
SOURCES={'local/F-case':('F:/case','F:/_quarantine_zero_filled/case'),
         'local/F-Disk-Drill':('F:/Disk Drill','F:/_quarantine_zero_filled/Disk Drill')}


def candidates():
    """Verify the fixed source/ledger-bound manifest; return thirty-five observations without effects.

    Inputs: exact SHA-pinned server metadata. Output: validated candidate rows.
    Effects: reads only. Choose before B2 validation or catalog admission so
    alternate sources, damaged originals and quarantine paths stay distinct.
    """
    if prior.digest(MANIFEST)!=MANIFEST_SHA:
        raise ValueError('candidate_manifest_changed')
    rows=prior.read_json(MANIFEST)['rows']
    if len(rows)!=35 or sum(r['damaged']['size'] for r in rows)!=25972799:
        raise ValueError('candidate_scope_changed')
    identities=set();versions={}
    for r in rows:
        d=r['damaged'];rel=PureWindowsPath(d['original_relative_path'])
        if d['source'] not in SOURCES or d['scope']!='':raise ValueError('F_source_not_allowed')
        root,quarantine=map(PureWindowsPath,SOURCES[d['source']])
        if rel.is_absolute() or rel.drive or '..' in rel.parts or len(rel.parts)<3 or any(':' in p for p in rel.parts) or rel.parts[0].lower() in ('_quarantine_zero_filled','to_be_deleted'):
            raise ValueError('unsafe_original_relative_path')
        if PureWindowsPath(d['original_path'])!=root/rel or PureWindowsPath(d['quarantine_path'])!=quarantine/rel:
            raise ValueError('original_quarantine_ledger_identity_mismatch')
        receipt=r['original_zero_move_receipt'];ledger=receipt['row']
        if ledger['decision']!='moved' or ledger['size']!=d['size'] or PureWindowsPath(ledger['src'])!=root/rel or PureWindowsPath(ledger['dst'])!=quarantine/rel:
            raise ValueError('unverified_original_move')
        old=d['catalog_occurrence'];metadata=old['metadata']
        if (old['source'],old['scope'],old['path'],old['size'])!=(d['source'],'',d['original_relative_path'],d['size']) or old['disposition']!='quarantined' or old['integrity_status']!='moved_to_quarantine' or PureWindowsPath(metadata['quarantined_to'])!=quarantine/rel or metadata['ledger_sha256']!=receipt['sha256'] or metadata['ledger_line']!=receipt['line']:
            raise ValueError('original_catalog_ledger_binding')
        if not 0<d['size']<=repair.MAX_BODY or not re.fullmatch('[a-f0-9]{64}',r['native_good_sha256']) or r['native_good_sha256']==d['computed_zero_sha256']:
            raise ValueError('invalid_damaged_source_scope')
        bindings=r['source_bindings']
        if not bindings or any(b['native_hash_kind']!='sha256' or b['native_hash']!=r['native_good_sha256'] or b['size']!=d['size'] or not repair.context_matches(d['original_relative_path'],b['path']) for b in bindings):
            raise ValueError('good_source_identity_not_bound')
        identity=(d['source'],d['original_relative_path'])
        if identity in identities:raise ValueError('duplicate_original_source')
        identities.add(identity)
        c=r['candidate'];fid=c['current_file_id'];binding=(c['key'],d['size'],r['native_good_sha256'],c['provider_sha1'])
        if c['verified_full_body_sha256']!=r['native_good_sha256'] or not re.fullmatch('[a-f0-9]{40}',c['provider_sha1']) or not fid:raise ValueError('candidate_identity_not_bound')
        if fid in versions and versions[fid]!=binding:raise ValueError('ambiguous_provider_version')
        versions[fid]=binding
    if len(versions)!=30:raise ValueError('unique_version_scope_changed')
    return rows


def validate(work):
    """Freshly read and fully validate thirty pinned B2 versions before any local source write.

    Input: thirty-five bound source candidates. Output: VPS validation JSON with exact
    file IDs, complete SHA256/format evidence and native metadata. Effects: at
    most thirty-two MiB of unique B2 reads; originals and catalogs remain unchanged.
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
        if total>32*1024*1024 or hashlib.sha256(body).hexdigest()!=r['native_good_sha256']:
            raise ValueError('candidate_full_body_hash_or_budget')
        check=repair.format_check(body,c['key'])
        if check['status']!='verified_good':
            raise ValueError('candidate_format_not_verified:'+check.get('reason','unknown'))
        observed[fid]={'candidate':{'current_file_id':fid,'key':c['key']},'file_id':fid,
          'sha256':r['native_good_sha256'],'size':len(body),'status':'verified_good',
          'format_evidence':check,'version_metadata':version}
    prior.write_json(work/'vps_validation.json',{'byline':'Codex GPT-6 2026-10-06',
      'at':prior.stamp(),'manifest_sha256':MANIFEST_SHA,'total_bytes_read':total,
      'rows':list(observed.values()),'local_sources_changed':0,'catalog_changed':False})


def expected(work,readback_sha):
    """Bind local native readbacks to the original ledger and independently validated cloud sources.

    Inputs: workflow-returned local receipt SHA and thirty-five candidate identities.
    Output: thirty-five new versioned source observations; no effects. Choose for
    current F repair observations while retaining former quarantined occurrences.
    """
    rows=candidates();p=work/'desktop_readback.json'
    if prior.digest(p)!=readback_sha:
        raise ValueError('desktop_readback_transport_mismatch')
    receipt=prior.read_json(p)
    if receipt['manifest_sha256']!=MANIFEST_SHA or receipt['vps_validation_sha256']!=prior.digest(work/'vps_validation.json') or receipt['workflow_id']!=WORKFLOW:
        raise ValueError('desktop_readback_provenance_mismatch')
    actual={(r['source'],r['path']):r for r in receipt['rows']}
    if len(actual)!=35 or len(receipt['rows'])!=35:
        raise ValueError('desktop_readback_count_mismatch')
    output=[]
    for item in rows:
        d=item['damaged'];r=actual[(d['source'],d['original_relative_path'])]
        if r['sha256']!=item['native_good_sha256'] or r['size']!=d['size'] or r['source_file_id']!=item['candidate']['current_file_id'] or r['b2_key']!=item['candidate']['key'] or PureWindowsPath(r['original_path'])!=PureWindowsPath(d['original_path']) or PureWindowsPath(r['quarantine_path'])!=PureWindowsPath(d['quarantine_path']) or r['quarantine_zero_sha256']!=d['computed_zero_sha256'] or not r['quarantine_retained_all_zero'] or not r['quarantine_unchanged']:
            raise ValueError('desktop_restoration_identity_mismatch')
        metadata={'kind':'source_bound_zero_replacement','original_path':r['original_path'],
          'quarantine_path':r['quarantine_path'],'quarantine_zero_sha256':r['quarantine_zero_sha256'],
          'damaged_original_occurrence_retained':True,'source_bindings':item['source_bindings'],
          'original_zero_move_receipt':item['original_zero_move_receipt'],
          'original_catalog_occurrence':d['catalog_occurrence'],'corrupt_recovery':d['corrupt_recovery'],
          'native_good_sha256':item['native_good_sha256'],'last_three_path_segments':item['last_three_path_segments'],
          'source_b2_version':item['candidate'],'restored_mtime':r['restored_mtime'],
          'desktop_readback_path':str(p),'desktop_readback_sha256':readback_sha,
          'vps_validation_sha256':receipt['vps_validation_sha256'],'workflow_id':WORKFLOW,
          'manifest_sha256':MANIFEST_SHA,'canonical_selection':'unassessed','package_completeness':'unassessed'}
        output.append({'source':d['source'],'scope':'','path':d['original_relative_path'],
          'source_id':WORKFLOW,'size':r['size'],'native_hash_kind':'sha256','native_hash':r['sha256'],
          'md5':r['md5'],'b2_key':r['b2_key'],'disposition':'copied',
          'matched_origin':'source_bound_zero_replacement','metadata':metadata,
          'integrity_status':'verified_good','integrity_reason':'full_local_readback_and_retained_zero_quarantine;native_source_SHA256_and_complete_format_validation'})
    return output


def catalog(work,readback_sha):
    """Append thirty-five current F observations and audit records in existing catalog tables.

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
DO $$ BEGIN IF (SELECT count(*) FROM repair_in)<>35 OR EXISTS(SELECT 1 FROM repair_in
WHERE source NOT IN ('local/F-case','local/F-Disk-Drill') OR scope<>'' OR source_id<>'restoration-f-zero-20261006-run01'
OR size<=0 OR native_hash_kind<>'sha256' OR native_hash !~ '^[a-f0-9]{64}$')
THEN RAISE EXCEPTION 'F repair admission failed'; END IF; END $$;
INSERT INTO raw_duck.source_occurrences
(source,scope,path,source_id,size,native_hash_kind,native_hash,md5,b2_key,disposition,matched_origin,metadata,integrity_status,integrity_reason)
SELECT source,scope,path,source_id,size,native_hash_kind,native_hash,md5,b2_key,disposition,matched_origin,metadata,integrity_status,integrity_reason
FROM repair_in ON CONFLICT(source,scope,path,source_id) DO NOTHING;
DO $$ BEGIN IF EXISTS(SELECT 1 FROM repair_in r JOIN raw_duck.source_occurrences o USING(source,scope,path,source_id)
WHERE (o.native_hash,o.size,o.b2_key,o.metadata,o.integrity_status) IS DISTINCT FROM
(r.native_hash,r.size,r.b2_key,r.metadata,r.integrity_status)) THEN RAISE EXCEPTION 'F repair conflicts'; END IF; END $$;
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
      'exit_code':p.returncode,'rows_expected':35,'sql_sha256':hashlib.sha256(sql.encode()).hexdigest(),
      'stdout_sha256':hashlib.sha256(p.stdout.encode()).hexdigest(),
      'stderr_sha256':hashlib.sha256(p.stderr.encode()).hexdigest(),'original_source_rows_changed':0})
    if p.returncode:
        raise RuntimeError('F_catalog_write_failed')


def catalog_readback(work,readback_sha):
    """Independently SELECT and compare thirty-five admitted F source observations and audit rows.

    Input: expected readback hash. Output: catalog readback proof. Effects:
    SELECT-only reads and derived receipt; no source or index mutations.
    Choose as a separate Activity after catalog transaction completion.
    """
    rows=expected(work,readback_sha)
    got=prior.pg_rows("SELECT * FROM raw_duck.source_occurrences WHERE source IN ('local/F-case','local/F-Disk-Drill') AND scope='' AND source_id="+repair.literal(WORKFLOW))
    by_path={(r['source'],r['path']):r for r in got}
    if len(got)!=35 or any(any(by_path[(r['source'],r['path'])][k]!=v for k,v in r.items()) for r in rows):
        raise ValueError('F_source_catalog_readback_mismatch')
    holds=prior.pg_rows("SELECT bucket,path,size,original_hash,detector FROM raw_duck.integrity_hold WHERE catalog='raw_duck.source_occurrences' AND bucket IN ('local/F-case','local/F-Disk-Drill') AND status='replacement_verified' AND detector LIKE "+repair.literal('%'+readback_sha+'%'))
    matched=[h for h in holds if json.loads(h['detector']).get('desktop_readback_sha256')==readback_sha]
    if len(matched)!=35 or any(by_path[(h['bucket'],h['path'])]['metadata']!=json.loads(h['detector']) or by_path[(h['bucket'],h['path'])]['native_hash']!=h['original_hash'] for h in matched):
        raise ValueError('F_audit_catalog_readback_mismatch')
    prior.write_json(work/'catalog_readback.json',{'byline':'Codex GPT-6 2026-10-06','at':prior.stamp(),
      'verified_source_observations':35,'verified_integrity_receipts':35,'source_rows':got,
      'audit_rows':matched,'original_source_occurrences_preserved':True,'search_refresh':'not_run'})


def main():
    """Dispatch one pinned VPS validation/catalog Activity; input CLI, output exclusive receipts."""
    parser=argparse.ArgumentParser()
    parser.add_argument('stage',choices=['validate','catalog','catalog_readback'])
    parser.add_argument('--work',required=True)
    parser.add_argument('--desktop-readback-sha256',default='')
    args=parser.parse_args();work=Path(args.work).resolve()
    if work!=ROOT/'f-restore-20261006-run01':
        raise ValueError('F_restore_work_scope_not_allowed')
    if args.stage=='validate':
        validate(work)
    else:
        if not re.fullmatch('[a-f0-9]{64}',args.desktop_readback_sha256):
            raise ValueError('desktop_readback_hash_required')
        {'catalog':catalog,'catalog_readback':catalog_readback}[args.stage](work,args.desktop_readback_sha256)


if __name__=='__main__':
    main()
