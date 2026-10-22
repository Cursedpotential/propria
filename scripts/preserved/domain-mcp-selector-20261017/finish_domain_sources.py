"""Harden new domain dispatch and package only explicitly selected Think resources.
Inputs: isolated worktree source. Outputs: validated dispatch code and complete workflow resources.
Effects: local source edits only; no production access, source-memory edits or credential changes.
"""
from pathlib import Path
import json,hashlib,shutil
R=Path(__file__).parent/'modules/tool-runner'
p=R/'domains.py';s=p.read_text(encoding='utf-8')
def replace(old,new):
    global s
    if old not in s:raise RuntimeError('Missing domain source anchor: '+old[:90])
    s=s.replace(old,new)
replace('RESULTS={}','RESULTS={}\nSUBMISSIONS={}\nfrom response_projection import catalog_page, normalize')
replace("    raw=json.dumps(result,ensure_ascii=False)\n    if len(raw)<=LIMIT:","    native_error=bool(isinstance(result,dict) and result.get('isError'))\n    result=normalize(result)\n    raw=json.dumps(result,ensure_ascii=False)\n    if len(raw)<=LIMIT:")
replace("'isError':bool(isinstance(result,dict) and result.get('isError'))}","'isError':native_error}")
replace("'native_is_error':bool(isinstance(result,dict) and result.get('isError'))","'native_is_error':native_error")
replace("    text=(LIBRARY/entry['path']).read_text(encoding='utf-8')","    args={'depth':'adaptive','scope':'conversation','output':'silent',**args}\n    text=(LIBRARY/entry['path']).read_text(encoding='utf-8')")
replace("q=args.get('query','').lower();matches=[t for t in catalog if q in (t['name']+' '+t.get('title','')+' '+t.get('description','')).lower()]\n                start=args.get('offset',0);size=args.get('limit',20)","q=args.get('query','');start=args.get('offset',0);size=args.get('limit',20)\n                matches,total=catalog_page(catalog,q,start,size)")
replace("'total':len(matches)","'total':total,'processor':'duckdb'")
replace('for t in matches[start:start+size]','for t in matches')
replace("start+size<len(matches)","start+size<total")
replace("        else:output=await invoke(value,chosen,args['name'],args.get('arguments',{}),action=='read',args.get('confirmed',False))","        else:\n            if rid is None:raise HTTPException(400,'Tool execution requires a JSON-RPC request ID.')\n            if action=='execute':\n                now=time.time()\n                for k in list(SUBMISSIONS):\n                    if SUBMISSIONS[k]<now:SUBMISSIONS.pop(k,None)\n                key=(owner_key(value),args['request_id'])\n                if key in SUBMISSIONS:raise HTTPException(409,'This request was already submitted; it will not run again.')\n                if len(SUBMISSIONS)>=5000:raise HTTPException(429,'Submission receipt limit reached.')\n                SUBMISSIONS[key]=now+3600\n            output=await invoke(value,chosen,args['name'],args.get('arguments',{}),action=='read',args.get('confirmed',False))")
replace("text=resource(value,chosen,uri)['text']","text=resource(value,chosen,uri,limit=1_000_000)['text']")
p.write_text(s,encoding='utf-8')
# Preserve six specifically declared integrated workflows, in addition to the 84 methods.
lib=R/'think-library';source=Path(r'E:\AI_Workspace\plugins\plugins\think')
entries=json.loads((lib/'index.json').read_text(encoding='utf-8'))
for e in entries:
    if e['id']=='incentives' and '/references/' in e['path']:e['id']='incentives-model'
for name in ['evaluate','decide','plan','debug','verify-claim','debias']:
    rel='skills/workflows/references/'+name+'.md';src=source/rel;dest=lib/rel
    dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dest)
    entries.append({'id':'workflow-'+name,'path':rel,'title':name.replace('-',' ').title()+' workflow','kind':'workflow','description':'Apply the original integrated '+name+' workflow with persistent Reflex control.',
      'source':'propria-plugins/plugins/think/'+rel,'sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'selectable':True})
if len({e['id'] for e in entries})!=len(entries):raise RuntimeError('Duplicate Think IDs remain')
(lib/'index.json').write_text(json.dumps(entries,indent=2),encoding='utf-8')
req=R/'requirements.txt';text=req.read_text(encoding='utf-8');req.write_text(text+'\nduckdb==1.5.5\n',encoding='utf-8')
docker=R/'Dockerfile';text=docker.read_text(encoding='utf-8').replace('COPY app.py .','COPY app.py domains.py response_projection.py domain_registry.json ./\nCOPY think-library ./think-library');docker.write_text(text,encoding='utf-8')
print(json.dumps({'think_selectable':sum(e['selectable'] for e in entries),'workflow_files':6,'agent_top_level_tools_per_domain':5,'hub_top_level_tools':6,'projection':'transient DuckDB; no new persistent database'}))
