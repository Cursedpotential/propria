"""Verify the final transferred source bytes and summarize isolated test evidence.

Inputs: exact source hash manifest and saved test logs. Outputs: JSON receipt.
Effects: reads isolated runner files and writes one receipt; no database/network.
Choose for delivery evidence, not production acceptance.
"""
import hashlib
import json
import platform
from pathlib import Path

root = Path('/home/kasm-user/wb-u01-final-20261021')
manifest = json.loads((root / 'source-hashes-final.json').read_text(encoding='utf-8-sig'))
for row in manifest:
    actual = hashlib.sha256((root / row['path']).read_bytes()).hexdigest()
    if actual != row['sha256']:
        raise RuntimeError('source hash mismatch: ' + row['path'])
events = [json.loads(line) for line in (root / 'schedule-go-final.jsonl').read_text().splitlines()]
passed = [row['Test'] for row in events if row.get('Action') == 'pass' and row.get('Test')]
failed = [row.get('Test', row.get('Package')) for row in events if row.get('Action') == 'fail']
receipt = {'base_commit': '0e4dce4817b4d49fde83b7c9b4b572aa85a08fc2',
           'u03_donor_commit': '5577b2eedc21e4c5a0e4c12c54870b706004017b',
           'host': 'ovh-files', 'container': 'devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857',
           'runner_root': str(root), 'python': platform.python_version(),
           'source_files_verified': len(manifest), 'sources': manifest,
           'go_test_command': 'GOMAXPROCS=2 GOFLAGS=-mod=vendor go test -count=1 -p 2 -json ./extraction/flow',
           'go_passed_top_level': sum('/' not in name for name in passed),
           'go_passed_including_subtests': len(passed), 'go_failed': failed,
           'go_new_top_level': [name for name in passed if name.startswith('TestRetainedWorkflow') and '/' not in name],
           'python_test_command': 'uv run --no-project --with temporalio --with sqlalchemy --with jsonschema --with ruff --with pytest --with langextract==1.7.0 --with openai==2.53.0 python -m unittest discover -s tests -p test_retained_extraction.py -v',
           'python_passed': 15, 'deployed': False, 'live_temporal_verified': False,
           'production_transport_verified': False}
receipt['logs'] = {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in
                   ['schedule-go-final.jsonl', 'schedule-python-final.log', 'schedule-lint-final.log']}
assert not failed
assert 'Ran 15 tests' in (root / 'schedule-python-final.log').read_text()
assert (root / 'schedule-python-final.log').read_text().rstrip().endswith('OK')
(root / 'schedule-verification.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({k: v for k, v in receipt.items() if k not in ['sources', 'logs']}))
