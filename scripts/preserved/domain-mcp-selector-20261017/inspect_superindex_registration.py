"""Read published ContextForge REST-tool and Superindex request contracts before registration.
Inputs: existing authorized catalog helper and verified Superindex API.
Outputs: schemas and read-only routes only. No records, secrets or writes.
"""
import importlib.util,json,urllib.request
from pathlib import Path
spec=importlib.util.spec_from_file_location('catalog',r'E:\AI_Workspace\plugins\plugins\propria-toolbox\scripts\generate_catalog.py')
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
a=c.cf_get('/openapi.json',c.cf_token())
create=a['paths']['/tools']['post'].get('requestBody',{})
print(json.dumps({'create':create,'schemas':{k:v for k,v in a['components']['schemas'].items() if k in ('ToolCreate','Body_create_tool_tools_post')}}))
with urllib.request.urlopen('http://100.91.190.107:8765/openapi.json',timeout=10) as r:b=json.load(r)
paths={p:v for p,v in b['paths'].items() if p in ('/chunks/search','/filesystem/search','/images/search')}
refs=[]
def collect(value):
    if isinstance(value,dict):
        if '$ref' in value:refs.append(value['$ref'].split('/')[-1])
        for v in value.values():collect(v)
    elif isinstance(value,list):
        for v in value:collect(v)
collect(paths)
models=b.get('components',{}).get('schemas',{})
for name in list(refs):
    if name in models:collect(models[name])
print(json.dumps({'superindex_paths':paths,'models':{k:models[k] for k in set(refs) if k in models}}))
