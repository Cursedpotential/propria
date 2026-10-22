"""Check D restoration source/ledger admission boundaries without credentials or corpus writes.

Inputs: generated metadata fixtures. Outputs: unittest assertions. Effects:
memory-only mocks, no cloud/local source operations. Choose before the native
restoration workflow; these tests alone never prove a physical restoration.
Byline: Codex, GPT-6, 2026-10-06.
"""
import copy
import unittest
from unittest.mock import patch

import restoration_d_zero_20261006 as driver


class ScopeTests(unittest.TestCase):
    """Exercise independent path, source-hash and historical move receipt safeguards."""

    def fixture(self):
        """Generate thirty-six synthetic source-bound observations; no external inputs or effects."""
        rows=[]
        for i in range(36):
            rel=f'exports/media/file{i}.png';size=1 if i<35 else 29401346
            original='D:/Backup/'+rel;quarantine='D:/Backup/_quarantine_zero_filled/'+rel
            rows.append({'damaged':{'store':'local/D-Backup','size':size,
              'original_relative_path':rel,'original_path':original,'quarantine_path':quarantine,
              'computed_zero_sha256':'b'*64},'expected_good_sha256':'a'*64,
              'original_move_ledger_row':{'source':original,'dest':quarantine,
                'verified_zero':'yes','result':'moved','post_check':'ok'},
              'source_bindings':[{'native_hash_kind':'sha256','native_hash':'a'*64,
                                  'size':size,'path':'alternate/'+rel}]})
        return rows

    def admit(self,rows):
        """Invoke scope admission with pinned synthetic metadata; return result, no filesystem reads."""
        with patch.object(driver.prior,'digest',return_value=driver.MANIFEST_SHA), \
             patch.object(driver.prior,'read_json',return_value={'rows':rows}):
            return driver.candidates()

    def test_valid_scope_and_count(self):
        """Accept the exact bounded fixture and reject a changed row count."""
        rows=self.fixture();self.assertEqual(len(self.admit(rows)),36)
        with self.assertRaises(ValueError):self.admit(rows[:-1])

    def test_manifest_hash(self):
        """Refuse changed source metadata before interpreting any paths."""
        with patch.object(driver.prior,'digest',return_value='0'*64):
            with self.assertRaises(ValueError):driver.candidates()

    def test_traversal_and_wrong_drive(self):
        """Refuse traversal and a target outside the original D backup root."""
        for field,value in [('original_relative_path','../../escape.png'),('original_path','E:/Backup/exports/media/file0.png')]:
            rows=self.fixture();rows[0]['damaged'][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):self.admit(rows)

    def test_quarantine_identity(self):
        """Refuse a quarantine path that does not reproduce the exact original relative path."""
        rows=self.fixture();rows[0]['damaged']['quarantine_path']='D:/Backup/_quarantine_zero_filled/unrelated.png'
        with self.assertRaises(ValueError):self.admit(rows)

    def test_incomplete_move_receipt(self):
        """Reject an unverified or failed historical move receipt."""
        for field,value in [('verified_zero','no'),('result','failed'),('post_check','unknown')]:
            rows=self.fixture();rows[0]['original_move_ledger_row'][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):self.admit(rows)

    def test_native_hash_binding(self):
        """Reject a matching filename/path when its source native content hash differs."""
        rows=self.fixture();rows[0]['source_bindings'][0]['native_hash']='c'*64
        with self.assertRaises(ValueError):self.admit(rows)

    def test_zero_not_good_candidate(self):
        """Never admit the damaged all-zero hash as the replacement identity."""
        rows=self.fixture();rows[0]['expected_good_sha256']='b'*64
        with self.assertRaises(ValueError):self.admit(rows)

    def test_path_context_binding(self):
        """Reject a content candidate with a different original parent context."""
        rows=self.fixture();rows[0]['source_bindings'][0]['path']='other/album/file0.png'
        with self.assertRaises(ValueError):self.admit(rows)


if __name__=='__main__':
    unittest.main()
