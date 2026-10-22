"""Rank extracted export-unit counterparts by complete ZIP-member path and size sets.

Inputs: pinned complete Takeout003 central-directory receipt and existing export-unit catalog.
Outputs: retained SQL/result and bounded candidate summary; no pairing admission or placement.
Effects: read-only catalog query and server receipts. Choose before source-identity/hash confirmation.
Byline: Codex GPT-6 2026-10-07.
"""
import hashlib
import json
from pathlib import Path
import subprocess


def main():
    """Compare every retained member with every existing extracted unit using normalized relative paths.

    Inputs: 10799 ZIP members with sizes. Outputs: all candidate-unit scores and unmatched counts.
    Effects: metadata reads and exclusive receipts; no provider writes or source mutation.
    """
    root = Path('/data/consignatio/archive-pairing-20261007-run01')
    raw = (root / 'takeout003-members.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != '46855ea7024e0f8945f61b76f1bbde0bdc75e754e875fccb3bc6cf36e8fb995b':
        raise ValueError('central-directory receipt changed')
    archive = json.loads(raw)
    if len(archive['members']) != 10799:
        raise ValueError('member scope changed')
    values = json.dumps(archive['members']).replace("'", "''")
    sql = """WITH zip AS MATERIALIZED(
      SELECT member_path,byte_size,crc32,CASE WHEN member_path LIKE 'Takeout/%%' THEN substring(member_path from 9) ELSE member_path END rel
      FROM jsonb_to_recordset('%s'::jsonb) AS x(member_path text,byte_size bigint,crc32 bigint)
    ), extracted AS MATERIALIZED(
      SELECT e.src,e.unit_root,e.rel source_rel,e.size,e.md5,
      CASE WHEN e.rel LIKE e.unit_root||'/%%' THEN substring(e.rel from length(e.unit_root)+2) ELSE e.rel END rel
      FROM raw_duck.export_unit_members_v1 e WHERE e.unit_root ILIKE '%%takeout%%'
    ), matches AS MATERIALIZED(
      SELECT e.*,z.member_path,z.byte_size,z.crc32 FROM extracted e JOIN zip z USING(rel)
    ), units AS MATERIALIZED(
      SELECT src,unit_root,count(DISTINCT member_path) path_matches,
      count(DISTINCT member_path) FILTER(WHERE size=byte_size) path_size_matches,
      count(DISTINCT member_path) FILTER(WHERE size<>byte_size) path_size_conflicts,
      count(DISTINCT member_path) FILTER(WHERE size=byte_size AND md5 IS NOT NULL) hash_available,
      sum(byte_size) FILTER(WHERE size=byte_size) matched_bytes
      FROM matches GROUP BY src,unit_root
    ) SELECT json_build_object('byline','Codex GPT-6 2026-10-07','observed_at',now(),'archive_key','consignatio/vault/v1/Archive/Takeout Data/Google Takeout/Takeout (1)/takeout-20231119T033545Z-003.zip','archive_members',10799,'archive_members_sha256','46855ea7024e0f8945f61b76f1bbde0bdc75e754e875fccb3bc6cf36e8fb995b','limits','Historical extracted-member catalog. Path/size scores discover candidates only; no source/export identity or member-byte hash admission.','units',(SELECT json_agg(z) FROM(SELECT *,10799-path_size_matches unmatched_members FROM units ORDER BY path_size_matches DESC,src,unit_root)z),'best_unit_matches',(SELECT json_agg(z) FROM(SELECT * FROM matches WHERE(src,unit_root) IN(SELECT src,unit_root FROM units WHERE path_size_matches=(SELECT max(path_size_matches) FROM units)) ORDER BY src,unit_root,member_path)z));""" % values
    with (root / 'member-set-query.sql').open('x', encoding='utf-8') as f:
        f.write(sql)
    run = subprocess.run(['docker','exec','-i','casebible-pg-oli1nf8wmj5atb9o7oylj4um-131418412167','psql','-X','-v','ON_ERROR_STOP=1','-U','postgres','-d','casebible','-At'], input=sql, text=True, capture_output=True, check=True)
    result = json.loads(run.stdout)
    with (root / 'member-set-result.json').open('xb') as f:
        f.write(run.stdout.encode('utf-8'))
    print(json.dumps({'archive_members':result['archive_members'],'units':result['units'],'sha256':hashlib.sha256(run.stdout.encode('utf-8')).hexdigest()}))


if __name__ == '__main__':
    main()
