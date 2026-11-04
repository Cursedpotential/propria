"""Verify the bounded reader-loader repair using preserved C85 source and dependencies.

Inputs: raw Git manifest and one patched test; existing verified C85 tree and dependency closure.
Outputs: new versioned source, build output, focused/full-smoke logs and exact inventories.
Effects: creates only the new task directory; executes offline Node tests and Vite build.
Choose for this test-only repair; never installs, starts browsers or calls application APIs.
"""
from pathlib import Path
import gzip
import hashlib
import json
import os
import re
import subprocess
import time

transfer = Path('/tmp/u19-reader-loader-20261026')
prior = Path('/home/kasm-user/wb-u19-release-7f6-20261026')
task = Path('/home/kasm-user/wb-u19-reader-loader-20261026')
relative_web = 'modules/Probata/probata/modules/workbench/web'
web = task/relative_web
manifest = json.loads((transfer/'source-manifest.json').read_text())
baseline = json.loads(Path('/tmp/u19-release-7f6-20261026/candidate-source-manifest.json').read_text())
digest = lambda data: hashlib.sha256(data).hexdigest()

def inventory(root, excluded=()):
    """Read file hashes below a root, optionally excluding generated dependency caches."""
    return {str(p.relative_to(root)): digest(p.read_bytes()) for p in sorted(root.rglob('*'))
            if p.is_file() and not set(p.relative_to(root).parts).intersection(excluded)}

expected = {e['path']: e['sha256'] for e in manifest['source_files']}
old_expected = {e['path']: e['sha256'] for e in baseline['source_files']}
assert len(expected) == len(old_expected) == 346
assert [p for p in expected if expected[p] != old_expected[p]] == [manifest['only_changed_source']]
assert {p: digest((prior/p).read_bytes()) for p in old_expected} == old_expected
deps = (prior/relative_web/'node_modules').resolve()
prior_record = json.loads((prior/'proof/candidate-verification.json').read_text())
assert str(deps) == prior_record['installed_dependency_root']
old_dependency_data = (prior/'proof/dependencies-after.json.gz').read_bytes()
assert digest(old_dependency_data) == '74bb91eee86721f4d9a2e143c288e611077267be478c38d42360fe1907b3401c'
before_deps = inventory(deps, {'.vite-temp', '.cache', '.vite'})
assert before_deps == json.loads(gzip.decompress(old_dependency_data))
prior_outputs = {n: inventory(prior/relative_web/n) for n in ('dist', 'storybook-static')}
prior_proof = inventory(prior/'proof')
old_smoke_proof = inventory(Path('/home/kasm-user/wb-u19-smoke-addendum-20261026'))
task.mkdir(mode=0o700)
for entry in manifest['source_files']:
    p = entry['path']
    data = (transfer/'decoded-reader.contract.test.mjs.raw').read_bytes() if p == manifest['only_changed_source'] else (prior/p).read_bytes()
    assert digest(data) == entry['sha256']
    dest = task/p
    assert dest.resolve().is_relative_to(task.resolve())
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open('xb') as stream:
        stream.write(data)
(web/'node_modules').symlink_to(deps, target_is_directory=True)
pins = {n: digest((web/n).read_bytes()) for n in prior_record['dependencies_after']}
assert pins == prior_record['dependencies_after']
proof = task/'proof'
proof.mkdir()

def write(name, value):
    """Create a new JSON receipt without replacing prior proof."""
    with (proof/name).open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')

def pack(name, value):
    """Create a deterministic compressed file inventory."""
    with (proof/name).open('xb') as stream:
        stream.write(gzip.compress(json.dumps(value, sort_keys=True).encode(), mtime=0))

record = {'source_commit': manifest['source_commit'], 'base_commit': manifest['base_commit'],
          'source_files': len(expected), 'dependency_files': len(before_deps), 'pins_before': pins,
          'SMOKE_BROWSER': 'explicitly unset', 'npm_config_offline': 'true', 'gates': {}}
write('sources-before.json', expected)
write('prior-outputs-before.json', prior_outputs)
write('prior-proof-before.json', prior_proof)
write('prior-smoke-proof-before.json', old_smoke_proof)
pack('dependencies-before.json.gz', before_deps)
env = dict(os.environ)
env.pop('SMOKE_BROWSER', None)
env['npm_config_offline'] = 'true'
record['versions'] = {n: subprocess.check_output([n, '--version'], text=True).strip() for n in ('node', 'npm')}
write('preflight.json', record)
print('Preflight PASS: 346 sources, only one changed test, 30869 dependency files; prior proofs preserved.', flush=True)
for name, command in [('focused', ['node', '--test', 'smoke/decoded-reader.contract.test.mjs']), ('smoke', ['npm', 'run', 'smoke'])]:
    with (proof/(name+'-RUN-ONCE.marker')).open('x') as stream:
        stream.write(' '.join(command)+'\n')
    start = time.monotonic()
    with (proof/(name+'.log')).open('x') as stream:
        result = subprocess.run(command, cwd=web, env=env, stdout=stream, stderr=subprocess.STDOUT)
    log = (proof/(name+'.log')).read_text()
    record['gates'][name] = {'command': command, 'exit_code': result.returncode, 'elapsed_seconds': round(time.monotonic()-start, 3),
        'summary': {k: int(v) for k, v in re.findall(r'^# (tests|pass|fail|skipped|cancelled|todo) (\d+)', log, re.M)}}
    print(name+': '+json.dumps(record['gates'][name]), flush=True)
    if result.returncode:
        break
after_sources = {p: digest((task/p).read_bytes()) for p in expected}
after_deps = inventory(deps, {'.vite-temp', '.cache', '.vite'})
write('sources-after.json', after_sources)
pack('dependencies-after.json.gz', after_deps)
write('dist-after.json', inventory(web/'dist'))
record.update(source_unchanged=after_sources == expected, dependencies_unchanged=after_deps == before_deps,
    prior_sources_unchanged={p: digest((prior/p).read_bytes()) for p in old_expected} == old_expected,
    prior_outputs_unchanged={n: inventory(prior/relative_web/n) for n in prior_outputs} == prior_outputs,
    prior_proof_unchanged=inventory(prior/'proof') == prior_proof,
    prior_smoke_proof_unchanged=inventory(Path('/home/kasm-user/wb-u19-smoke-addendum-20261026')) == old_smoke_proof,
    new_dist_matches_C85=inventory(web/'dist') == prior_outputs['dist'])
write('verification.json', record)
print(json.dumps(record, indent=2), flush=True)
