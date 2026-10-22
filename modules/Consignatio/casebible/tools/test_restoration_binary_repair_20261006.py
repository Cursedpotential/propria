"""Exercise fixed binary reconstruction against VPS-only fixtures and pinned vendor bytes.

Inputs: explicit private fixture directory. Outputs: unittest evidence and retained
wheel. Effects: official vendor download only; fake B2, no credentials or uploads.
Choose before parent review/live execution. Byline: Codex, GPT-6, 2026-10-06.
"""
import io
import json
import os
import struct
import unittest
import urllib.request
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import restoration_binary_repair_20261006 as target

WORK = Path(os.environ['BINARY_FIXTURE_WORK'])


class Checks(unittest.TestCase):
    """Check vendor identity, malformed fixtures and mutation guards without live B2 effects."""

    @classmethod
    def setUpClass(cls):
        """Acquire pinned vendor bytes once; input WORK, output retained wheel, HTTPS effect only."""
        path = WORK/target.WHEEL
        if not path.exists():
            with urllib.request.urlopen(target.URL, timeout=180) as response:
                data = response.read(target.MAX_WHEEL+1)
            if target.sha(data) != target.WHEEL_SHA or len(data) > target.MAX_WHEEL:
                raise ValueError('fixture_vendor_identity')
            target.retained(path, data)
        cls.body = path.read_bytes()
        cls.proof, cls.dlls = target.inspect_wheel(cls.body)

    def test_official_complete_wheel(self):
        """Verify real package CRC/RECORD and DLL PE bounds; output assertions, no effects."""
        self.assertTrue(self.proof['all_crc_verified'])
        self.assertGreater(self.proof['hashed_record_members'], 4)
        self.assertEqual(set(self.proof['checks']), set(target.DLLS | target.CONTEXT))
        for name, data in self.dlls.items():
            self.assertEqual(len(data), target.DLLS[name][0])
            self.assertEqual(target.sha(data), target.DLLS[name][1])
            self.assertEqual(self.proof['checks'][name]['pe']['machine'], 'AMD64')

    def test_changed_wheel_refused(self):
        """Reject mutated full wheel before ZIP parsing; output assertion, no effects."""
        with self.assertRaises(ValueError):
            target.inspect_wheel(self.body[:-1] + bytes([self.body[-1] ^ 1]))

    def test_zero_pe_refused(self):
        """Reject all-zero PE fixture; output assertion, no effects."""
        with self.assertRaises(ValueError):
            target.pe_check(bytes(1024))

    def test_truncated_pe_refused(self):
        """Reject header-only real DLL; output assertion, no effects."""
        with self.assertRaises(ValueError):
            target.pe_check(next(iter(self.dlls.values()))[:128])

    def test_section_bounds_refused(self):
        """Reject raw section extending beyond body; output assertion, memory-only fixture."""
        data = bytearray(next(iter(self.dlls.values())))
        offset = struct.unpack_from('<I', data, 60)[0]
        opt_size = struct.unpack_from('<H', data, offset+20)[0]
        struct.pack_into('<II', data, offset+24+opt_size+16, 4096, len(data)-1)
        with self.assertRaises(ValueError):
            target.pe_check(data)

    def test_arbitrary_upload_refused(self):
        """Reject arbitrary caller destination before network; output assertion, no effects."""
        with self.assertRaises(ValueError):
            target.upload_fixed(None, 'arbitrary.dll', b'anything', 'old')

    def test_changed_current_refused(self):
        """Reject concurrent current-ID change before upload; input fake provider, output assertion."""
        b2 = SimpleNamespace(api='https://fixture.invalid', bucket='fixture', token='fixture',
                             visible=lambda key: {'fileId':'changed'})
        response = io.BytesIO(json.dumps({'uploadUrl':'https://fixture.invalid/upload',
                                          'authorizationToken':'fixture'}).encode())
        name = next(iter(target.DLLS))
        with patch.object(target.urllib.request, 'urlopen', return_value=response) as mocked:
            with self.assertRaises(ValueError):
                target.upload_fixed(b2, name, self.dlls[name], 'old')
            self.assertEqual(mocked.call_count, 1)

    def test_native_upload_headers_and_fixed_key(self):
        """Assert native upload uses fixed destination and provenance; output assertions, fake network."""
        name = next(iter(target.DLLS))
        b2 = SimpleNamespace(api='https://fixture.invalid', bucket='fixture', token='fixture',
                             visible=lambda key: {'fileId':'old'})
        calls = []

        def respond(request, timeout):
            """Capture fake native request; inputs request/timeout, output JSON response, no network."""
            calls.append(request)
            payload = {'uploadUrl':'https://fixture.invalid/upload','authorizationToken':'fixture'} if len(calls)==1 else {'fileId':'new'}
            return io.BytesIO(json.dumps(payload).encode())

        with patch.object(target.urllib.request, 'urlopen', side_effect=respond):
            self.assertEqual(target.upload_fixed(b2, name, self.dlls[name], 'old')['fileId'], 'new')
        headers = {k.lower():v for k,v in calls[-1].header_items()}
        self.assertEqual(headers['x-bz-info-damaged-file-id'], 'old')
        self.assertEqual(headers['x-bz-info-vendor-wheel-sha256'], target.WHEEL_SHA)
        self.assertEqual(headers['x-bz-file-name'], target.urllib.parse.quote(target.PREFIX+name, safe='/'))

    def test_exact_body_checksum_refused(self):
        """Reject metadata/body checksum mismatch; output assertion, fake download only."""
        b2 = SimpleNamespace(download='https://fixture.invalid', token='fixture')
        version = {'fileId':'fixture', 'contentLength':3, 'contentSha1':'0'*40}
        with patch.object(target.urllib.request, 'urlopen', return_value=io.BytesIO(b'abc')):
            with self.assertRaises(ValueError):
                target.exact_body(b2, version, 10)

    def test_retained_conflict_preserved(self):
        """Retain conflicting fixture unchanged; input private path, output assertion, exclusive write only."""
        path = WORK/'retained-conflict.bin'
        target.retained(path, b'first')
        target.retained(path, b'first')
        with self.assertRaises(ValueError):
            target.retained(path, b'second')
        self.assertEqual(path.read_bytes(), b'first')


if __name__ == '__main__':
    unittest.main(verbosity=2)
