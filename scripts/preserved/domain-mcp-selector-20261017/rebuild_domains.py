"""Rebuild scoped ContextForge memberships; retire Octopoda, never delete source data.
Inputs: live registry and the established catalog helper's authorized connection.
Outputs: non-secret domain registry and a reversible server-membership snapshot.
Effects with --apply: domain server configuration, Octopoda registration removal only.
"""
import importlib.util,json,sys,urllib.request,urllib.error,time
from pathlib import Path
ROOT=Path(__file__).parent
spec=importlib.util.spec_from_file_location('catalog',r'E:\AI_Workspace\plugins\plugins\propria-toolbox\scripts\generate_catalog.py')
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
TOKEN=c.cf_token()
BASE=c.CF_URL

def api(method,path,body=None):
    """Call the existing authenticated registry without printing credentials or errors containing payloads."""
    req=urllib.request.Request(BASE+path,method=method,data=json.dumps(body).encode() if body is not None else None,headers={'Authorization':'Bearer '+TOKEN,'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=25) as response:
            data=response.read()
            return json.loads(data) if data else None
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f'{method} {path}: HTTP {exc.code}') from None

def rows(path,key):
    data=api('GET',path)
    return data if isinstance(data,list) else data[key]

servers=rows('/servers?include_inactive=true','servers')
tools=rows('/tools?include_inactive=true&limit=0','tools')
gateways=rows('/gateways?include_inactive=true','gateways')
by_name={s['name']:s for s in servers}
original=by_name['propria']
bad={t['id'] for t in tools if t['name'].startswith('octopoda-')}
active=[t for t in tools if t.get('enabled',True) and t['id'] not in bad]
keep=lambda *prefix:[t['id'] for t in active if any(t['name'].startswith(p) for p in prefix)]
selections={
 'n8n':keep('n8n-'),
 'docstore':keep('docstore-'),
 'storage':keep('docs-','mem-'),
 'platform':keep('advocatio-','family-court-','atomic-tools-','llm-probes-'),
 'think':[],
 'search':keep('memsearch-','docstore-search','docstore-get','context7-','n8n-docs-','cloudflare-docs-','glide-'),
 'admin':keep('coolify-write-'),
}
# n8n-docs belongs to search, not the automation server.
selections['n8n']=[i for i in selections['n8n'] if i not in keep('n8n-docs-')]
labels={'n8n':'n8n workflows and automation','docstore':'Governed documentation, decisions and records','storage':'Native database and file-store operations','platform':'Propria platform, case and family-court tools','think':'Individual Think methods, workflows and router','search':'Federated search and recall','admin':'Platform administration and infrastructure'}
print(json.dumps({'mode':'apply' if '--apply' in sys.argv else 'plan','retire_octopoda_tools':len(bad),'domain_counts':{k:len(v) for k,v in selections.items()},'combined_before':len(original.get('associatedToolIds',[]))}))
if '--apply' not in sys.argv:
    schema=api('GET','/openapi.json')
    print(json.dumps({'create_body':schema['paths']['/servers']['post'].get('requestBody'),'gateway_delete':schema['paths']['/gateways/{gateway_id}'].get('delete',{}).get('summary')}))
    sys.exit(0)

backup=Path.home()/'.secrets'/('domain-cutover-'+time.strftime('%Y%m%d-%H%M%S'))
backup.mkdir(parents=True,exist_ok=False)
# Server configs contain public OAuth metadata only; no gateway credentials are exported.
backup.joinpath('server-memberships.json').write_text(json.dumps([{'id':s['id'],'name':s['name'],'associatedTools':s.get('associatedToolIds',[]),'oauthEnabled':s.get('oauthEnabled'),'oauthConfig':s.get('oauthConfig')} for s in servers],indent=2),encoding='utf-8')
for s in servers:
    previous=s.get('associatedToolIds',[])
    clean=[i for i in previous if i not in bad]
    if s['name']=='propria':
        clean=keep('propria-runner-')
    if clean!=previous:
        api('PUT','/servers/'+s['id'],{'associatedTools':clean})
        check=api('GET','/servers/'+s['id'])
        if set(check.get('associatedToolIds',[]))!=set(clean):
            raise RuntimeError('Membership readback failed for '+s['name'])

oauth=original.get('oauthConfig') or {}
registry={'version':1,'base_url':'https://mcp.mitechconsult.com','auth_server_id':original['id'],'oauth':{k:v for k,v in oauth.items() if k in ('authorization_servers','client_id','scopes_supported')},'domains':{}}
for slug,ids in selections.items():
    found=by_name.get(slug)
    if found is None:
        found=api('POST','/servers',{'server':{'name':slug,'description':labels[slug],'oauth_enabled':True,'oauth_config':oauth},'associated_tools':ids})
        if isinstance(found,dict) and 'server' in found:found=found['server']
        if not isinstance(found,dict) or not found.get('id'):
            found=next(s for s in rows('/servers?include_inactive=true','servers') if s['name']==slug)
    api('PUT','/servers/'+found['id'],{'associatedTools':ids,'oauthEnabled':True,'oauthConfig':oauth,'description':labels[slug]+'; native backing catalog for the scoped progressive endpoint.'})
    checked=api('GET','/servers/'+found['id'])
    if set(checked.get('associatedToolIds',[]))!=set(ids) or not checked.get('oauthEnabled'):
        raise RuntimeError('Domain verification failed: '+slug)
    registry['domains'][slug]={'name':labels[slug],'server_id':found['id'],'path':'/'+slug+'/mcp','native_count':len(ids),'resource_root':slug,'availability':'local-methodology' if slug=='think' else 'registered' if ids else 'not-configured'}

# Remove unwanted MCP registrations, not databases, disks, folders, or memory records.
for s in servers:
    if s['name']=='agent-memory' and set(s.get('associatedToolIds',[]))<=bad:
        api('DELETE','/servers/'+s['id'])
for g in gateways:
    if g['name']=='octopoda':api('DELETE','/gateways/'+g['id'])
remaining=rows('/tools?include_inactive=true&limit=0','tools')
left=[t for t in remaining if t['name'].startswith('octopoda-')]
if left:
    for t in left:api('DELETE','/tools/'+t['id'])
verify=rows('/servers?include_inactive=true','servers')
if any(any(i in bad for i in s.get('associatedToolIds',[])) for s in verify):
    raise RuntimeError('An Octopoda association remains')
if any(t['name'].startswith('octopoda-') for t in rows('/tools?include_inactive=true&limit=0','tools')):
    raise RuntimeError('An Octopoda tool remains')
out=ROOT/'modules/tool-runner/domain_registry.json'
out.write_text(json.dumps(registry,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'verified':True,'octopoda_remaining':0,'combined_tools':len(next(s for s in verify if s['name']=='propria').get('associatedToolIds',[])),'domains':{k:{'id':v['server_id'],'count':v['native_count']} for k,v in registry['domains'].items()},'backup':str(backup),'registry':str(out)}))
