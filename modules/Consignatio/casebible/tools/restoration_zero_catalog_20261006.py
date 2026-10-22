"""Register independently verified zero replacements in existing placement and integrity catalogs.

Inputs: one completed zero-repair receipt directory and an allowlisted stage.
Outputs: additive placement/integrity records and independent SELECT readback.
Effects: bounded inserts only; original source occurrences, inventory generations
and damaged-source records remain intact. Choose after physical replacement;
this loader does not admit canonical survivors or imply search freshness.
Byline: Codex, GPT-6, 2026-10-06.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import restoration_audit_20261005 as prior

ROOT = Path('/data/consignatio/restoration-audit-20261005')


def literal(value):
    """Escape an explicit SQL literal; inputs strings, output quoted text, no effects."""
    return "'" + value.replace("'", "''") + "'"


def expected(work):
    """Derive at most 103 catalog records from completed copy, manifest and body readback evidence.

    Inputs: immutable sibling receipts. Output: bounded placement/audit rows.
    Effects: reads derived evidence only; incomplete copies cannot enter the load.
    Choose over historical name/size existence flags when registering a repair.
    """
    temporal = prior.read_json(work/'temporal_receipt.json')
    if not temporal['completed'] or completed_activity_count(temporal) != 5:
        raise ValueError('repair_workflow_not_complete')
    readback = prior.read_json(work/'readback.json')
    manifest = prior.read_json(work/'repair_manifest.json')
    copies = prior.read_json(work/'copy_results.json')
    m = {r['damaged']['src_key']:r for r in manifest['rows']}
    c = {r['dest_key']:r for r in copies['rows']}
    rows = []
    for r in readback['rows']:
        if r['status'] != 'replacement_verified':
            continue
        item, copied = m[r['dest_key']], c[r['dest_key']]
        check = item['replacement']['check']
        if r['sha256'] != check['sha256'] or not r['native_metadata_preserved']:
            raise ValueError('repair_evidence_mismatch')
        detector = json.dumps({'tool':'restoration_zero_catalog_20261006',
          'receipt_path':str(work/'readback.json'), 'receipt_sha256':prior.digest(work/'readback.json'),
          'manifest_sha256':prior.digest(work/'repair_manifest.json'),
          'damaged_file_id':item['damaged']['file_id'],
          'damaged_quarantine_key':item['damaged']['dest_key'],
          'source_file_id':copied['source_file_id'], 'replacement_file_id':r['file_id'],
          'source_sha256':r['sha256'], 'source_bindings':[
            {k:b[k] for k in ('source','scope','path','source_id','native_hash_kind','native_hash')}
            for b in item['replacement']['bindings']],
          'canonical_selection':'unassessed', 'package_completeness':'unassessed'}, sort_keys=True)
        rows.append({'plan_id':work.name, 'src_key':check['key'], 'dst_key':r['dest_key'],
          'src_size':r['size'], 'dst_size':r['size'], 'src_sha1':check['sha1'],
          'dst_sha1':check['sha1'], 'status':'ok', 'method':'b2_server_side_copy',
          'placed_at':copied['at'], 'verified_at':readback['at'],
          'proof_level':'vps_computed_sha1', 'sha256':r['sha256'], 'detector':detector})
    if len(rows) > 103 or len({r['dst_key'] for r in rows}) != len(rows):
        raise ValueError('catalog_scope_exceeded')
    return rows


def completed_activity_count(receipt):
    """Read completion counts from retained Go or Python SDK history receipts.

    Inputs: immutable physical workflow receipt. Outputs: completed Activity count.
    Effects: none. Choose for catalog admission; malformed histories are rejected.
    Byline: Codex / GPT-6 / 2026-10-07.
    """
    events = receipt.get('events')
    if isinstance(events, dict):
        count = events.get('ActivityTaskCompleted', 0)
        if type(count) is not int or count < 0:
            raise ValueError('malformed_activity_history')
        return count
    if isinstance(events, list) and all(type(event) is int for event in events):
        # Temporal API EventType.ACTIVITY_TASK_COMPLETED = 12; retain raw history.
        return events.count(12)
    raise ValueError('malformed_activity_history')


def register(work):
    """Insert verified repair facts using existing casevault_placement and integrity_hold contracts.

    Inputs: completed source-bound readback rows. Output: transaction receipt.
    Effects: bounded additive inserts, no DDL, deletes, source updates or listing
    replacement. Choose the same placement/hold pattern as existing governed
    loaders; original quarantine facts are retained alongside repair facts.
    """
    if work.name.startswith('binary-repair-'):
        return register_binary(work)
    rows = expected(work)
    prior.write_json(work/'catalog_expected.json', rows)
    payload = literal(json.dumps(rows))
    sql = """BEGIN;
