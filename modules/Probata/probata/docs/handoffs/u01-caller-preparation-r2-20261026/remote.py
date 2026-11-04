"""Receive pinned inputs or collect one foreground stage/launch; inert pending parent review.
Inputs: explicit action, caller manifest digest, bounded transfer JSON when receiving.
Outputs: exclusive fsynced invocation, transcript and actual-exit receipts under the fixed root.
Effects: future Linux reads/writes and one owned child; no retries, cleanup or process-group kills.
Choose transfer, stage or launch separately; a successful transfer never dispatches a helper.
"""
import argparse
import base64
import datetime
import hashlib
import json
import os
import pathlib
import re
import selectors
import signal
import stat
import subprocess
import sys
import time

ROOT = '/root/wb-u01-curated-20261026'
CALLER = 'metadata-caller-20261026'
PLAN = 'metadata-safe-stage-20261026'
PROPOSAL = 'metadata-proposal-f8606feb8'
ATTEMPT = 'attempt4-metadata-53077c077'
PLAN_SHA = '90f6f5c76b0eb18869cfa08abfebdb24396e25c5d12d0de83847b7f42ed42415'
OUTER_SHA = '8cb5999904cce39e3942743ad78633183f8b226725be5ec09b23571480d03712'
STAGER_SHA = '6d264f784f6d37406e9b9182afd853e728949b874ce3c075b4006e890795bc87'
RUNTIME_SHA = '396348ca832a7f47362f6c53737a78b884b21ac8422eb36f4d2d438a0266a445'
PY_SHA = '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'
PY = '/usr/bin/python3.14'
ENV = {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C'}
MAX = 32 << 20
LOG_MAX = 16 << 20
GIB = 1 << 30
STOP = None


def require(value, message):
    """Raise on failed input predicates; output is a refusal, without mutation or optimized asserts."""
    if not value:
        raise RuntimeError(message)


def now():
    """Return UTC receipt time; no effects, used for invocation and actual exit observations."""
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(data):
    """Hash bounded bytes; return hex identity without I/O, for every transfer and receipt."""
    return hashlib.sha256(data).hexdigest()


def decode(raw):
    """Parse bounded JSON with unique keys; refuse ambiguous controls before allocation."""
    def unique(pairs):
        """Build one JSON object; duplicate keys refuse, with no external effects."""
        result = {}
        for key, value in pairs:
            require(key not in result, 'duplicate JSON key')
            result[key] = value
        return result
    require(len(raw) <= MAX, 'oversized JSON')
    return json.loads(raw, object_pairs_hook=unique)


def segments(path):
    """Validate relative path input; output safe components, no I/O or path normalization."""
    require(isinstance(path, str) and path and '\\' not in path and '\x00' not in path,
            'invalid relative path')
    names = path.split('/')
    require(all(n not in ('', '.', '..') for n in names), 'unsafe relative path')
    return names


def directory(base, path):
    """Open real owner-controlled ancestors by descriptor; returns caller-owned fd, creates nothing."""
    fd = os.dup(base)
    try:
        for name in segments(path):
            nxt = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = nxt
            s = os.fstat(fd)
            require(s.st_uid == os.geteuid() and not s.st_mode & 0o022, 'unsafe directory')
        return fd
    except BaseException:
        os.close(fd)
        raise


def identity(s):
    """Return file identity and mutation metadata; no effects, used around reads and writes."""
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def read(base, path, maximum=MAX):
    """Read a captured regular single-link file; return bytes and stable identity, never follow links."""
    names = segments(path)
    parent = directory(base, '/'.join(names[:-1])) if len(names) > 1 else os.dup(base)
    captured = readable = None
    try:
        captured = os.open(names[-1], os.O_PATH | os.O_NOFOLLOW, dir_fd=parent)
        before = os.fstat(captured)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= maximum,
                'unsafe input')
        readable = os.open('/proc/self/fd/' + str(captured), os.O_RDONLY | os.O_NONBLOCK)
        blocks = []
        count = 0
        while True:
            block = os.read(readable, 65536)
            if not block:
                break
            count += len(block)
            require(count <= maximum, 'growing input')
            blocks.append(block)
        require(identity(before) == identity(os.fstat(readable)) ==
                identity(os.stat(names[-1], dir_fd=parent, follow_symlinks=False)), 'input changed')
        require(count == before.st_size, 'short input')
        return b''.join(blocks), identity(before)
    finally:
        for fd in (readable, captured, parent):
            if fd is not None:
                os.close(fd)


