"""Prove frozen supervisor Linux cleanup using harmless own children before any Go build.
Inputs: reviewed supervisor2.py. Outputs: four durable drill receipts and actual command records.
Effects: guard-preflight directory and own Python process groups only; Linux process APIs are real.
"""
import hashlib, importlib.util, json, os, pathlib, signal, subprocess, sys, time

ROOT = pathlib.Path('/root/wb-u01-curated-20261026')
BASE = ROOT / 'guard-preflight'
path = BASE / 'supervisor2.py'
assert hashlib.sha256(path.read_bytes()).hexdigest() == '5d5c80c7e00267a93301048c24843a26ef27534c6ba5b90717e578fb787df4a0'
spec = importlib.util.spec_from_file_location('reviewed_supervisor', path)
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)
child = BASE / 'harmless_child.py'
child.write_text('''import os,pathlib,signal,subprocess,sys,json
mode=sys.argv[1]; receipt=pathlib.Path(sys.argv[2])
if mode=='normal':
 receipt.write_text(json.dumps({'pid':os.getpid(),'pgid':os.getpgrp(),'sid':os.getsid(0)}));sys.exit(0)
desc=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'])
def stop(sig,frame):
 code=desc.wait(timeout=4)
 receipt.with_suffix('.reaped.json').write_text(json.dumps({'descendant_pid':desc.pid,'exit':code}))
 sys.exit(0)
signal.signal(signal.SIGTERM,stop)
receipt.write_text(json.dumps({'pid':os.getpid(),'pgid':os.getpgrp(),'sid':os.getsid(0),'descendant_pid':desc.pid,'descendant_pgid':os.getpgid(desc.pid),'descendant_sid':os.getsid(desc.pid)}))
signal.pause()
''', encoding='utf-8')
original_popen = s.subprocess.Popen
original_snapshot = s.snapshot
results = []
for mode in ['normal', 'monitor-error', 'threshold', 'signal']:
    folder = BASE / mode
    folder.mkdir(mode=0o700)
    s.ATTEMPT = folder
    child_receipt = folder / 'child.json'
    actual = ['nice','-n','10','taskset','-c','0,1','/usr/bin/python3',str(child),mode,str(child_receipt)]
    def command_adapter(command, *args, **kwargs):
        if command[:3] == ['nice','-n','10']:
            s.durable(folder/'actual-command.json', {'requested_template':command,'executed':actual}, True)
            return original_popen(actual, *args, **kwargs)
        return original_popen(command, *args, **kwargs)
    calls = [0]
    def controlled_snapshot():
        observation = original_snapshot()
        calls[0] += 1
        if calls[0] >= 2:
            deadline = time.monotonic() + 5
            while not child_receipt.exists() and time.monotonic() < deadline:
                time.sleep(0.02)
            assert child_receipt.exists(), 'child failed to initialize'
            if mode == 'monitor-error':
                raise RuntimeError('controlled non-ENOENT monitor failure')
            if mode == 'threshold':
                observation['MemAvailable'] = 3 * s.GIB
            if mode == 'signal':
                os.kill(os.getpid(), signal.SIGTERM)
        return observation
    s.subprocess.Popen = command_adapter
    s.snapshot = controlled_snapshot
    for sig in s.SIGNALS:
        signal.signal(sig, s.terminate)
    result = s.guarded(mode, ['harmless-preflight-placeholder'], {'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'})
    s.subprocess.Popen = original_popen
    s.snapshot = original_snapshot
    record = json.loads(child_receipt.read_text())
    samples = [json.loads(line) for line in (folder/'resource-samples.jsonl').read_text().splitlines()]
    assert samples and not result.get('cleanup_failure'), result
    assert not pathlib.Path('/proc',str(record['pid'])).exists(), 'leader not reaped'
    if mode == 'normal':
        assert s.accepted(result) and result['exit'] == 0, result
    else:
        assert result['failure'] and not s.accepted(result), result
        assert not pathlib.Path('/proc',str(record['descendant_pid'])).exists(), 'descendant not reaped'
        reaped = json.loads(child_receipt.with_suffix('.reaped.json').read_text())
        assert reaped['descendant_pid'] == record['descendant_pid'] and reaped['exit'] == -signal.SIGTERM
    results.append({'mode':mode,'pass':True,'processes':record,'receipt':result,'durable_samples':len(samples)})
    s.durable(BASE/('completed-'+mode+'.json'),results[-1],True)
s.durable(BASE/'RESULT.json',{'all_pass':True,'drills':results,'linux_process_apis':'actual, not mocked','go_commands_executed':0},True)
print(json.dumps({'all_pass':True,'drills':len(results)}),flush=True)
