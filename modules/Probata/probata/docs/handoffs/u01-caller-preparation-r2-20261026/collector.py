"""Collect one explicitly scheduled U01 transfer/stage/launch over the fixed SSH transport.
Inputs: action and independently reviewed caller-manifest SHA; exact local sibling bundles.
Outputs: exclusive fsynced local claim, bounded SSH transcripts and reconciled actual-exit receipt.
Effects when authorized: one foreground SSH child; no retries, cleanup, remote stop sweep or deployment.
Use separate invocations for transfer, stage and launch; never import/run during preparation.
"""
import argparse
import base64
import datetime
import hashlib
import json
import os
import pathlib
import queue
import re
import shlex
import stat
import subprocess
import sys
import threading
import time
import zlib

WORK = pathlib.Path('E:/AI_Workspace/Projects/Propria/_worktrees/wb-native-metadata-release-20261026')
PROOFS = WORK/'modules/Probata/probata/docs/handoffs'
HERE = PROOFS/'u01-caller-preparation-r2-20261026'
REMOTE = '/root/wb-u01-curated-20261026'
SSH = 'C:/Windows/System32/OpenSSH/ssh.exe'
KEY = 'C:/Users/matts/.ssh/ovh'
KNOWN = 'C:/Users/matts/.ssh/known_hosts'
HOST = 'root@100.91.190.107'
PY = '/usr/bin/python3.14'
PY_SHA = '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'
MAX = 32 << 20
LOG_MAX = 16 << 20


def require(value, message):
    """Reject invalid input with an exception; no effects, remains active under optimized Python."""
    if not value:
        raise RuntimeError(message)


def now():
    """Return UTC receipt time without external effects; used for transport start/end observations."""
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw):
    """Return bytes SHA256 without I/O; choose for all exact bundle/receipt identity comparisons."""
    return hashlib.sha256(raw).hexdigest()


def read(path):
    """Read bounded stable ordinary local file; refuse symlinks/reparse points/multiple links and drift."""
    for parent in [path, *path.parents]:
        s = parent.lstat()
        require(not stat.S_ISLNK(s.st_mode) and not getattr(s, 'st_file_attributes', 0) & 0x400,
                'local symlink/reparse point: '+str(parent))
    before = path.stat()
    require(path.is_file() and before.st_size <= MAX and before.st_nlink == 1, 'unsafe local input')
    raw = path.read_bytes()
    after = path.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns) and len(raw) == before.st_size,
            'local input changed')
    return raw


def persist(path, raw):
    """Create and fsync exclusive local output; preserve partial bytes on failure, never resume/overwrite."""
    require(len(raw) <= MAX, 'local output bound')
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    # Windows stdlib fsync flushes file contents; directory-entry power-loss durability is not claimed.


def read_system_ssh():
    """Read only the fixed trusted Windows SSH executable with its observed two system hardlinks.
    Inputs: fixed SSH constant, no caller-selected path or opt-out. Outputs: bounded bytes.
    Effects: read-only file open/hash input; no execution. Compare named and open-file identities
    before/after reading. Use only for SSH; all bundle/proof/receipt reads retain read()'s nlink1 rule.
    """
    require(SSH == 'C:/Windows/System32/OpenSSH/ssh.exe', 'fixed system executable only')
    path = pathlib.Path(SSH)

    def identity(value):
        """Return stable named/descriptor identity fields; no effects, omit name-derived Windows execute bits."""
        return (value.st_dev, value.st_ino, stat.S_IFMT(value.st_mode), value.st_nlink,
                value.st_size, value.st_mtime_ns, value.st_ctime_ns)

    def checked(value):
        """Require bounded regular non-reparse system file with exactly two links; return identity, no I/O."""
        require(stat.S_ISREG(value.st_mode) and not getattr(value, 'st_file_attributes', 0) & 0x400
                and value.st_nlink == 2 and 0 <= value.st_size <= MAX, 'unsafe fixed SSH executable')
        return identity(value)

    for parent in path.parents:
        value = parent.lstat()
        require(stat.S_ISDIR(value.st_mode) and not stat.S_ISLNK(value.st_mode)
                and not getattr(value, 'st_file_attributes', 0) & 0x400, 'unsafe SSH ancestor')
    before = checked(path.lstat())
    with path.open('rb') as stream:
        require(checked(os.fstat(stream.fileno())) == before, 'SSH changed before open')
        raw = stream.read(MAX+1)
        require(len(raw) == before[4] and len(raw) <= MAX, 'SSH grew or short read')
        require(checked(os.fstat(stream.fileno())) == before == checked(path.lstat()), 'SSH changed during read')
    for parent in path.parents:
        value = parent.lstat()
        require(stat.S_ISDIR(value.st_mode) and not stat.S_ISLNK(value.st_mode)
                and not getattr(value, 'st_file_attributes', 0) & 0x400, 'SSH ancestor changed')
    return raw


