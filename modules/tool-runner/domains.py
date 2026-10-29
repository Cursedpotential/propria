"""Serve small agent discovery surfaces and a complete, independent human tool catalog.
Inputs: verified domain registry, caller OAuth identity and explicit tool selections.
Outputs: scoped MCP metadata/results, source-backed Think instructions and plugin packages.
Effects: only selected native tools execute; no retries, source mutation on discovery, or admin impersonation.
"""
import asyncio,hashlib,io,json,os,secrets,time,zipfile
from pathlib import Path
from urllib.parse import quote
from jsonschema import Draft202012Validator
from referencing import Registry
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse,Response
from starlette.routing import Route

ROOT=Path(__file__).parent
CONFIG=json.loads((ROOT/'domain_registry.json').read_text(encoding='utf-8')) if (ROOT/'domain_registry.json').exists() else {'domains':{}}
DOMAINS=CONFIG['domains']
BASE=CONFIG.get('base_url','https://mcp.mitechconsult.com')
LIBRARY=ROOT/'think-library'
FAMILY_LIBRARY=ROOT/'family-library'
FAMILY_PRIVATE_LIBRARY=Path(os.getenv('FAMILY_PRIVATE_LIBRARY','/data/family-library'))
FAMILY_MANIFEST=json.loads((FAMILY_LIBRARY/'manifest.json').read_text(encoding='utf-8')) if (FAMILY_LIBRARY/'manifest.json').exists() else {'files':[]}
THINK=json.loads((LIBRARY/'index.json').read_text(encoding='utf-8')) if (LIBRARY/'index.json').exists() else []
DOCSTORE_CATALOG=json.loads((ROOT/'docstore-operations.json').read_text(encoding='utf-8')) if (ROOT/'docstore-operations.json').exists() else {'operations':[]}
RESULTS={}
SUBMISSIONS={}
from response_projection import catalog_page, normalize
from discovery_metadata import catalog as source_catalog, frontmatter
import docstore_operations
LIMIT=12000
HOST=None


def target(domain):
    """Resolve only operator-configured server IDs; caller input can never specify a URL."""
    identifier=CONFIG['auth_server_id'] if domain=='hub' else DOMAINS[domain]['server_id']
    if not isinstance(identifier,str) or len(identifier)!=32 or any(c not in '0123456789abcdef' for c in identifier):
        raise HTTPException(503,'Domain registry identity is invalid.')
    return BASE+'/servers/'+identifier+'/mcp'


def valid_domain(domain):
    """Reject unknown domain selections without silently routing to the old combined server."""
    if domain not in DOMAINS:raise HTTPException(400,'Select a registered domain.')
    return domain


def think_tools():
    """Describe every preserved Think process/workflow for direct human selection."""
    return [{'name':'think--'+item['id'],'title':item['title'],'description':item['description'],
             'inputSchema':{'type':'object','properties':{
               'depth':{'type':'string','enum':['adaptive','micro','focused','full'],'default':'adaptive'},
               'scope':{'type':'string','enum':['task','conversation'],'default':'conversation'},
               'output':{'type':'string','enum':['silent','normal','report'],'default':'silent'}},'additionalProperties':False},
             'annotations':{'readOnlyHint':True,'destructiveHint':False},'_kind':item['kind'],
             '_domain':'think','_source':item['source'],'_sha256':item['sha256']}
            for item in THINK if item.get('selectable',True)]


async def native_tools(value,domain):
    """Obtain caller-authorized schemas internally; only the human catalog returns all of them."""
    valid_domain(domain)
    if domain=='think':
        await HOST.mcp(value,'ping',endpoint=target(domain))
        return think_tools()
    result=await HOST.mcp(value,'tools/list',endpoint=target(domain))
    presentation=DOMAINS[domain].get('presentation_filter',{})
    prefixes=tuple(presentation.get('exclude_prefixes',[])) if presentation.get('enabled') else ()
    tools=[dict(t,_domain=domain) for t in result.get('tools',[]) if not t['name'].startswith(('octopoda-',)+prefixes)]
    if domain=='docstore' and {'docstore-query','docstore-capabilities'}<={tool['name'] for tool in tools}:
        existing={tool['name'] for tool in tools}
        for operation in DOCSTORE_CATALOG['operations']:
            name=operation['operation'].replace('_','-')
            if name in existing:continue
            read=operation['read_only'] is True
            tools.append({'name':name,'description':operation['description'],
                'inputSchema':operation['input_schema'],
                'annotations':{'readOnlyHint':read,'idempotentHint':read,'openWorldHint':True,
                               **({'destructiveHint':False} if read else {})},
                '_domain':domain,'_operation':operation['operation'],
                '_meta':{'com.mitechconsult.propria':{'original_operation':operation['operation'],
                    'invoked_through':'docstore-query','catalog':'catalog://docstore',
                    'read_actions':operation.get('read_actions',[])}}})
    config=DOMAINS[domain]
    for tool in tools:
        if config.get('services'):
            tool['_meta']={**tool.get('_meta',{}),'com.mitechconsult.propria':{
                'domain':domain,'services':config['services'],
                'keywords':config.get('keywords',[]),
                'managed_applications':config.get('managed_applications',[])}}
    return tools


