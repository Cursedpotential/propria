"""Compare retained VPS inputs to this checkout and the exact U01 dependency commit."""
import hashlib,json,pathlib,subprocess
repo=pathlib.Path.cwd()
prefix='modules/Probata/probata/modules/engine/'
dest=repo/'modules/Probata/probata/docs/handoffs/u10-native-edit-20261024'
manifest=json.loads((dest/'source-manifest.json').read_text())
failed=[]
for entry in manifest['inputs']:
    path=prefix+entry['path']
    raw=(subprocess.check_output(['git','show',manifest['dependency_commit']+':'+path])
         if entry['overlay'] else (repo/path).read_bytes())
    digest=hashlib.sha256(raw.replace(b'\r\n',b'\n')).hexdigest()
    if digest!=entry['lf_sha256']:
        failed.append(entry['path'])
result={'matched_inputs':len(manifest['inputs'])-len(failed),'mismatches':failed,
        'comparison':'SHA256 after CRLF to LF normalization; overlay bytes exported from exact dependency commit',
        'dependency_commit':manifest['dependency_commit'],'overlay_paths':[e['path'] for e in manifest['inputs'] if e['overlay']]}
(dest/'source-readback.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
assert not failed
