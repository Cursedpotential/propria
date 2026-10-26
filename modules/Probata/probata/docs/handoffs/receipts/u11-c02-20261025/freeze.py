"""Record exact retained source, compiler, runtime and output bytes after checks."""
import hashlib, json, pathlib, sys
base=pathlib.Path('/home/kasm-user/wb-u11-20261025')
wb=base/'modules/Probata/probata/modules/workbench'
manifest=json.loads((base/'manifest.json').read_text())
for f in manifest['files']:
    assert hashlib.sha256((base/f['path']).read_bytes()).hexdigest()==f['sha256'],f['path']
def inventory(root):
    entries=[]
    for p in sorted(root.rglob('*')):
        if p.is_file():
            b=p.read_bytes();entries.append({'path':p.relative_to(root).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
    return entries
node=inventory(wb/'web/node_modules')
site=pathlib.Path('/home/kasm-user/.cache/uv/archive-v0/gwduCoPUCHTLLdCw/lib/python3.12/site-packages')
python=inventory(site)
outputs=inventory(wb/'web/dist')
result={'commit':manifest['commit'],'source_files_matched':len(manifest['files']),
        'node_modules':node,'python_site_packages_root':str(site),'python_site_packages':python,'dist':outputs,
        'note':'Full retained dependency trees at check completion; source hashes rechecked. No source substitution.'}
(base/'receipts/input-freeze.json').write_text(json.dumps(result,separators=(',',':')))
print(json.dumps({k:len(v) for k,v in [('node_files',node),('python_files',python),('dist_files',outputs)]}))
