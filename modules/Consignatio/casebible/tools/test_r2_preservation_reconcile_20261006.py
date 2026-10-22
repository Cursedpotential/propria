"""Test complete remote-stream hashing and failure handling without touching corpus data.

Inputs: synthetic byte streams; outputs: unittest assertions; side effects: none.
Choose before preservation verification to distinguish complete reads from failed or empty streams.
Byline: Codex · GPT-6 · 2026-10-06.
"""
import hashlib
import io
import unittest
from unittest.mock import patch
import r2_preservation_reconcile_20261006 as repair


class FakeProcess:
    """Supply controlled read and exit behavior for an object-fetch subprocess."""
    def __init__(self, data, code=0):
        """Initialize synthetic stdout/stderr and exit code; no external processes are started."""
        self.stdout=io.BytesIO(data)
        self.stderr=io.BytesIO(b'read failed' if code else b'')
        self.code=code

    def wait(self):
        """Return the configured exit code without waiting for a real process."""
        return self.code


class StreamTests(unittest.TestCase):
    """Verify full-byte hashing including empty/all-zero payloads and transfer errors."""
    def test_all_bytes_hashed_across_chunks(self):
        """Hash data larger than one chunk and preserve its exact observed byte count."""
        data=b'a'*(4*1024*1024)+b'last bytes'
        with patch.object(repair.subprocess,'Popen',return_value=FakeProcess(data)):
            result=repair.stream_hash('r2:fixture/key')
        self.assertEqual(result['size'],len(data))
        for name in ('sha1','sha256','md5'):
            self.assertEqual(result[name],hashlib.new(name,data).hexdigest())

    def test_hash_does_not_promote_zero_payload(self):
        """Return byte identity for empty/all-zero payloads without declaring them usable."""
        for data in (b'',b'\x00'*1024):
            with patch.object(repair.subprocess,'Popen',return_value=FakeProcess(data)):
                result=repair.stream_hash('r2:fixture/key')
            self.assertNotIn('verified_good',result)
            self.assertEqual(result['size'],len(data))

    def test_failed_read_is_never_a_completed_hash(self):
        """Reject subprocess failure even when partial bytes were received."""
        with patch.object(repair.subprocess,'Popen',return_value=FakeProcess(b'partial',1)):
            with self.assertRaises(RuntimeError):
                repair.stream_hash('r2:fixture/key')


if __name__=='__main__':
    unittest.main()
