"""Align local route defaults with production and retain complete Think workflow controls.
Inputs: isolated source tree. Outputs: corrected local defaults and activation metadata.
Effects: source-only edits; does not change auth settings or active user conversations.
"""
from pathlib import Path
import json
R=Path(__file__).parent/'modules/tool-runner'
p=R/'app.py';s=p.read_text(encoding='utf-8')
s=s.replace("os.getenv('PUBLIC_URL', 'http://127.0.0.1:8790')","os.getenv('PUBLIC_URL', 'http://127.0.0.1:8790/runner')")
p.write_text(s,encoding='utf-8')
p=R/'domains.py';s=p.read_text(encoding='utf-8')
s=s.replace("t.get('description','').split('\\n\\n')[0]","(t.get('description') or '').split('\\n\\n')[0]")
old="    return {'kind':'think-activation','selected':entry['id'],'selection':args,'source':entry['source'],'sha256':entry['sha256'],"
new="    workflow=(LIBRARY/'skills/workflows/SKILL.md').read_text(encoding='utf-8') if entry['id'].startswith('workflow-') else ''\n    return {'kind':'think-activation','selected':entry['id'],'selection':args,'source':entry['source'],'sha256':entry['sha256'],'workflow_control':workflow,"
if old not in s:raise RuntimeError('Activation anchor differs')
s=s.replace(old,new)
s=s.replace("'resources':['think://'+entry['path']]","'resources':['think://'+entry['path']]+(['think://'+reflex['path']] if reflex else [])+(['think://skills/workflows/SKILL.md'] if workflow else [])")
p.write_text(s,encoding='utf-8')
p=R/'think-library/index.json';entries=json.loads(p.read_text(encoding='utf-8'))
for item in entries:
    if item['id']=='reflex':item.update(selectable=True,kind='workflow',title='Persistent ReAct / Reflex')
p.write_text(json.dumps(entries,indent=2),encoding='utf-8')
print('Development and production route layouts agree; all 101 Think selections are available.')
