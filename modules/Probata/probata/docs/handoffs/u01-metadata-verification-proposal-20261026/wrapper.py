"""Proposed once-only verification of pinned current source; never run during preparation.
Inputs: parent-authorized new staged attempt, frozen controls and existing toolchain/source receipts.
Outputs: build, JSON test, resource and identity receipts. Effects: owned outputs/cache/temp only.
Use only after independent review and explicit execution-slot authorization; no staging or installs here.
"""
import hashlib, importlib.util, json, os, pathlib, signal, stat, subprocess, sys

ROOT = pathlib.Path('/root/wb-u01-curated-20261026')
ATTEMPT = ROOT / 'attempt4-metadata-53077c077'
INPUT = ATTEMPT / 'input'
SOURCE = ATTEMPT / 'source'
PREFIX = 'modules/Probata/probata/modules/engine/'
COMMIT = '53077c077a71142c43dcca775c14fd632b60c48d'
SUPERVISOR_SHA = '6732cbbad6d0a92acd497bb61eebc5114a8ee3dc5b40e0a6c67c49d18370027f'
# Filled from local immutable control generation, not from an untrusted runtime manifest.
CONTROL_SHA = 'fc1c714664d39f2a6921fd8c8f4071ef53a0c036fe7a4278b22b18a671259edb'