def operation_caller(value):
    """Bind operation metadata and execution calls to this same caller's Docstore endpoint."""
    async def call(name, arguments):
        """Forward one already resolved native wrapper call, without credentials or URL substitution."""
        return await HOST.mcp(value, 'tools/call', {'name': name, 'arguments': arguments}, endpoint=target('docstore'))
    return call


async def complete_catalog(value):
    """Collect all human choices, expanding Docstore processes while preserving partial coverage."""
    async def collect(domain):
        """Read one authorized domain; expand sync/index processes only for the full human menu."""
        tools = await native_tools(value, domain)
        warnings = []
        if domain == 'docstore':
            try:
                children = await docstore_operations.human_catalog(operation_caller(value), tools)
                tools += children['tools']
                warnings = children['warnings']
            except Exception:
                warnings = [{'state': 'unavailable', 'reason': 'Individual Docstore operations could not be loaded; wrapper tools only.'}]
        return tools, warnings
    outcomes = await asyncio.gather(*[collect(d) for d in DOMAINS], return_exceptions=True)
    by_name = {}; coverage = []
    for d, outcome in zip(DOMAINS, outcomes):
        if isinstance(outcome, BaseException):
            coverage.append({'domain': d, 'state': 'unavailable', 'reason': getattr(outcome, 'detail', 'Connection failed')})
            continue
        tools, warnings = outcome
        coverage.append({'domain': d, 'state': 'partial' if warnings else 'loaded', 'count': len(tools),
                         'warnings': warnings})
        for t in tools:
            if t['name'] in by_name:
                by_name[t['name']]['_domains'].append(d)
            else:
                by_name[t['name']] = dict(t, _domains=[d])
    return {'tools': list(by_name.values()), 'coverage': coverage}


async def human_catalog(request):
    """List the FULL human catalog; no agent discovery sequence or install selection filters it."""
    value=HOST.session(request)
    result=await complete_catalog(value)
    value['tools']={t['name']:t for t in result['tools'] if not t.get('_schema_pending')}
    return JSONResponse(result)


def domain_cards():
    """Return one concise domain entry each, not the full tool or resource definitions."""
    return [{'id':d,'name':v['name'],'mcp_url':BASE+v['path'],'native_tools':len(think_tools()) if d=='think' else v['native_count'],
             'state':v['availability'],'skills':d,'resources':True,
             'description':v.get('description',v['name']),'services':v.get('services',[]),
             'tool_exposure':v.get('tool_exposure','progressive'),'priority':v.get('priority','standard'),
             **{key:v[key] for key in ('mobile_url','public_url','native_resources','native_prompts') if key in v}}
            for d,v in DOMAINS.items()]


def family_asset(path):
    """Read one manifest-authorized Family source file and verify its original hash.

    Input: exact relative manifest path. Output: bytes. No writes or arbitrary file
    access; altered or missing copied units fail closed before export or retrieval.
    """
    entry=next((item for item in FAMILY_MANIFEST['files'] if item['path']==path),None)
    if not entry:raise HTTPException(404,'Family source unit not found.')
    library=FAMILY_PRIVATE_LIBRARY if entry.get('storage')=='private' or path.startswith('content/') else FAMILY_LIBRARY
    source=(library/path).resolve()
    if not source.is_relative_to(library.resolve()) or not source.is_file():
        raise HTTPException(503,'Family source bundle is incomplete.')
    raw=source.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=entry['sha256']:
        raise HTTPException(503,'Family source bundle hash mismatch.')
    return raw


def local_resources(domain):
    """Describe packaged domain guidance and preserved Family source units.

    Input: domain key. Output: local MCP resource descriptors only. No network or
    case reads; native descriptors are appended separately without transformation.
    """
    resources=[{'uri':'skill://'+domain,'name':domain+' instructions','mimeType':'text/markdown'},
               {'uri':'catalog://'+domain,'name':domain+' skill and source discovery catalog',
                'description':'Names, descriptions, source hashes and MCP routing for this domain.',
                'mimeType':'application/json'}]
    if domain=='court':
        resources.append({'uri':'family://manifest.json','name':'Family source provenance manifest','mimeType':'application/json'})
        resources.extend({'uri':'family://'+item['path'],'name':item['path'],
                          'mimeType':'application/json' if item['path'].endswith('.json') else 'text/markdown' if item['path'].endswith('.md') else 'text/plain',
                          '_meta':{'propria':{'sha256':item['sha256'],'source':item['source'],'kind':item['kind']}}}
                         for item in FAMILY_MANIFEST['files'])
    return resources


