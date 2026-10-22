"""Verify listing validation and live receipt selection without touching corpus data.

Inputs: retained synthetic artifact root and optional --sql generation mode. Outputs: unittest
results or isolated-schema SQL. Effects: small retained fixtures and optional synthetic catalog
schema; no deletion or corpus access. Choose for inventory completeness regressions.
Byline: Codex GPT-6, 2026-10-06.
"""
import json
import os
from pathlib import Path
import sys
import unittest
import uuid

import bucket_objects_load as loader

ROOT = Path(os.environ.get('INVENTORY_TEST_ROOT',str(Path(__file__).parent / 'inventory-test-artifacts')))


def fixture(raw: str, code=0, timestamp='2026-10-06T22:00:00+00:00', legacy=False, patch=None):
    """Create one retained synthetic listing; inputs JSON/exit/time, output receipt/path, fixture writes only; use for parser and SQL tests."""
    root = ROOT / uuid.uuid4().hex
    root.mkdir(parents=True)
    listing = root / 'listing.json'
    listing.write_text(raw,encoding='utf-8')
    raw_hash, size = loader.digest(listing)
    command = dict(command=['rclone','lsjson','-R','--files-only','--hash','r2:fixture'],provider='r2',bucket='fixture',scope='whole_bucket',raw_sha256=raw_hash,raw_bytes=size,started_at=timestamp,ended_at='2026-10-06T23:00:00+00:00',exit_code=code)
    command.update(patch or {})
    work = root / 'load'
    receipt = loader.prepare('r2','fixture',listing,None if legacy else command,work)
    return receipt, work


class ValidationTests(unittest.TestCase):
    """Exercise whole-array and completion contracts; input fixtures, output assertions, retained fixture writes; no provider calls."""
    def test_compact_and_pretty_arrays(self):
        """Accept valid compact/pretty arrays; no inputs, assertions output, fixture writes; choose parser layout regression."""
        objects = [{'Path':'a\n\\\t.txt','Size':3,'Hashes':{'md5':'a'*32},'ModTime':'2026-10-01T00:00:00Z'}, {'Path':'b','Size':0}]
        for indent in (None,2):
            receipt,_ = fixture(json.dumps(objects,indent=indent))
            self.assertEqual((receipt['status'],receipt['object_count'],receipt['object_bytes']),('complete',2,3))

    def test_large_array_crosses_chunks(self):
        """Validate chunk boundaries; no inputs, assertion output, bounded fixture writes; choose streaming regression."""
        receipt,_ = fixture(json.dumps([{'Path':str(i)+'x'*70,'Size':i} for i in range(2000)]))
        self.assertEqual(receipt['object_count'],2000)
        self.assertEqual(receipt['status'],'complete')

    def test_empty_complete(self):
        """Distinguish verified empty; no inputs, assertion output, fixture writes; choose empty-bucket regression."""
        receipt,_ = fixture('[]')
        self.assertEqual(receipt['status'],'empty')

    def test_provider_versions_preserved_without_invented_hash(self):
        """Preserve opaque IDs and absent hashes; no inputs, TSV assertions output, retained fixture writes; choose version-reader regression."""
        receipt,work=fixture('[{"Path":"archive.zip","Size":7,"ID":"provider-version"}]')
        self.assertEqual(receipt['object_version_ids'],1)
        self.assertEqual((work/'objects.tsv').read_text().strip('\n').split('\t'),['archive.zip','7','','','','provider-version'])
        for invalid in (123,{},'bad\x00id'):
            self.assertEqual(fixture(json.dumps([{'Path':'a','Size':1,'ID':invalid}]))[0]['status'],'failed')

    def test_partial_and_failed_exit(self):
        """Retain failed command status; no inputs, assertion output, fixture writes; choose exit-code regression."""
        self.assertEqual(fixture('[{"Path":"a","Size":1}]',143)[0]['status'],'partial')
        self.assertEqual(fixture('[]',1)[0]['status'],'failed')

    def test_malformed_never_skips(self):
        """Reject malformed arrays and objects; no inputs, assertion output, fixture writes; choose fail-closed regression."""
        for raw in ('', '[', '[{"Path":"a","Size":1}', '[{"Path":"a","Size":1},]', '[{"Path":"a","Size":1}]junk', '[{}]', '[{"Path":"a","Size":-1}]','[{"Path":"a","Size":1,"IsDir":true}]','[{"Path":"same","Size":1},{"Path":"same","Size":2}]'):
            self.assertEqual(fixture(raw)[0]['status'],'failed',raw)

    def test_receipt_scope_identity_and_time(self):
        """Reject mismatched command evidence; no inputs, assertion output, fixture writes; choose provenance regression."""
        for patch in ({'raw_sha256':'0'*64},{'scope':'prefix'},{'bucket':'other'},{'exit_code':None},{'started_at':'bad'},{'command':['rclone','lsjson','-R','--hash','r2:fixture']},{'command':['rclone','lsjson','-R','--files-only','--hash','r2:fixture','--include','*.json']}):
            self.assertEqual(fixture('[]',patch=patch)[0]['status'],'failed')

    def test_legacy_never_claims_complete(self):
        """Keep unreceipted input explicit; no inputs, assertion output, fixture writes; choose historical-load regression."""
        self.assertEqual(fixture('[]',legacy=True)[0]['status'],'legacy_unverified')

    def test_nonstandard_json_and_duplicate_fields(self):
        """Reject nonstandard/ambiguous JSON; no inputs, assertions output, retained fixtures; choose strict JSON regression."""
        for raw in ('[{"Path":"a","Path":"b","Size":1}]','[{"Path":"a","Size":1,"extra":NaN}]','[{"Path":"a","Size":1,"Hashes":{"md5":0}}]','[{"Path":"a","Size":9223372036854775808}]'):
            self.assertEqual(fixture(raw)[0]['status'],'failed')


