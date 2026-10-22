"""Verify independent environments, graceful signals and child failure propagation on Linux.

Inputs: supervisor source path. Outputs: retained fixture results under /tmp.
Effects: starts disposable local child processes, no Temporal calls or file deletion.
Byline: Codex, GPT-6, 2026-10-20.
"""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

root = Path(tempfile.mkdtemp(prefix='worker-consolidation-tests-'))
supervisor = Path(sys.argv[1]).resolve()
child = root / 'child.py'
child.write_text('''import os,signal,time,pathlib,json,sys
root=pathlib.Path(os.environ['FIXTURE_ROOT'])
role=os.environ['ROLE']
(root/(role+'.json')).write_text(json.dumps({'value':os.environ['VALUE'],'cwd':os.getcwd()}))
def stop(s,f):
 (root/(role+'.signal')).write_text(str(s))
 sys.exit(0)
signal.signal(signal.SIGINT,stop)
signal.signal(signal.SIGTERM,stop)
if os.environ.get('FAIL')=='yes':
 time.sleep(.4)
 sys.exit(7)
while True:time.sleep(.05)
''')


def wait_for(path):
    """Wait at most five seconds for a fixture marker; input path, output none, read only."""
    deadline=time.monotonic()+5
    while not path.exists():
        if time.monotonic()>deadline:raise AssertionError(str(path))
        time.sleep(.05)


def run_case(name, fail=False):
    """Run two disposable children; inputs name/failure, output receipt, retains fixture files."""
    case=root/name;case.mkdir()
    specs=[]
    for role in ['api','worker']:
        env={**os.environ,'FIXTURE_ROOT':str(case),'ROLE':role,'VALUE':role+'-specific'}
        if fail and role=='api':env['FAIL']='yes'
        specs.append({'role':role,'command':[sys.executable,str(child)],'cwd':str(case),'environment':env})
    manifest=case/'manifest.json';manifest.write_text(json.dumps({'processes':specs,'shutdown_seconds':3}))
    with (case/'logs.txt').open('w') as logs:
        proc=subprocess.Popen([sys.executable,str(supervisor),'--manifest',str(manifest)],stdout=logs,stderr=logs)
        for role in ['api','worker']:wait_for(case/(role+'.json'))
        if not fail:proc.send_signal(signal.SIGTERM)
        code=proc.wait(timeout=6)
    assert code==(7 if fail else 0),(name,code)
    assert json.loads((case/'api.json').read_text())['value']=='api-specific'
    assert json.loads((case/'worker.json').read_text())['value']=='worker-specific'
    assert (case/'worker.signal').read_text()==str(signal.SIGINT)
    if not fail:assert (case/'api.signal').read_text()==str(signal.SIGTERM)
    return {'name':name,'exit_code':code,'independent_environments':True,'worker_graceful_signal':True}


print(json.dumps({'retained_fixtures':str(root),'tests':[run_case('graceful'),run_case('failure',True)]}))