def bundle(folder, manifest, digest):
    """Verify exact flat local bundle membership and pins; return bytes, without executing members."""
    raw = read(folder/manifest)
    require(sha(raw) == digest, 'manifest mismatch')
    rows = json.loads(raw)['files']
    files = {manifest: raw}
    for row in rows:
        name = row['path']
        require(re.fullmatch(r'[A-Za-z0-9_.-]+', name) and name not in files, 'member name')
        data = read(folder/name)
        require(len(data) == row['bytes'] and sha(data) == row['sha256'], 'member mismatch: '+name)
        files[name] = data
    require({p.name for p in folder.iterdir()} == set(files), 'extra local members')
    return files


def drain(stream, tag, events):
    """Read one transport pipe into bounded queue; output blocks/EOF/error, no filesystem mutation."""
    try:
        while True:
            block = stream.read(65536)
            if not block:
                break
            events.put((tag, block))
    except BaseException as error:
        events.put(('error', type(error).__name__+': '+str(error)))
    finally:
        events.put((tag, None))


def feed(stream, payload, errors):
    """Write bounded transfer input and EOF; retain exceptions for main receipt, never retry writes."""
    try:
        stream.write(payload)
        stream.flush()
        stream.close()
    except BaseException as error:
        errors.append(type(error).__name__+': '+str(error))


