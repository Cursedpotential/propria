"""Reconcile unresolved cloud migration identities through existing unique hash bridges on ovh-files.

Inputs: pinned retained result.json, existing catalog hash bridges and current B2 inventory.
Outputs: exclusive hash-result.json plus bounded summary; source identities and ambiguity retained.
Effects: read-only PostgreSQL query and retained server artifacts; no source or bucket writes.
Choose after historical path reconciliation to avoid copying renamed content twice.
Byline: Codex GPT-6 2026-10-07.
"""
import hashlib
import json
from pathlib import Path
import subprocess


def main():
    """Bind all 9455 pending identities to unique existing bridges and current B2 hashes.

    Inputs: retained server metadata only. Output: exclusive JSON proof and summary.
    Effects: server metadata reads/query/artifact creation. Choose for cloud copy preflight.
    """
    root = Path('/data/consignatio/user-data-cloud-coverage-20261007-run01')
    raw = (root / 'result.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != '5b788335d937b5a802f0084790d6569efef9a7e9fb54c661084c21f207ed1b20':
        raise ValueError('input receipt changed')
    prior = json.loads(raw)
    if len(prior['pending_rows']) != 9455:
        raise ValueError('pending scope changed')
    values = json.dumps(prior['pending_rows']).replace("'", "''")
    sql = """WITH scope AS MATERIALIZED (
    SELECT * FROM jsonb_to_recordset('%s'::jsonb) AS x(source text,scope text,path text,size bigint,source_id text,native_hash_kind text,native_hash text,md5 text,b2_key text,integrity_status text)
    ), md5links AS MATERIALIZED (
    SELECT b.md5,b.size,count(DISTINCT b.sha1) variants,min(b.sha1) sha1 FROM raw_duck.md5_sha1_bridge_20261002 b JOIN(SELECT DISTINCT md5,size FROM scope WHERE md5 IS NOT NULL)s USING(md5,size) GROUP BY b.md5,b.size
    ), hashes AS MATERIALIZED (
    SELECT s.source,s.scope,s.path,count(DISTINCT h.sha1) variants,min(h.sha1) sha1 FROM scope s LEFT JOIN raw_duck.hash_pass_20261001 h ON h.size_read=s.size AND h.status='ok' AND ((s.native_hash_kind='sha256' AND h.sha256=s.native_hash) OR(s.native_hash_kind='quickxor' AND h.quickxor=s.native_hash)) GROUP BY s.source,s.scope,s.path
    ), bound AS MATERIALIZED (
    SELECT s.*,h.variants native_bridge_variants,m.variants md5_bridge_variants,CASE WHEN h.variants=1 THEN h.sha1 WHEN m.variants=1 THEN m.sha1 END bound_sha1 FROM scope s LEFT JOIN hashes h USING(source,scope,path) LEFT JOIN md5links m USING(md5,size)
    ), current AS MATERIALIZED (
    SELECT b.sha1,b.size,count(*) matches,min(b.key) example_key FROM raw_duck.bucket_objects_current b JOIN(SELECT DISTINCT bound_sha1,size FROM bound WHERE bound_sha1 IS NOT NULL)x ON b.sha1=x.bound_sha1 AND b.size=x.size WHERE b.provider='b2' AND b.bucket='salem-data' GROUP BY b.sha1,b.size
    ), compared AS MATERIALIZED (
    SELECT b.*,c.matches current_hash_matches,c.example_key,CASE WHEN coalesce(b.integrity_status,'') IN('moved_to_quarantine','zero_filled','all_zero') THEN 'damaged_source_needs_recovery' WHEN c.matches>0 THEN 'recorded_source_hash_covered_current_B2' WHEN b.bound_sha1 IS NOT NULL THEN 'bound_hash_absent_current_B2' ELSE 'unbound_or_ambiguous_hash' END coverage_state FROM bound b LEFT JOIN current c ON c.sha1=b.bound_sha1 AND c.size=b.size
    ) SELECT json_build_object('byline','Codex GPT-6 2026-10-07','observed_at',now(),'input_sha256','5b788335d937b5a802f0084790d6569efef9a7e9fb54c661084c21f207ed1b20','summary',(SELECT json_agg(z) FROM(SELECT source,coverage_state,count(*) count,sum(size) bytes FROM compared GROUP BY 1,2 ORDER BY 1,2)z),'pending_count',(SELECT count(*) FROM compared WHERE coverage_state<>'recorded_source_hash_covered_current_B2'),'pending_rows',(SELECT json_agg(z) FROM(SELECT * FROM compared WHERE coverage_state<>'recorded_source_hash_covered_current_B2' ORDER BY source,path)z));""" % values
    with (root / 'hash-query.sql').open('x', encoding='utf-8') as f:
        f.write(sql)
    run = subprocess.run(['docker','exec','-i','casebible-pg-oli1nf8wmj5atb9o7oylj4um-131418412167','psql','-X','-v','ON_ERROR_STOP=1','-U','postgres','-d','casebible','-At'], input=sql, text=True, capture_output=True, check=True)
    result = json.loads(run.stdout)
    with (root / 'hash-result.json').open('xb') as f:
        f.write(run.stdout.encode('utf-8'))
    print(json.dumps({'summary':result['summary'],'pending_count':result['pending_count'],'sha256':hashlib.sha256(run.stdout.encode('utf-8')).hexdigest()}))


if __name__ == '__main__':
    main()
