"""Inspect authorized integration readiness without running writes or exposing credentials.
Inputs: existing Propria domain registry and approved catalog connection.
Outputs: native tool names, memory operation availability and local route health.
Effects: read-only MCP/schema and health requests; no workflow activation or memory changes.
"""
import asyncio,importlib.util,json,sys,time
from pathlib import Path
import httpx
ROOT=Path(__file__).parent
sys.path.insert(0,str(ROOT/'modules/tool-runner'))
import app,domains
spec=importlib.util.spec_from_file_location('catalog',r'E:\AI_Workspace\plugins\plugins\propria-toolbox\scripts\generate_catalog.py')
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)

def unwrap(value):
    for _ in range(6):
        if not isinstance(value,dict):return value
        if value.get('isError') or value.get('is_error'):return {'error':'native call failed'}
        if isinstance(value.get('structuredContent'),dict):value=value['structuredContent'];continue
        text=value.get('text')
        if not text and isinstance(value.get('content'),list):text='\n'.join(v.get('text','') for v in value['content'] if v.get('type')=='text')
        if isinstance(text,str):
            try:value=json.loads(text);continue
            except ValueError:return {'text_preview':text[:300]}
        return value
    return value

async def main():
    identity={'access_token':c.cf_token(),'expires':time.time()+3600,'refresh_lock':asyncio.Lock()}
    for domain in ('docstore','search','storage'):
        tools=await domains.native_tools(identity,domain)
        print(json.dumps({'domain':domain,'tools':[t['name'] for t in tools]}),flush=True)
    for domain,name,args in [('docstore','docstore-capabilities',{'group':'memory'}),('search','memsearch-status',{'probe_embedding':False})]:
        try:
            value=unwrap(await app.mcp(identity,'tools/call',{'name':name,'arguments':args},endpoint=domains.target(domain)))
            print(json.dumps({'check':name,'result':value},ensure_ascii=False)[:6500],flush=True)
        except Exception as e:print(json.dumps({'check':name,'error':type(e).__name__}),flush=True)
    async with httpx.AsyncClient(timeout=8,follow_redirects=False) as client:
        for label,url in [('review_api','http://100.72.169.40:8000/v1/knowledge-reconcile/reviews'),('superindex_health','http://100.91.190.107:8765/health')]:
            try:
                response=await client.get(url)
                print(json.dumps({'check':label,'http':response.status_code}),flush=True)
            except Exception as e:print(json.dumps({'check':label,'error':type(e).__name__}),flush=True)
if __name__=='__main__':asyncio.run(main())
