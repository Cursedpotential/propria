"""Package only canonical Think SKILL.md resources and license, not chats, caches or secrets.
Input: the owner's existing Think plugin skills. Output: content-hashed read-only method library.
Effects: new files in this isolated worktree only; no changes to the original Think plugin.
"""
from pathlib import Path
import json,re,hashlib,shutil
root=Path(__file__).parent/'modules/tool-runner/think-library'
source=Path(r'E:\AI_Workspace\plugins\plugins\think')
root.mkdir(parents=True,exist_ok=True)
entries=[]
for path in (source/'skills').rglob('SKILL.md'):
    if path.is_symlink():continue
    relative=path.relative_to(source)
    if any(part.startswith('.') for part in relative.parts):continue
    raw=path.read_text(encoding='utf-8-sig')
    name=path.parent.name
    description=re.search(r'^description:\s*(.+)$',raw,re.M)
    dest=root/relative
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(path,dest)
    kind='process' if 'references' in relative.parts else 'router' if name=='thinking-model-router' else 'workflow' if name=='workflows' else 'family'
    entries.append({'id':name,'path':relative.as_posix(),'title':name.replace('thinking-','').replace('-',' ').title(),'kind':kind,
      'description':description.group(1)[:300] if description else name,'source':'propria-plugins/plugins/think/'+relative.as_posix(),
      'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'selectable':name!='reflex'})
for name in ['LICENSE-upstream-thinking-skills','UPSTREAM.md']:
    if (source/name).is_file():shutil.copyfile(source/name,root/name)
(root/'index.json').write_text(json.dumps(entries,indent=2),encoding='utf-8')
print(json.dumps({'skill_files':len(entries),'selectable':sum(e['selectable'] for e in entries),'complete_reflex':any(e['id']=='reflex' for e in entries)}))