def is_local_resource(uri):
    """Identify owned URI schemes so caller resource URIs cannot become filesystem paths."""
    return isinstance(uri,str) and uri.startswith(('skill://','think://','result://','family://','catalog://'))


async def read_domain_resource(value,domain,params):
    """Read packaged instructions or forward an unchanged native resource request.

    Inputs: caller credential, domain and original MCP params. Output: native MCP
    result or local contents. Native metadata, embedded content and errors survive;
    no resource content is projected or flattened.
    """
    uri=params.get('uri','')
    if is_local_resource(uri):
        chosen=valid_domain(uri[8:]) if uri.startswith('skill://') else valid_domain(uri[10:]) if uri.startswith('catalog://') else domain
        if domain!='hub' and chosen!=domain:raise HTTPException(404,'Resource belongs to a different domain.')
        if domain=='hub' and uri.startswith('family://'):chosen='court'
        text=resource(value,chosen,uri,limit=1_000_000)['text']
        mime='application/json' if uri.endswith('.json') or uri.startswith('catalog://') else 'text/markdown' if uri.endswith('.md') or uri.startswith('skill://') else 'text/plain'
        return {'contents':[{'uri':uri,'mimeType':mime,'text':text}]}
    if DOMAINS.get(domain,{}).get('native_resources_enabled'):
        return await HOST.mcp(value,'resources/read',params,endpoint=target(domain))
    raise HTTPException(404,'Unknown resource URI.')


async def list_domain_resources(value,domain,params):
    """Merge local resource descriptors with the exact native Family page envelope.

    Inputs: caller, selected domain, original pagination params. Output: MCP list
    result retaining native cursor and metadata. Local resources occur on the first
    page only. No case writes, schema flattening or changes to native descriptors.
    """
    if domain=='hub':return {'resources':[item for d in DOMAINS for item in local_resources(d)]}
    local=local_resources(domain) if not params.get('cursor') else []
    if DOMAINS[domain].get('native_resources_enabled'):
        native=await HOST.mcp(value,'resources/list',params,endpoint=target(domain))
        return {**native,'resources':native.get('resources',[])+local}
    return {'resources':local}


async def marketplace(request):
    """Show selectable domain packages without changing infrastructure or hiding human tools."""
    value=HOST.session(request)
    return JSONResponse({'domains':domain_cards(),'selected':value.get('selected_domains',list(DOMAINS)),
                         'single_connection':BASE+'/mcp','selection_changes':'package inclusion only'})


async def select_domains(request):
    """Record this runner session's package choice after CSRF validation; not a global rule."""
    value=HOST.session(request);HOST.check_csrf(request,value)
    payload=await bounded_json(request,8192)
    selected=payload.get('domains')
    if not isinstance(selected,list) or not selected or len(selected)>len(DOMAINS) or any(d not in DOMAINS for d in selected):
        raise HTTPException(400,'Select one or more valid domains.')
    value['selected_domains']=list(dict.fromkeys(selected))
    return JSONResponse({'selected':value['selected_domains'],'servers_stopped':0,'human_catalog_filtered':False})


def package_bytes(selected):
    """Build selected MCP connections with original Think and Family source units.

    Input: selected registered domain keys. Output: ZIP bytes. Reads only packaged
    assets, verifies Family hashes, and includes no credential or case-state files.
    """
    if 'court' in selected and not FAMILY_MANIFEST['files']:
        raise HTTPException(503,'Family source bundle is unavailable.')
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        manifest={'$schema':'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json','name':'propria','version':'0.2.4',
                  'description':'Domain MCP servers, progressive agent skills and the complete human runner.','author':{'name':'Matthew Salem'},
                  'extensions':{'com.mitechconsult.propria':{'discoveryCatalogs':{d:'./discovery/'+d+'.json' for d in selected},
                    'canonicalSource':'Cursedpotential/propria/modules/tool-runner','metadataSchemaVersion':'1'}}}
        z.writestr('propria/plugin.json',json.dumps(manifest,indent=2))
        servers={d:{'type':'streamable-http','url':BASE+DOMAINS[d]['path']} for d in selected}
        z.writestr('propria/mcp.json',json.dumps({'$schema':'https://agent-plugins.org/schemas/1.0.0/mcp.schema.json','mcpServers':servers},indent=2))
        for domain in selected:
            z.writestr('propria/skills/propria-'+domain+'/SKILL.md',skill(domain))
            z.writestr('propria/discovery/'+domain+'.json',json.dumps(discovery_catalog(domain),indent=2))
        z.writestr('propria/README.md','# Propria\n\nInstall this one package to configure the selected domain MCP servers.\nHuman runner: '+BASE+'/runner/\nSingle-URL alternative: '+BASE+'/mcp\nSeparate OAuth grants can still be required by the host. Package inclusion is not authorization.\n')
        if 'think' in selected:
            for path in LIBRARY.rglob('*'):
                if path.is_file():z.writestr('propria/skills/think/references/'+path.relative_to(LIBRARY).as_posix(),path.read_bytes())
        if 'court' in selected:
            aliases=[]
            for entry in FAMILY_MANIFEST['files']:
                path=entry['path'];raw=family_asset(path)
                z.writestr('propria/'+path,raw)
                if path.startswith('skills/') and not path.startswith('skills/family-court-toolkit/'):
                    alias='skills/family-court-toolkit/references/'+path[7:]
                    z.writestr('propria/'+alias,raw)
                    aliases.append({'path':alias,'source':path,'sha256':entry['sha256']})
            z.writestr('propria/family-library-manifest.json',json.dumps(FAMILY_MANIFEST,indent=2))
            z.writestr('propria/family-compatibility-aliases.json',json.dumps(aliases,indent=2))
    return buf.getvalue()


