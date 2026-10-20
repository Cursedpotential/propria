"""Find and verify copies on this actual device without downloading, syncing or modifying files.

Inputs: a filename or absolute path, operator-authorized roots, optional SHA-256.
Outputs: bounded candidates or a timestamped presence/readability/hash receipt.
Effects: metadata and bounded file reads only. Pick find for unknown locations and
verify for an exact candidate. The stdio adapter takes its roots from configuration,
never from the request. Indexed paths are candidates, not verification receipts.
"""
from __future__ import annotations
import hashlib, json, os, socket, stat, sys, time
from datetime import datetime, timezone
from pathlib import Path

CLOUD = 0x1000 | 0x40000 | 0x400000
REPARSE = 0x400
MAX_HASH = 64 * 1024 * 1024
DENIED = {'.env', '.secrets', '.git', '.ssh', '.aws', 'node_modules', '__pycache__'}


def now():
    """Return an observation time, not an inferred source creation time."""
    return datetime.now(timezone.utc).isoformat()


def allowed_path(path, roots):
    """Resolve a lexical absolute path within an explicitly authorized root; no I/O."""
    if not isinstance(path, str) or not os.path.isabs(path) or '\x00' in path:
        raise ValueError('An absolute path on the selected device is required.')
    p = Path(os.path.abspath(path))
    candidates = [Path(os.path.abspath(r)) for r in roots if p.is_relative_to(Path(os.path.abspath(r)))]
    if not candidates or any(part in DENIED or part.startswith('.env.') for part in p.parts):
        raise PermissionError('Path is outside the authorized locations or is a protected configuration path.')
    return p, max(candidates, key=lambda r: len(r.parts))


def path_metadata(p, root):
    """Check each path component without following a symlink or cloud placeholder."""
    chain = [root] + [root.joinpath(*p.relative_to(root).parts[:i]) for i in range(1, len(p.relative_to(root).parts)+1)]
    final = None
    for entry in chain:
        final = entry.lstat()
        attrs = getattr(final, 'st_file_attributes', 0)
        if attrs & CLOUD:
            return final, 'cloud_placeholder'
        if stat.S_ISLNK(final.st_mode) or attrs & REPARSE:
            return final, 'indirection_unverified'
    return final, None


