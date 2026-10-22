"""Check actual pinned F manifest boundaries and additive admission using memory-only mutations.

Inputs: exact metadata manifest. Outputs: assertions. Effects: metadata reads
only; no cloud, source or catalog mutations. Choose before live F workflow.
Byline: Codex, GPT-6, 2026-10-06.
"""
import copy
import unittest
from unittest.mock import patch
import restoration_f_zero_20261006 as driver


class FScope(unittest.TestCase):
    """Exercise actual two-root identities, move/catalog bindings and native provenance."""

    def fixture(self):
        """Read and copy pinned metadata rows; input manifest, output independent rows, read-only."""
        return copy.deepcopy(driver.prior.read_json(driver.MANIFEST)['rows'])

    def admit(self,rows):
        """Admit mutated metadata under a mocked pinned hash; input rows, output scope, no writes."""
        with patch.object(driver.prior,'digest',return_value=driver.MANIFEST_SHA),patch.object(driver.prior,'read_json',return_value={'rows':rows}):
            return driver.candidates()

    def test_real_scope(self):
        """Accept exact35rows/30versions and both source roots; output assertions, metadata reads only."""
        rows=driver.candidates()
        self.assertEqual(len(rows),35)
        self.assertEqual(sum(r['damaged']['size'] for r in rows),25972799)
        self.assertEqual(len({r['candidate']['current_file_id'] for r in rows}),30)
        self.assertEqual({r['damaged']['source'] for r in rows},set(driver.SOURCES))

    def test_manifest_and_row_count(self):
        """Reject changed manifest or count; input fixtures, output assertions, no effects."""
        with patch.object(driver.prior,'digest',return_value='0'*64):
            with self.assertRaises(ValueError):driver.candidates()
        with self.assertRaises(ValueError):self.admit(self.fixture()[:-1])

    def test_source_root_paths(self):
        """Reject changed source/root/traversal/quarantine bindings; input fixtures, output assertions."""
        for field,value in [('source','local/D-Backup'),('original_path','F:/case/wrong.png'),('original_relative_path','../../escape.png'),('quarantine_path','F:/_quarantine_zero_filled/wrong.png')]:
            rows=self.fixture();rows[0]['damaged'][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):self.admit(rows)

    def test_move_and_catalog_binding(self):
        """Reject incomplete historical moves and changed original catalog provenance; assertions only."""
        rows=self.fixture();rows[0]['original_zero_move_receipt']['row']['decision']='failed'
        with self.assertRaises(ValueError):self.admit(rows)
        rows=self.fixture();rows[0]['damaged']['catalog_occurrence']['metadata']['ledger_line']+=1
        with self.assertRaises(ValueError):self.admit(rows)

    def test_native_hash_context(self):
        """Reject different good-source bytes or path context; input fixtures, output assertions."""
        for field,value in [('native_hash','0'*64),('path','unrelated/album/file.png')]:
            rows=self.fixture();rows[0]['source_bindings'][0][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):self.admit(rows)

    def test_duplicate_and_ambiguous_versions(self):
        """Reject repeated originals or inconsistent provider identity; input fixtures, output assertions."""
        rows=self.fixture();rows[1]=copy.deepcopy(rows[0])
        with self.assertRaises(ValueError):self.admit(rows)
        rows=self.fixture();rows[1]['candidate']['current_file_id']=rows[0]['candidate']['current_file_id'];rows[1]['candidate']['provider_sha1']='0'*40
        with self.assertRaises(ValueError):self.admit(rows)

    def test_additive_provenance_and_source_identity(self):
        """Bind35synthetic readbacks to both sources and retain complete damaged provenance; no mutations."""
        rows=self.fixture();local=[]
        for item in rows:
            d=item['damaged'];c=item['candidate']
            local.append({'source':d['source'],'path':d['original_relative_path'],'sha256':item['native_good_sha256'],'size':d['size'],'source_file_id':c['current_file_id'],'b2_key':c['key'],'original_path':d['original_path'],'quarantine_path':d['quarantine_path'],'quarantine_zero_sha256':d['computed_zero_sha256'],'quarantine_retained_all_zero':True,'quarantine_unchanged':True,'restored_mtime':'2026-10-06T00:00:00Z','md5':'a'*32})
        receipt={'rows':local,'manifest_sha256':driver.MANIFEST_SHA,'vps_validation_sha256':'b'*64,'workflow_id':driver.WORKFLOW}
        with patch.object(driver,'candidates',return_value=rows),patch.object(driver.prior,'digest',return_value='b'*64),patch.object(driver.prior,'read_json',return_value=receipt):
            output=driver.expected(driver.ROOT/'f-fixture','b'*64)
        self.assertEqual(len(output),35)
        for original,new in zip(rows,output):
            self.assertEqual(new['source'],original['damaged']['source'])
            self.assertEqual(new['metadata']['original_zero_move_receipt'],original['original_zero_move_receipt'])
            self.assertEqual(new['metadata']['original_catalog_occurrence'],original['damaged']['catalog_occurrence'])


if __name__=='__main__':
    unittest.main(verbosity=2)
