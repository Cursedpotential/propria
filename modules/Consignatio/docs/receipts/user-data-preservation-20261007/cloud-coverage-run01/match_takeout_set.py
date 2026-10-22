"""Compare a version-bracketed multipart ZIP set with historical extracted export units.

Inputs: retained ZIP-directory receipts and existing export-unit catalog.
Outputs: bounded per-unit/per-part scores and exact zero-folder recovery candidate locators.
Effects: session-local SQL temp table and exclusive VPS receipts; no corpus mutation.
Use for a reviewed pairing proposal, before member-byte validation and physical placement.
Byline: Codex GPT-6 2026-10-07.
"""
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess


def main():
    """Join every listed member by normalized relative path and size without merging exports.

    Inputs: sixteen stable native ZIP versions. Outputs: separate candidate-unit matches.
    Effects: metadata reads and receipt writes only; a path/size match is not accepted identity.
    """
    root = Path('/data/consignatio/archive-pairing-20261007-run01')
    receipt_raw = (root / 'takeout-set-members-receipt.json').read_bytes()
    receipt = json.loads(receipt_raw)
    if not receipt['versions_stable'] or len(receipt['parts']) != 16 or any(p['status'] != 'listed' for p in receipt['parts']):
        raise ValueError('Multipart set is incomplete or versions changed')
    output = io.StringIO()
    writer = csv.writer(output, lineterminator='\n')
    count = 0
    for part in receipt['parts']:
        raw = Path(part['receipt']).read_bytes()
        if hashlib.sha256(raw).hexdigest() != part['sha256']:
            raise ValueError('Member receipt changed')
        for member in json.loads(raw)['members']:
            path = member['member_path']
            rel = path[8:] if path.startswith('Takeout/') else path
            writer.writerow([part['name'],path,rel,member['byte_size'],member['crc32']])
            count += 1
    sql = """CREATE TEMP TABLE zip_members(part text,member_path text,rel text,byte_size bigint,crc32 bigint);
COPY zip_members FROM STDIN WITH (FORMAT csv);
""" + output.getvalue() + "\\.\n" + """
WITH extracted AS MATERIALIZED(
 SELECT e.src,e.unit_root,e.rel source_rel,e.size,e.md5,
 CASE WHEN e.rel LIKE e.unit_root||'/%' THEN substring(e.rel from length(e.unit_root)+2) ELSE e.rel END rel
 FROM raw_duck.export_unit_members_v1 e WHERE e.unit_root ILIKE '%takeout%'
), matched AS MATERIALIZED(
 SELECT z.*,e.src,e.unit_root,e.source_rel,e.size,e.md5
 FROM zip_members z JOIN extracted e USING(rel)
), unit_scores AS(
 SELECT src,unit_root,count(*) path_occurrence_matches,
 count(*) FILTER(WHERE size=byte_size) path_size_matches,
 count(*) FILTER(WHERE size<>byte_size) size_conflicts,
 count(DISTINCT part) FILTER(WHERE size=byte_size) matching_parts,
 count(*) FILTER(WHERE size=byte_size AND md5 IS NOT NULL) hashes_available
 FROM matched GROUP BY src,unit_root
), part_scores AS(
 SELECT part,src,unit_root,count(*) FILTER(WHERE size=byte_size) path_size_matches,
 count(*) FILTER(WHERE size<>byte_size) size_conflicts
 FROM matched GROUP BY part,src,unit_root
) SELECT json_build_object('byline','Codex GPT-6 2026-10-07','observed_at',now(),
 'archive_member_occurrences',(SELECT count(*) FROM zip_members),
 'distinct_member_paths',(SELECT count(DISTINCT member_path) FROM zip_members),
 'unit_scores',(SELECT json_agg(x) FROM(SELECT * FROM unit_scores ORDER BY path_size_matches DESC,src,unit_root)x),
 'part_scores',(SELECT json_agg(x) FROM(SELECT * FROM part_scores WHERE path_size_matches>10 ORDER BY part,path_size_matches DESC)x),
 'zero_folder_candidates',(SELECT json_agg(x) FROM(SELECT part,member_path,byte_size,crc32,src,unit_root,source_rel,md5 FROM matched WHERE size=byte_size AND unit_root ILIKE '%zero filled%' ORDER BY part,member_path)x),
 'limits','Historical catalog path/size candidates only; preserve separate export identities. No full member-byte hash, good-copy admission, package completeness or placement proof.');
"""
    with (root / 'takeout-set-match.sql').open('x',encoding='utf-8') as handle:
        handle.write(sql)
    run = subprocess.run(['docker','exec','-i','casebible-pg-oli1nf8wmj5atb9o7oylj4um-131418412167','psql','-X','-q','-v','ON_ERROR_STOP=1','-U','postgres','-d','casebible','-At'],input=sql,text=True,capture_output=True,check=True)
    result = json.loads(run.stdout)
    result['archive_set_receipt_sha256'] = hashlib.sha256(receipt_raw).hexdigest()
    raw = json.dumps(result).encode('utf-8')
    with (root / 'takeout-set-match-result.json').open('xb') as handle:
        handle.write(raw)
    print(json.dumps({'members':count,'distinct_paths':result['distinct_member_paths'],'unit_scores':result['unit_scores'],'zero_folder_candidates':len(result['zero_folder_candidates'] or []),'result_sha256':hashlib.sha256(raw).hexdigest()}))


if __name__ == '__main__':
    main()