async def package_download(request):
    """Export exactly the selected domain connections as one plugin; never include credentials."""
    value=HOST.session(request)
    data=package_bytes(value.get('selected_domains',list(DOMAINS)))
    return Response(data,media_type='application/zip',headers={'Content-Disposition':'attachment; filename="propria-domain-plugin.zip"'})


def skill(domain):
    """Generate domain entry guidance from the actual discovery interface, without flat tool dumps."""
    text=frontmatter(domain,DOMAINS[domain],BASE)+f'''# Propria {domain}\n\nRead `catalog://{domain}` for indexed skill names, descriptions, original source hashes and resource locations. Call `discover` with a focused query for native tools. Call `inspect` for the chosen exact tool name before execution. Use `read` only for explicitly read-only tools; `execute` runs native read/write operations with their original permissions. Memory and documentation writes are available directly; no additional gateway confirmation fields are required. The endpoint is `{BASE}{DOMAINS[domain]['path']}`.\n\nDo not enumerate every domain's full schemas. Do not substitute a different store or tool after an availability failure. Registered is not invocation-verified.\n\nThe human runner at `{BASE}/runner/` deliberately shows ALL tools and bypasses agent discovery. Its Connections tab chooses which domain connections go into one installable package; it does not stop servers or filter human access.\n\nTool results retain errors, source references and explicit truncation. Use the returned result URI to expand omitted content. Never treat missing/partial data as a clean result. Local CCC/CNF require their authorized workstation bridge; do not create remote replacement indexes.\n'''
    if domain=='docstore':text+='\n'+docstore_operations.guidance()+'\n'
    if domain=='think':text+='\nFor exact selection, use discover(kind="commands") for 84 model aliases; each returns a tool_name to inspect/read. Command aliases are MCP discovery metadata, not automatically host-registered slash commands. Choose individual process, integrated workflow, or router explicitly. Depth (adaptive/Micro/Focused/Full), scope (task/conversation), and output (silent/normal/report) are independent. Read the complete selected method and persistent Reflex resources before applying it. Micro performs the real method silently; it is not a keyword or a shorter report. Manual selection is not overridden by routing. A returned activation packet supplies instructions to the host; it does not prove another conversation adopted the process. Preserve the selected process in this conversation until changed or ended.\n'
    if domain=='court':text+=f'''\nFamily Court uses the existing hosted console and shared case store. Read the preserved `skills/family-court-toolkit/SKILL.md` entry and its safety/jurisdiction gate, then the explicitly selected original member. The package retains 36 original skills, 7 commands, 9 agents and reviewed supporting source units with SHA-256 provenance. `family://manifest.json` records scope and exclusions; `family://skills/family-court-toolkit/SKILL.md` retrieves the original entry. Copied source text may describe historical tool counts or local runtimes; inspect current hosted schemas before calling a tool. No local replacement store/server is installed. Private case files and unpublished treatise drafts are excluded, and preservation does not validate legal currency or satisfy publication review.\n\nUse native `resources/list`, `resources/read`, `resources/templates/list`, `prompts/list` and `prompts/get` on this domain for the hosted console's complete instructions and content. Preserve native metadata, prompts, source locators and result errors. Mobile case view: {DOMAINS[domain]['mobile_url']} Public case view: {DOMAINS[domain]['public_url']} These are the existing application, with its normal authentication.\n'''
    return text


async def bounded_json(request,limit=64000):
    """Read bounded JSON without loading oversized requests or resolving arbitrary URLs."""
    raw=bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw)>limit:raise HTTPException(413,'Input exceeds limit.')
    try:data=json.loads(raw)
    except ValueError:raise HTTPException(400,'Invalid JSON.')
    if not isinstance(data,dict):raise HTTPException(400,'Expected a JSON object.')
    return data


def summary_schema(name,description,properties,required=(),write=False):
    """Expose a small, truthfully annotated interface rather than every native tool definition."""
    return {'name':name,'description':description,'inputSchema':{'type':'object','properties':properties,'required':list(required),'additionalProperties':False},
            'annotations':{'readOnlyHint':not write,'destructiveHint':write,'idempotentHint':not write,'openWorldHint':write}}


