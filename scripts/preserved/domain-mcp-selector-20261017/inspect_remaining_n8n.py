"""Inspect only the remaining workflow credential and deployment prerequisites.
Inputs: established authorized Propria gateway and known integration identities.
Outputs: exact requested tool schemas and redacted app metadata only.
Effects: metadata reads; never changes credentials, memory, workflows or deployments.
"""
import asyncio,importlib.util,json,sys,time
from pathlib import Path
ROOT=Path(__file__).parent;sys.path.insert(0,str(ROOT/'modules/tool-runner'))
import app,domains
from response_projection import normalize
spec=importlib.util.spec_from_file_location('catalog',r'E:\AI_Workspace\plugins\plugins\propria-toolbox\scripts\generate_catalog.py')
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
async def main():
    value={'access_token':c.cf_token(),'expires':time.time()+3600,'refresh_lock':asyncio.Lock()}
    names={'n8n-list-credentials','n8n-get-workflow-details'}
    tools=await domains.native_tools(value,'n8n')
    print(json.dumps({'schemas':[{'name':t['name'],'input':t['inputSchema'],'annotations':t.get('annotations')} for t in tools if t['name'] in names]}),flush=True)
    for uuid in ['rz41wqhpjfh1rj796ixvjhfs','xjbuo6drbwjfby75lalk8bk7']:
        data=normalize(await app.mcp(value,'tools/call',{'name':'coolify-write-get-application','arguments':{'uuid':uuid}},endpoint=domains.target('admin')))
        print(json.dumps({'application':{k:data.get(k) for k in ('uuid','name','status','git_branch','git_repository','base_directory','docker_compose_location')},'contract_keys':list(data) if not data.get('uuid') else []}),flush=True)
if __name__=='__main__':asyncio.run(main())