def transport(argv, payload, folder, seconds):
    """Run one SSH handle with bounded transcript retention and actual local wait status.
    Inputs: pinned argv/payload and new folder. Effects: local SSH child and two fsynced logs.
    On loss/timeout kill only the local SSH handle; remote liveness stays unknown, never infer stop.
    """
    logs = {tag: (folder/(tag+'.log')).open('xb') for tag in ('stdout', 'stderr')}
    counts = {tag: 0 for tag in logs}
    dropped = {tag: 0 for tag in logs}
    events = queue.Queue(maxsize=16)
    readers = []
    errors = []
    proc = None
    failure = None
    exit_code = None
    start = time.monotonic()
    try:
        env = {'SystemRoot': 'C:/Windows', 'WINDIR': 'C:/Windows',
               'PATH': 'C:/Windows/System32/OpenSSH;C:/Windows/System32',
               'USERPROFILE': 'C:/Users/matts', 'TEMP': str(folder), 'TMP': str(folder)}
        proc = subprocess.Popen(argv, cwd=WORK, env=env, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        persist(folder/'transport-child.json', json.dumps({'pid': proc.pid, 'started_at': now()}).encode())
        for tag, stream in [('stdout', proc.stdout), ('stderr', proc.stderr)]:
            thread = threading.Thread(target=drain, args=(stream, tag, events), daemon=True)
            thread.start()
            readers.append(thread)
        writer = threading.Thread(target=feed, args=(proc.stdin, payload, errors), daemon=True)
        writer.start()
        done = set()
        while len(done) != 2:
            require(time.monotonic()-start < seconds, 'transport wall bound exceeded')
            try:
                tag, value = events.get(timeout=0.2)
            except queue.Empty:
                continue
            require(tag != 'error', str(value))
            if value is None:
                done.add(tag)
                continue
            keep = value[:max(0, LOG_MAX-counts[tag])]
            logs[tag].write(keep)
            logs[tag].flush()
            os.fsync(logs[tag].fileno())
            counts[tag] += len(keep)
            dropped[tag] += len(value)-len(keep)
            require(not dropped[tag], 'transport transcript cap exceeded')
        exit_code = proc.wait(timeout=max(1, seconds-(time.monotonic()-start)))
        writer.join(timeout=5)
        require(not writer.is_alive() and not errors, 'transfer input completion unknown: '+repr(errors))
    except BaseException as error:
        failure = type(error).__name__+': '+str(error)
        if proc is not None:
            try:
                proc.kill()  # Direct local Popen handle only; never an SSH remote kill or PID sweep.
                exit_code = proc.wait(timeout=10)
            except BaseException as stop_error:
                failure += '; local SSH stop unconfirmed: '+str(stop_error)
    finally:
        for stream in logs.values():
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
    return {'ssh_exit': exit_code, 'failure': failure, 'captured_bytes': counts,
            'discarded_bytes': dropped, 'input_errors': errors,
            'remote_stop_confirmed': False, 'elapsed_seconds': time.monotonic()-start}


def main():
    """Validate immutable controls, collect one action and reconcile exits; no chained action or retry."""
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['transfer', 'stage', 'launch'])
    parser.add_argument('--manifest-sha256', required=True)
    args = parser.parse_args()
    require(os.name == 'nt' and pathlib.Path(__file__).absolute() == HERE/'collector.py', 'fixed Windows entry only')
    require(re.fullmatch('[0-9a-f]{64}', args.manifest_sha256), 'trusted manifest digest required')
    own = bundle(HERE, 'CALLER-MANIFEST.json', args.manifest_sha256)
    plan = bundle(PROOFS/'u01-safe-staging-preparation-20261026', 'STAGING-MANIFEST.json',
                  '90f6f5c76b0eb18869cfa08abfebdb24396e25c5d12d0de83847b7f42ed42415')
    outer = bundle(PROOFS/'u01-metadata-verification-proposal-20261026', 'MANIFEST.json',
                   '8cb5999904cce39e3942743ad78633183f8b226725be5ec09b23571480d03712')
    read_system_ssh()  # Only the fixed system executable permits its observed two hardlinks.
    read(pathlib.Path(KNOWN))  # Single-link host-key input; never read private-key bytes.
    require(pathlib.Path(KEY).is_file(), 'configured key absent')
    bootstrap = ("import base64,hashlib,zlib; b=zlib.decompress(base64.b64decode("+repr(base64.b64encode(zlib.compress(own['remote.py'], 9)).decode())+
                 ")); h=hashlib.sha256(b).hexdigest(); "
                 "h=="+repr(sha(own['remote.py']))+" or (_ for _ in ()).throw(RuntimeError('bootstrap pin')); "
                 "exec(compile(b,'<pinned-remote-collector>','exec'))")
    python = [PY, '-I', '-S', '-B']
    if args.action == 'transfer':
        python += ['-c', bootstrap]
    else:
        python += [REMOTE+'/metadata-caller-20261026/remote.py']
    python += [args.action, '--caller-sha256', args.manifest_sha256]
    check = 'test "$(/usr/bin/sha256sum '+shlex.quote(PY)+' | /usr/bin/cut -d " " -f 1)" = '+shlex.quote(PY_SHA)
    if args.action != 'transfer':
        check += ' && test "$(/usr/bin/sha256sum '+shlex.quote(REMOTE+'/metadata-caller-20261026/remote.py')+' | /usr/bin/cut -d " " -f 1)" = '+shlex.quote(sha(own['remote.py']))
    command = check+' && cd '+shlex.quote(REMOTE)+' && exec '+shlex.join(
        ['/usr/bin/env', '-i', 'PATH=/usr/bin:/bin', 'LANG=C.UTF-8', 'LC_ALL=C', *python])
    argv = [SSH, '-T', '-F', 'NUL', '-i', KEY, '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes',
            '-o', 'StrictHostKeyChecking=yes', '-o', 'UserKnownHostsFile='+KNOWN,
            '-o', 'ConnectTimeout=15', '-o', 'ServerAliveInterval=15', '-o', 'ServerAliveCountMax=2', HOST, command]
    require(len(subprocess.list2cmdline(argv).encode('utf-16-le'))//2 < 32000,
            'Windows command line bound; no alternate transport or split fallback')
    payload = b''
    if args.action == 'transfer':
        payload = json.dumps({folder: {name: base64.b64encode(data).decode() for name, data in files.items()}
                              for folder, files in [('metadata-caller-20261026', own),
                                                   ('metadata-safe-stage-20261026', plan),
                                                   ('metadata-proposal-f8606feb8', outer)]}).encode()
    require(len(payload) <= MAX, 'payload too large')
    base = WORK/'.local/u01-caller-records-20261026'
    for parent in [(WORK/'.local'), WORK, *WORK.parents]:
        current = parent.lstat()
        require(stat.S_ISDIR(current.st_mode) and not stat.S_ISLNK(current.st_mode) and
                not getattr(current, 'st_file_attributes', 0) & 0x400, 'unsafe local output ancestor')
    if not base.exists():
        base.mkdir(mode=0o700)
    require(base.is_dir() and not base.is_symlink() and not getattr(base.lstat(), 'st_file_attributes', 0) & 0x400, 'unsafe receipt parent')
    folder = base/args.action
    folder.mkdir(mode=0o700)  # Existing directory/link/file refuses, no reuse.
    state = {'action': args.action, 'started_at': now(), 'caller_sha256': args.manifest_sha256,
             'command': argv, 'payload_bytes': len(payload), 'payload_sha256': sha(payload),
             'ssh_executable_sha256': sha(read_system_ssh()),
             'known_hosts_sha256': sha(read(pathlib.Path(KNOWN))), 'consistent_completion': False}
    persist(folder/'invocation.json', json.dumps(state, indent=2).encode())
    try:
        state.update(transport(argv, payload, folder, 600 if args.action == 'transfer' else 2100 if args.action == 'stage' else 5700))
        raw = read(folder/'stdout.log')
        envelope = json.loads(raw)
        require(set(envelope) == {'receipt_b64', 'sha256'}, 'unexpected remote output')
        remote = base64.b64decode(envelope['receipt_b64'], validate=True)
        require(sha(remote) == envelope['sha256'], 'remote receipt digest mismatch')
        persist(folder/'remote-exit.json', remote)
        value = json.loads(remote)
        require(state['ssh_exit'] == 0 and state['failure'] is None, 'transport incomplete/nonzero')
        require(value['action'] == args.action and value['caller_sha256'] == args.manifest_sha256 and
                value['consistent_completion'] is True, 'remote exit mismatch/incomplete')
        if args.action != 'transfer':
            require(value.get('child_exit') == 0 and value.get('phase_receipt_claims_success') is True,
                    'child/phase status inconsistency')
        state['remote_receipt_sha256'] = sha(remote)
        state['consistent_completion'] = True
    except BaseException as error:
        state['collection_failure'] = type(error).__name__+': '+str(error)
    state['finished_at'] = now()
    state['interpretation'] = 'collector consistency only; full underlying phase proof requires independent review'
    persist(folder/'actual-exit.json', json.dumps(state, indent=2).encode())
    print(json.dumps({'action': args.action, 'consistent_completion': state['consistent_completion'], 'receipt': str(folder/'actual-exit.json')}))
    return 0 if state['consistent_completion'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