def exclusive(base, name, data):
    """Create one fsynced regular file exclusively; preserve partial data on error, never overwrite."""
    require(len(segments(name)) == 1 and len(data) <= MAX, 'invalid output')
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=base)
    try:
        view = memoryview(data)
        while view:
            n = os.write(fd, view)
            require(n > 0, 'short write')
            view = view[n:]
        os.fchmod(fd, 0o444)
        os.fsync(fd)
        require(identity(os.fstat(fd)) == identity(os.stat(name, dir_fd=base, follow_symlinks=False)),
                'output substituted')
    finally:
        os.close(fd)
    os.fsync(base)


def receipt(base, name, value):
    """Persist exclusive JSON and return exact bytes; choose for claims and end receipts, no replacement."""
    raw = json.dumps(value, sort_keys=True, indent=2).encode()
    exclusive(base, name, raw)
    return raw


def bundle(files, manifest, digest):
    """Validate flat exact member bytes against caller-trusted manifest; no allocation or imports."""
    require(manifest in files and sha(files[manifest]) == digest, 'manifest pin mismatch')
    control = decode(files[manifest])
    expected = {manifest}
    for row in control['files']:
        name = row['path']
        require(len(segments(name)) == 1 and name not in expected, 'duplicate/nested member')
        expected.add(name)
        require(name in files and len(files[name]) == row['bytes'] and sha(files[name]) == row['sha256'],
                'member pin mismatch: ' + name)
    require(set(files) == expected, 'bundle membership mismatch')
    return control


def disk_bundle(root, folder, manifest, digest):
    """Read a complete flat pinned bundle; reject directories/links/extras, allocate nothing."""
    fd = directory(root, folder)
    try:
        names = os.listdir(fd)
        require(len(names) <= 40, 'too many members')
        files = {name: read(fd, name)[0] for name in names}
        bundle(files, manifest, digest)
        return files
    finally:
        os.close(fd)


def runtime(slash):
    """Verify interpreter, host and strict environment; return current identity without executing a helper."""
    require(os.name == 'posix' and sys.flags.isolated and sys.flags.no_site and
            sys.dont_write_bytecode and sys.flags.optimize == 0 and dict(os.environ) == ENV,
            'require exact clean non-optimized -I -S -B runtime')
    raw, ident = read(slash, PY[1:])
    require(sha(raw) == PY_SHA and len(raw) == 7477160 and stat.S_IMODE(ident[2]) == 0o755,
            'Python executable drift')
    require(ident[0:2] == [2049, 9024] and ident[5] == 1787222518000000000,
            'parent-observed Python identity drift')
    require(os.readlink('/proc/self/exe') == PY and os.readlink('/usr/bin/python3') == 'python3.14',
            'Python path drift')
    machine, _ = read(slash, 'etc/machine-id', 1024)
    # Parent clarified the actual observer hashes raw bytes, including any trailing newline.
    require(sha(machine) == '838c29ae2852b579e8ff37ce44b07652b3b558d4bdf883bff1bcae335d7beb43',
            'host machine identity mismatch')
    return {'python': ident, 'sha256': sha(raw), 'version': sys.version}


def capacity(root):
    """Check admission plus 256MiB caller allowance; output observation, run bounded read-only du only."""
    require(os.stat('/root').st_dev != os.stat('/data').st_dev, 'filesystem identity')
    v = os.statvfs(ROOT)
    data = os.statvfs('/data')
    mem = next(int(x.split()[1]) * 1024 for x in pathlib.Path('/proc/meminfo').read_text().splitlines()
               if x.startswith('MemAvailable:'))
    du = subprocess.run(['/usr/bin/du', '-s', '-B1', '--', ROOT], env=ENV,
                        capture_output=True, timeout=30)
    match = re.fullmatch(rb'(\d+)\t' + ROOT.encode() + rb'\n?', du.stdout)
    require(du.returncode == 0 and not du.stderr and match is not None, 'du admission failed')
    observed = {'memory': mem, 'root_free': v.f_bavail*v.f_frsize,
                'data_free': data.f_bavail*data.f_frsize, 'allocated': int(match[1])}
    require(mem >= 8*GIB and observed['root_free'] >= 20*GIB+(256<<20) and
            observed['data_free'] >= GIB and observed['allocated']+(256<<20) < 12*GIB, 'capacity gate')
    named = os.stat(ROOT, follow_symlinks=False)
    require((named.st_dev, named.st_ino) == (os.fstat(root).st_dev, os.fstat(root).st_ino), 'root replaced')
    return observed


