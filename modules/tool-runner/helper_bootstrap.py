"""Extend the existing runner without replacing OAuth, Family resources, or domain routing.

Inputs: the original app and configured helper probes. Outputs: the same ASGI app
with a direct human helper and discoverable helper tools behind the Docstore domain.
Effects: handler registration only at startup; source/data writes require native tools.
"""
import inspect, json
from pathlib import Path
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Route
from starlette.exceptions import HTTPException
from docstore_helper import Helper, guidance

RUN_SCHEMA = {'type':'object','properties':{'name':{'type':'string','description':'Exact tool name returned by the catalog.'},'arguments':{'type':'object','description':'Inputs conforming to that tool inputSchema.'},'request_id':{'type':'string','minLength':16,'maxLength':100,'description':'A new UUID for each submission. Never replay an uncertain write.'},'confirmed':{'type':'boolean','description':'Explicit user confirmation, required true for modifying tools.'}},'required':['name','arguments','request_id'],'additionalProperties':False}

PUBLIC = {'docstore-query','docstore-capabilities','docstore-search','docstore-get','docstore-health'}


def execution_contract(host):
    """Describe the existing run route so a new client does not have to guess its request envelope."""
    return {'method':'POST','path':host.PREFIX+'/api/run','input_schema':RUN_SCHEMA,
            'prepare':'GET catalog_url for the exact names and their inputSchema. Action labels are not executable tool names.',
            'authentication':'Use the signed-in session. Obtain csrf from session_url and send X-CSRF-Token for POST.',
            'confirmation':'Use confirmed=true only for the exact user-authorized modifying operation.',
            'effects':'Opening catalogs never executes operations.'}


def install(host, domains, targets=None):
    """Install one reversible extension around documented runner extension points."""
    if getattr(domains, '_docstore_helper', None):return domains._docstore_helper
    helper=Helper(host,domains,targets)
    original_native=domains.native_tools
    original_invoke=domains.invoke
    original_skill=domains.skill
    original_complete=domains.complete_catalog

    async def native_tools(value,domain):
        """Retain all original domains; refresh Docstore forms from the actual capability source."""
        tools=await original_native(value,domain)
        if domain!='docstore':return tools
        bases=[t for t in tools if not t.get('_operation')]
        try:
            catalog=await helper.catalog(value)
            names={t['name'] for t in bases}
            for t in catalog['tools']:
                if t['name'] not in names:bases.append(t);names.add(t['name'])
            if not catalog['complete']:
                for t in bases:t['_catalog_warning']=catalog['warnings']
        except Exception:
            for t in tools:
                if t.get('_operation'):
                    bases.append(dict(t,available=False,_unavailable_reason='Live native schema discovery failed; the retained catalog is only a candidate.'))
            for t in bases:t['_catalog_warning']=[{'state':'unavailable','reason':'Live operation discovery failed.'}]
        return bases+helper.tools()

    async def invoke(value,domain,name,args,read_only=False,confirmed=False):
        """Route helper/native-operation calls through fresh schemas and the caller's existing guards."""
        if domain=='docstore' and (name.startswith('helper-') or (name.startswith(('docstore-','coco-docstore-')) and name not in PUBLIC)):
            result=await helper.execute(value,name,args,read_only,confirmed)
            if isinstance(result,dict) and 'content' not in result:
                return {'content':[{'type':'text','text':json.dumps(result,ensure_ascii=False)}],
                        'structuredContent':result,'isError':bool(result.get('isError') or result.get('is_error'))}
            return result
        return await original_invoke(value,domain,name,args,read_only=read_only,confirmed=confirmed)

    async def complete_catalog(value):
        """Mark incomplete native operation coverage explicitly while keeping all human choices visible."""
        data=await original_complete(value)
        warnings=[w for t in data['tools'] for w in t.get('_catalog_warning',[])]
        if warnings:
            for row in data.get('coverage',[]):
                if row.get('domain')=='docstore':row.update(state='partial',warnings=warnings[:32])
        return data

    def skill(domain):
        """Append implementation-derived helper instructions to the original domain skill."""
        text=original_skill(domain)
        return text+'\n\n'+guidance() if domain=='docstore' else text

    async def page(request):
        """Serve the direct human helper shell; content APIs still require the existing signed-in session."""
        return FileResponse(Path(__file__).parent/'static/helper.html',media_type='text/html')

    async def catalog(request):
        """Return all direct forms for the human helper and cache them in the same execution session."""
        value=host.session(request)
        inventory=await helper.catalog(value,request.query_params.get('refresh')=='1')
        local=helper.tools()
        value.setdefault('tools',{}).update({t['name']:t for t in inventory['tools']+local if t.get('available',True) and 'inputSchema' in t})
        return JSONResponse({**inventory,'helper_tools':local,'overview':await helper.overview(value),
                             'execute_url':host.PREFIX+'/api/run','session_url':host.PREFIX+'/api/session',
                             'execution_contract':execution_contract(host)})

    async def root(request):
        """Expose human goals and navigable API links, not hidden implementation instructions."""
        value=host.session(request)
        return JSONResponse({**await helper.overview(value),'catalog_url':host.PREFIX+'/api/helper/catalog',
                             'execute_url':host.PREFIX+'/api/run','session_url':host.PREFIX+'/api/session',
                             'execution_contract':execution_contract(host)})

    domains.native_tools=native_tools
    domains.invoke=invoke
    domains.complete_catalog=complete_catalog
    domains.skill=skill
    domains._docstore_helper=helper
    host.app.router.routes.extend([Route(host.PREFIX+'/helper',page),
        Route(host.PREFIX+'/api/helper',root),Route(host.PREFIX+'/api/helper/catalog',catalog)])
    return helper


# Uvicorn uses the existing application's normal OAuth and domain initialization.
import app as _runner
import domains as _domains
install(_runner,_domains)
app=_runner.app
