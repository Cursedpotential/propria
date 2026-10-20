"""Synthetic acceptance fixture for the real helper; never imported by production.

Inputs: a temporary root and marked test identity. Outputs: a local ASGI app backed
by deterministic native-tool doubles. Native services are not contacted. Tests and
cold-agent receipts must explicitly report this fixture boundary.
"""
import asyncio, copy, importlib.util, json, sys, time, types, uuid
from pathlib import Path
from unittest.mock import patch
from starlette.applications import Starlette
from starlette.routing import Route, Mount
from starlette.staticfiles import StaticFiles
from starlette.responses import JSONResponse
from starlette.exceptions import HTTPException
from docstore_helper import validate

MEM_SCHEMA={'type':'object','properties':{'payload':{'type':'object','properties':{
 'kind':{'type':'string','enum':['observation','decision','fact']},'claim':{'type':'string','minLength':11,'maxLength':599},
 'evidence':{'type':'string','minLength':1},'agent':{'type':'string','minLength':1},
 'scope':{'type':'string','default':'propria/helper-tests'},'detail':{'type':['string','null']},
 'confidence':{'type':['number','null'],'minimum':0,'maximum':1}},
 'required':['kind','claim','evidence','agent'],'additionalProperties':False}},'required':['payload'],'additionalProperties':False}
RECALL={'type':'object','properties':{'query':{'type':'string'},'scope':{'type':'string'},'limit':{'type':'integer'}},'required':['query'],'additionalProperties':False}


