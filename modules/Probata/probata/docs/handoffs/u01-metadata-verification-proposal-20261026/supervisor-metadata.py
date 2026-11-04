"""Inert extension of the reviewed supervisor for a proposed current-source verification.
Inputs: separately staged current source and existing pinned toolchain. Outputs: new attempt receipts.
Effects when explicitly invoked by wrapper: owned attempt logs/output and existing cache/temp only.
Use only after parent review and explicit replacement authorization.
"""
import datetime
import hashlib
import json
import os
import pathlib
import re
import signal
import stat
import subprocess
import time

ROOT = pathlib.Path('/root/wb-u01-curated-20261026')
ATTEMPT = ROOT / 'attempt4-metadata-53077c077'
SOURCE = ATTEMPT / 'source'
WALL_LIMITS = {'build': 1800, 'focused-tests': 900}
GIB = 1024 ** 3
SIGNALS = (signal.SIGTERM, signal.SIGINT, signal.SIGHUP) if os.name == 'posix' else ()


def digest(path):
    """Return SHA256 for one file without modifying it or loading it whole."""
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


def durable(path, value, exclusive=False):
    """Write and fsync a receipt; exclusive mode rejects an existing attempt artifact."""
    with path.open('x' if exclusive else 'w', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2)
        stream.flush()
        os.fsync(stream.fileno())


def append_sample(path, value):
    """Append and fsync one resource observation so exceptions preserve earlier samples."""
    with path.open('a', encoding='utf-8') as stream:
        stream.write(json.dumps(value) + '\n')
        stream.flush()
        os.fsync(stream.fileno())


def parse_du(result, target):
    """Accept one numeric du total and only exact owned-root ENOENT diagnostics.
    Inputs: completed du process and exact target. Output: total and preserved diagnostics.
    Effects: none. Any other return, diagnostic or malformed output fails closed.
    """
    match = re.fullmatch(r'([0-9]+)\t' + re.escape(str(target)) + r'\n?', result.stdout)
    if match is None or result.returncode not in (0, 1):
        raise RuntimeError('du malformed/failed: ' + repr((result.returncode, result.stdout, result.stderr)))
    diagnostics = result.stderr.splitlines()
    if result.returncode == 0 and diagnostics:
        raise RuntimeError('unexpected successful du diagnostics: ' + repr(diagnostics))
    if result.returncode == 1 and not diagnostics:
        raise RuntimeError('du exit1 without diagnostic')
    for line in diagnostics:
        error = re.fullmatch(r"du: cannot access '([^']+)': No such file or directory", line)
        if error is None:
            raise RuntimeError('unrecognized du error: ' + line)
        path = pathlib.PurePosixPath(error.group(1))
        if '..' in path.parts or not path.is_relative_to(pathlib.PurePosixPath(str(target))) or path == target:
            raise RuntimeError('du error outside exact owned target: ' + line)
    return int(match.group(1)), diagnostics


def usage(target):
    """Read allocated bytes, strictly distinguishing transient disappearance from other errors."""
    process = subprocess.run(['du', '-s', '-B1', str(target)], capture_output=True, text=True,
                             env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}, timeout=30)
    return parse_du(process, target)


def snapshot():
    """Read all authorized budgets; preserve tolerated du diagnostics in this observation."""
    mem = {line.split(':')[0]: int(line.split(':')[1].split()[0]) * 1024
           for line in pathlib.Path('/proc/meminfo').read_text().splitlines()
           if line.startswith(('MemAvailable:', 'SwapFree:'))}
    def free(path):
        value = os.statvfs(path)
        return value.f_bavail * value.f_frsize
    allocated, errors = usage(ROOT)
    parts = {}
    for name, path in [('cache', ROOT / 'cache'), ('tmp', ROOT / 'tmp'),
                       ('outputs', ROOT / 'out'), ('logs', ROOT / 'logs'),
                       ('current_attempt', ATTEMPT)]:
        if path.exists():
            amount, notes = usage(path)
            parts[name] = amount
            errors.extend(notes)
    return dict(at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                root_free=free('/root'), data_free=free('/data'), task_allocated=allocated,
                components=parts, du_enoent_diagnostics=errors, **mem)


def violations(value):
    """Name breached hard floors and total task allowance; swap is never a resource reserve."""
    return [name for name, bad in [('root_free', value['root_free'] < 20 * GIB),
            ('data_free', value['data_free'] < GIB), ('memory', value['MemAvailable'] < 4 * GIB),
            ('task_budget', value['task_allocated'] >= 12 * GIB)] if bad]


class Interrupted(BaseException):
    """Carry termination into the owned process cleanup path without skipping receipts."""


def terminate(signum, frame):
    """Convert supervisor termination to controlled cleanup; never address external groups."""
    raise Interrupted('supervisor received signal ' + str(signum))


def identity(pid):
    """Read Linux process group/session/starttime; zombie leader remains pinned until reaped."""
    fields = pathlib.Path('/proc', str(pid), 'stat').read_text().rsplit(') ', 1)[1].split()
    return (int(fields[2]), int(fields[3]), int(fields[19]))


def exited(proc):
    """Observe exit without reaping, retaining the leader identity for safe group cleanup."""
    return os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None