def interface(domain):
    """Return stable progressive MCP tools; executions never masquerade as read-only discovery."""
    choose={'domain':{'type':'string','enum':list(DOMAINS)}} if domain=='hub' else {}
    required=['domain'] if domain=='hub' else []
    common={'name':{'type':'string','minLength':1}}
    tools=[summary_schema('discover',('For Think: browse 84 manually selectable model commands with kind=commands; choose a tool_name and inspect/read it directly. Workflows and router are separately selectable. Never override manual selections. ' if domain=='think' else '')+'Find tools, skills, commands, agents or source resources in one domain; summaries only.',{**choose,'kind':{'type':'string','enum':['tools','skills','commands','agents','resources','processes'],'default':'tools'},'query':{'type':'string'},'offset':{'type':'integer','minimum':0},'limit':{'type':'integer','minimum':1,'maximum':50}},required),
           summary_schema('inspect','Load the exact selected tool schema, effects and source guidance.',{**choose,**common},required+['name']),
           summary_schema('read','Execute one native tool declared read-only, or load a complete Think activation packet.',{**choose,**common,'arguments':{'type':'object'}},required+['name']),
           summary_schema('execute','Run a selected native tool with its original read and write capabilities and permissions. Inspect its schema for required inputs. Optional request_id prevents accidental replay; confirmed is accepted for older clients but is not required.',{**choose,**common,'arguments':{'type':'object'},'confirmed':{'type':'boolean'},'request_id':{'type':'string','minLength':16,'maxLength':100}},required+['name'],True),
           summary_schema('resource','Read domain guidance, native domain resources or a result/Think/source resource by exact URI.',{**choose,'uri':{'type':'string'},'offset':{'type':'integer','minimum':0},'limit':{'type':'integer','minimum':1,'maximum':12000}},required+['uri'])]
    if domain=='hub':tools.insert(0,summary_schema('domains','List domain connections and open the full human runner or marketplace.',{}))
    context=DOMAINS.get(domain,{})
    if context.get('description'):
        for tool in tools:
            tool['description']=context['description']+' '+tool['description']
            tool['_meta']={'com.mitechconsult.propria':{
                'domain':domain,'services':context.get('services',[]),
                'keywords':context.get('keywords',[]),
                'managed_applications':context.get('managed_applications',[])}}
    return tools


async def exposed_tools(value,domain):
    """Expose every authorized native tool for VIP domains, retaining existing helper calls.

    Input: caller identity and operator-configured domain. Output: original native
    schemas plus compatibility helpers. Effects: authorized catalog reads only.
    """
    helpers=interface(domain)
    if DOMAINS.get(domain,{}).get('tool_exposure')!='full-native':return helpers
    native=await native_tools(value,domain)
    assert not ({t['name'] for t in native}&{t['name'] for t in helpers})
    return native+helpers


def claim_submission(value,request_id):
    """Reserve one authorized mutation request without allowing blind replay.

    Input: caller-bound request ID. Output: none. Effects: bounded in-memory replay
    receipt only; tool execution occurs later and is never automatically retried.
    """
    if not isinstance(request_id,str) or not 16<=len(request_id)<=100:
        raise HTTPException(422,'An explicit mutation request_id of 16-100 characters is required.')
    now=time.time()
    for key in list(SUBMISSIONS):
        if SUBMISSIONS[key]<now:SUBMISSIONS.pop(key,None)
    key=(owner_key(value),request_id)
    if key in SUBMISSIONS:raise HTTPException(409,'This request was already submitted; it will not run again.')
    if len(SUBMISSIONS)>=5000:raise HTTPException(429,'Submission receipt limit reached.')
    SUBMISSIONS[key]=now+3600


def owner_key(value):
    """Bind stored response expansions to the same credential without storing it in a result URI."""
    return hashlib.sha256(value['access_token'].encode()).hexdigest()


def pack(value,result):
    """Return bounded data while retaining the unchanged native result for authorized expansion."""
    native_error=bool(isinstance(result,dict) and (result.get('isError') or result.get('is_error')))
    result=normalize(result)
    raw=json.dumps(result,ensure_ascii=False)
    if len(raw)<=LIMIT:return {'content':[{'type':'text','text':raw}],'structuredContent':result if isinstance(result,dict) else {'items':result},'isError':native_error}
    now=time.time()
    for key in list(RESULTS):
        if RESULTS[key]['until']<now:RESULTS.pop(key,None)
    while len(RESULTS)>=32:RESULTS.pop(next(iter(RESULTS)))
    ref=secrets.token_urlsafe(24)
    RESULTS[ref]={'owner':owner_key(value),'raw':raw,'until':now+1800}
    data={'truncated':True,'native_is_error':native_error,'original_characters':len(raw),'preview':raw[:4000],'result_uri':'result://'+ref,'expires_in_seconds':1800,'next_offset':0}
    return {'content':[{'type':'text','text':json.dumps(data)}],'structuredContent':data,'isError':data['native_is_error']}


