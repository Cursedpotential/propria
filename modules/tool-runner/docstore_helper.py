"""Direct Docstore operations, editable memories and independently verified local copies.

Inputs: the same caller's native MCP transport, operator-configured device probes,
and explicit user-selected content. Outputs: native schemas/results plus separate
verification receipts. Discovery has no write effects. Executions use native
read/write guards; this module creates no memory store, corpus index or sync job.
"""
from __future__ import annotations
import asyncio, copy, hashlib, inspect, json, os, re, time
from pathlib import Path
from typing import Any
from jsonschema import Draft202012Validator
from referencing import Registry
from starlette.exceptions import HTTPException
import local_copy_probe as probe

OP = re.compile(r'^(?:docstore_|coco_docstore_)[a-zA-Z0-9_]{1,110}$')
GROUP = re.compile(r'^[a-z][a-z0-9_-]{0,63}$')
ROOT = Path(__file__).parent
MAX_RESULT = 2_000_000


def unpack(value):
    """Decode native envelopes without suppressing an error or fabricating a result."""
    for _ in range(7):
        if not isinstance(value, dict): raise HTTPException(502, 'Native response was not an object.')
        if value.get('isError') or value.get('is_error'):
            raise HTTPException(502, 'Native operation reported an error; inspect its receipt before retrying.')
        if isinstance(value.get('structuredContent'), dict): value=value['structuredContent']; continue
        if isinstance(value.get('content'), list) and len(value['content'])==1 and value['content'][0].get('type')=='text':
            try:value=json.loads(value['content'][0]['text']);continue
            except (ValueError, KeyError):break
        if isinstance(value.get('text'), str) and set(value)<={'text','is_error','isError'}:
            try:value=json.loads(value['text']);continue
            except ValueError:break
        return value
    raise HTTPException(502, 'Native response could not be decoded safely.')


def validate(schema, arguments):
    """Validate against the current native schema without fetching external references."""
    try:Draft202012Validator(schema, registry=Registry()).validate(arguments)
    except Exception as exc:
        message = getattr(exc, 'message', 'Unsupported input schema')
        raise HTTPException(422, 'Check inputs: '+str(message)[:300]) from None


def schema_tool(name, function, properties, required=()):
    """Generate one described helper tool from its implementation docstring."""
    return {'name':name, 'title':name.removeprefix('helper-').replace('-',' ').title(),
            'description':inspect.getdoc(function), '_domain':'docstore', '_helper':True,
            'inputSchema':{'type':'object','properties':properties,'required':list(required),'additionalProperties':False},
            'annotations':{'readOnlyHint':True,'destructiveHint':False,'idempotentHint':True}}


