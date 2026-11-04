"""Propose focused harmless checks of frozen U01 staging and owned-child stop primitives.
Inputs: separately reviewed caller digest and existing exact helper bundles on ovh-files.
Outputs: retained exclusive fixture directory and fsynced JSON; no source build or real attempt.
Effects when separately authorized: tiny synthetic files, one short Python child, owned-child signals.
Never import/run during preparation; this harness is not full staging or supervisor acceptance.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import pathlib
import signal
import subprocess
import sys
import time
import types

ROOT = pathlib.Path('/root/wb-u01-curated-20261026')
BASE = ROOT/'guard-metadata-caller-20261026'
PLAN = ROOT/'metadata-safe-stage-20261026'
OUTER = ROOT/'metadata-proposal-f8606feb8'
CALLER = ROOT/'metadata-caller-20261026'
ENV = {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C'}
RESULTS = []


def interrupted(signum, frame):
    """Turn catchable fixture interruption into unwinding; owned stop finally handles its direct child."""
    raise RuntimeError('harmless harness interrupted: '+str(signum))


def require(value, message):
    """Refuse unmet test predicates; output exception without effects and without optimized asserts."""
    if not value:
        raise RuntimeError(message)


def load(path, digest, name):
    """Hash then import one frozen reviewed helper for an authorized drill; imports never occur in preparation."""
    require(hashlib.sha256(path.read_bytes()).hexdigest() == digest and not path.is_symlink(), 'helper mismatch')
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def expect_refusal(name, operation):
    """Run a specific negative fixture operation; record exception, fail if it unexpectedly succeeds."""
    try:
        operation()
    except (RuntimeError, OSError) as error:
        RESULTS.append({'case': name, 'refused': True, 'exception': type(error).__name__, 'message': str(error)})
        return
    raise RuntimeError('expected refusal absent: '+name)


class PartialWriteOS:
    """Inject one partial synthetic write then failure; forwards other OS operations unchanged.
    Inputs: real os module. Outputs: real four-byte partial plus controlled exception.
    Effects: only the caller-owned fixture; use to exercise failure retention without corrupting source.
    """
    def __init__(self, original):
        """Store original OS and write count; no I/O, used only around the one fixture write."""
        self.original = original
        self.calls = 0

    def __getattr__(self, name):
        """Forward unchanged OS attributes; no effects itself, preserves frozen helper implementation."""
        return getattr(self.original, name)

    def write(self, fd, data):
        """Write four real bytes once then raise; never touches any path outside provided fixture fd."""
        self.calls += 1
        if self.calls == 1:
            return self.original.write(fd, data[:4])
        raise OSError('controlled fixture write failure')


def file_cases(s, fd):
    """Exercise exact stager primitives against synthetic files; preserve every partial/link/replaced file."""
    s.new_file(fd, 'original.bin', b'unchanged')
    original, before = s.read_file(fd, 'original.bin')
    expect_refusal('exclusive-existing', lambda: s.new_file(fd, 'original.bin', b'replacement'))
    require(s.read_file(fd, 'original.bin')[0] == original, 'existing output changed')
    os.symlink('original.bin', BASE/'linked.bin')
    expect_refusal('read-symlink', lambda: s.read_file(fd, 'linked.bin'))
    os.mkdir(BASE/'real-parent', 0o700)
    os.symlink('real-parent', BASE/'linked-parent')
    expect_refusal('write-symlink-parent', lambda: s.new_file(fd, 'linked-parent/never.bin', b'no'))
    require(not (BASE/'real-parent/never.bin').exists(), 'followed symlink parent')
    os.rename(BASE/'original.bin', BASE/'retained-original.bin')
    s.new_file(fd, 'original.bin', original)
    _, after = s.read_file(fd, 'original.bin')
    require(before['identity'] != after['identity'] and before['sha256'] == after['sha256'], 'replacement invisible')
    RESULTS.append({'case': 'same-byte-replacement', 'identity_changed': True})
    original_os = s.os
    try:
        s.os = PartialWriteOS(original_os)
        expect_refusal('partial-output', lambda: s.new_file(fd, 'partial.bin', b'abcdefgh'))
    finally:
        s.os = original_os
    require((BASE/'partial.bin').read_bytes() == b'abcd', 'partial not retained')
    old_start = s.START
    try:
        s.START = time.monotonic()-1801
        expect_refusal('expired-work', s.deadline)
        s.receipt(fd, 'expired-work-failure.json', {'accepted': False, 'controlled_deadline': True})
    finally:
        s.START = old_start
    require(json.loads((BASE/'expired-work-failure.json').read_bytes())['accepted'] is False, 'failure receipt absent')
    expect_refusal('receipt-no-overwrite', lambda: s.receipt(fd, 'expired-work-failure.json', {'accepted': True}))
    RESULTS.append({'case': 'deadline-failure-receipt', 'retained': True})


def optimization_case(s):
    """Exercise frozen runtime refusal before file access using a named sys-flags substitution; no real launch."""
    old = s.sys
    try:
        s.sys = types.SimpleNamespace(flags=types.SimpleNamespace(optimize=1, isolated=1, no_site=1),
                                      dont_write_bytecode=True)
        expect_refusal('optimized-runtime-first-guard', lambda: s.runtime_check(-1, s.RUNTIME_SHA))
    finally:
        s.sys = old
    RESULTS.append({'case': 'optimization-substitution', 'real_optimized_process_executed': False})


def stop_case(supervisor, fd, s):
    """Exercise frozen Linux WNOWAIT/identity/TERM/KILL/reap on one owned harmless sleeper; no Go substitution.
    Outputs: actual child identity and exit. Effects: only a freshly spawned Python process group.
    This directly covers stop_reap, not guarded(), descendant trees, memory admission or wall monitoring.
    """
    proc = None
    owned = None
    oldmask = signal.pthread_sigmask(signal.SIG_BLOCK, supervisor.SIGNALS)
    try:
        proc = subprocess.Popen([sys.executable, '-I', '-S', '-B', '-c', 'import time; time.sleep(30)'],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                env=ENV, start_new_session=True,
                                preexec_fn=lambda: signal.pthread_sigmask(signal.SIG_SETMASK, oldmask))
        owned = supervisor.identity(proc.pid)
        s.receipt(fd, 'harmless-child.json', {'pid': proc.pid, 'identity': owned,
                                           'argv': [sys.executable, '-I', '-S', '-B', '-c', 'import time; time.sleep(30)']})
    finally:
        try:
            if proc is not None:
                code = supervisor.stop_reap(proc, owned)
                s.receipt(fd, 'harmless-child-exit.json', {'pid': proc.pid, 'identity': owned, 'actual_exit': code})
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, oldmask)
    require(proc is not None and proc.returncode in (-signal.SIGTERM, -signal.SIGKILL), 'unexpected harmless exit')
    RESULTS.append({'case': 'owned-stop-primitive', 'actual_exit': proc.returncode,
                    'real_linux_process_calls': True, 'descendant_cleanup_tested': False})


def main():
    """Run the narrowly selected once-only fixture group after separate authorization; never stage real source."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--caller-sha256', required=True)
    args = parser.parse_args()
    require(sys.flags.optimize == 0 and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
            'require -I -S -B, no optimization')
    require(dict(os.environ) == ENV and os.name == 'posix', 'runtime/environment')
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, interrupted)
    # Parent validates manifest, this entry and interpreter before startup; receiver supplies same safe checks.
    manifest = (CALLER/'CALLER-MANIFEST.json').read_bytes()
    require(hashlib.sha256(manifest).hexdigest() == args.caller_sha256, 'caller manifest')
    pins = {r['path']: r for r in json.loads(manifest)['files']}
    require(pathlib.Path(__file__).absolute() == CALLER/'guard_harness.py' and
            hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest() == pins['guard_harness.py']['sha256'], 'entry pin')
    r = load(CALLER/'remote.py', pins['remote.py']['sha256'], 'reviewed_remote')
    slash = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    root = r.directory(slash, str(ROOT)[1:])
    fd = None
    try:
        r.runtime(slash)
        r.disk_bundle(root, r.CALLER, 'CALLER-MANIFEST.json', args.caller_sha256)
        r.disk_bundle(root, r.PLAN, 'STAGING-MANIFEST.json', r.PLAN_SHA)
        r.disk_bundle(root, r.PROPOSAL, 'MANIFEST.json', r.OUTER_SHA)
        r.capacity(root)
        r.absent(root, r.ATTEMPT)
        os.mkdir(BASE.name, 0o700, dir_fd=root)
        os.fsync(root)
        fd = r.directory(root, BASE.name)
        r.receipt(fd, 'CLAIM.json', {'inert_proposal_now_authorized_externally': True,
                                   'caller_sha256': args.caller_sha256, 'synthetic_byte_allowance': 128<<20})
        s = load(PLAN/'stage.py', r.STAGER_SHA, 'frozen_stage')
        supervisor = load(OUTER/'supervisor-metadata.py',
                          '6732cbbad6d0a92acd497bb61eebc5114a8ee3dc5b40e0a6c67c49d18370027f', 'frozen_supervisor')
        optimization_case(s)
        file_cases(s, fd)
        stop_case(supervisor, fd, s)
        r.absent(root, r.ATTEMPT)
        r.receipt(fd, 'RESULT.json', {'selected_checks_passed': True, 'cases': RESULTS,
                                    'full_stage_or_supervisor_proof': False, 'compiler_executed': False})
    except BaseException as error:
        if fd is not None:
            r.receipt(fd, 'FAILURE.json', {'selected_checks_passed': False, 'cases': RESULTS,
                                         'failure': type(error).__name__+': '+str(error)})
        raise
    finally:
        if fd is not None:
            os.close(fd)
        os.close(root)
        os.close(slash)


if __name__ == '__main__':
    main()
