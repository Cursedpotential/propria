"""Verify complete human sync choices and progressive agent operation routes on the existing app.
Inputs: synthetic user sessions and source capability fixtures. Outputs: HTTP assertions.
Effects: no remote calls, sync jobs, stores, credentials or production configuration changes.
"""
import asyncio
import time
import unittest
from unittest.mock import patch

import httpx
import app
import domains
import docstore_operations as ops
from test_docstore_operations import NativeFixture, TOOLS


class OperationRouteTests(unittest.IsolatedAsyncioTestCase):
    """Keep direct human choices, source authorization and VIP native exposure compatible."""
    async def asyncSetUp(self):
        self.native = NativeFixture()
        async def mcp(value, method, params=None, endpoint=None):
            if value['access_token'] != 'operation-test-owner':
                raise app.HTTPException(401, 'Unauthorized test identity')
            if method == 'ping':
                return {}
            if method == 'tools/list':
                if endpoint == domains.target('docstore'):
                    return {'tools': [dict(t, description='Existing native wrapper', inputSchema={'type': 'object'}) for t in TOOLS]}
                return {'tools': []}
            if method == 'tools/call' and endpoint == domains.target('docstore'):
                return await self.native(params['name'], params.get('arguments', {}))
            raise AssertionError('Unexpected endpoint or call')
        self.patcher = patch.object(app, 'mcp', side_effect=mcp)
        self.patcher.start()
        domains.SUBMISSIONS.clear()
        self.sid = 'operation-test-session'
        self.value = {'access_token': 'operation-test-owner', 'expires': time.time()+3600,
                      'until': time.time()+3600, 'name': 'Test owner', 'csrf': 'operation-csrf',
                      'run_lock': asyncio.Lock(), 'refresh_lock': asyncio.Lock(), 'tools': {}, 'used_ids': set()}
        app.SESSIONS[self.sid] = self.value
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app.app), base_url=app.ORIGIN)

    async def asyncTearDown(self):
        self.patcher.stop()
        app.SESSIONS.clear()
        domains.SUBMISSIONS.clear()
        await self.client.aclose()

    async def rpc(self, domain, method, params=None):
        return await self.client.post('/'+domain+'/mcp', headers={'Authorization': 'Bearer operation-test-owner'},
                                      json={'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}})

    async def test_complete_source_manifest_passes_native_and_wrapper_routes(self):
        """Forward a manifest larger than the old cap intact through supported routes."""
        arguments={'files':[{'project':'propria','path':'docs/source.md',
                            'sha256':'a'*64,'content':'x'*407656}]}
        query={'operation':'docstore_source_plan','arguments':arguments,'mode':'read'}
        for params in (
            {'name':'docstore-source-plan','arguments':arguments},
            {'name':'docstore-query','arguments':query},
            {'name':'read','arguments':{'name':'docstore-source-plan','arguments':arguments}},
            {'name':'execute','arguments':{'name':'docstore-query','arguments':query}},
        ):
            with self.subTest(route=params['name']):
                response=await self.rpc('docstore','tools/call',params)
                self.assertEqual(response.status_code,200,response.text)
                self.assertEqual(self.native.calls[-1],('docstore-query',query))

    async def test_native_source_routes_forward_compact_receipt_mode(self):
        """Validate generated source schemas and forward compact mode unchanged."""
        for operation,extra,mode in (
            ('docstore_source_plan',{},'read'),
            ('docstore_source_apply',{'plan_id':'exact-plan','retract':[]},'write'),
        ):
            arguments={'files':[],'receipt_mode':'compact',**extra}
            for params in (
                {'name':operation.replace('_','-'),'arguments':arguments},
                {'name':'execute','arguments':{'name':operation.replace('_','-'),'arguments':arguments}},
            ):
                with self.subTest(operation=operation,route=params['name']):
                    response=await self.rpc('docstore','tools/call',params)
                    self.assertEqual(response.status_code,200,response.text)
                    self.assertEqual(self.native.calls[-1],('docstore-query',{
                        'operation':operation,'arguments':arguments,'mode':mode}))

    async def test_vip_native_surface_retains_controls_without_eager_operation_calls(self):
        """Expose the configured native catalog and controls without executing discovery wrappers."""
        result = await self.rpc('docstore', 'tools/list')
        self.assertEqual(result.status_code, 200)
        tools = result.json()['result']['tools']
        names = {tool['name'] for tool in tools}
        self.assertTrue({tool['name'] for tool in domains.interface('docstore')} <= names)
        self.assertTrue({tool['name'] for tool in TOOLS} <= names)
        self.assertTrue({entry['operation'].replace('_', '-') for entry in domains.DOCSTORE_CATALOG['operations']} <= names)
        self.assertFalse(any(t['name'].startswith(ops.PREFIX) for t in tools))
        self.assertEqual(self.native.calls, [])

    async def test_human_menu_directly_lists_all_native_processes_with_forms(self):
        self.client.cookies.set(app.COOKIE, self.sid)
        self.value['selected_domains'] = ['n8n']
        result = await self.client.get(app.PREFIX+'/api/tools')
        self.assertEqual(result.status_code, 200)
        rows = result.json()['tools']
        processes = [r for r in rows if r['name'].startswith(ops.PREFIX)]
        self.assertEqual(len(processes), 3)
        self.assertTrue(all(r.get('inputSchema') for r in processes))
        self.assertTrue(all(r['description'] for r in processes))
        self.assertFalse(any(n == 'docstore-query' for n, _ in self.native.calls))

    async def test_agent_discovery_reads_summaries_not_all_input_schemas(self):
        result = await self.rpc('docstore', 'tools/call', {'name': 'discover', 'arguments': {'query': 'sync'}})
        self.assertEqual(result.status_code, 200)
        data = result.json()['result']['structuredContent']
        self.assertEqual(len(data['tools']), 2)
        self.assertTrue(all('inputSchema' not in t for t in data['tools']))
        self.assertFalse(any('operation' in args for _, args in self.native.calls))

    async def test_agent_inspect_loads_only_the_selected_operation(self):
        result = await self.rpc('docstore', 'tools/call', {'name': 'inspect', 'arguments': {'name': ops.PREFIX+'docstore_index_plan'}})
        self.assertEqual(result.status_code, 200)
        self.assertIn('inputSchema', result.json()['result']['structuredContent'])
        self.assertEqual(self.native.calls, [('docstore-capabilities', {'operation': 'docstore_index_plan'})])

    async def test_native_operation_cannot_be_invoked_through_another_domain(self):
        result = await self.rpc('n8n', 'tools/call', {'name': 'read', 'arguments': {'name': ops.PREFIX+'docstore_index_plan', 'arguments': {'paths': ['docs/x.md']}}})
        self.assertEqual(result.status_code, 404)
        self.assertEqual(self.native.calls, [])

    async def test_sync_write_once_through_existing_human_confirmation_and_receipt(self):
        self.client.cookies.set(app.COOKIE, self.sid)
        await self.client.get(app.PREFIX+'/api/tools')
        headers = {'Origin': app.ORIGIN, 'X-CSRF-Token': 'operation-csrf'}
        data = {'name': ops.PREFIX+'docstore_index_full', 'arguments': {'paths': ['docs/x.md']}, 'request_id': 'unique-sync-request-0001'}
        rejected = await self.client.post(app.PREFIX+'/api/run', headers=headers, json=data)
        self.assertEqual(rejected.status_code, 409)
        data['confirmed'] = True
        first = await self.client.post(app.PREFIX+'/api/run', headers=headers, json=data)
        repeated = await self.client.post(app.PREFIX+'/api/run', headers=headers, json=data)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(repeated.status_code, 409)
        writes = [(n, a) for n, a in self.native.calls if n == 'docstore-query']
        self.assertEqual(len(writes), 1)
        self.assertEqual(writes[0][1]['operation'], 'docstore_index_full')
        self.assertEqual(writes[0][1]['mode'], 'write')

    async def test_pending_schema_visible_but_absent_from_executable_session_catalog(self):
        self.native.fail_operation = 'docstore_index_full'
        self.client.cookies.set(app.COOKIE, self.sid)
        result = await self.client.get(app.PREFIX+'/api/tools')
        item = next(t for t in result.json()['tools'] if t['name'] == ops.PREFIX+'docstore_index_full')
        self.assertTrue(item['_schema_pending'])
        self.assertNotIn(item['name'], self.value['tools'])
        coverage = next(c for c in result.json()['coverage'] if c['domain'] == 'docstore')
        self.assertEqual(coverage['state'], 'partial')
        self.assertEqual(coverage['warnings'][0]['operation'], 'docstore_index_full')

    async def test_missing_group_reported_to_agent_not_empty_success(self):
        self.native.fail_group = 'index'
        result = await self.rpc('docstore', 'tools/call', {'name': 'discover', 'arguments': {'query': 'sync'}})
        self.assertEqual(result.status_code, 200)
        data = result.json()['result']['structuredContent']
        self.assertEqual(data['total'], 0)
        self.assertEqual(data['operation_coverage']['state'], 'partial')
        self.assertEqual(data['operation_coverage']['warnings'][0]['group'], 'index')

    def test_guidance_distinguishes_sync_from_think_and_other_memory_stores(self):
        text = domains.skill('docstore')
        self.assertIn('Sync / indexing', text)
        self.assertIn('not the separate Think', text)
        self.assertIn('Memsearch/CCC', text)


if __name__ == '__main__':
    unittest.main()