def absent(root, name):
    """Refuse any existing destination including dangling links; read-only, mkdir/O_EXCL remains authority."""
    try:
        os.stat(name, dir_fd=root, follow_symlinks=False)
    except FileNotFoundError:
        return
    raise RuntimeError('destination already exists: ' + name)


def stopped(signum, frame):
    """Record catchable stop intent; no immediate signal or I/O, main loop forwards only to owned child."""
    global STOP
    STOP = 'collector signal ' + str(signum)


def transfer(root, caller_sha):
    """Receive bounded exact bundles into absent destinations; write hashes/receipts, never stage source."""
    blocks = []
    total = 0
    started = time.monotonic()
    selector = selectors.DefaultSelector()
    os.set_blocking(sys.stdin.fileno(), False)
    selector.register(sys.stdin, selectors.EVENT_READ)
    try:
        while selector.get_map():
            require(STOP is None and time.monotonic()-started < 120, 'transfer input interrupted/timeout')
            for key, _ in selector.select(0.2):
                block = os.read(key.fileobj.fileno(), 65536)
                if not block:
                    selector.unregister(key.fileobj)
                    break
                total += len(block)
                require(total <= MAX, 'transfer exceeds 32MiB')
                blocks.append(block)
    finally:
        selector.close()
    raw = b''.join(blocks)
    receipt(root, 'metadata-transfer-invocation-20261026.log',
            {'input_bytes': len(raw), 'input_sha256': sha(raw), 'received_at': now(),
             'content': 'bounded exact input payload; content is retained in pinned bundles'})
    payload = decode(raw)
    expected = {CALLER, PLAN, PROPOSAL}
    require(set(payload) == expected, 'wrong transfer groups')
    groups = {}
    for folder, encoded in payload.items():
        require(isinstance(encoded, dict) and len(encoded) <= 40, 'transfer member count')
        groups[folder] = {name: base64.b64decode(value, validate=True) for name, value in encoded.items()}
    bundle(groups[CALLER], 'CALLER-MANIFEST.json', caller_sha)
    bundle(groups[PLAN], 'STAGING-MANIFEST.json', PLAN_SHA)
    bundle(groups[PROPOSAL], 'MANIFEST.json', OUTER_SHA)
    runtime_raw = groups[PLAN]['PARENT-PYTHON-RUNTIME-PIN-20261026.json']
    require(sha(runtime_raw) == RUNTIME_SHA, 'runtime receipt pin')
    for name in [*expected, 'metadata-runtime-pin-20261026.json']:
        absent(root, name)
    copied = {}
    for folder, files in groups.items():
        require(STOP is None, 'transfer interrupted')
        capacity(root)
        os.mkdir(folder, 0o700, dir_fd=root)
        os.fsync(root)
        fd = directory(root, folder)
        try:
            for name, blob in files.items():
                require(STOP is None, 'transfer interrupted')
                exclusive(fd, name, blob)
                observed, _ = read(fd, name)
                require(observed == blob, 'transfer readback')
                copied[folder+'/'+name] = {'bytes': len(blob), 'sha256': sha(blob)}
            require(set(os.listdir(fd)) == set(files), 'post-transfer membership')
        finally:
            os.close(fd)
    exclusive(root, 'metadata-runtime-pin-20261026.json', runtime_raw)
    require(read(root, 'metadata-runtime-pin-20261026.json')[0] == runtime_raw, 'runtime transfer readback')
    return {'transfer_complete': True, 'files': copied, 'runtime_receipt_sha256': RUNTIME_SHA,
            'child_exit': None, 'runtime_execution': False}