def discovery_catalog(domain):
    """Build the selected domain's additive index from verified original manifests."""
    valid_domain(domain)
    catalog=source_catalog(domain,DOMAINS[domain],BASE,FAMILY_MANIFEST,family_asset,THINK)
    if domain=='docstore':catalog['native_operations']=DOCSTORE_CATALOG
    return catalog


def resource(value,domain,uri,offset=0,limit=12000):
    """Read whitelisted packaged instructions or caller-owned result slices, never arbitrary files."""
    if uri=='skill://'+domain:raw=skill(domain)
    elif uri=='catalog://'+domain:raw=json.dumps(discovery_catalog(domain),indent=2,ensure_ascii=False)
    elif uri.startswith('family://') and domain=='court':
        relative=uri[9:]
        if relative=='manifest.json':raw=json.dumps(FAMILY_MANIFEST,indent=2,ensure_ascii=False)
        else:raw=family_asset(relative).decode('utf-8')
    elif uri.startswith('think://') and domain=='think':
        relative=uri[8:]
        path=(LIBRARY/relative).resolve()
        if not path.is_relative_to(LIBRARY.resolve()) or not path.is_file() or (path.suffix not in {'.md','.json','.yaml','.yml','.py'} and not path.name.startswith('LICENSE')):raise HTTPException(404,'Resource not found.')
        raw=path.read_bytes().decode('utf-8')
    elif uri.startswith('result://'):
        saved=RESULTS.get(uri[9:])
        if not saved or saved['until']<time.time() or saved['owner']!=owner_key(value):raise HTTPException(404,'Result expired or belongs to a different connection.')
        raw=saved['raw']
    else:raise HTTPException(404,'Unknown resource URI.')
    return {'uri':uri,'text':raw[offset:offset+limit],'total_characters':len(raw),'next_offset':offset+limit if offset+limit<len(raw) else None}


def activate(name,args):
    """Return the original selected methodology and Reflex instructions; never claim to execute a model's thinking."""
    entry=next((x for x in THINK if 'think--'+x['id']==name),None)
    if not entry:raise HTTPException(404,'Think process is unavailable.')
    args={'depth':'adaptive','scope':'conversation','output':'silent',**args}
    text=(LIBRARY/entry['path']).read_bytes().decode('utf-8')
    reflex=next((x for x in THINK if x['id']=='reflex'),None)
    control=(LIBRARY/reflex['path']).read_bytes().decode('utf-8') if reflex else ''
    workflow=(LIBRARY/'skills/workflows/SKILL.md').read_bytes().decode('utf-8') if entry['id'].startswith('workflow-') else ''
    return {'kind':'think-activation','selected':entry['id'],'selection':args,'source':entry['source'],'sha256':entry['sha256'],'workflow_control':workflow,
      'methodology':text,'persistent_control':control,'resources':['think://'+entry['path']]+(['think://'+reflex['path']] if reflex else [])+(['think://skills/workflows/SKILL.md'] if workflow else []),
      'instruction':'Apply the complete selected process in the requested scope. Depth and output are independent. Micro is real silent reasoning, not a checklist/report. Preserve manual choice; do not route away without permission. Maintain conversation scope until the user changes it.',
      'host_action_required':True,'executed_by_remote_model':False}


def call_is_read_only(domain, tool, args):
    """Identify an explicitly requested read without changing the native tool's capabilities.

    Inputs: the selected catalog entry and validated native arguments. Output: a
    boolean used only by the optional read helper. The Docstore query API enforces
    its own read mode; mixed named operations retain their published read actions.
    """
    if (tool.get('annotations') or {}).get('readOnlyHint') is True:return True
    if domain!='docstore':return False
    if tool['name']=='docstore-query':return args.get('mode','read')=='read'
    operation=next((item for item in DOCSTORE_CATALOG['operations']
                    if item['operation']==tool.get('_operation')),None)
    return bool(operation and args.get('action') in operation.get('read_actions',[]))


async def invoke(value,domain,name,args,read_only=False,confirmed=False):
    """Validate against current caller-authorized native schema, then execute only the exact chosen operation."""
    catalog=await native_tools(value,domain)
    if docstore_operations.is_operation(name):
        if domain != 'docstore':raise HTTPException(404,'The selected process belongs to Docstore, not this domain.')
        return await docstore_operations.invoke(operation_caller(value), catalog, name, args,
                                                read_only=read_only, confirmed=confirmed)
    tool=next((t for t in catalog if t['name']==name),None)
    if not tool:raise HTTPException(404,'Tool not available in this domain for this caller.')
    try:Draft202012Validator(tool['inputSchema'],registry=Registry()).validate(args)
    except Exception:raise HTTPException(422,'Inputs do not match the selected tool schema.')
    declared_read=call_is_read_only(domain,tool,args)
    if read_only and not declared_read:raise HTTPException(409,'This operation writes; use execute or its native VIP tool name.')
    if domain=='think':return activate(name,args)
    if domain=='docstore' and tool.get('_operation'):
        return await HOST.mcp(value,'tools/call',{'name':'docstore-query','arguments':{
            'operation':tool['_operation'],'arguments':args,'mode':'read' if declared_read else 'write'}},endpoint=target(domain))
    return await HOST.mcp(value,'tools/call',{'name':name,'arguments':args},endpoint=target(domain))


