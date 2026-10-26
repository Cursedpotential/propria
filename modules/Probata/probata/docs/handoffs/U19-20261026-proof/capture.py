"""Capture exact U19 archive/source, dependency and build-output proof without changing sources.

Inputs: isolated devbox root and the two retained Git archives. Output: JSON manifests in
the existing u19-proof directory. Effects: writes proof only. Use after focused verification;
this does not infer deployment or production data acceptance from fixture success.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile

base = Path('/home/kasm-user/wb-u19-9e13fe389-r2')
web = base / 'modules/Probata/probata/modules/workbench/web'
proof = web / 'u19-proof'
digest = lambda value: hashlib.sha256(value).hexdigest()
expected = {}
archives = []
for name in ['/tmp/u19-source-9e13fe389.tar', '/tmp/u19-browser-fixture-correction.tar']:
    archives.append({'path': name, 'sha256': digest(Path(name).read_bytes())})
    with tarfile.open(name) as archive:
        for entry in archive.getmembers():
            if entry.isfile():
                expected[entry.name] = digest(archive.extractfile(entry).read())
sources = [{'path': name, 'git_archive_sha256': sha, 'current_sha256': digest((base / name).read_bytes())} for name, sha in expected.items()]
dependencies = {}
for name in ['package.json', 'package-lock.json', 'node_modules/.package-lock.json']:
    dependencies[name] = digest((web / name).read_bytes())
installed = subprocess.run(['npm', 'ls', '--depth=0', '--json'], cwd=web, capture_output=True, text=True)
(proof / 'installed-dependencies.json').write_text(installed.stdout)
outputs = {directory: [{'path': str(p.relative_to(web)), 'sha256': digest(p.read_bytes())} for p in sorted((web / directory).rglob('*')) if p.is_file()] for directory in ['dist', 'storybook-static']}
result = {'archives': archives, 'source_files': len(sources), 'sources': sources, 'source_mismatches': [s['path'] for s in sources if s['git_archive_sha256'] != s['current_sha256']], 'dependencies': dependencies, 'npm_ls_exit': installed.returncode, 'outputs': outputs}
(proof / 'source-readback.json').write_text(json.dumps(result, indent=2))
print(json.dumps({'source_files': len(sources), 'source_mismatches': result['source_mismatches'], 'npm_ls_exit': installed.returncode, 'dist_files': len(outputs['dist']), 'storybook_files': len(outputs['storybook-static'])}))