class Helper:
    """Bind all helper calls to one existing runner and its domain authorization path."""
    def __init__(self, host, domains, targets=None):
        self.host=host; self.domains=domains; self.cache={}
        self._original_native=domains.native_tools
        configured = json.loads(os.environ.get('PROPRIA_COPY_TARGETS_JSON','[]')) if targets is None else targets
        if not isinstance(configured,list):raise ValueError('Copy targets must be an operator-configured array.')
        self.targets={'runner-host':{'id':'runner-host','label':'Runner host: packaged application files',
                                     'transport':'local','roots':[str(ROOT)]}}
        for target in configured:
            if not isinstance(target,dict) or not re.fullmatch(r'[a-z0-9_-]{1,60}',target.get('id','')):
                raise ValueError('Invalid configured device identity.')
            if target.get('transport') not in ('local','command'):raise ValueError('Unsupported configured probe transport.')
            if target['transport']=='local' and (not target.get('roots') or any(not os.path.isabs(r) for r in target['roots'])):
                raise ValueError('Local roots must be explicit absolute directories.')
            if target['transport']=='command' and (not target.get('argv') or any(not isinstance(a,str) for a in target['argv'])):
                raise ValueError('Configure a fixed command argv, never a shell expression.')
            self.targets[target['id']]=target
        self.probe_slots=asyncio.Semaphore(2)

    async def native(self,value,name,args):
        """Call only this caller's existing Docstore wrapper; no service-identity substitution."""
        return await self.host.mcp(value,'tools/call',{'name':name,'arguments':args},endpoint=self.domains.target('docstore'))

    async def capabilities(self,value,args):
        """Read source operation metadata under a bounded deadline."""
        return unpack(await asyncio.wait_for(self.native(value,'docstore-capabilities',args),20))

    async def operation(self,value,operation):
        """Fetch the exact operation schema and reject mismatched identities or malformed schemas."""
        if not isinstance(operation,str) or not OP.fullmatch(operation):raise HTTPException(400,'Invalid native operation name.')
        data=await self.capabilities(value,{'operation':operation})
        if data.get('operation')!=operation or data.get('invoke')!='docstore_query' or not isinstance(data.get('input_schema'),dict):
            raise HTTPException(502,'Native operation identity/schema did not verify.')
        if len(json.dumps(data['input_schema']))>131072:raise HTTPException(502,'Native schema is oversized.')
        try:Draft202012Validator.check_schema(data['input_schema'])
        except Exception:raise HTTPException(502,'Native schema is invalid.') from None
        return data

    async def catalog(self,value,refresh=False):
        """List every native operation and its own form, preserving explicit partial coverage."""
        key=hashlib.sha256(value['access_token'].encode()).hexdigest()
        cached=self.cache.get(key)
        if not refresh and cached and cached[0]>time.monotonic():return copy.deepcopy(cached[1])
        root=await self.capabilities(value,{})
        groups=root.get('groups')
        if not isinstance(groups,list) or len(groups)>32 or len(set(groups))!=len(groups) or any(not isinstance(g,str) or not GROUP.fullmatch(g) for g in groups):
            raise HTTPException(502,'Native group inventory did not verify.')
        slots=asyncio.Semaphore(4); warnings=[]
        async def group(g):
            try:
                async with slots:data=await self.capabilities(value,{'group':g})
                if data.get('group')!=g or not isinstance(data.get('operations'),list):raise ValueError()
                rows=data['operations']
                if len(rows)>192:raise ValueError()
                return [dict(r,group=g) for r in rows]
            except Exception:
                warnings.append({'group':g,'state':'unavailable'});return []
        rows=[r for items in await asyncio.gather(*(group(g) for g in groups)) for r in items]
        if len(rows)>256 or len({r.get('operation') for r in rows})!=len(rows):raise HTTPException(502,'Native operation inventory is ambiguous.')
        async def item(row):
            name=row.get('operation')
            if not isinstance(name,str) or not OP.fullmatch(name):raise HTTPException(502,'Native operation name is invalid.')
            try:
                async with slots:detail=await self.operation(value,name)
                readonly=detail.get('read_only') is True
                return {'name':name.replace('_','-'),'title':name.removeprefix('docstore_').replace('_',' ').title(),
                        'description':detail.get('description') or row.get('description') or name,
                        'inputSchema':detail['input_schema'],'_domain':'docstore','_operation':name,
                        '_operation_group':row['group'],'_read_actions':detail.get('read_actions',[]),
                        'annotations':{'readOnlyHint':readonly,'destructiveHint':not readonly},'available':True}
            except Exception:
                warnings.append({'operation':name,'state':'schema_unavailable'})
                return {'name':name.replace('_','-'),'title':name,'description':row.get('description',''),
                        '_domain':'docstore','_operation':name,'_operation_group':row['group'],
                        '_unavailable_reason':'Native input schema is unavailable. Refresh before execution.',
                        'annotations':{'readOnlyHint':False},'available':False}
        tools=await asyncio.gather(*(item(r) for r in rows))
        expected=root.get('operation_count')
        complete=not warnings and (not isinstance(expected,int) or expected==len(rows))
        if isinstance(expected,int) and expected!=len(rows):warnings.append({'state':'count_mismatch','advertised':expected,'returned':len(rows)})
        result={'tools':tools,'groups':groups,'advertised_operations':expected,'returned_operations':len(rows),
                'complete':complete,'warnings':warnings,'checked_at':probe.now()}
        for k in list(self.cache):
            if self.cache[k][0]<time.monotonic():self.cache.pop(k,None)
        if len(self.cache)<128:self.cache[key]=(time.monotonic()+45,copy.deepcopy(result))
        return result

    def device_cards(self):
        """List configured checkers, not every device a search index once mentioned."""
        return [{'id':t['id'],'label':t.get('label',t['id']),'transport':t['transport'],
                 'roots':t.get('roots',[]),'availability':'configured_not_live_tested'} for t in self.targets.values()]

    async def overview(self,value):
        """Discover helper actions, memory destinations, local-device checkers and the human menu.

        Returns the authorized operation inventory with explicit coverage. Create memory
        uses a selected native operation's own schema and destination. No records are
        created by opening this overview. For a copy, find candidates then verify the
        actual selected device/path; absence from an index is not filesystem proof.
        """
        inventory=await self.catalog(value)
        write=next((t for t in inventory['tools'] if t.get('_operation')=='docstore_memory_remember'),None)
        return {'human_url':self.domains.BASE+'/runner/helper','actions':['create_memory','submit_content','all_operations','find_local_copy','verify_local_copy'],
                'inventory':{k:v for k,v in inventory.items() if k!='tools'},
                'destinations':[{'id':'docstore','label':'Governed Docstore memory','available':bool(write and write.get('available')),
                                 'create_tool':write['name'] if write else None},
                                *[{'id':s,'available':False,'reason':'No native writer is bound to this helper; no fallback store is selected.'} for s in ('engram','memsearch','cnf')]],
                'devices':self.device_cards(),'verification':'A candidate locator is not a live copy check.'}

    async def check_device(self,device,request):
        """Use a configured local or fixed-argv probe; never execute user-provided commands."""
        target=self.targets.get(device)
        if not target:return {'device':device,'state':'device_unavailable','checked_at':probe.now(),
                              'reason':'No authorized checker is configured for this device. Nothing was checked.',
                              'global_absence_proven':False}
        async with self.probe_slots:
            if target['transport']=='local':
                try:
                    if request['action']=='find':return await asyncio.to_thread(probe.find,request['filename'],target['roots'],request.get('limit',30),device=device)
                    return await asyncio.to_thread(probe.verify,request['path'],target['roots'],request.get('expected_sha256'),request.get('hash_bytes',False),device)
                except ValueError as exc:raise HTTPException(422,str(exc)[:240]) from None
            process=None
            try:
                process=await asyncio.create_subprocess_exec(*target['argv'],stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
                process.stdin.write(json.dumps(request).encode());await process.stdin.drain();process.stdin.close()
                raw=await asyncio.wait_for(process.stdout.read(MAX_RESULT+1),15)
                await asyncio.wait_for(process.wait(),3)
                if process.returncode or len(raw)>MAX_RESULT:raise ValueError('Probe failed')
                result=json.loads(raw)
                if not isinstance(result,dict) or not result.get('checked_at') or not result.get('state'):raise ValueError('Invalid receipt')
                result['device']=device
                return result
            except Exception:
                return {'device':device,'state':'device_unavailable','checked_at':probe.now(),
                        'reason':'The authorized checker failed or timed out. No absence conclusion is possible.',
                        'global_absence_proven':False}
            finally:
                if process and process.returncode is None:
                    process.kill();await process.wait()

    async def find_local(self,value,filename,device='runner-host',limit=30):
        """Find candidate local copies by filename on the selected authorized device.

        Inputs: filename fragment, configured device, bounded limit. Output names full
        paths and actual searched locations; candidates require a separate verification.
        No download, index rebuild, move, hydration or synchronization is performed.
        """
        return await self.check_device(device,{'action':'find','filename':filename,'limit':limit})

    async def verify_local(self,value,path,device='runner-host',expected_sha256=None,hash_bytes=False):
        """Verify a local candidate on its actual device, optionally compare its SHA-256.

        Returns presence, readability and hash-match states separately. Offline,
        permission-denied, placeholders and changed-during-check remain explicit.
        A byte match does not confer authority or evidentiary status. Never downloads
        missing bytes, follows unapproved links, or silently searches another machine.
        """
        return await self.check_device(device,{'action':'verify','path':path,'expected_sha256':expected_sha256,'hash_bytes':hash_bytes})

    def tools(self):
        """Expose helper functions behind the existing five-control domain interface."""
        device={'type':'string','default':'runner-host','description':'Exact configured device ID; discover devices first.'}
        return [schema_tool('helper-overview',self.overview,{}),
                schema_tool('helper-find-local-copy',self.find_local,{'filename':{'type':'string','minLength':1,'maxLength':255},'device':device,'limit':{'type':'integer','minimum':1,'maximum':100,'default':30}},['filename']),
                schema_tool('helper-verify-local-copy',self.verify_local,{'path':{'type':'string','minLength':1,'maxLength':32768},'device':device,
                       'expected_sha256':{'type':['string','null'],'pattern':'^[a-fA-F0-9]{64}$'},'hash_bytes':{'type':'boolean','default':False}},['path'])]

    async def execute(self,value,name,args,read_only=False,confirmed=False):
        """Execute a current schema through native gates and return distinct verification stages."""
        local=next((t for t in self.tools() if t['name']==name),None)
        if local:
            validate(local['inputSchema'],args)
            await self.host.mcp(value,'ping',endpoint=self.domains.target('docstore'))
            fn={'helper-overview':self.overview,'helper-find-local-copy':self.find_local,'helper-verify-local-copy':self.verify_local}[name]
            return await fn(value,**args)
        operation=name.replace('-','_')
        detail=await self.operation(value,operation)
        validate(detail['input_schema'],args)
        readonly=detail.get('read_only') is True or args.get('action') in detail.get('read_actions',[])
        if (read_only and not readonly) or (not readonly and confirmed is not True):
            raise HTTPException(409,'This operation writes. Review and confirm the exact selected payload.')
        native=await self.native(value,'docstore-query',{'operation':operation,'arguments':args,'mode':'read' if readonly else 'write'})
        if operation!='docstore_memory_remember':return native
        try:data=unpack(native)
        except HTTPException:return native
        stages={'accepted':True,'persistence':'unverified','indexing':'not_reported','readback':'not_attempted'}
        if data.get('outcome') in ('written','superseded') and data.get('id'):
            stages['persistence']='native_confirmed'
            payload=args['payload']
            try:
                found=unpack(await self.native(value,'docstore-query',{'operation':'docstore_memory_recall','mode':'read',
                    'arguments':{'query':payload['claim'],'scope':payload.get('scope','propria'),'limit':10}}))
                rows=found.get('results',[])
                match=next((r for r in rows if r.get('id')==data['id'] and r.get('claim')==payload['claim']),None)
                stages['readback']='verified' if match else 'not_found_yet'
                stages['indexing']='recall_observed' if match else 'pending_or_unknown'
            except Exception:stages['readback']='unavailable'
        return {'native_result':data,'verification':stages,'destination':'docstore','source_modified':not readonly}


def guidance():
    """Use the Docstore/Memory helper alongside, not instead of, the Think helper.

    Open helper-overview for supported destinations, device checkers and coverage.
    The human helper lists every native operation with descriptions and editable
    nested forms. Create memory selects its actual destination and source schema.
    Import text/file content into a field only by explicit choice; no model writes
    content for you. Review before submission. Request accepted, native persistence,
    indexing and read-back are separate stages. Failed/unknown writes are not retried.

    Find local copies produces candidates within reported roots. Verify local copies
    checks exact paths on configured devices. Select the correct machine; runner-host
    means the hosted application container, NOT your desktop. A browser-selected file
    proves readable selected bytes, not its full path or permanent disk residency.
    An unconfigured/offline checker is not evidence of absence. No implicit hydration,
    full synchronization, source deletion, evidence promotion or new global rule.

    Agents continue using bounded discover/inspect/read/execute/resource controls.
    Human users bypass that sequence. Native stores and installation selection remain
    independent. The helper has no authority to replace one unavailable store with another.
    """
    return inspect.getdoc(guidance)