def make_fixture(root):
    """Install actual helper routes and invoke code on an authenticated local fixture host."""
    rows=[{'operation':'docstore_memory_remember','group':'memory','description':'Create one scoped memory. Required payload: kind, claim, evidence, agent.','read_only':False,'input_schema':MEM_SCHEMA},
          {'operation':'docstore_memory_recall','group':'memory','description':'Recall saved memories by query and scope.','read_only':True,'input_schema':RECALL},
          {'operation':'docstore_index_plan','group':'index','description':'Plan indexing for selected source paths without changing data.','read_only':True,
           'input_schema':{'type':'object','properties':{'paths':{'type':'array','items':{'type':'string'}}},'required':['paths'],'additionalProperties':False}},
          {'operation':'docstore_submit_note','group':'governance','description':'Submit user-written note content and reference to the selected source.','read_only':False,
           'input_schema':{'type':'object','properties':{'text':{'type':'string'},'source':{'type':'string'}},'required':['text','source'],'additionalProperties':False}}]
    state={'rows':rows,'records':[],'calls':[],'fail_group':None,'fail_schema':None,'recall_fail':False,'deny':False}
    host=types.ModuleType('app');domains=types.ModuleType('domains')
    value={'access_token':'fixture-owner','csrf':'fixture-csrf','tools':{},'used_ids':set(),'run_lock':asyncio.Lock()}
    async def mcp(v,method,params=None,endpoint=None):
        state['calls'].append((method,params))
        if v.get('access_token')!='fixture-owner' or state['deny']:raise HTTPException(401,'Not authorized')
        if method=='ping':return {}
        params=params or {};name=params.get('name');args=params.get('arguments',{})
        if name=='docstore-capabilities':
            if args.get('operation'):
                if args['operation']==state['fail_schema']:raise HTTPException(503,'Metadata unavailable')
                row=next((r for r in rows if r['operation']==args['operation']),None)
                if row is None:raise HTTPException(404,'Unknown operation')
                return {**copy.deepcopy(row),'invoke':'docstore_query','read_actions':[]}
            if args.get('group'):
                if args['group']==state['fail_group']:raise HTTPException(503,'Group offline')
                return {'group':args['group'],'operations':[copy.deepcopy(r) for r in rows if r['group']==args['group']]}
            return {'groups':['memory','index','governance'],'operation_count':len(rows)}
        if name=='docstore-query':
            row=next((r for r in rows if r['operation']==args['operation']),None)
            if not row:raise HTTPException(404,'Unknown operation')
            validate(row['input_schema'],args['arguments'])
            if not row['read_only'] and args['mode']!='write':raise HTTPException(409,'Native write gate')
            if row['operation']=='docstore_memory_remember':
                p=args['arguments']['payload'];record={'id':'memory:'+uuid.uuid4().hex,**p};state['records'].append(record)
                return {'outcome':'written','id':record['id']}
            if row['operation']=='docstore_memory_recall':
                if state['recall_fail']:raise HTTPException(503,'Recall unavailable')
                return {'results':[r for r in state['records'] if args['arguments']['query'] in r['claim']]}
            if row['operation']=='docstore_submit_note':state['records'].append(args['arguments']);return {'accepted':True,'status':'queued'}
            return {'planned_paths':args['arguments']['paths'],'written':False}
        raise HTTPException(404,'Unknown native call')
    def session(request):
        if request.headers.get('authorization')!='Bearer fixture-owner':raise HTTPException(401,'Sign in')
        return value
    def csrf(request,v):
        if request.headers.get('x-csrf-token')!=v['csrf']:raise HTTPException(403,'CSRF check failed')
    async def native(v,d):
        await mcp(v,'ping')
        return [{'name':n,'description':n,'inputSchema':{'type':'object','properties':{}},'_domain':d,'annotations':{'readOnlyHint':True}} for n in ('docstore-capabilities','docstore-query')]
    async def invoke(v,d,n,a,read_only=False,confirmed=False):raise HTTPException(404,'Not a fixture operation')
    async def complete(v):return {'tools':await domains.native_tools(v,'docstore'),'coverage':[{'domain':'docstore','state':'loaded'}]}
    async def run(request):
        v=session(request);csrf(request,v);p=await request.json();rid=p.get('request_id')
        if not isinstance(rid,str) or not 16<=len(rid)<=100:raise HTTPException(400,'Request ID required')
        if rid in v['used_ids']:raise HTTPException(409,'Duplicate request')
        tool=v['tools'].get(p.get('name'))
        if not tool:raise HTTPException(400,'Choose a loaded tool')
        validate(tool['inputSchema'],p['arguments'])
        if tool.get('annotations',{}).get('readOnlyHint') is not True and p.get('confirmed') is not True:raise HTTPException(409,'Confirm writes')
        v['used_ids'].add(rid)
        result=await domains.invoke(v,'docstore',p['name'],p['arguments'],confirmed=p.get('confirmed',False))
        from docstore_helper import unpack
        return JSONResponse({'tool':p['name'],'result':unpack(result),'is_error':result.get('isError',False),'elapsed_ms':1})
    async def me(request):return JSONResponse({'name':'Acceptance fixture','csrf':session(request)['csrf']})
    async def error(request,exc):return JSONResponse({'error':exc.detail},status_code=exc.status_code)
    host.app=Starlette(routes=[Route('/runner/api/session',me),Route('/runner/api/run',run,methods=['POST']),Mount('/runner/static',app=StaticFiles(directory=Path(__file__).parent/'static'))],exception_handlers={HTTPException:error})
    host.PREFIX='/runner';host.mcp=mcp;host.session=session;host.check_csrf=csrf
    domains.native_tools=native;domains.invoke=invoke;domains.complete_catalog=complete;domains.skill=lambda d:'Domain instructions';domains.target=lambda d:'fixture://'+d;domains.BASE='http://test'
    spec=importlib.util.spec_from_file_location('fixture_helper_bootstrap',Path(__file__).parent/'helper_bootstrap.py')
    module=importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules,{'app':host,'domains':domains}):spec.loader.exec_module(module)
    helper=domains._docstore_helper
    helper.targets={'fixture-device':{'id':'fixture-device','label':'Acceptance fixture device','transport':'local','roots':[str(root)]}}
    return host.app,helper,state,value,domains
