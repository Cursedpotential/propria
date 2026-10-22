"""Exercise exact-version range guards and ZIP CRC checks without accessing private bodies.

Inputs: frozen archive driver. Outputs: unittest evidence. Effects: synthetic memory fixtures only.
Choose before running the bounded archive validation Activity. Byline: Codex GPT-6 2026-10-07.
"""
import ast
import io
from pathlib import Path
import types
import unittest
import zipfile


class Response:
    """Provide a synthetic context-managed HTTP response with body-read accounting."""
    def __init__(self,status=206,identity='fixed',body=b'abcd',content_range='bytes 0-3/100'):
        """Set synthetic headers and payload; inputs are explicit test values, no effects."""
        self.status_code=status;self.headers={'content-range':content_range,'x-bz-file-id':identity};self.body=body;self.reads=0
    def __enter__(self):
        """Return the fixture; no network or mutation beyond test state."""
        return self
    def __exit__(self,*args):
        """Close the synthetic response; no external effects."""
        return False
    def read(self):
        """Count synthetic body reads and return fixture bytes."""
        self.reads+=1;return self.body


class ExactRangesTest(unittest.TestCase):
    """Check that unsafe responses cannot cause full-object consumption."""
    @classmethod
    def setUpClass(cls):
        """Load the actual generated range adapter, stopping before its live execution block."""
        root=Path(__file__).parent
        tree=ast.parse((root/'restoration_b2_history_20261007.py').read_text())
        template=max((n.value for n in ast.walk(tree) if isinstance(n,ast.Constant) and isinstance(n.value,str)),key=len)
        code=template.split('settings=Settings.from_env().resolved()')[0].replace('__SCOPE__','{}').replace('__FUNCTIONS__','')
        ns={};exec(code,ns);cls.adapter=ns['ExactFileRanges']
    def reader(self,response):
        """Construct the real adapter around a synthetic HTTP client and counters."""
        obj=self.adapter.__new__(self.adapter)
        obj._size=100;obj._key='fixture';obj.file_id='fixed';obj.token='fixture';obj.download='https://fixture.invalid'
        obj._client=types.SimpleNamespace(stream=lambda *a,**kw:response)
        obj._store=types.SimpleNamespace(counters=types.SimpleNamespace(record=lambda *a:None))
        return obj
    def test_exact_range(self):
        """Accept precisely matching version, range and body bytes."""
        response=Response();self.assertEqual(self.reader(response)._get_range(0,4),b'abcd');self.assertEqual(response.reads,1)
    def test_full_response_rejected_before_body(self):
        """Reject HTTP 200 before consuming any response bytes."""
        response=Response(status=200)
        with self.assertRaises(ValueError): self.reader(response)._get_range(0,4)
        self.assertEqual(response.reads,0)
    def test_wrong_version_rejected_before_body(self):
        """Reject another native file ID before consuming the response."""
        response=Response(identity='wrong')
        with self.assertRaises(ValueError): self.reader(response)._get_range(0,4)
        self.assertEqual(response.reads,0)
    def test_wrong_range_rejected_before_body(self):
        """Reject an incorrect total length or offset before consuming bytes."""
        response=Response(content_range='bytes 0-3/101')
        with self.assertRaises(ValueError): self.reader(response)._get_range(0,4)
        self.assertEqual(response.reads,0)
    def test_short_body_rejected(self):
        """Reject a truncated body despite matching response headers."""
        with self.assertRaises(ValueError): self.reader(Response(body=b'ab'))._get_range(0,4)
    def test_out_of_bounds_rejected_before_body(self):
        """Reject a range outside the frozen archive size without network access."""
        response=Response()
        with self.assertRaises(ValueError): self.reader(response)._get_range(99,4)
        self.assertEqual(response.reads,0)
    def test_complete_member_crc(self):
        """Prove full ZIP member consumption rejects corrupted stored member bytes."""
        handle=io.BytesIO()
        with zipfile.ZipFile(handle,'w') as archive: archive.writestr('fixture.json',b'{"fixture":true}')
        raw=handle.getvalue().replace(b'{"fixture":true}',b'{"fixture":fals}')
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            with self.assertRaises(zipfile.BadZipFile): archive.read('fixture.json')


if __name__=='__main__':
    unittest.main()