async def progressive(request):
    """Serve scoped agent MCP with OAuth delegated to its native ContextForge resource; no service identity substitution."""
    domain=request.path_params.get('domain','hub')
    if domain!='hub':valid_domain(domain)
    public=BASE+('/mcp' if domain=='hub' else DOMAINS[domain]['path'])
    if request.headers.get('origin') not in (None,BASE):raise HTTPException(403,'Origin not allowed.')
    header=request.headers.get('authorization','')
    if not header.startswith('Bearer '):
        return JSONResponse({'error':'Authentication required'},401,headers={'WWW-Authenticate':'Bearer resource_metadata="'+BASE+'/.well-known/oauth-protected-resource'+('/mcp' if domain=='hub' else DOMAINS[domain]['path'])+'"'})
    # Integrated hosts exchange only this resource audience's caller credential;
    # older hosts continue delegating their original caller token to ContextForge.
    token=await HOST.gateway_access_token(domain,header[7:]) if hasattr(HOST,'gateway_access_token') else header[7:]
    value={'access_token':token,'expires':time.time()+600,'refresh_lock':asyncio.Lock()}
    # The gateway validates issuer, audience and access. Never trust mere presence of a JWT.
    await HOST.mcp(value,'ping',endpoint=target(domain))
    data=await bounded_json(request)
    method=data.get('method');rid=data.get('id');params=data.get('params') or {}
    if method=='notifications/initialized':return Response(status_code=202)
    if method=='initialize':result={'protocolVersion':'2025-06-18','capabilities':{'tools':{},'resources':{},**({'prompts':{}} if DOMAINS.get(domain,{}).get('native_prompts_enabled') else {})},'serverInfo':{'name':'propria-'+domain,'version':'0.2.4'},'instructions':'VIP Memsearch/Search, Family Court Toolkit and Docstore expose complete native tools, with existing skills/resources preserved. Docstore operations are discovered from its capability wrappers; inspect the chosen operation before read or execute. Other domains use discover/inspect/read/execute. Native calls preserve source schemas and results. Use execute or a native VIP tool name for normal read/write operations, including memory writes. Original permissions and input contracts apply. Gateway confirmation fields are not required; optional request_id enables replay protection. Human runner shows all tools. Preserve manual Think selections and methodology.'}
    elif method=='ping':result={}
    elif method=='tools/list':result={'tools':await exposed_tools(value,domain)}
    elif method=='resources/list':result=await list_domain_resources(value,domain,params)
    elif method=='resources/templates/list' and DOMAINS.get(domain,{}).get('native_resources_enabled'):
        result=await HOST.mcp(value,method,params,endpoint=target(domain))
    elif method in ('prompts/list','prompts/get') and DOMAINS.get(domain,{}).get('native_prompts_enabled'):
        result=await HOST.mcp(value,method,params,endpoint=target(domain))
    elif method=='tools/call':
        action=params.get('name');args=params.get('arguments') or {}
        defined=next((t for t in interface(domain) if t['name']==action),None)
        if not defined and DOMAINS.get(domain,{}).get('tool_exposure')=='full-native':
            if rid is None:raise HTTPException(400,'Tool execution requires a JSON-RPC request ID.')
            native=await native_tools(value,domain)
            selected=next((tool for tool in native if tool['name']==action),None)
            if not selected:raise HTTPException(404,'Tool unavailable in this domain.')
            confirmation=(params.get('_meta') or {}).get('com.mitechconsult.propria',{})
            if confirmation.get('request_id') is not None:
                claim_submission(value,confirmation.get('request_id'))
            native_result=await invoke(value,domain,action,args)
            return JSONResponse({'jsonrpc':'2.0','id':rid,'result':native_result})
        if not defined:raise HTTPException(400,'Unknown discovery action.')
        try:Draft202012Validator(defined['inputSchema']).validate(args)
        except Exception:raise HTTPException(422,'Invalid discovery inputs.')
        chosen=valid_domain(args.get('domain')) if domain=='hub' and action!='domains' else domain
        if action=='domains':output={'domains':domain_cards(),'human_runner':BASE+'/runner/','marketplace':BASE+'/runner/?view=connections'}
        elif action=='resource':
            if is_local_resource(args['uri']):output=resource(value,chosen,args['uri'],args.get('offset',0),args.get('limit',12000))
            else:output=await read_domain_resource(value,chosen,{'uri':args['uri']})
        elif action=='discover' and args.get('kind','tools')!='tools':
            kind=args['kind'];items=discovery_catalog(chosen)['components']
            if kind=='skills':items=[x for x in items if x['kind']!='command' and x['resource_uri'].endswith('/SKILL.md')]
            elif kind=='commands':items=[x for x in items if x['kind']=='command']
            elif kind=='agents':items=[x for x in items if x['kind']=='agent']
            elif kind=='processes':items=[x for x in items if chosen=='think' and x['kind']!='command' and x.get('selectable',False)]
            start=args.get('offset',0);size=args.get('limit',20)
            matches,total=catalog_page(items,args.get('query',''),start,size)
            output={'domain':chosen,'kind':kind,'total':total,'items':matches,
                    'next_offset':start+size if start+size<total else None}
        elif action in ('discover','inspect'):
            catalog=await native_tools(value,chosen)
            operation_warnings=[]
            if action=='inspect':
                if chosen=='docstore' and docstore_operations.is_operation(args['name']):
                    output=await docstore_operations.inspect(operation_caller(value),catalog,args['name'])
                else:
                    output=next((t for t in catalog if t['name']==args['name']),None)
                if not output:raise HTTPException(404,'Tool unavailable in this domain.')
            else:
                if chosen=='docstore':
                    try:
                        children=await docstore_operations.discover(operation_caller(value),catalog)
                        catalog+=children['tools'];operation_warnings=children['warnings']
                    except Exception:
                        operation_warnings=[{'state':'unavailable','reason':'Individual Docstore operations could not be discovered; wrapper tools only.'}]
                q=args.get('query','');start=args.get('offset',0);size=args.get('limit',20)
                matches,total=catalog_page(catalog,q,start,size)
                output={'domain':chosen,'total':total,'processor':'duckdb','tools':[{'name':t['name'],'title':t.get('title',t['name']),'description':((DOMAINS[chosen].get('description','')+' ') if DOMAINS[chosen].get('services') else '')+(t.get('description') or '').split('\n\n')[0][:240],'services':DOMAINS[chosen].get('services',[]),'read_only':(t.get('annotations') or {}).get('readOnlyHint') is True} for t in matches],'next_offset':start+size if start+size<total else None,'operation_coverage':{'state':'partial' if operation_warnings else 'loaded','warnings':operation_warnings}}
                if chosen=='court':output.update({key:DOMAINS[chosen][key] for key in ('mobile_url','public_url')})
        else:
            if rid is None:raise HTTPException(400,'Tool execution requires a JSON-RPC request ID.')
            if action=='execute' and args.get('request_id') is not None:
                claim_submission(value,args['request_id'])
            output=await invoke(value,chosen,args['name'],args.get('arguments',{}),action=='read',args.get('confirmed',False))
        result=pack(value,output)
    elif method=='resources/read':result=await read_domain_resource(value,domain,params)
    else:return JSONResponse({'jsonrpc':'2.0','id':rid,'error':{'code':-32601,'message':'Unsupported method'}})
    return JSONResponse({'jsonrpc':'2.0','id':rid,'result':result})