SET LOCAL lock_timeout='5s';
SET LOCAL statement_timeout='60s';
CREATE TEMP TABLE repair_in AS SELECT * FROM jsonb_to_recordset(""" + payload + """::jsonb)
AS r(plan_id text,src_key text,dst_key text,src_size bigint,dst_size bigint,
     src_sha1 text,dst_sha1 text,status text,method text,placed_at timestamptz,
     verified_at timestamptz,proof_level text,sha256 text,detector text);
DO $$ BEGIN
 IF (SELECT count(*) FROM repair_in)>103 OR EXISTS(SELECT 1 FROM repair_in
 WHERE dst_key NOT LIKE 'consignatio/vault/v1/%' OR status<>'ok' OR src_size<>dst_size
 OR src_sha1<>dst_sha1 OR sha256 !~ '^[0-9a-f]{64}$')
 THEN RAISE EXCEPTION 'repair admission failed'; END IF;
END $$;
INSERT INTO raw_duck.casevault_placement
(plan_id,src_key,dst_key,src_size,dst_size,src_sha1,dst_sha1,status,method,placed_at,verified_at,proof_level)
SELECT plan_id,src_key,dst_key,src_size,dst_size,src_sha1,dst_sha1,status,method,placed_at,verified_at,proof_level
FROM repair_in ON CONFLICT(plan_id,dst_key) DO NOTHING;
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM repair_in r JOIN raw_duck.casevault_placement p USING(plan_id,dst_key)
 WHERE (p.src_key,p.src_size,p.dst_size,p.src_sha1,p.dst_sha1,p.status,p.proof_level)
 IS DISTINCT FROM (r.src_key,r.src_size,r.dst_size,r.src_sha1,r.dst_sha1,r.status,r.proof_level))
 THEN RAISE EXCEPTION 'existing repair placement conflicts'; END IF;
END $$;
INSERT INTO raw_duck.integrity_hold
(catalog,bucket,path,size,hash_kind,original_hash,status,reason,detector)
SELECT 'raw_duck.casevault_placement','b2:salem-data',dst_key,dst_size,'sha256',sha256,
'replacement_verified','all_zero_original_retained;whole_source_hash_and_format_validation;native_source_sha256_and_path_context;package_unassessed',detector
FROM repair_in r WHERE NOT EXISTS(SELECT 1 FROM raw_duck.integrity_hold h
 WHERE h.catalog='raw_duck.casevault_placement' AND h.path=r.dst_key AND h.detector=r.detector);
