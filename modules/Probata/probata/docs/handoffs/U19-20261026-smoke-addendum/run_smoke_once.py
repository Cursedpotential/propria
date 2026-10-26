"""Run the one authorized offline smoke gate against the existing U19 release tree.

Inputs: existing candidate source, parent proof and installed dependencies on ovh-files.
Outputs: separate inventories, preserved prior dist, command log and numeric exit receipt.
Effects: moves prior dist into this new proof directory, builds new dist, runs Node tests.
Use only for the requested single smoke addendum; never installs or launches browsers.
"""
from pathlib import Path
import datetime
import gzip
import hashlib
import json
import os
import re
import subprocess
import time

task = Path('/home/kasm-user/wb-u19-release-7f6-20261026')
web = task/'modules/Probata/probata/modules/workbench/web'
proof = Path('/home/kasm-user/wb-u19-smoke-addendum-20261026')
manifest_path = Path('/tmp/u19-release-7f6-20261026/candidate-source-manifest.json')
digest = lambda data: hashlib.sha256(data).hexdigest()
manifest = json.loads(manifest_path.read_text())
prior = json.loads((task/'proof/candidate-verification.json').read_text())
expected = {entry['path']: entry['sha256'] for entry in manifest['source_files']}
assert len(expected) == 346
assert manifest['candidate_tree'] == '21556d51dc5c3ac3f95b12f54f3df9e4da4acd4b'
deps = (web/'node_modules').resolve()
assert str(deps) == prior['installed_dependency_root']
assert digest((task/'proof/dependencies-after.json.gz').read_bytes()) == '74bb91eee86721f4d9a2e143c288e611077267be478c38d42360fe1907b3401c'
proof.mkdir(mode=0o700)

def inventory(directory, excluded=()):
    """Return hashes for files beneath one directory, excluding named generated caches."""
    return {str(p.relative_to(directory)): digest(p.read_bytes()) for p in sorted(directory.rglob('*'))
            if p.is_file() and not set(p.relative_to(directory).parts).intersection(excluded)}

def write(name, value):
    """Create a new proof JSON file without replacing an existing receipt."""
    with (proof/name).open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')

def packed(name, value):
    """Create a compressed deterministic inventory in the new proof directory."""
    data = json.dumps(value, sort_keys=True).encode()
    with (proof/name).open('xb') as stream:
        stream.write(gzip.compress(data, mtime=0))
    return {'files': len(value), 'sha256': digest((proof/name).read_bytes())}

def sources():
    """Read every candidate source hash without mutating source."""
    return {name: digest((task/name).read_bytes()) for name in expected}

before_sources = sources()
assert before_sources == expected
pins = {name: digest((web/name).read_bytes()) for name in prior['dependencies_after']}
assert pins == prior['dependencies_after']
before_deps = inventory(deps, {'.vite-temp', '.cache', '.vite'})
assert before_deps == json.loads(gzip.decompress((task/'proof/dependencies-after.json.gz').read_bytes()))
before_outputs = {name: inventory(web/name) for name in ('dist', 'storybook-static')}
old_proof = inventory(task/'proof')
record = {
    'candidate_commit': 'c85bb43507f103eb257eed95a67b0c4afe0ea7cf',
    'candidate_tree': manifest['candidate_tree'], 'source_files': len(expected),
    'cwd': str(web), 'command': ['npm', 'run', 'smoke'],
    'SMOKE_BROWSER': 'explicitly unset', 'runs_authorized': 1,
    'dependency_pins_before': pins,
    'dependencies_before': packed('dependencies-before.json.gz', before_deps),
    'versions': {cmd: subprocess.check_output([cmd, '--version'], text=True).strip() for cmd in ('node', 'npm')},
}
write('sources-before.json', before_sources)
write('outputs-before.json', before_outputs)
write('parent-proof-before.json', old_proof)
write('preflight.json', record)
print('Preflight passed: 346 raw sources and 30869 installed dependency files match prior proof.', flush=True)

# Preserve the original build directory before Vite's normal output replacement.
# Both resolved paths are contained under this task's named /home/kasm-user directories.
assert (web/'dist').resolve().is_relative_to(task.resolve())
assert (proof/'prior-dist').resolve().is_relative_to(proof.resolve())
assert not (proof/'prior-dist').exists()
(web/'dist').rename(proof/'prior-dist')
assert inventory(proof/'prior-dist') == before_outputs['dist']
env = dict(os.environ)
env.pop('SMOKE_BROWSER', None)
assert 'SMOKE_BROWSER' not in env
env['npm_config_offline'] = 'true'
with (proof/'RUN-ONCE.marker').open('x') as stream:
    stream.write(datetime.datetime.now(datetime.timezone.utc).isoformat()+'\n')
started = time.monotonic()
with (proof/'npm-run-smoke.log').open('x') as stream:
    result = subprocess.run(['npm', 'run', 'smoke'], cwd=web, env=env, stdout=stream, stderr=subprocess.STDOUT)
record['exit_code'] = result.returncode
record['elapsed_seconds'] = round(time.monotonic()-started, 3)
log = (proof/'npm-run-smoke.log').read_text()
record['tap_summary'] = {k: int(v) for k, v in re.findall(r'^# (tests|suites|pass|fail|cancelled|skipped|todo) (\d+)', log, re.M)}
record['failed_test_lines'] = re.findall(r'^not ok .+$', log, re.M)
after_sources = sources()
after_deps = inventory(deps, {'.vite-temp', '.cache', '.vite'})
after_outputs = {name: inventory(web/name) for name in ('dist', 'storybook-static')}
record['source_unchanged'] = after_sources == before_sources
record['dependencies_unchanged'] = after_deps == before_deps
record['parent_proof_unchanged'] = inventory(task/'proof') == old_proof
record['prior_dist_preserved'] = inventory(proof/'prior-dist') == before_outputs['dist']
record['output_content_unchanged'] = after_outputs == before_outputs
record['dependencies_after'] = packed('dependencies-after.json.gz', after_deps)
record['dependency_pins_after'] = {name: digest((web/name).read_bytes()) for name in pins}
write('sources-after.json', after_sources)
write('outputs-after.json', after_outputs)
write('verification.json', record)
print(json.dumps(record, indent=2), flush=True)
