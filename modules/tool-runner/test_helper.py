"""Test helper discovery, native writes, copy receipts and failure boundaries using marked fixtures."""
import asyncio, hashlib, json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import httpx
from starlette.exceptions import HTTPException
import local_copy_probe as probe
from helper_test_fixture import make_fixture
from docstore_helper import unpack

class CopyTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.file=self.root/'sample-note.md';self.file.write_bytes(b'copy verification fixture\n');self.sha=hashlib.sha256(self.file.read_bytes()).hexdigest()
 def tearDown(self):self.tmp.cleanup()
 def test_present_readable(self):
  r=probe.verify(str(self.file),[str(self.root)]);self.assertEqual(r['state'],'readable_copy');self.assertTrue(r['readable']);self.assertIsNone(r['sha256'])
 def test_match(self):self.assertEqual(probe.verify(str(self.file),[str(self.root)],self.sha)['state'],'matching_copy')
 def test_mismatch(self):self.assertEqual(probe.verify(str(self.file),[str(self.root)],'0'*64)['state'],'different_copy')
 def test_bad_hash(self):
  with self.assertRaises(ValueError):probe.verify(str(self.file),[str(self.root)],'no')
 def test_missing(self):self.assertEqual(probe.verify(str(self.root/'missing'),[str(self.root)])['state'],'not_found')
 def test_outside_root(self):self.assertEqual(probe.verify('/etc/passwd',[str(self.root)])['state'],'permission_denied')
 def test_relative_not_accepted(self):
  with self.assertRaises(ValueError):probe.verify('sample-note.md',[str(self.root)])
 def test_secret_path(self):
  p=self.root/'.env';p.write_text('not a real secret');self.assertEqual(probe.verify(str(p),[str(self.root)])['state'],'permission_denied')
 def test_directory(self):self.assertEqual(probe.verify(str(self.root),[str(self.root)])['state'],'not_a_regular_file')
 def test_link_not_followed(self):
  p=self.root/'linked';p.symlink_to(self.file);self.assertEqual(probe.verify(str(p),[str(self.root)])['state'],'indirection_unverified')
 def test_cloud_no_read(self):
  with patch.object(probe,'path_metadata',return_value=(self.file.stat(),'cloud_placeholder')),patch.object(probe,'safe_open') as opened:
   r=probe.verify(str(self.file),[str(self.root)]);self.assertEqual(r['state'],'cloud_placeholder');opened.assert_not_called()
 def test_hash_size_bound(self):
  with patch.object(probe,'MAX_HASH',2):r=probe.verify(str(self.file),[str(self.root)],hash_bytes=True)
  self.assertEqual(r['state'],'present');self.assertEqual(r['hash_state'],'over_size_limit');self.assertEqual(r['bytes_read'],0)
 def test_find_candidates(self):
  r=probe.find('sample-note',[str(self.root)]);self.assertEqual(len(r['candidates']),1);self.assertEqual(r['candidates'][0]['state'],'candidate_unverified');self.assertFalse(r['global_absence_proven'])
 def test_find_partial(self):
  for n in range(4):(self.root/f'file-{n}').write_text('test')
  r=probe.find('file',[str(self.root)],limit=1);self.assertFalse(r['complete_within_roots'])
 def test_unreachable_root_inconclusive(self):
  r=probe.find('nothing',[str(self.root/'nonexistent')]);self.assertEqual(r['state'],'inconclusive')
 def test_link_coverage(self):
  (self.root/'linked').symlink_to(self.root,target_is_directory=True);r=probe.find('missing',[str(self.root)]);self.assertFalse(r['complete_within_roots'])
 def test_permissions(self):
  with patch.object(probe,'path_metadata',side_effect=PermissionError('denied')):r=probe.verify(str(self.file),[str(self.root)])
  self.assertEqual(r['state'],'permission_denied')

