"""Find current B2 archive-context candidates for all retained unresolved cloud identities.

Inputs: pinned hash-result.json and current B2 inventory on ovh-files.
Outputs: exclusive context-query.sql/context-result.json, bounded summary and hash.
Effects: read-only catalog query, retained server metadata; no source or provider writes.
Choose for candidate discovery only: basename/size and path context never establish content identity.
Byline: Codex GPT-6 2026-10-07.
"""
import hashlib
import json
from pathlib import Path
import subprocess


def main():
    """Retain all B2 name/size candidates and exact suffix-context evidence without admitting copies.

    Inputs: 1101 frozen cloud identities. Outputs: candidate receipt and summary.
    Effects: server metadata query/artifact creation. Choose before provider hash validation.
    """
    root = Path('/data/consignatio/user-data-cloud-coverage-20261007-run01')
    raw = (root / 'hash-result.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != '1b9d20eb0524632001d67b523a8b798dbdcb987ed50e33d8d3cd44b34cc36262':
        raise ValueError('frozen input changed')
    prior = json.loads(raw)
    if len(prior['pending_rows']) != 1101:
        raise ValueError('frozen scope changed')
    values = json.dumps(prior['pending_rows']).replace("'", "''")
    sql = """WITH scope AS MATERIALIZED (
      SELECT *,reverse(split_part(reverse(path),'/',1)) basename FROM jsonb_to_recordset('%s'::jsonb) AS x(source text,scope text,path text,size bigint,source_id text,native_hash_kind text,native_hash text,md5 text,b2_key text,integrity_status text,bound_sha1 text,coverage_state text)
    ), wanted AS MATERIALIZED(SELECT DISTINCT basename,size FROM scope), candidates AS MATERIALIZED(
      SELECT b.key,b.size,b.sha1,b.md5,b.object_version_id,b.listed_at,reverse(split_part(reverse(b.key),'/',1)) basename
      FROM raw_duck.bucket_objects_current b JOIN wanted w ON reverse(split_part(reverse(b.key),'/',1))=w.basename AND b.size=w.size
      WHERE b.provider='b2' AND b.bucket='salem-data'
    ), compared AS MATERIALIZED(
      SELECT s.source,s.scope,s.path,s.size,s.source_id,s.native_hash_kind,s.native_hash,s.md5,s.bound_sha1,s.coverage_state,
      count(c.key) candidate_count,count(DISTINCT c.sha1) candidate_sha1_variants,
      count(c.key) FILTER(WHERE right(c.key,length(s.path)+1)='/'||s.path) exact_path_suffix_matches,
      jsonb_agg(jsonb_build_object('key',c.key,'size',c.size,'sha1',c.sha1,'md5',c.md5,'file_id',c.object_version_id,'listed_at',c.listed_at,'exact_path_suffix',right(c.key,length(s.path)+1)='/'||s.path)) FILTER(WHERE c.key IS NOT NULL) candidates
      FROM scope s LEFT JOIN candidates c USING(basename,size)
      GROUP BY s.source,s.scope,s.path,s.size,s.source_id,s.native_hash_kind,s.native_hash,s.md5,s.bound_sha1,s.coverage_state
    ) SELECT json_build_object('byline','Codex GPT-6 2026-10-07','observed_at',now(),'input_sha256','1b9d20eb0524632001d67b523a8b798dbdcb987ed50e33d8d3cd44b34cc36262','limits','Candidate discovery only; matching name/size/path is not source-byte identity or format integrity. No row is admitted as preserved by this query.','summary',(SELECT json_agg(z) FROM(SELECT source,count(*) count,count(*) FILTER(WHERE candidate_count>0) with_candidates,count(*) FILTER(WHERE exact_path_suffix_matches>0) exact_path_suffix,count(*) FILTER(WHERE candidate_count=0) without_candidates,sum(size) bytes FROM compared GROUP BY 1 ORDER BY 1)z),'rows',(SELECT json_agg(z) FROM(SELECT * FROM compared ORDER BY source,path)z),'B2_receipt',(SELECT row_to_json(z) FROM(SELECT * FROM raw_duck.bucket_inventory_current_receipts WHERE provider='b2' AND bucket='salem-data')z));""" % values
    with (root / 'context-query.sql').open('x', encoding='utf-8') as f:
        f.write(sql)
    run = subprocess.run(['docker','exec','-i','casebible-pg-oli1nf8wmj5atb9o7oylj4um-131418412167','psql','-X','-v','ON_ERROR_STOP=1','-U','postgres','-d','casebible','-At'], input=sql, text=True, capture_output=True, check=True)
    result = json.loads(run.stdout)
    with (root / 'context-result.json').open('xb') as f:
        f.write(run.stdout.encode('utf-8'))
    print(json.dumps({'summary':result['summary'],'rows':len(result['rows']),'sha256':hashlib.sha256(run.stdout.encode('utf-8')).hexdigest()}))


if __name__ == '__main__':
    main()
