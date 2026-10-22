"""Verify memory writes and mixed Docstore queries preserve native behavior.

Inputs: a synthetic native API and authenticated ASGI caller. Outputs: exact
forwarding assertions. Effects: no network calls or stored memory test records.
"""
import json
import unittest
from unittest.mock import patch
import httpx
import app
import domains


class NativeCapabilityTests(unittest.IsolatedAsyncioTestCase):
    """Cover direct VIP and progressive execution without extra permission fields."""
    async def asyncSetUp(self):
        self.calls=[]
        self.failed=False
        self.core=[{'name':'docstore-capabilities','inputSchema':{'type':'object'},
                    'annotations':{'readOnlyHint':True}},
                   {'name':'docstore-query','inputSchema':{'type':'object',
                    'properties':{'operation':{'type':'string'},'arguments':{'type':'object'},
                                  'mode':{'enum':['read','write']}},
                    'required':['operation'],'additionalProperties':False},
                    'annotations':{'readOnlyHint':False}}]
        self.operation={'operation':'docstore_memory_remember','description':'Save a memory',
                        'input_schema':{'type':'object','properties':{'text':{'type':'string'}},
                                        'required':['text'],'additionalProperties':False},
                        'read_only':False,'read_actions':[]}
        async def source(value,method,params=None,endpoint=None):
            """Echo the intended API call without making a persistent write."""
            if method=='tools/list':return {'tools':self.core}
            if method=='tools/call':
                self.calls.append(params)
                return {'content':[{'type':'text','text':json.dumps(params)}],
                        'isError':self.failed,'_meta':{'native_result':True}}
            return {}
        self.source=patch.object(app,'mcp',side_effect=source);self.source.start()
        self.catalog=patch.object(domains,'DOCSTORE_CATALOG',{'operations':[self.operation]});self.catalog.start()
        self.client=httpx.AsyncClient(transport=httpx.ASGITransport(app=app.app),base_url=domains.BASE)

    async def asyncTearDown(self):
        self.source.stop();self.catalog.stop();await self.client.aclose()

    async def call(self,name,args):
        """Call the selected tool without wrapper confirmation metadata."""
        return await self.client.post('/docstore/mcp',headers={'Authorization':'Bearer synthetic'},
            json={'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':name,'arguments':args}})

    async def test_memory_write_direct_and_progressive(self):
        """Both supported interfaces must reach the same native memory write API."""
        for name,args in [('docstore-memory-remember',{'text':'synthetic'}),
                          ('execute',{'name':'docstore-memory-remember','arguments':{'text':'synthetic'}})]:
            response=await self.call(name,args)
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(self.calls[-1],{'name':'docstore-query','arguments':{
                'operation':'docstore_memory_remember','arguments':{'text':'synthetic'},'mode':'write'}})

    async def test_generic_read_and_write_forward_exactly(self):
        """A mixed-capability wrapper must not be globally restricted to either mode."""
        for mode in ['read','write']:
            args={'operation':'docstore_memory_remember','arguments':{'text':'synthetic'},'mode':mode}
            response=await self.call('docstore-query',args)
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(self.calls[-1],{'name':'docstore-query','arguments':args})

    async def test_explicit_read_helper_uses_native_query_read_mode(self):
        """Read helper accepts the native read mode while retaining write execution elsewhere."""
        response=await self.call('read',{'name':'docstore-query','arguments':{
            'operation':'docstore_health','mode':'read'}})
        self.assertEqual(response.status_code,200,response.text)
        before=len(self.calls)
        response=await self.call('read',{'name':'docstore-memory-remember','arguments':{'text':'synthetic'}})
        self.assertEqual(response.status_code,409)
        self.assertEqual(len(self.calls),before)

    async def test_upstream_error_and_schema_validation_are_preserved(self):
        """Forward native errors and reject invalid inputs without substituting success."""
        self.failed=True
        response=await self.call('docstore-memory-remember',{'text':'synthetic'})
        self.assertTrue(response.json()['result']['isError'])
        self.assertEqual(response.json()['result']['_meta'],{'native_result':True})
        before=len(self.calls)
        response=await self.call('docstore-memory-remember',{'unexpected':True})
        self.assertEqual(response.status_code,422)
        self.assertEqual(len(self.calls),before)

    async def test_write_is_not_annotated_read_only_or_automatically_destructive(self):
        """Keep write availability truthful without inferring destruction from a write flag."""
        tools=await domains.native_tools({'access_token':'synthetic'},'docstore')
        memory=next(tool for tool in tools if tool['name']=='docstore-memory-remember')
        self.assertFalse(memory['annotations']['readOnlyHint'])
        self.assertNotIn('destructiveHint',memory['annotations'])
        execute=next(tool for tool in domains.interface('docstore') if tool['name']=='execute')
        self.assertEqual(execute['inputSchema']['required'],['name'])


if __name__=='__main__':unittest.main()
