"""Test complete-container stream bounds without network or corpus reads.

Inputs: tiny synthetic streams. Outputs: unittest results. Effects: none.
Choose before starting the native-version-bound archive Activities.
Byline: Codex GPT-6 2026-10-07.
"""
import hashlib
import io
import unittest
from restoration_takeout_fullhash_20261007 import digest_stream


class FullArchiveStreamTests(unittest.TestCase):
    """Check all-byte hashing and rejection of truncated or oversized native responses."""
    def test_hashes_cover_complete_binary_and_empty_streams(self):
        """Compare complete-stream digests with direct hashes; input fixtures only, no side effects."""
        for data in (b'', b'\x00\xfforiginal archive\x00' * 300000):
            result = digest_stream(io.BytesIO(data), len(data))
            self.assertEqual(result['size'], len(data))
            for name in ('sha1', 'sha256', 'md5'):
                self.assertEqual(result[name], hashlib.new(name, data).hexdigest())

    def test_size_mismatch_is_rejected(self):
        """Reject truncated and overlong bodies before admitting proof; no side effects."""
        for expected in (2, 4):
            with self.subTest(expected=expected), self.assertRaises(ValueError):
                digest_stream(io.BytesIO(b'abc'), expected)


if __name__ == '__main__':
    unittest.main()
