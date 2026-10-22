"""Exercise zero-repair corruption rejection and source-binding safety with in-memory fixtures.

Inputs: no corpus or credentials. Outputs: unittest results. Effects: memory-only
fixtures, bounded media subprocesses and mocked receipt writes; run on VPS beside the repair driver. Choose
before a driver release; these tests do not prove any live replacement occurred.
Byline: Codex, GPT-6, 2026-10-06.
"""
import io
import sys
import subprocess
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from PIL import Image
import restoration_zero_repair_20261006 as repair


class FormatTests(unittest.TestCase):
    """Check supported full-file parsers with bounded memory fixtures and no source effects."""

    def test_complete_and_truncated_image(self):
        """Accept a decoded image and reject a truncated counterpart; memory-only image fixture."""
        stream = io.BytesIO()
        Image.new('RGB',(3,3),'red').save(stream,format='PNG')
        self.assertEqual(repair.format_check(stream.getvalue())['status'],'verified_good')
        self.assertEqual(repair.format_check(stream.getvalue()[:30])['status'],'corrupt')

    def test_zeros_and_unknown_binary(self):
        """Distinguish all-zero bytes from unsupported nonzero bytes; no format guessing."""
        self.assertEqual(repair.format_check(bytes(100))['status'],'all_zero')
        self.assertEqual(repair.format_check(b'unsupported nonzero binary')['status'],'unknown')

    def test_missing_heif_decoder_is_explicit(self):
        """Hold unsupported HEIF rather than silently treating nonzero bytes as good."""
        with patch.dict(sys.modules, {'pillow_heif': None}):
            self.assertEqual(repair.format_check(b'not a zero image', 'photo.heic'),
                             {'status': 'unknown', 'reason': 'heif_decoder_unavailable'})

    def test_complete_and_truncated_heif(self):
        """Decode a small generated HEIF and reject incomplete container bytes on the VPS."""
        import pillow_heif
        stream = io.BytesIO()
        pillow_heif.from_pillow(Image.new('RGB', (8, 8), 'red')).save(stream)
        body = stream.getvalue()
        result = repair.format_check(body, 'photo.heic')
        self.assertEqual(result['status'], 'verified_good')
        self.assertEqual(result['frames'], 1)
        self.assertEqual(repair.format_check(body[:24], 'photo.heic')['status'], 'corrupt')

    def test_json_and_carved_name(self):
        """Parse complete JSON despite a carved filename and hold incomplete syntax; memory only."""
        self.assertEqual(repair.format_check(b'{"valid":[1,2]}','carved.bin')['status'],'verified_good')
        self.assertEqual(repair.format_check(b'{"invalid":','test.json')['status'],'unknown')

    def test_csv_text_and_python(self):
        """Reject malformed CSV, binary text and incomplete code without executing source text."""
        cases = [(b'col1,col2\nval1,val2\n','test.csv','verified_good'),
                 (b'col1,col2\nval1\n','test.csv','unknown'),
                 (b'abc\x00def','test.txt','unknown'),
                 (b'print(1)\n','test.py','verified_good'),
                 (b'def broken(','test.py','unknown')]
        for body,name,status in cases:
            with self.subTest(name=name,expected=status):
                self.assertEqual(repair.format_check(body,name)['status'],status)

    def test_full_zip_and_missing_directory(self):
        """Validate every ZIP member and reject missing central-directory bytes; memory-only archive."""
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,'w') as archive:
            archive.writestr('member.json','{"x":1}')
        self.assertEqual(repair.format_check(stream.getvalue(),'test.zip')['status'],'verified_good')
        self.assertEqual(repair.format_check(stream.getvalue()[:-20],'test.zip')['status'],'corrupt')

    def test_complete_and_truncated_media(self):
        """Decode generated MP4 and hold truncation; bounded VPS decoder fixtures, no files."""
        generated=subprocess.run(['ffmpeg','-hide_banner','-v','error','-threads','1',
            '-f','lavfi','-i','sine=frequency=440:duration=0.1','-c:a','aac',
            '-movflags','frag_keyframe+empty_moov','-f','mp4','pipe:1'],
            capture_output=True,check=True,timeout=20).stdout
        self.assertEqual(repair.format_check(generated,'fixture.mp4')['status'],'verified_good')
        self.assertEqual(repair.format_check(generated[:300],'fixture.mp4')['status'],'unknown')

    def test_html_document_boundaries(self):
        """Accept inert complete HTML and hold fragments, missing closes and script-only bodies."""
        good=b'<html><head><title>Export</title></head><body>Original exported document content.</body></html>'
        self.assertEqual(repair.format_check(good,'index.html')['status'],'verified_good')
        self.assertEqual(repair.format_check(good[:-7],'index.html')['status'],'unknown')
        self.assertEqual(repair.format_check(b'<html><body><script>twenty characters of JavaScript</script></body></html>','index.html')['status'],'unknown')
        self.assertEqual(repair.format_check(b'plain text that is not a HTML document','index.html')['status'],'unknown')


class BindingTests(unittest.TestCase):
    """Verify ambiguous, unsupported and incorrectly linked candidates never enter the repair manifest."""

    def decision(self,candidates,occurrences):
        """Run manifest selection with mocked immutable receipts; return one decision, no file writes."""
        bad={'src_key':'consignatio/vault/v1/export/Google Photos/screens/a.png',
             'dest_key':'quarantine/a.png','size':10,'sha1':'zero'}
        scope={'damaged':[bad],'occurrences':occurrences}
        checks={'rows':[{'key':'quarantine/a.png','status':'all_zero','sha1':'zero'}]+candidates}
        captured={}
        with patch.object(repair.prior,'read_json',side_effect=[scope,checks]), \
             patch.object(repair.prior,'write_json',side_effect=lambda p,v:captured.update(v)):
            repair.select(Path('/unused'))
        return captured['rows'][0]

    def test_identity_and_context(self):
        """Require full native hash and original context; reject wrong hash, album, and unknown content."""
        candidate={'key':'candidate','status':'verified_good','bytes_read':10,'sha256':'good'}
        occurrence={'native_hash_kind':'sha256','native_hash':'good','path':'Backup/Google Photos/screens/a.png'}
        self.assertEqual(self.decision([candidate],[occurrence])['action'],'replace_absent')
        self.assertEqual(self.decision([candidate],[{**occurrence,'native_hash':'different'}])['action'],'hold')
        self.assertEqual(self.decision([candidate],[{**occurrence,'path':'different/album/a.png'}])['action'],'hold')
        self.assertEqual(self.decision([{**candidate,'status':'unknown'}],[occurrence])['action'],'hold')
        self.assertFalse(repair.context_matches('prefix/Google Photos/screens/a.png','other/a.png'))

    def test_conflicting_valid_versions(self):
        """Hold two valid content variants instead of silently selecting one by name or date."""
        a={'key':'candidate','status':'verified_good','bytes_read':10,'sha256':'first'}
        b={**a,'key':'other','sha256':'second'}
        o={'native_hash_kind':'sha256','native_hash':'first','path':'Backup/Google Photos/screens/a.png'}
        self.assertEqual(self.decision([a,b],[o,{**o,'native_hash':'second'}])['action'],'hold')


if __name__=='__main__':
    unittest.main()
