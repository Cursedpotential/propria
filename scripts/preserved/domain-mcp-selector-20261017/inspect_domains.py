"""Inspect the existing ContextForge catalog through its established read-only helper.
Inputs: existing local helper configuration. Outputs: IDs, names, counts and schemas only.
Effects: read-only API requests; no credentials or raw tool results are printed.
"""
import importlib.util, json
from pathlib import Path
helper=Path(r'E:\AI_Workspace\plugins\plugins\propria-toolbox\scripts\generate_catalog.py')
spec=importlib.util.spec_from_file_location('existing_catalog',helper)
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
token=c.cf_token()
servers=c.cf_get('/servers?include_inactive=true',token)
gateways=c.cf_get('/gateways?include_inactive=true',token)
tools=c.cf_get('/tools?include_inactive=true&limit=0',token)
print(json.dumps({'servers':[{'id':s['id'],'name':s['name'],'enabled':s.get('enabled'),'oauth':s.get('oauthEnabled'),'count':len(s.get('associatedToolIds',[]))} for s in servers], 'gateways':[{'id':g['id'],'name':g['name'],'enabled':g.get('enabled'),'count':g.get('toolCount')} for g in gateways], 'tool_prefixes':sorted({t['name'].split('-')[0] for t in tools})}))
api=c.cf_get('/openapi.json',token)
print(json.dumps({'state_routes':{p:list(v) for p,v in api['paths'].items() if ('/state' in p and ('server' in p or 'gateway' in p))},'server_update':api['components']['schemas']['ServerUpdate'],'server_create':api['components']['schemas']['ServerCreate']}))
print(json.dumps(api['components']['schemas']['Body_create_server_servers_post']))
