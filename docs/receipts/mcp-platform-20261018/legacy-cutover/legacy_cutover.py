"""Remove verified domain replacements from the legacy Propria connection.

Inputs: existing authenticated registry, approved domain configuration, and an
explicit --apply flag. Outputs: a nonsecret plan and before/after receipt. Effects:
only legacy virtual-server memberships change; native tools, domain servers,
authentication, service configuration and stored data are never removed.
"""
import argparse
import asyncio
import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0,r'E:\AI_Workspace\Projects\Propria\.runtime\gateway-auth-20261015')
from access import context, cf
sys.path.insert(0,r'E:\AI_Workspace\Projects\Propria\_worktrees\mcp-corrections-20261018\modules\tool-runner')
import app
import domains
import httpx

LEGACY='320572d2bdd440f3ac61c8b64418d7b3'
BASE='https://mcp.mitechconsult.com'
OUT=Path(__file__).parent
PROBES={
    'admin':[('coolify-write-get-infrastructure-overview',{})],
    'docstore':[('docstore-health',{})],
    'storage':[('docs-info',{}),('mem-info',{})],
    'n8n':[('n8n-search-workflows',{'limit':1})],
    'platform':[('llm-probes-tracked-models',{})],
}


def digest(value):
    """Hash canonical JSON for comparison without exposing sensitive settings."""
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def save(name,value):
    """Write a new local audit receipt and refuse to overwrite a different record."""
    path=OUT/name
    raw=(json.dumps(value,indent=2,ensure_ascii=False)+'\n').encode()
    if path.exists():
        if path.read_bytes()!=raw:raise RuntimeError('Receipt already exists: '+name)
    else:
        with path.open('xb') as stream:stream.write(raw)
    assert path.read_bytes()==raw


async def rpc(client,domain,method,params=None):
    """Call the exact replacement URL; never send probes through the legacy plugin."""
    response=await client.post(BASE+domains.DOMAINS[domain]['path'],headers={
        'Authorization':'Bearer '+cf['CF_MCP_CLIENT_TOKEN'],
        'Accept':'application/json, text/event-stream'},json={
        'jsonrpc':'2.0','id':time.time_ns(),'method':method,'params':params or {}})
    response.raise_for_status()
    value=response.json()
    if 'error' in value:raise RuntimeError('Replacement protocol failure: '+domain+'/'+method)
    return value['result']


async def discover(client,domain):
    """Read every native-tool summary page through a selected replacement endpoint."""
    found={};offset=0
    while True:
        result=await rpc(client,domain,'tools/call',{'name':'discover','arguments':{
            'query':'','offset':offset,'limit':10}})
        data=await unpack(client,domain,result)
        if result.get('isError'):raise RuntimeError('Replacement discovery failed: '+domain)
        found.update({tool['name']:tool for tool in data['tools']})
        offset=data.get('next_offset')
        if offset is None:break
    return found


async def unpack(client,domain,result):
    """Expand bounded responses through the same authenticated domain endpoint."""
    if result.get('isError'):raise RuntimeError('Replacement tool returned an error: '+domain)
    data=result['structuredContent']
    if not data.get('truncated'):return data
    uri=data['result_uri'];offset=0;chunks=[]
    while True:
        page=await rpc(client,domain,'tools/call',{'name':'resource','arguments':{
            'uri':uri,'offset':offset,'limit':4000}})
        if page.get('isError'):raise RuntimeError('Replacement result expansion failed: '+domain)
        part=page['structuredContent']
        assert not part.get('truncated'),'Result slice unexpectedly exceeds response bound.'
        chunks.append(part['text'])
        offset=part.get('next_offset')
        if offset is None:break
    raw=''.join(chunks)
    assert len(raw)==data['original_characters']
    return json.loads(raw)


async def read_probe(client,domain,name,args):
    """Verify a read with one bounded retry for an intermittent upstream failure."""
    for attempt in range(1,3):
        result=await rpc(client,domain,'tools/call',{'name':'read','arguments':{
            'name':name,'arguments':args}})
        if not result.get('isError'):
            return {'tool':name,'success':True,'attempts':attempt,'result_digest':digest(result)}
    raise RuntimeError('Replacement read failed twice: '+domain+'/'+name)