def stop_reap(proc, owned_identity):
    """Stop only the verified spawned session/group, then reap its leader.
    Inputs: unreaped Popen and identity captured after setsid. Output: exit code/cleanup record.
    Effects: SIGTERM/SIGKILL exclusively to that group; any identity contradiction refuses kill.
    """
    previous = {sig: signal.signal(sig, signal.SIG_IGN) for sig in SIGNALS}
    try:
        def verified_kill(sig):
            # waitid also verifies this is still our unreaped child; PID cannot be recycled.
            exited(proc)
            current = identity(proc.pid) if owned_identity is not None else (os.getpgid(proc.pid), os.getsid(proc.pid))
            if (owned_identity is not None and current != owned_identity) or current[:2] != (proc.pid, proc.pid) or proc.pid == os.getpgrp():
                raise RuntimeError('owned group identity contradiction; refused kill')
            os.killpg(proc.pid, sig)
        verified_kill(signal.SIGTERM)
        deadline = time.monotonic() + 5
        while not exited(proc) and time.monotonic() < deadline:
            time.sleep(0.1)
        # Leader remains unreaped even after exit; kill any remaining group descendants.
        verified_kill(signal.SIGKILL)
        return proc.wait(timeout=10)
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


def guarded(name, args, env):
    """Run exactly one command with durable samples and cleanup on every catchable failure."""
    command = ['nice', '-n', '10', 'taskset', '-c', '0,1', str(ROOT / 'toolchain/bin/go'), *args]
    cwd = SOURCE / 'modules/Probata/probata/modules/engine'
    durable(ATTEMPT / (name + '-command.json'), dict(command=command, cwd=str(cwd), environment=env), True)
    receipt = dict(command=command, started_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   exit=None, failure=None, stopped_for=[], completed_before_cleanup=False)
    proc = None
    owned = None
    start = time.monotonic()
    try:
        first = snapshot()
        first.update(phase=name, elapsed_seconds=0)
        append_sample(ATTEMPT / 'resource-samples.jsonl', first)
        if first['MemAvailable'] < 8 * GIB:
            raise RuntimeError('start requires 8 GiB MemAvailable')
        if violations(first):
            receipt['stopped_for'] = violations(first)
            raise RuntimeError('initial resource threshold')
        with (ATTEMPT / (name + '.log')).open('xb') as log:
            # Block termination across spawn and identity capture so cleanup always owns a handle.
            oldmask = signal.pthread_sigmask(signal.SIG_BLOCK, SIGNALS)
            try:
                proc = subprocess.Popen(command, cwd=cwd, env=env, stdout=log,
                                        stderr=subprocess.STDOUT, start_new_session=True,
                                        restore_signals=True,
                                        preexec_fn=lambda: signal.pthread_sigmask(signal.SIG_SETMASK, oldmask))
                owned = identity(proc.pid)
                if owned[:2] != (proc.pid, proc.pid):
                    raise RuntimeError('spawn did not establish owned session')
            finally:
                signal.pthread_sigmask(signal.SIG_SETMASK, oldmask)
            while True:
                state = snapshot()
                state.update(phase=name, pid=proc.pid, elapsed_seconds=round(time.monotonic() - start, 3))
                append_sample(ATTEMPT / 'resource-samples.jsonl', state)
                receipt['stopped_for'] = violations(state)
                if receipt['stopped_for']:
                    raise RuntimeError('resource threshold: ' + repr(receipt['stopped_for']))
                if time.monotonic() - start > WALL_LIMITS[name]:
                    receipt['stopped_for'].append('wall_timeout')
                    raise RuntimeError('owned command wall timeout')
                if exited(proc):
                    receipt['completed_before_cleanup'] = True
                    break
                time.sleep(5)
    except BaseException as error:
        receipt['failure'] = type(error).__name__ + ': ' + str(error)
    finally:
        # Keep termination blocked until exit/cleanup evidence is durably recorded.
        final_mask = signal.pthread_sigmask(signal.SIG_BLOCK, SIGNALS)
        try:
            if proc is not None:
                receipt['exit'] = stop_reap(proc, owned)
                receipt['owned_identity'] = owned
        except BaseException as error:
            receipt['cleanup_failure'] = type(error).__name__ + ': ' + str(error)
        receipt['elapsed_seconds'] = round(time.monotonic() - start, 3)
        logpath = ATTEMPT / (name + '.log')
        if logpath.exists():
            receipt['log_sha256'] = digest(logpath)
        durable(ATTEMPT / (name + '-receipt.json'), receipt, True)
        signal.pthread_sigmask(signal.SIG_SETMASK, final_mask)
    return receipt


def verify_inputs():
    """Validate all original source and toolchain identities against attempt1 inventories."""
    manifest = json.loads((ROOT / 'logs/source-manifest.json').read_text())
    files = [row for row in manifest['files'] if not row['excluded_build_output']]
    assert len(files) == 5496
    for row in files:
        p = ROOT / 'source' / row['path']
        assert p.stat().st_size == row['bytes'] and digest(p) == row['sha256'], row['path']
    tools = json.loads((ROOT / 'logs/toolchain-before.json').read_text())
    for row in tools:
        p = ROOT / 'toolchain' / row['path']
        if 'symlink' in row:
            assert p.is_symlink() and os.readlink(p) == row['symlink'] and p.resolve().is_relative_to(ROOT / 'toolchain')
        else:
            assert p.stat().st_size == row['bytes'] and digest(p) == row['sha256']
            assert stat.S_IMODE(p.stat().st_mode) == row['mode']
    return dict(source_files=len(files), source_bytes=sum(row['bytes'] for row in files),
                toolchain_entries=len(tools), mismatches=[])


def accepted(receipt):
    """Require observed normal command completion and successful monitor/cleanup for acceptance."""
    return receipt['exit'] == 0 and receipt['completed_before_cleanup'] and not receipt['failure'] and not receipt.get('cleanup_failure') and not receipt['stopped_for']


if __name__ == '__main__':
    raise SystemExit('Inert supervisor library: reviewed wrapper and explicit parent execution authorization required')
