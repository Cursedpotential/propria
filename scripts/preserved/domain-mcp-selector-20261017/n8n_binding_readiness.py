"""Read actual n8n credential metadata and reconciliation node bindings without revealing secrets.
Inputs: authorized gateway and exact existing workflow ID. Outputs: names, types and placeholder flags.
Effects: read-only metadata requests; no workflow activation or credential creation.
"""
import asyncio,importlib.util,json,sys,time
from pathlib import Path
ROOT=Path(__file__).parent;sys.path.insert(0,str(ROOT/'modules/tool-runner'))
import app,domains
from response_projection import normalize
spec=importlib.util.spec_from_file_location('catalog',r'E:\AI_Workspace\plugins\plugins\propria-toolbox\scripts\generate_catalog.py')
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)

def records(value,predicate):
    output=[]
    def visit(item):
        if isinstance(item,dict):
            if predicate(item):output.append(item)
            for v in item.values():visit(v)
        elif isinstance(item,list):
            for v in item:visit(v)
    visit(value)
    return output

async def main():
    identity={'access_token':c.cf_token(),'expires':time.time()+3600,'refresh_lock':asyncio.Lock()}
    async def call(name,args):
        return normalize(await app.mcp(identity,'tools/call',{'name':name,'arguments':args},endpoint=domains.target('n8n')))
    for kind in ['httpHeaderAuth','smtp']:
        value=await call('n8n-list-credentials',{'type':kind,'limit':100})
        entries=records(value,lambda x:'id' in x and 'name' in x and 'type' in x)
        print(json.dumps({'credential_type':kind,'actual_credentials':[{'name':x['name'],'type':x['type']} for x in entries],'response_fields':list(value) if isinstance(value,dict) else [],'error':value.get('isError',value.get('error')) if isinstance(value,dict) else None}),flush=True)
    value=await call('n8n-get-workflow-details',{'workflowId':'BORSjvRVDfP7CQQG','detailLevel':'full'})
    candidates=records(value,lambda x:isinstance(x.get('nodes'),list))
    if not candidates:print(json.dumps({'workflow_details_unavailable':True,'fields':list(value)}));return
    workflow=candidates[0]
    refs=[{'node':node['name'],'type':kind,'name':binding.get('name'),'placeholder':binding.get('id')=='REPLACE_ME'} for node in workflow['nodes'] for kind,binding in node.get('credentials',{}).items()]
    print(json.dumps({'workflow_id':workflow.get('id'),'active':workflow.get('active'),'credential_bindings':refs}),flush=True)
if __name__=='__main__':asyncio.run(main())
