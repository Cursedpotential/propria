"""Complete tracked Think support resources and apply lossless response-envelope cleanup.
Inputs: explicitly tracked Think skill/support files and isolated runner source.
Outputs: complete static library with hashes; normalized human/MCP results.
Effects: source files only. No arbitrary resource execution, secrets, evidence or memory edits.
"""
from pathlib import Path
import hashlib,json,shutil,subprocess
W=Path(__file__).parent;R=W/'modules/tool-runner';P=Path(r'E:\AI_Workspace\plugins');L=R/'think-library'
tracked=subprocess.check_output(['git','-C',str(P),'ls-files','--','plugins/think/skills'],text=True).splitlines()
paths=[x for x in tracked if not x.endswith('SKILL.md')]
paths += ['plugins/think/'+x for x in ['skill-registry.json','skill-routing.schema.json','DIRECT-COMMANDS.md','ROUTING-METADATA-ADOPTION.md','README.md']]
manifest=[]
for name in paths:
    source=P/name
    if source.is_symlink() or not source.is_file() or source.suffix not in {'.md','.json','.yaml','.yml','.py'}:continue
    relative=source.relative_to(P/'plugins/think')
    if any(p in {'.secrets','.env','.cnf','.memsearch'} for p in relative.parts):raise RuntimeError('Unexpected private path in plugin resources')
    dest=L/relative;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,dest)
    manifest.append({'path':relative.as_posix(),'source':'propria-plugins/'+name,'sha256':hashlib.sha256(source.read_bytes()).hexdigest()})
(L/'support-resources.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
p=R/'domains.py';s=p.read_text(encoding='utf-8')
s=s.replace("path.suffix!='.md'","(path.suffix not in {'.md','.json','.yaml','.yml','.py'} and not path.name.startswith('LICENSE'))")
s=s.replace("raw=path.read_text(encoding='utf-8')","raw=path.read_bytes().decode('utf-8')")
s=s.replace("text=(LIBRARY/entry['path']).read_text(encoding='utf-8')","text=(LIBRARY/entry['path']).read_bytes().decode('utf-8')")
s=s.replace("control=(LIBRARY/reflex['path']).read_text(encoding='utf-8') if reflex else ''","control=(LIBRARY/reflex['path']).read_bytes().decode('utf-8') if reflex else ''")
s=s.replace("workflow=(LIBRARY/'skills/workflows/SKILL.md').read_text(encoding='utf-8')","workflow=(LIBRARY/'skills/workflows/SKILL.md').read_bytes().decode('utf-8')")
s=s.replace("bool(isinstance(result,dict) and result.get('isError'))","bool(isinstance(result,dict) and (result.get('isError') or result.get('is_error')))")
s=s.replace("tool.get('annotations',{}).get", "(tool.get('annotations') or {}).get").replace("t.get('annotations',{}).get", "(t.get('annotations') or {}).get")
s=s.replace("'version':'0.2.0'","'version':'0.2.1'")
p.write_text(s,encoding='utf-8')
p=R/'app.py';s=p.read_text(encoding='utf-8')
old="return JSONResponse({'tool': name, 'request_id': rid, 'elapsed_ms': round((time.monotonic()-start)*1000), 'result': result})"
new="native_error = bool(isinstance(result, dict) and (result.get('isError') or result.get('is_error')))\n        from response_projection import normalize\n        return JSONResponse({'tool': name, 'request_id': rid, 'elapsed_ms': round((time.monotonic()-start)*1000), 'result': normalize(result), 'is_error': native_error, 'projection': 'duckdb'})"
if old not in s:raise RuntimeError('Runner result contract changed')
s=s.replace(old,new).replace('Output: untouched MCP result with timing.','Output: semantic result, native error flag and timing; only redundant protocol envelopes are removed.')
s=s.replace("tool.get('annotations', {}).get","(tool.get('annotations') or {}).get")
p.write_text(s,encoding='utf-8')
p=R/'static/app.js';s=p.read_text(encoding='utf-8').replace("data.result.isError?","(data.is_error ?? data.result?.isError ?? data.result?.is_error)?")
p.write_text(s,encoding='utf-8')
print(json.dumps({'support_files':len(manifest),'router_matrix_present':(L/'skills/thinking-model-router/references/decision-matrix.md').is_file(),'native_errors_retained':True,'source_writes':0}))
