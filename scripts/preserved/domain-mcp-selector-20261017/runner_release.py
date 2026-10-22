"""Inspect or release only the existing Propria runner through the authorized admin domain.
Inputs: --inspect, --repoint, --deploy, or --deployment ID. Outputs: redacted release metadata.
Effects: explicit Coolify lifecycle calls only; never starts containers outside Coolify.
"""
import asyncio,importlib.util,json,sys,time
from pathlib import Path
ROOT=Path(__file__).parent
sys.path.insert(0,str(ROOT/'modules/tool-runner'))
import app,domains
spec=importlib.util.spec_from_file_location('existing_catalog',r'E:\AI_Workspace\plugins\plugins\propria-toolbox\scripts\generate_catalog.py')
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
APP='bd12dh0rta210otkr98xlxuv'
BRANCH='codex/domain-mcp-selector-20261017'

def unwrap(data):
    """Decode native MCP text without printing secrets or complete application configuration."""
    for _ in range(5):
        if not isinstance(data,dict):break
        if data.get('isError') or data.get('is_error'):raise RuntimeError('Administrative tool rejected the request')
        if isinstance(data.get('structuredContent'),dict):data=data['structuredContent'];continue
        if isinstance(data.get('content'),list):
            text='\n'.join(x.get('text','') for x in data['content'] if x.get('type')=='text')
            try:data=json.loads(text);continue
            except ValueError:break
        if isinstance(data.get('text'),str):
            try:data=json.loads(data['text']);continue
            except ValueError:break
        break
    return data

async def main():
    """Re-read exact application identity before any release mutation; preserve existing auth and deployment guards."""
    identity={'access_token':c.cf_token(),'expires':time.time()+3600,'refresh_lock':asyncio.Lock()}
    async def tool(name,arguments):
        result=await app.mcp(identity,'tools/call',{'name':name,'arguments':arguments},endpoint=domains.target('admin'))
        return unwrap(result)
    record=await tool('coolify-write-get-application',{'uuid':APP})
    if record.get('uuid')!=APP or record.get('name')!='propria-tool-runner' or record.get('git_repository')!='Cursedpotential/propria':raise RuntimeError('Application identity did not verify')
    print(json.dumps({'app':record['name'],'uuid':APP,'branch':record['git_branch'],'status':record['status'],'base':record['base_directory'],'compose':record['docker_compose_location']}),flush=True)
    if '--repoint' in sys.argv:
        result=await tool('coolify-write-update-application',{'uuid':APP,'git_branch':BRANCH,'description':'Propria domain MCP hub: progressive agent endpoints, full human runner and one-package connection marketplace.','confirm':True})
        print(json.dumps(result),flush=True)
    elif '--deploy' in sys.argv:
        if record['git_branch']!=BRANCH:raise RuntimeError('Refusing to deploy an unexpected branch')
        result=await tool('coolify-write-deploy-application',{'uuid':APP,'force':False})
        print(json.dumps(result),flush=True)
    elif '--deployment' in sys.argv:
        identifier=sys.argv[sys.argv.index('--deployment')+1]
        result=await tool('coolify-write-get-deployment',{'deployment_uuid':identifier})
        print(json.dumps({k:result.get(k) for k in ('deployment_uuid','status','error_lines','last_lines')}),flush=True)

if __name__=='__main__':asyncio.run(main())
