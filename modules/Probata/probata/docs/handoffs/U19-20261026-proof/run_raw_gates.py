"""Run U19 gates and record exact return codes on isolated raw Git source.

Inputs: authorized devbox working directory with dependencies and raw archive. Outputs:
logs, source and dependency hashes, exit codes. Effects: builds and controlled local browser
fixtures only. Use when exact committed source must be distinguished from converted archives.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile

base = Path('/home/kasm-user/wb-u19-2860522-raw')
web = base / 'modules/Probata/probata/modules/workbench/web'
proof = web / 'u19-proof'
proof.mkdir(exist_ok=True)
digest = lambda data: hashlib.sha256(data).hexdigest()
with tarfile.open('/tmp/u19-raw-source.tar') as archive:
    expected = {m.name: digest(archive.extractfile(m).read()) for m in archive.getmembers() if m.isfile()}
def source_state():
    return {name: digest((base / name).read_bytes()) for name in expected}
def dependencies():
    return {name: digest((web / name).read_bytes()) for name in ['package.json', 'package-lock.json', 'node_modules/.package-lock.json']}
before = source_state()
assert before == expected
result = {'archive_sha256': digest(Path('/tmp/u19-raw-source.tar').read_bytes()), 'before_sources': before, 'dependencies_before': dependencies(), 'gates': {}}
(proof / 'before.json').write_text(json.dumps(result, indent=2))
env = dict(os.environ, SMOKE_BROWSER='/opt/google/chrome/chrome', U19_PROOF_DIR='u19-proof/browser')
commands = {
    'contracts': ['node','--test','smoke/proffer-operations.contract.test.mjs','smoke/proffer-artifact-availability.test.mjs'],
    'lint': ['npm','run','lint'], 'build': ['npm','run','build'],
    'storybook': ['npm','run','build-storybook'],
    'browser': ['node','smoke/activity-ledger.browser.mjs'],
}
for name, command in commands.items():
    with (proof / f'{name}.log').open('w') as log:
        completed = subprocess.run(command, cwd=web, env=env, stdout=log, stderr=subprocess.STDOUT)
    result['gates'][name] = {'command': command, 'exit_code': completed.returncode}
    print(f'{name}: {completed.returncode}', flush=True)
    (proof / 'gates-progress.json').write_text(json.dumps(result['gates'], indent=2))
    if completed.returncode: break
result['after_sources'] = source_state()
result['dependencies_after'] = dependencies()
result['source_mismatches'] = [name for name, sha in expected.items() if sha != result['after_sources'][name]]
result['dependencies_unchanged'] = result['dependencies_before'] == result['dependencies_after']
result['outputs'] = {directory: {str(p.relative_to(web)): digest(p.read_bytes()) for p in sorted((web/directory).rglob('*')) if p.is_file()} for directory in ['dist','storybook-static']}
(proof / 'raw-source-readback.json').write_text(json.dumps(result, indent=2))
assert not result['source_mismatches'] and result['dependencies_unchanged']