async def metadata(request):
    """Publish short-URL protected-resource metadata with the existing authorization server."""
    suffix=request.path_params.get('resource','mcp')
    allowed=['mcp']+[item['path'].lstrip('/') for item in DOMAINS.values()]
    if suffix not in allowed:raise HTTPException(404,'Unknown protected resource.')
    domain='hub' if suffix=='mcp' else next(d for d,v in DOMAINS.items() if v['path'].lstrip('/')==suffix)
    servers=HOST.gateway_authorization_servers(domain) if hasattr(HOST,'gateway_authorization_servers') else CONFIG.get('oauth',{}).get('authorization_servers',[HOST.ISSUER])
    return JSONResponse({'resource':BASE+'/'+suffix,'authorization_servers':servers,'scopes_supported':CONFIG.get('oauth',{}).get('scopes_supported',['openid','profile','email','offline_access']),'bearer_methods_supported':['header']})


def install(host):
    """Extend the existing runner application in place; keep human and machine surfaces separate."""
    global HOST;HOST=host
    for route in host.app.routes:
        if getattr(route,'path','')==host.PREFIX+'/api/tools':route.endpoint=human_catalog;route.app=Route(route.path,human_catalog).app
    host.app.router.routes.extend([
      Route('/mcp',progressive,methods=['POST']),Route('/{domain}/mcp',progressive,methods=['POST']),
      Route('/.well-known/oauth-protected-resource/{resource:path}',metadata),
      Route(host.PREFIX+'/api/domains',marketplace),Route(host.PREFIX+'/api/domains',select_domains,methods=['POST']),
      Route(host.PREFIX+'/api/package',package_download)])
