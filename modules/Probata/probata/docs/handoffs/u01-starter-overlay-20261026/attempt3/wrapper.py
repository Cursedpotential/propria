"""Run one reviewed ten-test starter verification through a single raw-Git overlay.
Inputs: frozen supervisor, untouched752308stage and e11ab68 test blob. Outputs: attempt3 receipts.
Effects: owned attempt3/cache/tmp only; no production compile, DB, network or source overwrite.
"""
import hashlib, importlib.util, json, pathlib, signal

ROOT=pathlib.Path('/root/wb-u01-curated-20261026')
ATTEMPT=ROOT/'attempt3'
TEST_PATH='modules/Probata/probata/modules/engine/temporal/cmd/starter/context_native_read_compatibility_test.go'
NEW_SHA='85542f1e9c499f29cf63afd15bc61c53d9d32f8e402b45f2bcc0dfa2f0277d27'
FINAL_SOURCE='e11ab68bd5a0b37ca1e7e7bcaf9d29266908151f'
TESTS=['TestConversationExtractionRoutesMountBesideExistingOnes','TestCuratedNativeReadCompatibility',
       'TestEntityExtractionRoutesMountBesideExistingOnes','TestLegalContextMountLeavesExistingRoutesAndNonReadMethodsIntact',
       'TestMountCaseIdentityRoutesOwnsOnlyItsExactPaths','TestMountPreviewRoutesForwardsEveryPreviewRoute',
       'TestMountPreviewRoutesOwnsOpaqueStartAndPreservesLegacyFallback','TestMountReviewOverlayRoutesOwnsOnlyItsExactPaths',
       'TestNativeHumanRoutesPreservePrefixOwnership','TestNativeReadComposition']


def membership():
    """Require exact original source membership; tests may not add or remove staged source files."""
    manifest=json.loads((ROOT/'logs/source-manifest.json').read_text())
    rows=[row for row in manifest['files'] if not row['excluded_build_output']]
    expected={row['path'] for row in rows}
    actual={str(p.relative_to(ROOT/'source')) for p in (ROOT/'source').rglob('*') if p.is_file()}
    assert actual==expected, {'missing':sorted(expected-actual),'unexpected':sorted(actual-expected)}
    return rows


def main():
    """Validate overlay provenance, run only selected missing tests once, then verify preserved inputs."""
    reviewed=ROOT/'guard-preflight/supervisor2.py'
    assert hashlib.sha256(reviewed.read_bytes()).hexdigest()=='5d5c80c7e00267a93301048c24843a26ef27534c6ba5b90717e578fb787df4a0'
    spec=importlib.util.spec_from_file_location('reviewed_supervisor',reviewed)
    s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
    s.ATTEMPT=ATTEMPT
    assert ATTEMPT.exists() and not (ATTEMPT/'RESULT.json').exists()
    assert not (ATTEMPT/'starter-compatibility-command.json').exists()
    input_file=ATTEMPT/'input/context_native_read_compatibility_test.go'
    assert input_file.stat().st_size==4899 and s.digest(input_file)==NEW_SHA
    assert input_file.stat().st_mode & 0o222 == 0, 'raw Git overlay input must be read-only'
    overlay=ATTEMPT/'overlay.json'
    expected={'Replace':{str(ROOT/'source'/TEST_PATH):str(input_file)}}
    assert json.loads(overlay.read_text())==expected
    overlay_sha=s.digest(overlay)
    assert s.digest(ROOT/'logs/environment.json')=='8f825ff71e263eb995bbbf9be958210c163099cbCCE6b9de03f3af2c51dac097'.lower()
    env=json.loads((ROOT/'logs/environment.json').read_text())
    before=s.verify_inputs();rows=membership()
    assert json.loads((ROOT/'attempt2/RESULT.json').read_text())['missing_selected_tests']==TESTS
    logical=[{'path':row['path'],'bytes':4899 if row['path']==TEST_PATH else row['bytes'],
              'sha256':NEW_SHA if row['path']==TEST_PATH else row['sha256']} for row in rows]
    logical.sort(key=lambda row:row['path'])
    s.durable(ATTEMPT/'logical-final-inputs.json',logical,True)
    s.durable(ATTEMPT/'inputs-before.json',{'original':before,'final_source':FINAL_SOURCE,
              'overlay_sha256':overlay_sha,'overlay_input_sha256':NEW_SHA,
              'logical_manifest_sha256':s.digest(ATTEMPT/'logical-final-inputs.json'),
              'source_membership':len(rows),'production_binary_source':'752308d2ac211cd72a129b6b6d2423dff97573cb'},True)
    for sig in s.SIGNALS:signal.signal(sig,s.terminate)
    result={'final_source':FINAL_SOURCE,'production_binary_source':'752308d2ac211cd72a129b6b6d2423dff97573cb',
            'selected_tests':TESTS,'overlay_sha256':overlay_sha,'new_test_sha256':NEW_SHA}
    try:
        receipt=s.guarded('starter-compatibility',['test','-json','-p','2','-mod=vendor','-tags','fts5','-trimpath',
            '-count=1','-timeout=180s','-overlay',str(overlay),'-run','^('+'|'.join(TESTS)+')$',
            './temporal/cmd/starter'],env)
        result['command']=receipt;events=[];package_events=[]
        for line in (ATTEMPT/'starter-compatibility.log').read_text().splitlines():
            try:event=json.loads(line)
            except json.JSONDecodeError:continue
            if event.get('Action') in ('pass','fail','skip','build-fail'):
                if event.get('Test'):events.append(event)
                else:package_events.append(event)
        s.durable(ATTEMPT/'test-events.json',events,True)
        result['package_events']=package_events
        result['top_level']={a:sum(e['Action']==a and '/' not in e['Test'] for e in events) for a in ('pass','fail','skip')}
        result['subtests']={a:sum(e['Action']==a and '/' in e['Test'] for e in events) for a in ('pass','fail','skip')}
        result['missing_selected_tests']=sorted(set(TESTS)-{e['Test'] for e in events})
        result['accepted']=s.accepted(receipt) and result['top_level']=={'pass':10,'fail':0,'skip':0} and not result['missing_selected_tests'] and not result['subtests']['fail'] and not result['subtests']['skip']
    except BaseException as error:
        result['failure']=type(error).__name__+': '+str(error)
    finally:
        try:
            result['original_inputs_after']=s.verify_inputs()
            result['original_membership_after']=len(membership())
            result['overlay_unchanged']=s.digest(overlay)==overlay_sha and s.digest(input_file)==NEW_SHA
            result['final_resources']=s.snapshot()
            result['final_resource_violations']=s.violations(result['final_resources'])
            assert result['overlay_unchanged'], 'overlay or raw Git input changed after tests'
            assert not result['final_resource_violations'], 'final resource threshold: '+repr(result['final_resource_violations'])
        except BaseException as error:
            result['postcheck_failure']=type(error).__name__+': '+str(error)
            result['accepted']=False
        s.durable(ATTEMPT/'RESULT.json',result,True)


if __name__=='__main__':main()
