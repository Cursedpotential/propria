"""Verify progressive agent endpoints, full human catalog and portable domain packaging.
Inputs: synthetic authorized catalogs. Outputs: assertions. No real tools or network are invoked.
"""
import asyncio,io,json,time,unittest,zipfile
from unittest.mock import patch
import httpx
import app,domains
from response_projection import normalize,catalog_page

class DomainTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.calls=[];domains.SUBMISSIONS.clear()
        async def fake(value,method,params=None,endpoint=None):
            self.calls.append((method,params,endpoint))
            if value['access_token']=='invalid':raise app.HTTPException(401,'Invalid credential')
            if method=='ping':return {}
            d=next((key for key,val in domains.DOMAINS.items() if val['server_id'] in (endpoint or '')),'hub')
            if method=='tools/list':return {'tools':[{'name':d+'-read','description':'Read a record','inputSchema':{'type':'object','properties':{},'additionalProperties':False},'annotations':{'readOnlyHint':True}}, {'name':d+'-write','description':'Modify a record','inputSchema':{'type':'object','properties':{},'additionalProperties':False},'annotations':{'readOnlyHint':False}}]}
            if method=='tools/call':return {'content':[{'type':'text','text':json.dumps({'ok':True,'tool':params['name']})}],'isError':False}
            if method=='resources/list':return {'resources':[{'uri':'court://native/'+str(n),'name':'Native '+str(n),'annotations':{'audience':['assistant']},'_meta':{'ui':{'resourceUri':'ui://court'}}} for n in range(10)],'nextCursor':'native-page-2','_meta':{'page':'preserved'}}
            if method=='resources/read':return {'contents':[{'uri':params['uri'],'mimeType':'text/html','text':'<main>Native</main>','annotations':{'audience':['user']},'_meta':{'ui':{'csp':{'connectDomains':['https://example.invalid']}}}}],'_meta':{'native':'resource-result'}}
            if method=='resources/templates/list':return {'resourceTemplates':[{'uriTemplate':'court://record/{id}','name':'Record','_meta':{'native':True}}]}
            if method=='prompts/list':return {'prompts':[{'name':'court-prompt-'+str(n),'arguments':[{'name':'topic','required':True}],'_meta':{'native':True}} for n in range(2)],'nextCursor':'prompt-next','_meta':{'page':'native'}}
            if method=='prompts/get':return {'description':'Native Family prompt','messages':[{'role':'user','content':{'type':'resource','resource':{'uri':'court://guide','mimeType':'text/markdown','text':'Original'}}}],'_meta':{'arguments':params.get('arguments'),'native':True}}
            return {}
        self.patcher=patch.object(app,'mcp',side_effect=fake);self.patcher.start()
        self.client=httpx.AsyncClient(transport=httpx.ASGITransport(app=app.app),base_url='https://mcp.mitechconsult.com')
        self.sid='domain-test-session'
        app.SESSIONS[self.sid]={'access_token':'synthetic-owner','expires':time.time()+3600,'until':time.time()+3600,'name':'Test owner','csrf':'unit-csrf','run_lock':asyncio.Lock(),'refresh_lock':asyncio.Lock(),'tools':{},'used_ids':set()}
        self.prefix=app.PREFIX
    async def asyncTearDown(self):
        self.patcher.stop();app.SESSIONS.clear();await self.client.aclose()
    async def rpc(self,path,name,args=None,rid=1):
        return await self.client.post(path,headers={'Authorization':'Bearer synthetic-owner'},json={'jsonrpc':'2.0','id':rid,'method':name,'params':args or {}})
    def user(self):
        self.client.cookies.set(app.COOKIE,self.sid)
    async def test_anonymous_endpoint_and_metadata(self):
        r=await self.client.post('/n8n/mcp',json={'method':'initialize','id':1})
        self.assertEqual(r.status_code,401)
        self.assertIn('/.well-known/oauth-protected-resource/n8n/mcp',r.headers['www-authenticate'])
        meta=await self.client.get('/.well-known/oauth-protected-resource/n8n/mcp')
        self.assertEqual(meta.status_code,200)
        self.assertEqual(meta.json()['resource'],domains.BASE+'/n8n/mcp')
    async def test_invalid_credential_cannot_list_tools(self):
        r=await self.client.post('/admin/mcp',headers={'Authorization':'Bearer invalid'},json={'jsonrpc':'2.0','id':1,'method':'tools/list'})
        self.assertEqual(r.status_code,401)
        self.assertIn('/.well-known/oauth-protected-resource/admin/mcp',r.headers['www-authenticate'])
    async def test_docstore_request_exact_byte_boundary(self):
        """Accept the authenticated Docstore cap and reject one extra streamed byte."""
        prefix=b'{"jsonrpc":"2.0","id":1,"method":"ping","padding":"'
        suffix=b'"}'
        for size,status in ((domains.DOCSTORE_INPUT_BYTES,200),(domains.DOCSTORE_INPUT_BYTES+1,413)):
            with self.subTest(size=size):
                async def body():
                    yield prefix
                    remaining=size-len(prefix)-len(suffix)
                    while remaining:
                        chunk=min(remaining,65536)
                        yield b'x'*chunk
                        remaining-=chunk
                    yield suffix
                response=await self.client.post('/docstore/mcp',
                    headers={'Authorization':'Bearer synthetic-owner'},content=body())
                self.assertEqual(response.status_code,status)
                if status==200:self.assertEqual(response.json()['result'],{})

    async def test_other_domains_keep_original_input_limit(self):
        """Keep all non-Docstore routes, including hub, at 64,000 bytes."""
        prefix=b'{"jsonrpc":"2.0","id":1,"method":"ping","params":{"domain":"docstore","padding":"'
        suffix=b'"}}'
        for domain in ['hub']+[d for d in domains.DOMAINS if d!='docstore']:
            path='/mcp' if domain=='hub' else '/'+domain+'/mcp'
            for size,status in ((64000,200),(64001,413)):
                with self.subTest(domain=domain,size=size):
                    body=prefix+b'x'*(size-len(prefix)-len(suffix))+suffix
                    response=await self.client.post(path,
                        headers={'Authorization':'Bearer synthetic-owner'},content=body)
                    self.assertEqual(response.status_code,status)

    async def test_docstore_authentication_precedes_body_read(self):
        """Reject missing and invalid credentials without consuming a request body."""
        for headers in ({},{'Authorization':'Bearer invalid'}):
            with self.subTest(headers=headers):
                async def unread_body():
                    raise AssertionError('Unauthenticated request body was consumed')
                    yield b''
                response=await self.client.post('/docstore/mcp',headers=headers,content=unread_body())
                self.assertEqual(response.status_code,401)

    async def test_docstore_large_request_keeps_json_validation(self):
        """Retain JSON syntax/object checks under the larger authenticated route cap."""
        for body in (b' '*64001+b'{',b' '*64001+b'[]'):
            response=await self.client.post('/docstore/mcp',
                headers={'Authorization':'Bearer synthetic-owner'},content=body)
            self.assertEqual(response.status_code,400)

    async def test_agent_initial_surface_is_small(self):
        for domain in domains.DOMAINS:
            r=await self.rpc('/'+domain+'/mcp','tools/list')
            self.assertEqual(r.status_code,200)
            self.assertEqual(len(r.json()['result']['tools']),7 if domains.DOMAINS[domain].get('tool_exposure')=='full-native' else 5)
        root=await self.rpc('/mcp','tools/list')
        self.assertEqual(len(root.json()['result']['tools']),6)
    async def test_discovery_is_bounded_and_schemas_are_on_demand(self):
        r=await self.rpc('/n8n/mcp','tools/call',{'name':'discover','arguments':{'query':'read','limit':1}})
        data=r.json()['result']['structuredContent']
        self.assertEqual(data['processor'],'duckdb')
        self.assertEqual(len(data['tools']),1)
        self.assertNotIn('inputSchema',data['tools'][0])
        r=await self.rpc('/n8n/mcp','tools/call',{'name':'inspect','arguments':{'name':'n8n-read'}})
        self.assertIn('inputSchema',r.json()['result']['structuredContent'])
    async def test_domain_boundary_and_read_write_classification(self):
        r=await self.rpc('/n8n/mcp','tools/call',{'name':'read','arguments':{'name':'admin-read','arguments':{}}})
        self.assertEqual(r.status_code,404)
        r=await self.rpc('/n8n/mcp','tools/call',{'name':'read','arguments':{'name':'n8n-write','arguments':{}}})
        self.assertEqual(r.status_code,409)
        self.assertFalse(any(c[0]=='tools/call' for c in self.calls))
    async def test_authorized_execution_is_not_replayed(self):
        args={'name':'execute','arguments':{'name':'n8n-write','arguments':{},'confirmed':True,'request_id':'test-request-0000001'}}
        first=await self.rpc('/n8n/mcp','tools/call',args)
        second=await self.rpc('/n8n/mcp','tools/call',args)
        self.assertEqual(first.status_code,200);self.assertEqual(second.status_code,409)
        self.assertEqual(sum(c[0]=='tools/call' for c in self.calls),1)
    async def test_human_catalog_ignores_package_selection(self):
        self.user();app.SESSIONS[self.sid]['selected_domains']=['docstore']
        r=await self.client.get(self.prefix+'/api/tools')
        self.assertEqual(r.status_code,200)
        names={t['name'] for t in r.json()['tools']}
        self.assertIn('n8n-write',names);self.assertIn('admin-write',names)
        self.assertIn('think--thinking-first-principles',names)
        self.assertEqual(len(r.json()['coverage']),len(domains.DOMAINS))
    async def test_marketplace_cannot_modify_selection_without_csrf(self):
        self.user()
        r=await self.client.post(self.prefix+'/api/domains',json={'domains':['n8n']})
        self.assertEqual(r.status_code,403)
        r=await self.client.post(self.prefix+'/api/domains',headers={'Origin':app.ORIGIN,'X-CSRF-Token':'unit-csrf'},json={'domains':['n8n']})
        self.assertEqual(r.status_code,200)
        catalog=await self.client.get(self.prefix+'/api/tools')
        self.assertIn('admin-write',{t['name'] for t in catalog.json()['tools']})
    async def test_complete_think_method_and_controls(self):
        r=await self.rpc('/think/mcp','tools/call',{'name':'read','arguments':{'name':'think--thinking-first-principles','arguments':{'depth':'micro','scope':'conversation','output':'silent'}}})
        self.assertEqual(r.status_code,200)
        packet=r.json()['result']['structuredContent']
        if packet.get('truncated'):
            entry=domains.RESULTS[packet['result_uri'][9:]];packet=json.loads(entry['raw'])
        self.assertEqual(packet['selection']['depth'],'micro')
        self.assertGreater(len(packet['methodology']),500)
        self.assertGreater(len(packet['persistent_control']),500)
        self.assertTrue(packet['host_action_required'])
        self.assertFalse(packet['executed_by_remote_model'])
    def test_resources_cannot_escape_packaged_tree(self):
        with self.assertRaises(app.HTTPException):domains.resource({'access_token':'x'},'think','think://../../../anything.md')
    def test_one_package_contains_selected_servers_and_full_method_sources(self):
        with zipfile.ZipFile(io.BytesIO(domains.package_bytes(['n8n','think']))) as z:
            servers=json.loads(z.read('propria/mcp.json'))['mcpServers']
            self.assertEqual(set(servers),{'n8n','think'})
            self.assertEqual(servers['n8n']['url'],domains.BASE+'/n8n/mcp')
            names=z.namelist()
            self.assertTrue(any('/reflex/SKILL.md' in n for n in names))
            self.assertTrue(any('/workflows/references/plan.md' in n for n in names))
            self.assertFalse(any('.secrets' in n or n.endswith('.env') for n in names))
    def test_every_think_entry_has_unique_identity_and_preserved_source(self):
        self.assertEqual(len({x['id'] for x in domains.THINK}),len(domains.THINK))
        self.assertEqual(sum(x['kind']=='workflow' and x['id'].startswith('workflow-') for x in domains.THINK),6)
        for entry in domains.THINK:self.assertTrue((domains.LIBRARY/entry['path']).is_file())
    def test_duckdb_projection_does_not_remove_error_evidence(self):
        value={'content':[{'type':'text','text':'not JSON, an actual source excerpt'}],'isError':True}
        self.assertEqual(normalize(value),value)
        projected=domains.pack({'access_token':'fake'}, {'content':[{'type':'text','text':'{"error":"missing"}'}],'isError':True})
        self.assertTrue(projected['isError']);self.assertEqual(projected['structuredContent']['error'],'missing')

    async def test_court_card_route_and_initialize_use_existing_server(self):
        """Verify the existing hosted Family identity, selectable card and mobile URLs."""
        card=next(card for card in domains.domain_cards() if card['id']=='court')
        self.assertEqual(card['mcp_url'],domains.BASE+'/court/mcp')
        self.assertEqual(card['native_tools'],31)
        self.assertEqual(card['native_resources'],10)
        self.assertEqual(card['native_prompts'],2)
        self.assertEqual(card['mobile_url'],'https://family-court.tilapia-skilift.ts.net/')
        self.assertEqual(card['public_url'],'https://family-court.int.mitechconsult.com/')
        response=await self.rpc('/court/mcp','initialize')
        self.assertEqual(response.json()['result']['capabilities']['prompts'],{})
        self.assertTrue(self.calls[-1][2].endswith('/servers/0b85f64905be468ba477d75cb2a80323/mcp'))
        anonymous=await self.client.post('/court/mcp',json={'method':'initialize','id':1})
        self.assertEqual(anonymous.status_code,401)
        self.assertIn('/.well-known/oauth-protected-resource/court/mcp',anonymous.headers['www-authenticate'])
        metadata=await self.client.get('/.well-known/oauth-protected-resource/court/mcp')
        self.assertEqual(metadata.json()['resource'],card['mcp_url'])

    async def test_court_uses_host_audience_authorization_hooks_when_installed(self):
        """Bind caller exchange and protected-resource metadata to the selected audience."""
        from unittest.mock import AsyncMock
        exchange=AsyncMock(return_value='synthetic-owner')
        with patch.object(app,'gateway_access_token',exchange,create=True):
            response=await self.rpc('/court/mcp','tools/list')
        self.assertEqual(response.status_code,200)
        exchange.assert_awaited_once_with('court','synthetic-owner')
        issuer=domains.BASE+'/court'
        with patch.object(app,'gateway_authorization_servers',return_value=[issuer],create=True) as resolve:
            response=await self.client.get('/.well-known/oauth-protected-resource/court/mcp')
        self.assertEqual(response.json()['authorization_servers'],[issuer])
        resolve.assert_called_once_with('court')

    async def test_court_resources_preserve_native_metadata_and_pagination(self):
        """Retain ten native descriptors, envelope metadata and opaque native cursors."""
        response=await self.rpc('/court/mcp','resources/list',{'_meta':{'request':'kept'}})
        result=response.json()['result']
        self.assertEqual(result['_meta'],{'page':'preserved'})
        self.assertEqual(result['nextCursor'],'native-page-2')
        self.assertEqual(result['resources'][0],{'uri':'court://native/0','name':'Native 0','annotations':{'audience':['assistant']},'_meta':{'ui':{'resourceUri':'ui://court'}}})
        uris={entry['uri'] for entry in result['resources']}
        self.assertIn('skill://court',uris)
        self.assertIn('family://manifest.json',uris)
        self.assertIn('family://skills/family-court-toolkit/SKILL.md',uris)
        next_params={'cursor':result['nextCursor'],'_meta':{'request':'kept'}}
        second=await self.rpc('/court/mcp','resources/list',next_params)
        self.assertEqual(len(second.json()['result']['resources']),10)
        self.assertEqual(self.calls[-1][1],next_params)

    async def test_court_native_resource_reads_and_templates_are_unflattened(self):
        """Forward exact read/template params and preserve UI/resource metadata."""
        params={'uri':'ui://family-console','_meta':{'keep':'request'}}
        response=await self.rpc('/court/mcp','resources/read',params)
        result=response.json()['result']
        self.assertEqual(self.calls[-1][1],params)
        self.assertEqual(result['_meta'],{'native':'resource-result'})
        self.assertEqual(result['contents'][0]['mimeType'],'text/html')
        self.assertEqual(result['contents'][0]['annotations'],{'audience':['user']})
        self.assertEqual(result['contents'][0]['_meta']['ui']['csp']['connectDomains'],['https://example.invalid'])
        templates=await self.rpc('/court/mcp','resources/templates/list',{'cursor':'templates-next'})
        self.assertTrue(templates.json()['result']['resourceTemplates'][0]['_meta']['native'])
        self.assertEqual(self.calls[-1][1],{'cursor':'templates-next'})

    async def test_court_native_prompts_keep_arguments_messages_and_metadata(self):
        """Forward both native prompts and exact prompt arguments without projection."""
        response=await self.rpc('/court/mcp','prompts/list',{'cursor':'p1'})
        result=response.json()['result']
        self.assertEqual(len(result['prompts']),2)
        self.assertEqual(result['nextCursor'],'prompt-next')
        self.assertEqual(result['_meta'],{'page':'native'})
        params={'name':'court-prompt-0','arguments':{'topic':'unchanged'},'_meta':{'request':'preserved'}}
        response=await self.rpc('/court/mcp','prompts/get',params)
        result=response.json()['result']
        self.assertEqual(self.calls[-1][1],params)
        self.assertEqual(result['_meta']['arguments'],{'topic':'unchanged'})
        self.assertEqual(result['messages'][0]['content']['type'],'resource')
        self.assertEqual(result['messages'][0]['content']['resource']['text'],'Original')
        denied=await self.rpc('/n8n/mcp','prompts/get',params)
        self.assertEqual(denied.json()['error']['code'],-32601)

    async def test_court_discovery_exposes_mobile_and_preserves_inspection(self):
        """Return mobile discovery links and retain native schemas for explicit selection."""
        response=await self.rpc('/court/mcp','tools/call',{'name':'discover','arguments':{'query':'read'}})
        self.assertEqual(response.json()['result']['structuredContent']['mobile_url'],domains.DOMAINS['court']['mobile_url'])
        response=await self.rpc('/court/mcp','tools/call',{'name':'inspect','arguments':{'name':'court-read'}})
        self.assertIn('inputSchema',response.json()['result']['structuredContent'])
        response=await self.rpc('/court/mcp','tools/call',{'name':'read','arguments':{'name':'court-read'}})
        self.assertEqual(response.status_code,200)
        self.assertTrue(self.calls[-1][2].endswith('/servers/0b85f64905be468ba477d75cb2a80323/mcp'))

    async def test_packaged_family_sources_and_native_errors_fail_closed(self):
        """Read only manifest-listed source units and retain native read failures."""
        response=await self.rpc('/court/mcp','resources/read',{'uri':'family://skills/family-court-toolkit/SKILL.md'})
        self.assertEqual(response.json()['result']['contents'][0]['text'],domains.family_asset('skills/family-court-toolkit/SKILL.md').decode('utf-8'))
        hub=await self.rpc('/mcp','resources/read',{'uri':'family://skills/family-court-toolkit/SKILL.md'})
        self.assertEqual(hub.json()['result'],response.json()['result'])
        blocked=await self.rpc('/court/mcp','resources/read',{'uri':'family://../../app.py'})
        self.assertEqual(blocked.status_code,404)
        blocked=await self.rpc('/n8n/mcp','resources/read',{'uri':'family://manifest.json'})
        self.assertEqual(blocked.status_code,404)
        async def failed(value,method,params=None,endpoint=None):
            """Return authorization ping but fail native resource reads deterministically."""
            if method=='ping':return {}
            raise app.HTTPException(503,'Native unavailable')
        with patch.object(app,'mcp',side_effect=failed):
            response=await self.rpc('/court/mcp','resources/list')
        self.assertEqual(response.status_code,503)

    @unittest.skipUnless(domains.FAMILY_PRIVATE_LIBRARY.is_dir(),
        'server-side integration test: needs the private Family library mount (FAMILY_PRIVATE_LIBRARY), '
        'which never leaves the server and is absent from GitHub CI (owner, 2026-10-30)')
    def test_family_package_preserves_source_units_hashes_and_legacy_aliases(self):
        """Compare every exported source byte/hash and legacy alias with its manifest.

        Runs only where the private Family library is mounted (the tool-runner host), because the
        157 private content files are deliberately kept out of the repository.
        """
        import hashlib
        self.assertEqual(domains.FAMILY_MANIFEST['counts'],{'skill':36,'command':7,'agent':9,'resource':178})
        with zipfile.ZipFile(io.BytesIO(domains.package_bytes(['court']))) as bundle:
            self.assertEqual(json.loads(bundle.read('propria/mcp.json'))['mcpServers'],{'court':{'type':'streamable-http','url':domains.BASE+'/court/mcp'}})
            manifest=json.loads(bundle.read('propria/family-library-manifest.json'))
            for entry in manifest['files']:
                raw=bundle.read('propria/'+entry['path'])
                self.assertEqual(hashlib.sha256(raw).hexdigest(),entry['sha256'])
                self.assertEqual(len(raw),entry['bytes'])
            aliases=json.loads(bundle.read('propria/family-compatibility-aliases.json'))
            self.assertGreaterEqual(len(aliases),35)
            for alias in aliases:self.assertEqual(bundle.read('propria/'+alias['path']),bundle.read('propria/'+alias['source']))
            self.assertEqual(len(bundle.namelist()),len(set(bundle.namelist())))
            self.assertFalse(any('/mcp-app/' in path or '/custody-guide/draft/' in path or path.endswith('.env') or path.endswith('case.json') for path in bundle.namelist()))
        with zipfile.ZipFile(io.BytesIO(domains.package_bytes(['n8n']))) as bundle:
            self.assertNotIn('propria/family-library-manifest.json',bundle.namelist())

    def test_altered_family_source_is_rejected_before_delivery(self):
        """Reject a copied source with a mismatched hash before resource/export delivery."""
        entry={**domains.FAMILY_MANIFEST['files'][0],'sha256':'0'*64}
        with patch.object(domains,'FAMILY_MANIFEST',{'files':[entry]}):
            with self.assertRaises(app.HTTPException) as raised:domains.family_asset(entry['path'])
        self.assertEqual(raised.exception.status_code,503)

    async def test_platform_family_presentation_filter_is_separate_and_reversible(self):
        """Keep verified Family tools in Court and preserve the reversible presentation switch."""
        self.assertTrue(domains.DOMAINS['platform']['presentation_filter']['enabled'])
        async def combined(value,method,params=None,endpoint=None):
            """Return a mixed registered catalog without modifying any upstream binding."""
            return {'tools':[{'name':'platform-read'},{'name':'family-court-case-query'}]}
        with patch.object(app,'mcp',side_effect=combined):
            filtered=await domains.native_tools({'access_token':'test'},'platform')
            self.assertEqual([tool['name'] for tool in filtered],['platform-read'])
            with patch.dict(domains.DOMAINS['platform']['presentation_filter'],{'enabled':False}):
                all_tools=await domains.native_tools({'access_token':'test'},'platform')
            self.assertEqual(len(all_tools),2)

    async def test_vip_native_tools_keep_schemas_results_and_domain_routing(self):
        """Expose original VIP tools and forward their MCP results without projection."""
        for domain in ['court','docstore','search']:
            response=await self.rpc('/'+domain+'/mcp','tools/list')
            tools=response.json()['result']['tools']
            native=next(tool for tool in tools if tool['name']==domain+'-read')
            self.assertEqual(native['inputSchema'],{'type':'object','properties':{},'additionalProperties':False})
            self.assertIn(domain+'-write',{tool['name'] for tool in tools})
            response=await self.rpc('/'+domain+'/mcp','tools/call',{'name':domain+'-read','arguments':{}})
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json()['result'],{'content':[{'type':'text','text':json.dumps({'ok':True,'tool':domain+'-read'})}],'isError':False})
            self.assertTrue(self.calls[-1][2].endswith('/servers/'+domains.DOMAINS[domain]['server_id']+'/mcp'))
        response=await self.rpc('/court/mcp','tools/call',{'name':'docstore-read','arguments':{}})
        self.assertEqual(response.status_code,404)

    async def test_native_vip_writes_keep_native_permissions_and_optional_replay_protection(self):
        """Allow native writes directly and honor caller-selected replay protection."""
        response=await self.rpc('/court/mcp','tools/call',{'name':'court-write','arguments':{}})
        self.assertEqual(response.status_code,200)
        self.assertEqual(sum(method=='tools/call' for method,params,endpoint in self.calls),1)
        params={'name':'court-write','arguments':{},'_meta':{'com.mitechconsult.propria':{'confirmed':True,'request_id':'native-confirmation-0001'}}}
        response=await self.rpc('/court/mcp','tools/call',params)
        self.assertEqual(response.status_code,200)
        executed=sum(method=='tools/call' for method,params,endpoint in self.calls)
        response=await self.rpc('/court/mcp','tools/call',params)
        self.assertEqual(response.status_code,409)
        self.assertEqual(sum(method=='tools/call' for method,params,endpoint in self.calls),executed)
        response=await self.rpc('/court/mcp','tools/call',{'name':'court-read','arguments':{'invalid':True}})
        self.assertEqual(response.status_code,422)

    async def test_admin_service_names_are_in_short_descriptions_and_search_metadata(self):
        """Find hosted service names without claiming unregistered direct Tailscale controls."""
        response=await self.rpc('/admin/mcp','tools/list')
        for tool in response.json()['result']['tools']:
            for service in ['Coolify','Docker','Tailscale']:self.assertIn(service,tool['description'])
            self.assertTrue(tool['_meta']['com.mitechconsult.propria']['services'])
        response=await self.rpc('/admin/mcp','tools/call',{'name':'discover','arguments':{'query':'Tailscale'}})
        self.assertEqual(response.json()['result']['structuredContent']['total'],2)
        self.assertIn('direct Tailscale API controls are not registered',json.dumps(response.json()))
        from discovery_metadata import parse_frontmatter
        skill=parse_frontmatter(domains.skill('admin'))
        self.assertIn('Coolify',skill['description'])
        self.assertIn('Tailscale',skill['description'])
        self.assertTrue(skill['metadata']['managed-applications'])
        self.assertEqual(next(card for card in domains.domain_cards() if card['id']=='court')['priority'],'vip')


    async def test_docstore_vip_exposes_every_existing_operation_schema(self):
        """Keep all 58 original operations directly discoverable through authorized query access."""
        core=[{'name':'docstore-'+name,'description':'Original entry','inputSchema':{'type':'object','properties':{}},'annotations':{'readOnlyHint':name!='query'}} for name in ['health','search','get','capabilities','query']]
        async def source(value,method,params=None,endpoint=None):
            self.calls.append((method,params,endpoint))
            if method=='tools/list':return {'tools':core}
            if method=='tools/call':return {'content':[{'type':'text','text':json.dumps(params)}],'isError':False,'_meta':{'native':'preserved'}}
            return {}
        with patch.object(app,'mcp',side_effect=source):
            response=await self.rpc('/docstore/mcp','tools/list')
            tools=response.json()['result']['tools'];by_name={tool['name']:tool for tool in tools}
            self.assertEqual(len(tools),64)
            self.assertEqual(len(domains.DOCSTORE_CATALOG['operations']),58)
            for operation in domains.DOCSTORE_CATALOG['operations']:
                name=operation['operation'].replace('_','-')
                self.assertIn(name,by_name)
                if name not in {tool['name'] for tool in core}:
                    self.assertEqual(by_name[name]['inputSchema'],operation['input_schema'])
                    self.assertEqual(by_name[name]['annotations']['readOnlyHint'],operation['read_only'])
            response=await self.rpc('/docstore/mcp','tools/call',{'name':'docstore-project-sources','arguments':{}})
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json()['result']['_meta'],{'native':'preserved'})
            self.assertEqual(self.calls[-1][1],{'name':'docstore-query','arguments':{'operation':'docstore_project_sources','arguments':{},'mode':'read'}})
            self.user()
            human=await self.client.get(self.prefix+'/api/tools')
            self.assertIn('docstore-project-sources',{tool['name'] for tool in human.json()['tools']})
            human=await self.client.post(self.prefix+'/api/run',headers={'Origin':app.ORIGIN,'X-CSRF-Token':'unit-csrf'},json={'name':'docstore-project-sources','arguments':{},'request_id':'human-docstore-read-0001'})
            self.assertEqual(human.status_code,200,human.text)
            self.assertEqual(self.calls[-1][1],{'name':'docstore-query','arguments':{'operation':'docstore_project_sources','arguments':{},'mode':'read'}})


    async def test_docstore_named_writes_keep_original_query_contract(self):
        """Forward named writes to the existing API without inventing approval parameters."""
        core=[{'name':'docstore-'+name,'description':'Original entry','inputSchema':{'type':'object','properties':{}},'annotations':{'readOnlyHint':name!='query'}} for name in ['health','search','get','capabilities','query']]
        async def source(value,method,params=None,endpoint=None):
            self.calls.append((method,params,endpoint))
            if method=='tools/list':return {'tools':core}
            if method=='tools/call':return {'content':[{'type':'text','text':'{}'}],'isError':False}
            return {}
        with patch.object(app,'mcp',side_effect=source):
            args={'files':[],'plan_id':'exact-reviewed-plan'}
            response=await self.rpc('/docstore/mcp','tools/call',{'name':'docstore-source-apply','arguments':args})
            self.assertEqual(response.status_code,200)
            self.assertEqual(sum(method=='tools/call' for method,params,endpoint in self.calls),1)
            response=await self.rpc('/docstore/mcp','tools/call',{'name':'execute','arguments':{'name':'docstore-source-apply','arguments':args}})
            self.assertEqual(response.status_code,200)
            self.assertEqual(self.calls[-1][1],{'name':'docstore-query','arguments':{'operation':'docstore_source_apply','arguments':args,'mode':'write'}})


if __name__=='__main__':unittest.main()
