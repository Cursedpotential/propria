"""Verify exact Linux compile inputs against LF checkout exports and the bounded U01/U10 composition."""
import hashlib,json,pathlib,subprocess
repo=pathlib.Path.cwd()
prefix='modules/Probata/probata/modules/engine/'
dest=repo/'modules/Probata/probata/docs/handoffs/u10-native-reopen-20261024'
manifest=json.loads((dest/'source-manifest.json').read_text())
failed=[]
for entry in manifest['inputs']:
    path=prefix+entry['path']
    raw=(repo/path).read_bytes()
    local=raw if entry['path'] in ('go.mod','go.sum') else raw.replace(b'\r\n',b'\n')
    expected=local
    if entry['overlay']:
        expected=subprocess.check_output(['git','show',manifest['dependency_commit']+':'+path]).replace(b'\r\n',b'\n')
        if entry['path']=='postgres/ai_content_review_store.go':
            start=b'// ListAICandidates reads retained-source proposal rows'
            end=b'// DecideAICandidate applies an attributed'
            assert expected.count(start)==expected.count(end)==local.count(start)==local.count(end)==1
            expected=expected[:expected.index(start)]+local[local.index(start):local.index(end)]+expected[expected.index(end):]
    if hashlib.sha256(expected).hexdigest()!=entry['sha256']:
        failed.append(entry['path'])
result={'matched_exact_linux_inputs':len(manifest['inputs'])-len(failed),'mismatches':failed,
        'expected_byte_policy':'LF Go/SQL checkout export; go.mod/go.sum copied byte-for-byte with existing CRLF; exact U01 blob for runtimeapi/proffer_batch.go; U01 store blob with only current U10 ListAICandidates comment/function section substituted',
        'comparison':'SHA256 of expected Linux bytes equals raw SHA256 of actual effective compile input; no normalization of received Linux bytes',
        'dependency_commit':manifest['dependency_commit']}
(dest/'source-readback.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
assert not failed