def sha(path):
    """Read one bounded control hash; no write or runtime action."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(s, manifest):
    """Verify exact old/current membership, file hashes and original toolchain/host identities.
    Inputs: fixed manifests. Outputs: counts/pins or refusal. Effects: read-only local runtime checks.
    """
    assert sha(ROOT/'logs/source-manifest.json') == manifest['prior_manifest_sha256']
    assert sha(ROOT/'logs/toolchain-before.json') == sha(INPUT/'toolchain-before.json')
    before = s.verify_inputs()
    old = json.loads((ROOT/'logs/source-manifest.json').read_text())
    oldpaths = {r['path'] for r in old['files'] if not r['excluded_build_output']}
    assert {p.relative_to(ROOT/'source').as_posix() for p in (ROOT/'source').rglob('*') if p.is_file()} == oldpaths
    assert manifest['source_commit'] == COMMIT and not manifest['removed_prior_paths']
    rows = manifest['files']
    assert {p.relative_to(SOURCE).as_posix() for p in SOURCE.rglob('*') if p.is_file()} == {r['path'] for r in rows}
    assert not any(p.is_symlink() for p in SOURCE.rglob('*')), 'current source must contain regular copies only'
    for row in rows:
        path = SOURCE/row['path']
        assert path.resolve().is_relative_to(SOURCE.resolve()) and path.is_file()
        assert path.stat().st_size == row['bytes'] and s.digest(path) == row['sha256'], row['path']
        assert stat.S_IMODE(path.stat().st_mode) == (0o555 if row['git_mode']=='100755' else 0o444), row['path']
    tools = json.loads((ROOT/'logs/toolchain-before.json').read_text())
    assert {p.relative_to(ROOT/'toolchain').as_posix() for p in (ROOT/'toolchain').rglob('*') if p.is_file() or p.is_symlink()} == {r['path'] for r in tools}
    host = json.loads((INPUT/'host-toolchain.json').read_text())
    for path, expected in host['hashes'].items():
        assert s.digest(pathlib.Path(path)) == expected, path
    assert sha(INPUT/'CONTROL-PINS.json') == CONTROL_SHA
    controls = json.loads((INPUT/'CONTROL-PINS.json').read_text())
    for row in controls:
        path = INPUT/row['path']
        assert path.stat().st_size == row['bytes'] and s.digest(path) == row['sha256'], row['path']
    return {'old_inputs':before,'current_source_commit':COMMIT,'current_files':len(rows),'current_bytes':sum(r['bytes'] for r in rows),'current_manifest_sha256':sha(INPUT/'CURRENT-SOURCE-MANIFEST.json'),'toolchain_entries':len(tools),'host_hashes':host['hashes']}


def test_summary(log, selected, expected_subtests):
    """Parse actual Go JSON and expose missing/duplicate/unexpected terminals and package failures.
    Inputs: captured log and exact selected names. Outputs: auditable counts; never infer PASS from exit alone.
    """
    events=[]; nonjson=[]
    for ordinal, line in enumerate(log.read_text().splitlines(),1):
        try: event=json.loads(line)
        except json.JSONDecodeError:
            nonjson.append(ordinal); continue
        if event.get('Action') in ('run','pass','fail','skip','build-fail'):events.append(event)
    module='github.com/Cursedpotential/probata/engine'
    expected={(module+r['package'][1:],r['name']) for r in selected}
    terminals=[e for e in events if e.get('Test') and e['Action'] in ('pass','fail','skip')]
    actual=[(e.get('Package'),e['Test']) for e in terminals if '/' not in e['Test']]
    subs=[e for e in terminals if '/' in e['Test']]
    expected_subs={(module+r['package'][1:],r['test']) for r in expected_subtests}
    actual_subs=[(e.get('Package'),e['Test']) for e in subs]
    packages=[e for e in events if not e.get('Test') and e['Action'] in ('pass','fail','skip','build-fail')]
    wanted_packages={p for p,n in expected}
    passed_packages=[e.get('Package') for e in packages if e['Action']=='pass']
    counts=lambda seq:{a:sum(e['Action']==a for e in seq) for a in ('pass','fail','skip')}
    result={'events':events,'non_json_line_numbers':nonjson,'top_level':counts([e for e in terminals if '/' not in e['Test']]),'subtests':counts(subs),'package_events':packages,
            'missing_parents':sorted(expected-set(actual)),'unexpected_parents':sorted(set(actual)-expected),'duplicate_parent_terminals':len(actual)-len(set(actual)),
            'missing_subtests':sorted(expected_subs-set(actual_subs)),'unexpected_subtests':sorted(set(actual_subs)-expected_subs),'duplicate_subtest_terminals':len(actual_subs)-len(set(actual_subs))}
    result['accepted']=set(actual)==expected and len(actual)==len(expected) and set(actual_subs)==expected_subs and len(actual_subs)==len(expected_subs) and all(e['Action']=='pass' for e in terminals) and set(passed_packages)==wanted_packages and len(passed_packages)==len(wanted_packages) and all(e['Action']=='pass' for e in packages)
    return result


def main():
    """After explicit scheduling, build once and run exact focused selection once; never retry or install.
    Inputs: pre-staged read-only source/control files. Outputs: exclusive owned receipts. Effects: bounded children.
    """
    assert sys.argv[1:]==['--execute-current-source'], 'Inert proposal; explicit scheduled invocation required'
    assert os.name=='posix' and os.stat('/root').st_dev!=os.stat('/data').st_dev
    assert {0,1}.issubset(os.sched_getaffinity(0))
    assert ATTEMPT.is_dir() and not ATTEMPT.is_symlink()
    assert not (ATTEMPT/'RESULT.json').exists() and not (ATTEMPT/'EXECUTION-CLAIM.json').exists()
    assert sha(INPUT/'supervisor-metadata.py')==SUPERVISOR_SHA
    spec=importlib.util.spec_from_file_location('metadata_supervisor',INPUT/'supervisor-metadata.py')
    s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
    assert s.ATTEMPT==ATTEMPT and s.SOURCE==SOURCE
    manifest=json.loads((INPUT/'CURRENT-SOURCE-MANIFEST.json').read_text())
    selected=json.loads((INPUT/'SELECTED-TESTS.json').read_text())
    subtests=json.loads((INPUT/'EXPECTED-SUBTESTS.json').read_text())
    initial=s.snapshot()
    assert initial['MemAvailable']>=8*s.GIB and not s.violations(initial)
    before=verify(s,manifest)
    env=json.loads((INPUT/'environment.json').read_text())
    assert env==json.loads((ROOT/'logs/environment.json').read_text()), 'environment drift'
    initial=s.snapshot()
    assert initial['MemAvailable']>=8*s.GIB and not s.violations(initial)
    s.durable(ATTEMPT/'EXECUTION-CLAIM.json',{'source':COMMIT,'purpose':'once-only current-source build and focused tests'},True)
    s.durable(ATTEMPT/'inputs-before.json',before,True)
    for sig in s.SIGNALS:signal.signal(sig,s.terminate)
    result={'source':COMMIT,'accepted':False,'tests_executed':False,'selected_parents':selected,'expected_subtests':subtests}
    try:
        build=s.guarded('build',['build','-v','-p','2','-mod=vendor','-tags','fts5','-trimpath','-ldflags=-s -w','-o',str(ATTEMPT/'proffer-starter'),'./temporal/cmd/starter'],env)
        result['build']=build
        if not s.accepted(build):return False
        binary=ATTEMPT/'proffer-starter'
        result['binary']={'bytes':binary.stat().st_size,'sha256':s.digest(binary),'executed':False}
        for label,args in [('elf',['readelf','-l','-d','--version-info',str(binary)]),('build-info',[str(ROOT/'toolchain/bin/go'),'version','-m',str(binary)])]:
            data=subprocess.run(args,env=env,capture_output=True,timeout=30,check=True)
            with (ATTEMPT/(label+'.txt')).open('xb') as stream:
                stream.write(data.stdout+data.stderr);stream.flush();os.fsync(stream.fileno())
        names=[r['name'] for r in selected]
        packages=sorted({r['package'] for r in selected})
        result['tests_executed']=True
        receipt=s.guarded('focused-tests',['test','-json','-p','2','-mod=vendor','-tags','fts5','-trimpath','-count=1','-parallel=1','-timeout=180s','-run','^('+'|'.join(names)+')$',*packages],env)
        result['focused_tests']=receipt
        summary=test_summary(ATTEMPT/'focused-tests.log',selected,subtests)
        s.durable(ATTEMPT/'test-events.json',summary,True)
        result['accepted']=s.accepted(receipt) and summary['accepted']
    except BaseException as error:
        result['failure']=type(error).__name__+': '+str(error);result['accepted']=False
    finally:
        try:
            result['inputs_after']=verify(s,manifest)
            assert result['inputs_after']==before
            result['final_resources']=s.snapshot()
            result['final_resource_violations']=s.violations(result['final_resources'])
            assert not result['final_resource_violations']
        except BaseException as error:
            result['postcheck_failure']=type(error).__name__+': '+str(error);result['accepted']=False
        s.durable(ATTEMPT/'RESULT.json',result,True)

    return result['accepted']


if __name__=='__main__': raise SystemExit(0 if main() else 1)