async def main(apply=False):
    """Verify replacement schemas and reads, then contract only verified legacy sets.

    Mutations require --apply and a still-matching plan. Unclassified tools and
    settings remain. Four memsearch tools stay pending their read-only metadata
    correction; their replacement is not marked accepted by this operation.
    """
    before=context('/servers/'+LEGACY)
    assert before['id']==LEGACY and before['name']=='propria'
    registry=context('/tools?limit=0');by_name={tool['name']:tool['id'] for tool in registry}
    by_id={tool['id']:tool for tool in registry}
    legacy_ids={by_name.get(value,value) for value in before['associatedTools']}
    assert len(legacy_ids)==130,'Legacy catalog changed; inspect rather than guessing.'
    removed=set();groups=[]
    protected=['id','name','enabled','oauthEnabled','oauthConfig','visibility','teamId','ownerEmail']
    protected_hash=digest({key:before.get(key) for key in protected})
    value={'access_token':cf['CF_MCP_CLIENT_TOKEN'],'expires':time.time()+3600,
           'refresh_lock':asyncio.Lock()}
    async with httpx.AsyncClient(timeout=60) as client:
        for domain,probes in PROBES.items():
            authorized=await domains.native_tools(value,domain)
            native={tool['name']:tool for tool in authorized}
            candidate={by_name[name] for name in native if name in by_name}&legacy_ids
            assert candidate and not (candidate&removed)
            available=await discover(client,domain)
            assert {by_id[identifier]['name'] for identifier in candidate}<=set(available)
            gate=asyncio.Semaphore(4)
            async def verify_schema(identifier):
                async with gate:
                    name=by_id[identifier]['name']
                    inspected=await rpc(client,domain,'tools/call',{'name':'inspect','arguments':{'name':name}})
                    replacement=await unpack(client,domain,inspected)
                    assert not inspected.get('isError')
                    assert all(replacement.get(key)==native[name].get(key)
                               for key in ['name','inputSchema','outputSchema','annotations']),name
            await asyncio.gather(*(verify_schema(identifier) for identifier in sorted(candidate)))
            read_receipts=[]
            for name,args in probes:
                assert (native[name].get('annotations') or {}).get('readOnlyHint') is True
                read_receipts.append(await read_probe(client,domain,name,args))
            row={'domain':domain,'replacement_url':BASE+domains.DOMAINS[domain]['path'],
                 'schema_parity_count':len(candidate),'read_checks':read_receipts,
                 'removed_tools':[{'id':identifier,'name':by_id[identifier]['name']} for identifier in sorted(candidate)]}
            groups.append(row);removed|=candidate
            print(json.dumps({'verified_domain':domain,'tools_ready_for_legacy_removal':len(candidate)}),flush=True)
        family=context('/servers/'+domains.DOMAINS['court']['server_id'])
        def memberships(record,key):return set(record.get(key,[]))
        resource_remove=memberships(before,'associatedResources')&memberships(family,'associatedResources')
        prompt_remove=memberships(before,'associatedPrompts')&memberships(family,'associatedPrompts')
        family_resources=await rpc(client,'court','resources/list')
        family_prompts=await rpc(client,'court','prompts/list')
        assert len(family_resources['resources'])>=243 and len(family_prompts['prompts'])==2
        assert len(resource_remove)==10 and len(prompt_remove)==2
        kept=legacy_ids-removed
        kept_names=sorted(by_id[identifier]['name'] for identifier in kept)
        assert len(removed)==125 and kept_names==[
            'memsearch-expand','memsearch-recall','memsearch-search','memsearch-status','propria-runner-open-runner']
        plan={'legacy_server_id':LEGACY,'legacy_tool_count_before':len(legacy_ids),
              'legacy_tool_count_after':len(kept),'verified_tools_to_remove':len(removed),
              'retained_tools':kept_names,'groups':groups,
              'family_resources_to_remove':sorted(resource_remove),'family_prompts_to_remove':sorted(prompt_remove),
              'retained_reason':'memsearch read-only annotations are absent; finish that domain cutover before retirement.',
              'protected_settings_digest':protected_hash,'services_or_native_tools_deleted':False}
        save('legacy-cutover-plan.json',plan)
        if not apply:
            print(json.dumps({'plan_saved':True,'apply':False,'legacy_tools_unchanged':130}));return
        latest=context('/servers/'+LEGACY)
        assert {by_name.get(x,x) for x in latest['associatedTools']}==legacy_ids
        assert memberships(latest,'associatedResources')==memberships(before,'associatedResources')
        assert memberships(latest,'associatedPrompts')==memberships(before,'associatedPrompts')
        assert digest({key:latest.get(key) for key in protected})==protected_hash
        changes={'associatedTools':sorted(kept),
                 'associatedResources':sorted(memberships(before,'associatedResources')-resource_remove),
                 'associatedPrompts':sorted(memberships(before,'associatedPrompts')-prompt_remove)}
        save('legacy-cutover-before-memberships.json',{
            key:before.get(key) for key in ['id','name','associatedTools','associatedResources','associatedPrompts']})
        context('/servers/'+LEGACY,changes,'PUT')
        after=context('/servers/'+LEGACY)
        assert {by_name.get(x,x) for x in after['associatedTools']}==kept
        assert all(memberships(after,key)==set(changes[key]) for key in ['associatedResources','associatedPrompts'])
        assert digest({key:after.get(key) for key in protected})==protected_hash
        post=[]
        for domain,probes in PROBES.items():
            for name,args in probes:
                result=await read_probe(client,domain,name,args)
                post.append({'domain':domain,**result})
        old=await app.mcp(value,'tools/list',endpoint=BASE+'/servers/'+LEGACY+'/mcp')
        assert sorted(tool['name'] for tool in old['tools'])==kept_names
        old_resources=await app.mcp(value,'resources/list',endpoint=BASE+'/servers/'+LEGACY+'/mcp')
        old_prompts=await app.mcp(value,'prompts/list',endpoint=BASE+'/servers/'+LEGACY+'/mcp')
        assert not old_resources.get('resources') and not old_prompts.get('prompts')
        receipt={'applied_at_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
                 'legacy_tools_before':130,'legacy_tools_after':5,'tools_struck_from_legacy':125,
                 'legacy_resources_after':0,'legacy_prompts_after':0,'retained_tools':kept_names,
                 'native_tools_preserved':True,'protected_settings_verified':True,
                 'replacement_reads_after_cutover':post,'client_catalog_refresh_verified':False}
        save('legacy-cutover-applied.json',receipt)
        print(json.dumps(receipt),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    asyncio.run(main(args.apply))