COMMIT;
"""
    names = subprocess.check_output(['docker','ps','--format','{{.Names}}'],text=True).splitlines()
    matches = [n for n in names if n.startswith('casebible-pg-')]
    if len(matches) != 1:
        raise ValueError('catalog_container_ambiguous')
    proc = subprocess.run(['docker','exec','-i',matches[0],'psql','-X','-q','-U','postgres',
               '-d','casebible','-v','ON_ERROR_STOP=1'],input=sql,text=True,capture_output=True,timeout=90)
    prior.write_json(work/'catalog_write.json', {'at':prior.stamp(), 'exit_code':proc.returncode,
      'rows_expected':len(rows), 'sql_sha256':hashlib.sha256(sql.encode()).hexdigest(),
      'stdout':proc.stdout[-1000:], 'stderr':proc.stderr[-1000:],
      'original_source_rows_changed':0, 'whole_bucket_generation_changed':False})
    if proc.returncode:
        raise RuntimeError('bounded_catalog_registration_failed')


def readback(work):
    """Independently SELECT exact repair placement/audit rows and compare all admitted identities.

    Input: saved expected records. Output: verified catalog receipt or failure.
    Effects: read-only SQL and derived receipt; no search refresh is inferred.
    Choose after register in a separate Temporal Activity and database session.
    """
    if work.name.startswith('binary-repair-'):
        return readback_binary(work)
    rows = prior.read_json(work/'catalog_expected.json')
    got = prior.pg_rows('SELECT * FROM raw_duck.casevault_placement WHERE plan_id='+literal(work.name)+' ORDER BY dst_key')
    by_key = {r['dst_key']:r for r in got}
    if len(got) != len(rows):
        raise ValueError('placement_readback_count_mismatch')
    detectors = ','.join(literal(r['detector']) for r in rows)
    holds = prior.pg_rows("SELECT path,size,original_hash,detector FROM raw_duck.integrity_hold WHERE catalog='raw_duck.casevault_placement' AND status='replacement_verified' AND detector IN ("+detectors+")") if rows else []
    by_hold = {r['path']:r for r in holds}
    if len(holds) != len(rows):
        raise ValueError('integrity_readback_count_mismatch')
    for r in rows:
        p, h = by_key[r['dst_key']], by_hold[r['dst_key']]
        if any(p[k] != r[k] for k in ('src_key','dst_key','src_size','dst_size','src_sha1','dst_sha1','status','method','proof_level')):
            raise ValueError('placement_identity_mismatch')
        if h['original_hash'] != r['sha256'] or h['detector'] != r['detector'] or h['size'] != r['dst_size']:
            raise ValueError('repair_provenance_mismatch')
    prior.write_json(work/'catalog_readback.json', {'at':prior.stamp(), 'host':'ovh-files',
      'verified_placements':len(got), 'verified_integrity_receipts':len(holds),
      'placement_rows':got, 'integrity_rows':holds, 'source_occurrences_preserved':True,
      'bucket_snapshot_preserved':True, 'search_refresh':'not_run',
      'expected_sha256':prior.digest(work/'catalog_expected.json')})


def binary_expected(work):
    """Bind three reconstructed source observations to complete vendor and exact-version readback evidence.

    Input: completed six-Activity binary run. Output: three source-occurrence
    records with root URL/hash, package and damaged-version provenance. Effects:
    derived reads only. Choose for vendor reconstruction, never historical-source
    identity, canonical selection, or falsely identical whole-wheel/DLL copies.
    """
    import restoration_binary_repair_20261006 as binary
    temporal = prior.read_json(work/'temporal_receipt.json')
    if not temporal['completed'] or temporal['events'].get('ActivityTaskCompleted') != 6:
        raise ValueError('binary_workflow_incomplete')
    proof = prior.read_json(work/'readback.json')
    package = prior.read_json(work/'package.json')
    integrity = prior.read_json(work/'integrity.json')
    by_key = {r['key']:r for r in proof['rows']}
    if len(by_key)!=3 or not package['all_crc_verified'] or package['wheel_sha256']!=binary.WHEEL_SHA:
        raise ValueError('binary_package_readback_scope')
    wheel = by_key[binary.WHEEL_KEY]
    rows=[]
    for name,key,expected_sha in [(binary.WHEEL,binary.WHEEL_KEY,binary.WHEEL_SHA)]+[
            (name,binary.PREFIX+name,sha) for name,(_,sha) in binary.DLLS.items()]:
        r=by_key[key]
        if not r['current'] or r['sha256']!=expected_sha:
            raise ValueError('binary_current_hash_mismatch')
        if name in binary.DLLS and r.get('old_zero_version_retained')!=integrity['rows'][name]['file_id']:
            raise ValueError('binary_damaged_version_not_retained')
        metadata={'kind':'source_linked_vendor_reconstruction',
          'root_source':{'url':binary.URL,'release_url':binary.RELEASE,'sha256':binary.WHEEL_SHA},
          'retained_whole_package':{'key':binary.WHEEL_KEY,'file_id':wheel['file_id'],
                                    'members':package['members'],'all_crc_verified':True},
          'member':name,'member_sha256':expected_sha,'object_file_id':r['file_id'],
          'damaged_file_id':r.get('old_zero_version_retained'),
          'format_evidence':package['checks'].get(name,{'whole_vendor_wheel_sha256_verified':True}),
          'same_environment_context':{k:v['sha256'] for k,v in integrity['rows'].items() if k in binary.CONTEXT},
          'historical_installed_version':'not_uniquely_known', 'canonical_selection':'unassessed',
          'receipt_path':str(work/'readback.json'),'receipt_sha256':prior.digest(work/'readback.json'),
          'workflow_id':temporal['workflow_id'],'run_id':temporal['run_id']}
        rows.append({'source':'vendor/pypi/flet-desktop','scope':'0.80.2/windows-amd64',
          'path':name,'source_id':'sha256:'+binary.WHEEL_SHA, 'size':r['size'],
          'native_hash_kind':'sha256','native_hash':expected_sha,'b2_key':key,
          'disposition':'copied','matched_origin':'pinned_vendor_wheel_RECORD_and_exact_B2_readback',
          'metadata':metadata,'integrity_status':'verified_good',
          'integrity_reason':'full_vendor_package_CRC_RECORD_and_PE_checks;historical_installed_version_unknown'})
    return rows


def register_binary(work):
    """Append three vendor source observations and repair audit rows in existing catalog tables.

    Inputs: complete physical reconstruction receipts. Output: transaction proof.
    Effects: bounded inserts only; no DDL, inventory-generation replacement or
    mutation of historical source occurrences. Choose when a reconstructed member
    derives from a retained whole package rather than a byte-identical copy key.
    """
    rows=binary_expected(work)
    prior.write_json(work/'catalog_expected.json',rows)
    sql="""BEGIN;