class HelperTests(unittest.IsolatedAsyncioTestCase):
 async def asyncSetUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);(self.root/'sample-note.md').write_text('copy verification fixture\n')
  self.app,self.helper,self.state,self.value,self.domains=make_fixture(self.root)
  self.client=httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),base_url='http://test',headers={'Authorization':'Bearer fixture-owner','X-CSRF-Token':'fixture-csrf'})
 async def asyncTearDown(self):await self.client.aclose();self.tmp.cleanup()
 async def test_catalog_full(self):
  r=await self.client.get('/runner/api/helper/catalog');self.assertEqual(r.status_code,200);d=r.json();self.assertTrue(d['complete']);self.assertEqual(d['returned_operations'],4);self.assertEqual(len(d['helper_tools']),3)
  self.assertTrue(all(t.get('description') and t.get('inputSchema') for t in d['tools']))
 async def test_catalog_no_write(self):
  await self.helper.catalog(self.value);self.assertFalse(any(c[1] and c[1].get('name')=='docstore-query' for c in self.state['calls']))
 async def test_authorization(self):
  self.client.headers.pop('Authorization');r=await self.client.get('/runner/api/helper/catalog');self.assertEqual(r.status_code,401)
 async def test_group_unavailable_is_partial(self):
  self.state['fail_group']='index';r=await self.helper.catalog(self.value);self.assertFalse(r['complete']);self.assertTrue(r['warnings'])
 async def test_schema_unavailable_visible(self):
  self.state['fail_schema']='docstore_index_plan';r=await self.helper.catalog(self.value);t=next(t for t in r['tools'] if t['_operation']=='docstore_index_plan');self.assertFalse(t['available']);self.assertIn('_unavailable_reason',t)
 async def test_unknown_device(self):
  r=await self.helper.verify_local(self.value,str(self.root/'sample-note.md'),'offline-computer');self.assertEqual(r['state'],'device_unavailable');self.assertFalse(r['global_absence_proven'])
 async def test_real_fixture_copy(self):
  r=await self.helper.verify_local(self.value,str(self.root/'sample-note.md'),'fixture-device',hash_bytes=True);self.assertEqual(r['state'],'readable_copy');self.assertEqual(len(r['sha256']),64)
 async def test_write_requires_confirmation(self):
  with self.assertRaises(HTTPException) as exc:await self.helper.execute(self.value,'docstore-memory-remember',self.memory())
  self.assertEqual(exc.exception.status_code,409);self.assertEqual(self.state['records'],[])
 def memory(self):return {'payload':{'kind':'observation','claim':'A marked helper acceptance memory was created for this test.','evidence':'Synthetic acceptance fixture','agent':'independent tester','scope':'propria/helper-tests'}}
 async def test_write_and_recall(self):
  r=await self.helper.execute(self.value,'docstore-memory-remember',self.memory(),confirmed=True);self.assertEqual(r['verification']['persistence'],'native_confirmed');self.assertEqual(r['verification']['readback'],'verified')
 async def test_readback_failure_not_false_pass(self):
  self.state['recall_fail']=True;r=await self.helper.execute(self.value,'docstore-memory-remember',self.memory(),confirmed=True);self.assertEqual(r['verification']['persistence'],'native_confirmed');self.assertEqual(r['verification']['readback'],'unavailable')
 async def test_invalid_input_no_write(self):
  args=self.memory();args['payload']['claim']='short'
  with self.assertRaises(HTTPException) as exc:await self.helper.execute(self.value,'docstore-memory-remember',args,confirmed=True)
  self.assertEqual(exc.exception.status_code,422);self.assertEqual(self.state['records'],[])
 async def test_read_route_rejects_write(self):
  with self.assertRaises(HTTPException):await self.helper.execute(self.value,'docstore-memory-remember',self.memory(),read_only=True,confirmed=True)
 async def test_fresh_schema(self):
  await self.helper.catalog(self.value);self.state['fail_schema']='docstore_memory_remember'
  with self.assertRaises(HTTPException):await self.helper.execute(self.value,'docstore-memory-remember',self.memory(),confirmed=True)
  self.assertEqual(self.state['records'],[])
 async def test_protocol_envelope(self):
  r=await self.domains.invoke(self.value,'docstore','helper-overview',{},read_only=True);self.assertIn('content',r);self.assertIn('structuredContent',r);self.assertFalse(r['isError'])
 async def test_native_read(self):
  r=await self.helper.execute(self.value,'docstore-index-plan',{'paths':['/source/test.md']},read_only=True);self.assertFalse(r['written'])
 async def test_submit_exact_content(self):
  args={'text':'My own exact content.','source':'owner test fixture'};r=await self.helper.execute(self.value,'docstore-submit-note',args,confirmed=True);self.assertEqual(r['status'],'queued');self.assertEqual(self.state['records'][0],args)
 async def test_csrf_and_duplicate(self):
  await self.client.get('/runner/api/helper/catalog');payload={'name':'docstore-memory-remember','arguments':self.memory(),'confirmed':True,'request_id':'fixture-unique-request-id'}
  no=await self.client.post('/runner/api/run',json=payload,headers={'X-CSRF-Token':'wrong'});self.assertEqual(no.status_code,403)
  first=await self.client.post('/runner/api/run',json=payload);again=await self.client.post('/runner/api/run',json=payload)
  self.assertEqual(first.status_code,200);self.assertEqual(again.status_code,409);self.assertEqual(len(self.state['records']),1)
 async def test_other_store_not_silently_substituted(self):
  o=await self.helper.overview(self.value);dest={d['id']:d for d in o['destinations']};self.assertTrue(dest['docstore']['available']);self.assertFalse(dest['engram']['available'])
 async def test_page_assets(self):
  for path in ['/runner/helper','/runner/static/helper.js','/runner/static/helper.css']:
   self.assertEqual((await self.client.get(path)).status_code,200)
 async def test_cache_is_owner_bound(self):
  await self.helper.catalog(self.value);self.state['deny']=True
  with self.assertRaises(HTTPException):await self.helper.catalog({'access_token':'other-person'})
 async def test_native_catalog_has_helpers(self):
  r=await self.domains.native_tools(self.value,'docstore');self.assertTrue(any(t['name']=='helper-find-local-copy' for t in r));self.assertTrue(any(t['name']=='docstore-memory-remember' for t in r))

if __name__=='__main__':unittest.main()
