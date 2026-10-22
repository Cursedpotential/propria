"""Check ledger path containment and full-byte digest behavior with tiny disposable fixtures.

Inputs: synthetic bytes and keys. Outputs: unittest results. Effects: fixture files only.
Choose before launching the authorized bulk preservation job.
Byline: Codex GPT-6 2026-10-07.
"""
import hashlib
import unittest
from unittest.mock import patch
from pathlib import Path
from r2_hashledger_bulk_20261007 import guard_key, hash_local, listing


class LedgerSafetyTests(unittest.TestCase):
    """Test malformed-key rejection and nonempty/empty full-body hashing."""
    def test_unsafe_paths_rejected(self):
        """Reject escaping and line-breaking keys; no effects, use for transfer-manifest containment."""
        for key in ('../escape', '/absolute', 'a/../escape', 'a\nb', 'a\rb', 'a\x00b', 'a\\b', ''):
            with self.subTest(key=key), self.assertRaises(ValueError):
                guard_key(key)

    def test_original_relative_keys_preserved(self):
        """Keep legitimate nested source identities unchanged; no effects, use for original path preservation."""
        key = '_deferred/abcd/example.json'
        self.assertEqual(guard_key(key), key)

    def test_complete_and_zero_byte_hashes(self):
        """Hash complete binary and empty fixtures; local fixture effects, choose for digest/zero preservation."""
        # Keep fixtures after testing: only the owner removes files in this workspace.
        root = Path(__file__).parents[4] / 'to_be_deleted' / 'hashledger-test-fixtures'
        root.mkdir(parents=True, exist_ok=True)
        for i, content in enumerate((b'', b'\x00abc\xff' * 300000)):
            path = root / f'fixture-{i}.bin'
            path.write_bytes(content)
            result = hash_local(path)
            self.assertEqual(result['size'], len(content))
            for name in ('md5', 'sha1', 'sha256'):
                self.assertEqual(result[name], hashlib.new(name, content).hexdigest())

    def test_listing_avoids_optional_per_object_head_fields(self):
        """Require bulk-list flags that avoid MIME/custom-metadata HEADs; writes retained fixture only."""
        root = Path(__file__).parents[4] / 'to_be_deleted' / 'hashledger-test-fixtures'
        root.mkdir(parents=True, exist_ok=True)
        def fake_run(args, **kwargs):
            """Inspect fixed listing argv and emit a synthetic provider page; no remote effects."""
            self.assertIn('--no-mimetype', args)
            self.assertIn('--no-modtime', args)
            self.assertIn('--fast-list', args)
            self.assertNotIn('--metadata', args)
            kwargs['stdout'].write('[{"Path":"original.json","Size":3}]')
        with patch('r2_hashledger_bulk_20261007.subprocess.run', side_effect=fake_run):
            self.assertEqual(listing(root, 'synthetic-list', 'r2:fixture')['original.json']['Size'], 3)


if __name__ == '__main__':
    unittest.main()