def safe_open(p, root):
    """Open metadata-first without following the final link or recalling remote bytes."""
    if os.name == 'nt':
        import ctypes, msvcrt
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                      wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        kernel.CreateFileW.restype = wintypes.HANDLE
        handle = kernel.CreateFileW(str(p), 0x80000000, 7, None, 3, 0x00300000, None)
        if handle == wintypes.HANDLE(-1).value:
            raise PermissionError('The local file could not be opened without recall.')
        class Info(ctypes.Structure):
            _fields_ = [('attributes', wintypes.DWORD), ('tag', wintypes.DWORD)]
        info = Info()
        kernel.GetFileInformationByHandleEx.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
        kernel.GetFinalPathNameByHandleW.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        try:
            if not kernel.GetFileInformationByHandleEx(handle, 9, ctypes.byref(info), ctypes.sizeof(info)):
                raise PermissionError('Cannot verify the opened file attributes.')
            if info.attributes & (CLOUD | REPARSE):
                raise PermissionError('File became a placeholder or reparse point; no bytes read.')
            buf = ctypes.create_unicode_buffer(32768)
            n = kernel.GetFinalPathNameByHandleW(handle, buf, len(buf), 0)
            if not n or n >= len(buf):
                raise PermissionError('Cannot verify the opened file location.')
            final = buf.value.removeprefix('\\\\?\\')
            if not Path(final).is_relative_to(root):
                raise PermissionError('Opened file escaped the authorized root.')
            fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
            handle = None
            return os.fdopen(fd, 'rb')
        finally:
            if handle is not None:
                kernel.CloseHandle(handle)
    fd = os.open(p, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise PermissionError('Only regular files can be read.')
        descriptor = Path('/proc/self/fd') / str(fd)
        final = Path(os.path.realpath(descriptor)) if descriptor.exists() else p.resolve(strict=True)
        if not final.is_relative_to(root.resolve(strict=True)):
            raise PermissionError('Opened file escaped the authorized root.')
        return os.fdopen(fd, 'rb')
    except BaseException:
        os.close(fd)
        raise


def verify(path, roots, expected_sha256=None, hash_bytes=False, device=None):
    """Verify one live path, keeping presence, read access and version match separate."""
    receipt = {'device': device or socket.gethostname(), 'path': path, 'checked_at': now(),
               'state': 'unverified', 'readable': None, 'sha256': None, 'matches_expected': None,
               'bytes_read': 0, 'downloaded': False, 'source_modified': False}
    if expected_sha256 is not None and (not isinstance(expected_sha256, str) or
            len(expected_sha256) != 64 or any(c not in '0123456789abcdefABCDEF' for c in expected_sha256)):
        raise ValueError('Expected SHA-256 must contain exactly 64 hexadecimal characters.')
    try:
        p, root = allowed_path(path, roots)
        before, blocked = path_metadata(p, root)
        receipt.update(path=str(p), checked_root=str(root))
        if blocked:
            receipt.update(state=blocked, reason='No file data read or hydrated.'); return receipt
        if not stat.S_ISREG(before.st_mode):
            receipt.update(state='not_a_regular_file'); return receipt
        receipt.update(state='present', size=before.st_size,
                       modified_at=datetime.fromtimestamp(before.st_mtime, timezone.utc).isoformat())
        wants_hash = bool(hash_bytes or expected_sha256)
        cap = MAX_HASH if wants_hash else 65536
        if wants_hash and before.st_size > cap:
            receipt.update(hash_state='over_size_limit', reason='Present; full hash not attempted.'); return receipt
        with safe_open(p, root) as stream:
            opened = os.fstat(stream.fileno())
            if (opened.st_ino, opened.st_dev, opened.st_size, opened.st_mtime_ns) != (before.st_ino, before.st_dev, before.st_size, before.st_mtime_ns):
                receipt.update(state='changed_during_check'); return receipt
            digest = hashlib.sha256()
            while receipt['bytes_read'] <= cap:
                data = stream.read(min(65536, cap + 1 - receipt['bytes_read']))
                if not data: break
                receipt['bytes_read'] += len(data); digest.update(data)
                if not wants_hash: break
            after = os.fstat(stream.fileno())
        if (opened.st_size, opened.st_mtime_ns) != (after.st_size, after.st_mtime_ns) or receipt['bytes_read'] > cap:
            receipt.update(state='changed_during_check'); return receipt
        receipt.update(state='readable_copy', readable=True)
        if wants_hash:
            receipt['sha256'] = digest.hexdigest()
            receipt['hash_state'] = 'complete'
            if expected_sha256:
                receipt['matches_expected'] = digest.hexdigest() == expected_sha256.lower()
                receipt['state'] = 'matching_copy' if receipt['matches_expected'] else 'different_copy'
        return receipt
    except FileNotFoundError:
        receipt.update(state='not_found', reason='Not found at this checked path; other locations were not ruled out.')
    except PermissionError as exc:
        receipt.update(state='permission_denied', reason=str(exc), readable=False)
    except OSError:
        receipt.update(state='unavailable', reason='Filesystem check failed; this is not proof the file is absent.')
    return receipt


def find(filename, roots, limit=30, max_entries=20000, seconds=5, device=None):
    """Find filename candidates in bounded authorized locations; never claim a global absence."""
    if not isinstance(filename, str) or not filename or len(filename)>255 or '/' in filename or '\\' in filename:
        raise ValueError('Search by a filename or part of its name, not a path.')
    if not 1 <= limit <= 100: raise ValueError('Limit must be between 1 and 100.')
    output = {'device': device or socket.gethostname(), 'query': filename, 'checked_at': now(),
              'candidates': [], 'checked_roots': [], 'complete_within_roots': True,
              'coverage': [], 'entries_examined': 0, 'global_absence_proven': False, 'excluded_names': sorted(DENIED)}
    deadline = time.monotonic()+seconds
    for raw in roots:
        root = Path(os.path.abspath(raw)); output['checked_roots'].append(str(root)); stack=[root]
        while stack:
            if time.monotonic() >= deadline or output['entries_examined'] >= max_entries or len(output['candidates'])>=limit:
                output['complete_within_roots']=False; output['coverage'].append({'root':str(root),'state':'limit_reached'}); stack=[]; break
            directory = stack.pop()
            try:
                _, blocked=path_metadata(directory,root)
                if blocked:
                    output['complete_within_roots']=False; output['coverage'].append({'path':str(directory),'state':blocked}); continue
                with os.scandir(directory) as entries:
                    for entry in entries:
                        output['entries_examined']+=1
                        if time.monotonic()>=deadline or output['entries_examined']>=max_entries:
                            output['complete_within_roots']=False; stack=[]; break
                        if entry.name in DENIED or entry.name.startswith('.env.'):continue
                        info=entry.stat(follow_symlinks=False)
                        flags=getattr(info,'st_file_attributes',0)
                        if entry.is_symlink() or flags&(CLOUD|REPARSE):
                            output['complete_within_roots']=False
                            output['coverage'].append({'path':entry.path,'state':'cloud_placeholder' if flags&CLOUD else 'indirection_unverified'})
                            if filename.casefold() in entry.name.casefold():output['candidates'].append({'device':output['device'],'path':entry.path,'state':'candidate_unverified'})
                        elif stat.S_ISDIR(info.st_mode):
                            stack.append(Path(entry.path))
                        elif filename.casefold() in entry.name.casefold():
                            output['candidates'].append({'device':output['device'],'path':entry.path,'state':'candidate_unverified'})
                            if len(output['candidates'])>=limit:output['complete_within_roots']=False;stack=[];break
            except (OSError, ValueError):
                output['complete_within_roots']=False;output['coverage'].append({'path':str(directory),'state':'unavailable'})
    output['state']='candidates_found' if output['candidates'] else 'not_found_in_checked_locations' if output['complete_within_roots'] else 'inconclusive'
    return output


def main():
    """Serve one bounded JSON request on stdin; use only operator-configured roots."""
    roots=json.loads(os.environ.get('PROPRIA_LOCAL_COPY_ROOTS','[]'))
    if not isinstance(roots,list) or not roots or any(not isinstance(r,str) or not os.path.isabs(r) for r in roots):
        raise ValueError('Configure explicit absolute PROPRIA_LOCAL_COPY_ROOTS before use.')
    raw=sys.stdin.read(65537)
    if len(raw)>65536:raise ValueError('Request exceeds limit.')
    request=json.loads(raw)
    if request.get('action')=='find':result=find(request['filename'],roots,request.get('limit',30))
    elif request.get('action')=='verify':result=verify(request['path'],roots,request.get('expected_sha256'),request.get('hash_bytes',False))
    else:raise ValueError('Use find or verify.')
    print(json.dumps(result,ensure_ascii=False))

if __name__=='__main__':main()