def child_run(root, action):
    """Capture one child with bounded fsynced output and actual wait status; uncertain stop remains incomplete.
    Inputs: anchored root and stage/launch action. Effects: one child, owned pidfd TERM only on failure.
    No group kill or forced KILL is added; existing wrapper supervises compiler descendants.
    """
    argv = [PY, '-I', '-S', '-B', ROOT+'/'+PLAN+'/stage.py', action,
            '--plan-sha256', PLAN_SHA, '--runtime-sha256', RUNTIME_SHA]
    name = 'metadata-'+action+'-invocation-20261026.log'
    log = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=root)
    proc = None
    pidfd = None
    failure = None
    started = time.monotonic()
    sent = None
    captured = discarded = 0
    digest = hashlib.sha256()
    child_exit = None
    owned = None
    selector = selectors.DefaultSelector()
    try:
        proc = subprocess.Popen(argv, cwd=ROOT, env=ENV, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        pidfd = os.pidfd_open(proc.pid)
        state = pathlib.Path('/proc', str(proc.pid), 'stat').read_text().rsplit(') ', 1)[1].split()
        owned = {'pid': proc.pid, 'pgid': int(state[2]), 'sid': int(state[3]), 'starttime': int(state[19])}
        receipt(root, 'metadata-'+action+'-child-20261026.json', owned)
        os.set_blocking(proc.stdout.fileno(), False)
        selector.register(proc.stdout, selectors.EVENT_READ)
        while True:
            if STOP is not None and failure is None:
                failure = STOP
            if time.monotonic()-started > (1900 if action == 'stage' else 5400) and failure is None:
                failure = 'caller wall bound exceeded'
            if failure and sent is None:
                try:
                    signal.pidfd_send_signal(pidfd, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                sent = time.monotonic()
            for key, _ in selector.select(0.1):
                block = os.read(key.fileobj.fileno(), 65536)
                if not block:
                    selector.unregister(key.fileobj)
                    continue
                keep = block[:max(0, LOG_MAX-captured)]
                view = memoryview(keep)
                while view:
                    n = os.write(log, view)
                    require(n > 0, 'transcript short write')
                    view = view[n:]
                captured += len(keep)
                digest.update(keep)
                discarded += len(block)-len(keep)
                os.fsync(log)
                if discarded:
                    failure = failure or 'transcript cap exceeded; truncated'
            if proc.poll() is not None and not selector.get_map():
                child_exit = proc.wait()
                break
            if sent is not None and time.monotonic()-sent > 60:
                failure = failure or 'stop completion unknown'
                break
    except BaseException as error:
        failure = type(error).__name__ + ': ' + str(error)
        if proc is not None:
            try:
                if pidfd is not None:
                    try:
                        signal.pidfd_send_signal(pidfd, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                    sent = time.monotonic()
                child_exit = proc.wait(timeout=60)
            except BaseException:
                pass
    finally:
        selector.close()
        if proc is not None and proc.stdout is not None:
            proc.stdout.close()
        if pidfd is not None:
            os.close(pidfd)
        os.fsync(log)
        if identity(os.fstat(log)) != identity(os.stat(name, dir_fd=root, follow_symlinks=False)):
            failure = failure or 'transcript path replaced'
        os.close(log)
        os.fsync(root)
    result = {'child_exit': child_exit, 'failure': failure, 'captured_bytes': captured,
              'discarded_bytes': discarded, 'transcript_sha256': digest.hexdigest(),
              'owned_child': owned, 'stop_forwarded': sent is not None, 'child_completion_observed': child_exit is not None,
              'descendant_quiescence': 'requires unchanged supervisor receipts; not inferred by caller'}
    path = ATTEMPT + ('/STAGE-RESULT.json' if action == 'stage' else '/RESULT.json')
    try:
        raw, ident = read(root, path)
        status = decode(raw)
        result['phase_receipt'] = {'path': path, 'bytes': len(raw), 'sha256': sha(raw), 'identity': ident}
        require(status.get('accepted') is True and status.get('source') ==
                '53077c077a71142c43dcca775c14fd632b60c48d', 'phase receipt not accepted')
        if action == 'stage':
            require(status.get('plan_sha256') == PLAN_SHA and status.get('runtime_sha256') == RUNTIME_SHA,
                    'stage receipt control mismatch')
        else:
            require(status.get('tests_executed') is True and not status.get('failure') and
                    not status.get('postcheck_failure'), 'wrapper completion contradiction')
            result['supporting_receipts'] = {}
            for field, name in [('build', 'build-receipt.json'), ('focused_tests', 'focused-tests-receipt.json')]:
                detail_raw, _ = read(root, ATTEMPT+'/'+name)
                detail = decode(detail_raw)
                require(detail == status.get(field) and detail.get('exit') == 0 and
                        detail.get('completed_before_cleanup') is True and not detail.get('failure') and
                        not detail.get('cleanup_failure') and detail.get('stopped_for') == [],
                        'actual command receipt contradicts wrapper: '+field)
                result['supporting_receipts'][name] = {'bytes': len(detail_raw), 'sha256': sha(detail_raw)}
            detail_raw, _ = read(root, ATTEMPT+'/test-events.json')
            detail = decode(detail_raw)
            require(detail.get('accepted') is True and detail.get('top_level') == {'pass': 27, 'fail': 0, 'skip': 0}
                    and detail.get('subtests') == {'pass': 122, 'fail': 0, 'skip': 0}, 'test summary contradiction')
            result['supporting_receipts']['test-events.json'] = {'bytes': len(detail_raw), 'sha256': sha(detail_raw)}
        result['phase_receipt_claims_success'] = True
    except BaseException as error:
        result['phase_receipt_claims_success'] = False
        result['receipt_error'] = type(error).__name__ + ': ' + str(error)
    result['consistent_completion'] = child_exit == 0 and failure is None and not discarded and result['phase_receipt_claims_success']
    return result


def main():
    """Select exactly one separately authorized action; emit exact durable remote receipt or nonzero failure."""
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['transfer', 'stage', 'launch'])
    parser.add_argument('--caller-sha256', required=True)
    args = parser.parse_args()
    require(re.fullmatch('[0-9a-f]{64}', args.caller_sha256), 'caller digest required')
    for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, stopped)
    slash = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    root = None
    end_name = 'metadata-'+args.action+'-exit-20261026.json'
    state = {'action': args.action, 'started_at': now(), 'caller_sha256': args.caller_sha256,
             'plan_sha256': PLAN_SHA, 'outer_sha256': OUTER_SHA, 'runtime_sha256': RUNTIME_SHA,
             'cwd': ROOT, 'environment': ENV, 'consistent_completion': False}
    claimed = False
    try:
        state['runtime'] = runtime(slash)
        root = directory(slash, ROOT[1:])
        for name in [end_name, 'metadata-'+args.action+'-invocation-20261026.log',
                     'metadata-'+args.action+'-claim-20261026.json', 'metadata-'+args.action+'-child-20261026.json']:
            absent(root, name)
        state['capacity'] = capacity(root)
        if args.action == 'transfer':
            receipt(root, 'metadata-transfer-claim-20261026.json', state)
            claimed = True
            state.update(transfer(root, args.caller_sha256))
            state['consistent_completion'] = STOP is None
        else:
            caller = disk_bundle(root, CALLER, 'CALLER-MANIFEST.json', args.caller_sha256)
            own, _ = read(root, CALLER+'/remote.py')
            require(own == caller['remote.py'] and os.path.abspath(__file__) == ROOT+'/'+CALLER+'/remote.py', 'entry mismatch')
            plan = disk_bundle(root, PLAN, 'STAGING-MANIFEST.json', PLAN_SHA)
            require(sha(plan['stage.py']) == STAGER_SHA, 'stager drift')
            disk_bundle(root, PROPOSAL, 'MANIFEST.json', OUTER_SHA)
            require(sha(read(root, 'metadata-runtime-pin-20261026.json')[0]) == RUNTIME_SHA, 'runtime control drift')
            prior, _ = read(root, 'metadata-transfer-exit-20261026.json')
            require(decode(prior).get('consistent_completion') is True and
                    decode(prior).get('caller_sha256') == args.caller_sha256, 'transfer not accepted')
            if args.action == 'launch':
                prior, _ = read(root, 'metadata-stage-exit-20261026.json')
                require(decode(prior).get('consistent_completion') is True and
                        decode(prior).get('caller_sha256') == args.caller_sha256, 'caller stage not accepted')
            state['child_argv'] = [PY, '-I', '-S', '-B', ROOT+'/'+PLAN+'/stage.py', args.action,
                                   '--plan-sha256', PLAN_SHA, '--runtime-sha256', RUNTIME_SHA]
            receipt(root, 'metadata-'+args.action+'-claim-20261026.json', state)
            claimed = True
            state.update(child_run(root, args.action))
        require(STOP is None, 'collector interrupted')
        named = os.stat(ROOT, follow_symlinks=False)
        require((named.st_dev, named.st_ino) == (os.fstat(root).st_dev, os.fstat(root).st_ino), 'root replaced before receipt')
    except BaseException as error:
        state['failure'] = type(error).__name__ + ': ' + str(error)
        state['consistent_completion'] = False
    state['finished_at'] = now()
    try:
        require(root is not None and claimed, 'no owned invocation claim; external transcript is evidence')
        raw = receipt(root, end_name, state)
        envelope = {'receipt_b64': base64.b64encode(raw).decode(), 'sha256': sha(raw)}
        print(json.dumps(envelope, sort_keys=True), flush=True)
    finally:
        if root is not None:
            os.close(root)
        os.close(slash)
    return 0 if state['consistent_completion'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