def sql_tests() -> str:
    """Generate isolated live SQL invariants; no inputs, output SQL, fixture writes; retains synthetic schema instead of deleting it."""
    schema = 'inventory_refresh_test_20261006_' + uuid.uuid4().hex[:10]
    result = 'CREATE SCHEMA '+schema+';\n'
    sequences = [('[{"Path":"prior","Size":9}]',0,'complete',1),
                 ('[{"Path":"partial","Size":2}]',143,'complete',1),
                 ('[]',0,'empty',0),
                 ('[{"Path":"broken","Size":1}',0,'empty',0),
                 ('[{"Path":"fresh","Size":7}]',0,'complete',1)]
    for i,(raw,exit_code,status,count) in enumerate(sequences):
        receipt,work = fixture(raw,exit_code,timestamp=f'2026-10-06T22:0{i}:00+00:00')
        result += loader.load_sql(receipt,work / 'objects.tsv').replace('raw_duck.',schema+'.')
        result += "DO $$ BEGIN IF (SELECT status FROM "+schema+".bucket_inventory_current_receipts) <> '"+status+"' OR (SELECT count(*) FROM "+schema+".bucket_objects_current) <> "+str(count)+" THEN RAISE EXCEPTION 'Current generation invariant failed'; END IF; END $$;\n"
    # An idempotent replay and a newer unverified input cannot change the accepted complete generation.
    result += loader.load_sql(receipt,work / 'objects.tsv').replace('raw_duck.',schema+'.')
    legacy,legacy_work = fixture('[{"Path":"unverified","Size":100}]',legacy=True)
    result += loader.load_sql(legacy,legacy_work / 'objects.tsv').replace('raw_duck.',schema+'.')
    late,late_work = fixture('[{"Path":"late","Size":2}]',timestamp='2026-10-06T22:03:30+00:00')
    result += loader.load_sql(late,late_work / 'objects.tsv').replace('raw_duck.',schema+'.')
    result += "DO $$ BEGIN IF (SELECT key FROM "+schema+".bucket_objects_current) <> 'fresh' THEN RAISE EXCEPTION 'Replay, legacy or late completion replaced current'; END IF; END $$;\n"
    # Historical data is visible with an explicit unverified receipt, but cannot outrank verified data.
    result += "INSERT INTO "+schema+".bucket_objects(provider,bucket,key,size,sha1,md5,modtime,listed_at) VALUES('r2','legacy','old',1,NULL,NULL,NULL,'2026-10-01');\n"
    result += loader.DDL.replace('raw_duck.',schema+'.') + 'COMMIT;\n'
    result += "DO $$ BEGIN IF (SELECT status FROM "+schema+".bucket_inventory_current_receipts WHERE bucket='legacy') <> 'legacy_unverified' THEN RAISE EXCEPTION 'Legacy not explicit'; END IF; END $$;\n"
    result += Path(__file__).with_name('lake_publish_refresh_v1.sql').read_text().replace('raw_duck.',schema+'.')
    for day in ('06','07'):
        result += "INSERT INTO "+schema+".lake_publication_objects(table_name,rows,parquet_bytes,b2_key,sha256,published_at,status,object_kind) VALUES('LATEST',1,10,'consignatio/_system/lake/LATEST','"+'a'*64+"','2026-10-"+day+"','pointer','text');\n"
    result += "DO $$ BEGIN IF (SELECT count(*) FROM "+schema+".lake_publication_objects) <> 2 THEN RAISE EXCEPTION 'Recurring pointer receipt rejected'; END IF; END $$;\n"
    result += "SELECT 'invariants_passed|"+schema+"';\n"
    return result


if __name__ == '__main__':
    if '--sql' in sys.argv:
        print(sql_tests())
    else:
        unittest.main()