SET LOCAL lock_timeout='5s'; SET LOCAL statement_timeout='60s';
CREATE TEMP TABLE repair_in AS SELECT * FROM jsonb_to_recordset("""+literal(json.dumps(rows))+"""::jsonb)
AS r(source text,scope text,path text,source_id text,size bigint,native_hash_kind text,native_hash text,
     b2_key text,disposition text,matched_origin text,metadata jsonb,integrity_status text,integrity_reason text);
DO $$ BEGIN
 IF (SELECT count(*) FROM repair_in)<>3 OR EXISTS(SELECT 1 FROM repair_in
 WHERE source<>'vendor/pypi/flet-desktop' OR scope<>'0.80.2/windows-amd64'
 OR native_hash_kind<>'sha256' OR native_hash !~ '^[0-9a-f]{64}$'
 OR b2_key NOT LIKE 'consignatio/casevault/Recovered/_Incoming/r2-preservation-20261006/%')
 THEN RAISE EXCEPTION 'binary repair admission failed'; END IF;
END $$;
INSERT INTO raw_duck.source_occurrences
(source,scope,path,source_id,size,native_hash_kind,native_hash,b2_key,disposition,matched_origin,metadata,integrity_status,integrity_reason)
SELECT source,scope,path,source_id,size,native_hash_kind,native_hash,b2_key,disposition,matched_origin,metadata,integrity_status,integrity_reason
FROM repair_in ON CONFLICT(source,scope,path,source_id) DO NOTHING;
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM repair_in r JOIN raw_duck.source_occurrences o USING(source,scope,path,source_id)
 WHERE (o.size,o.native_hash,o.b2_key,o.metadata,o.integrity_status)
 IS DISTINCT FROM (r.size,r.native_hash,r.b2_key,r.metadata,r.integrity_status))
 THEN RAISE EXCEPTION 'existing binary reconstruction conflicts'; END IF;
