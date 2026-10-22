"""Verify published domain endpoints with read-only authenticated requests and no credential output.
Inputs: existing owner connection, committed domain registry. Outputs: compact acceptance receipt.
Effects: MCP metadata and n8n workflow-list reads only; no workflow, database or memory mutations.
"""
import asyncio,importlib.util,json,sys,time
from pathlib import Path
import httpx
ROOT=Path(__file__).parent
sys.path.insert(0,str(ROOT/'modules/tool-runner'))
import app,domains
spec=importlib.util.spec_from_file_location('catalog',r'E:\AI_Workspace\plugins\plugins\propria-toolbox\scripts\generate_catalog.py')
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)

async def main():
    """Check short URL auth boundaries, bounded discovery, a real native read, and the complete human backend catalog."""
    token=c.cf_token();base=domains.BASE
    records=[]
    async with httpx.AsyncClient(timeout=90,follow_redirects=False) as client:
        async def rpc(path,method,params=None,authenticated=True):
            response=await client.post(base+path,headers={'Authorization':'Bearer '+token} if authenticated else {},json={'jsonrpc':'2.0','id':1,'method':method,'params':params or {}})
            data=response.json()
            return response,data
        for path in ['/runner/','/runner/static/connections.js','/runner/static/connections.css']:
            response=await client.get(base+path)
            records.append({'path':path,'http':response.status_code})
        for d in domains.DOMAINS:
            path='/'+d+'/mcp'
            response,_=await rpc(path,'initialize',authenticated=False)
            meta=await client.get(base+'/.well-known/oauth-protected-resource'+path)
            authenticated,data=await rpc(path,'tools/list')
            tools=data.get('result',{}).get('tools',[])
            records.append({'domain':d,'unauthenticated_http':response.status_code,'challenge':bool(response.headers.get('www-authenticate')),'metadata_http':meta.status_code,'resource_matches':meta.status_code==200 and meta.json().get('resource')==base+path,'authenticated_http':authenticated.status_code,'initial_tools':len(tools),'native_schemas_exposed':any(t.get('name','').startswith(('n8n-','coolify-','think--','octopoda-')) for t in tools)})
        response,data=await rpc('/mcp','tools/list')
        records.append({'domain':'hub','http':response.status_code,'initial_tools':len(data.get('result',{}).get('tools',[]))})
        response,data=await rpc('/n8n/mcp','tools/call',{'name':'discover','arguments':{'query':'search-workflows','limit':1}})
        payload=data.get('result',{}).get('structuredContent',{})
        records.append({'check':'n8n_discovery','http':response.status_code,'processor':payload.get('processor'),'matches':payload.get('total'),'schemas_in_summary':any('inputSchema' in t for t in payload.get('tools',[]))})
        response,data=await rpc('/n8n/mcp','tools/call',{'name':'read','arguments':{'name':'n8n-search-workflows','arguments':{'limit':1}}})
        result=data.get('result',{});payload=result.get('structuredContent',{})
        records.append({'check':'real_n8n_read','http':response.status_code,'is_error':result.get('isError'),'result_keys':list(payload) if isinstance(payload,dict) else [],'contains_workflow_data':'Proffer' in json.dumps(payload) or 'workflows' in payload})
    identity={'access_token':token,'expires':time.time()+3600,'refresh_lock':asyncio.Lock()}
    catalog=await domains.complete_catalog(identity)
    records.append({'check':'complete_human_backend','tools':len(catalog['tools']),'think_entries':sum(t['name'].startswith('think--') for t in catalog['tools']),'octopoda':sum(t['name'].startswith('octopoda-') for t in catalog['tools']),'coverage':catalog['coverage']})
    receipt={'verified_at':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'checks':records}
    (ROOT/'domain-live-receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    for row in records:print(json.dumps(row),flush=True)

if __name__=='__main__':asyncio.run(main())