END $$;
INSERT INTO raw_duck.integrity_hold
(catalog,bucket,path,size,hash_kind,original_hash,status,reason,detector)
SELECT 'raw_duck.source_occurrences',source,path,size,'sha256',native_hash,'replacement_verified',integrity_reason,metadata::text
FROM repair_in r WHERE NOT EXISTS(SELECT 1 FROM raw_duck.integrity_hold h
 WHERE h.catalog='raw_duck.source_occurrences' AND h.bucket=r.source AND h.path=r.path AND h.original_hash=r.native_hash AND h.detector=r.metadata::text);
COMMIT;
"""
    names=subprocess.check_output(['docker','ps','--format','{{.Names}}'],text=True).splitlines()
    pg=[n for n in names if n.startswith('casebible-pg-')]
    if len(pg)!=1:
        raise ValueError('catalog_container_ambiguous')
    proc=subprocess.run(['docker','exec','-i',pg[0],'psql','-X','-q','-U','postgres','-d','casebible','-v','ON_ERROR_STOP=1'],
                        input=sql,text=True,capture_output=True,timeout=90)
    prior.write_json(work/'catalog_write.json',{'at':prior.stamp(),'exit_code':proc.returncode,
      'rows_expected':3,'sql_sha256':hashlib.sha256(sql.encode()).hexdigest(),
      'stdout':proc.stdout[-1000:],'stderr':proc.stderr[-1000:],
      'original_source_rows_changed':0,'whole_bucket_generation_changed':False})
    if proc.returncode:
        raise RuntimeError('binary_catalog_registration_failed')


def readback_binary(work):
    """Independently verify all vendor observations and their audit provenance by exact source identity.

    Input: admitted three records. Output: catalog readback receipt. Effects:
    SELECT-only SQL and derived write. Choose after binary registration; source
    reconstruction is distinct from installed-version proof or index freshness.
    """
    rows=prior.read_json(work/'catalog_expected.json')
    source_id=rows[0]['source_id']
    got=prior.pg_rows("SELECT * FROM raw_duck.source_occurrences WHERE source='vendor/pypi/flet-desktop' AND scope='0.80.2/windows-amd64' AND source_id="+literal(source_id))
    by_path={r['path']:r for r in got}
    if len(got)!=3:
        raise ValueError('binary_source_readback_count')
    for expected_row in rows:
        actual=by_path[expected_row['path']]
        if any(actual[k]!=v for k,v in expected_row.items()):
            raise ValueError('binary_source_readback_identity')
    holds=prior.pg_rows("SELECT path,size,original_hash,detector FROM raw_duck.integrity_hold WHERE catalog='raw_duck.source_occurrences' AND bucket='vendor/pypi/flet-desktop' AND status='replacement_verified'")
    for hold in holds:
        hold['metadata']=json.loads(hold.pop('detector'))
    matched=[h for h in holds if h['metadata'].get('receipt_path')==str(work/'readback.json')]
    if len(matched)!=3 or any(by_path[h['path']]['metadata']!=h['metadata'] for h in matched):
        raise ValueError('binary_audit_readback_identity')
    prior.write_json(work/'catalog_readback.json',{'at':prior.stamp(),'host':'ovh-files',
      'verified_vendor_source_observations':3,'verified_integrity_receipts':3,
      'source_rows':got,'audit_rows':matched,'original_source_occurrences_preserved':True,
      'bucket_snapshot_preserved':True,'search_refresh':'not_run',
      'expected_sha256':prior.digest(work/'catalog_expected.json')})


def main():
    """Dispatch one catalog operation; inputs allowlisted stage/path, outputs bounded receipts."""
    parser = argparse.ArgumentParser()
    parser.add_argument('stage',choices=['catalog','catalog_readback'])
    parser.add_argument('--work',required=True)
    args = parser.parse_args()
    work = Path(args.work).resolve()
    if work.parent != ROOT or not work.name.startswith(('zero-repair-','binary-repair-')):
        raise ValueError('unapproved_receipt_scope')
    {'catalog':register,'catalog_readback':readback}[args.stage](work)


if __name__ == '__main__':
    main()
