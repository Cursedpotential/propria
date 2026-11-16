"""Provider hook interface and the shared helpers every detector uses.

> **HARD RULES (Matt, 2026-11-16 02:05; full text at the top of ``docs/OWNER-RULES.md``).**
> 1. **Never split a file.** One file is never cut into several packages or turned into many files.
> 2. **Dependent files stay with their file.** A package is a file plus the files and folders that depend on it
>    (an SMS XML with its ``attachments/`` and ``.derived/``; a thread folder with its media; an HTML page with
>    its folder of subpages). Matt, 02:02: "It only becomes part of the package because it is dependent."
>
> A detector reads names and a bounded header, fingerprints, says what it is, recommends CANDIDATES and stops: no
> record parse, no extraction, no normalized messages, parsed text or chunks. Matt reshapes the candidates at
> approval (takes files out, splits, merges, packages at a higher folder level).

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (S5 helpers and fingerprint; S5b boundary helpers and rule text)_
"""
from __future__ import annotations
from typing import Iterable, Protocol
from ..models import Container, Package, PackageMember
from ..reader import SourceReader

#: Short form of the owner's two hard rules, carried in every detector's capabilities.
RULE = ('HARD RULES (Matt, 2026-11-16 02:05): 1) never split a file - one file is never cut into several packages '
        'or turned into many files; 2) dependent files stay with their file - a package is a file plus the files '
        'and folders that depend on it. Detectors read names and headers, recommend candidates and stop; Matt '
        'reshapes them at approval. See docs/OWNER-RULES.md.')

#: Bytes a detector may read from the start of a file to recognize it (a bounded prefix, never the whole file).
HEAD_BYTES = 16384

#: Archive suffixes a detector keeps whole: a ZIP or TAR is one file, so it is one package and is never cut up.
ARCHIVE_SUFFIXES = ('.zip', '.tar', '.tar.gz', '.tgz', '.7z', '.rar')


class Detector(Protocol):
    """A provider detector: recognizes an export and recommends candidate packages. It never changes a source."""
    name: str
    version: str
    def detect(self, container: Container, reader: SourceReader) -> tuple[list[Package],list[dict]]:
        """Return (candidate packages, findings) for one candidate container. Follows ``RULE``."""
        ...


def uri(reader: SourceReader, key: str) -> str:
    """The URI the storage reports for a member key, or ``unresolved:<key>`` when it cannot see the file."""
    info=reader.store.stat(key)
    return info.uri if info else 'unresolved:'+key


def head(reader: SourceReader, key: str, n: int = HEAD_BYTES) -> bytes:
    """Read at most ``n`` bytes from the start of one file (signature and header only). Raises on an unreadable file."""
    with reader.store.open(key) as handle:
        return handle.read(n)


def is_archive(path: str) -> bool:
    """True when ``path`` names an archive file (``ARCHIVE_SUFFIXES``), which always stays one whole package."""
    return path.lower().endswith(ARCHIVE_SUFFIXES)


def export_root(container: Container) -> str:
    """The export folder prefix (``'<export folder>/'`` or ``''``) the container's foldered members sit under.

    Input: one candidate container. Output: ``export_key + '/'`` when every member that sits in a folder starts with
    it (an export scanned from above its own folder; loose siblings such as the export's own ZIP beside it do not
    count), else ``''``. Providers refine this from their own folder names (``facebook.export_root_of``,
    ``snapchat.export_root_of``). Pure; reads no file.
    """
    key = (container.export_key or '').strip('/')
    foldered = [p for p in container.members if '/' in p]
    if key and foldered and all(p.startswith(key + '/') for p in foldered):
        return key + '/'
    return ''


def unique_root(roots: Iterable[str], fallback: str = '') -> str:
    """The one export root the provider's own folder names point to, or ``fallback`` when they disagree or say nothing."""
    found = set(roots)
    return found.pop() if len(found) == 1 else fallback


def shallowest_file_folder(paths: Iterable[str], root: str = '') -> dict[str, str]:
    """Map each path to the shallowest folder below ``root`` on its path that directly holds a file.

    This is the folder-structure boundary for "one directory" candidates: an activity folder with its media
    subfolders stays together, while a wrapper folder that holds only folders (``your_facebook_activity/``) is
    looked through. A path outside ``root`` is measured from the scan root. Inputs: the paths and the export root
    prefix. Output: ``{path: folder}``, where ``folder`` is a prefix ending in ``/``, or ``''`` for a file directly in
    the export root (a loose file, its own candidate). Pure; names only.
    """
    paths = list(paths)
    holders = {p[:p.rfind('/') + 1] for p in paths}
    out: dict[str, str] = {}
    for path in paths:
        base = root if root and path.startswith(root) else ''
        parts = path[len(base):].split('/')[:-1]
        out[path] = ''
        for depth in range(1, len(parts) + 1):
            folder = base + '/'.join(parts[:depth]) + '/'
            if folder in holders:
                out[path] = folder
                break
    return out


def label_of(key: str) -> str:
    """A package's readable ``group_key`` from its path key: the last file or folder name, never a slash.

    Matt's package and folder name is one path segment (``membership.package_folder`` refuses a slash), so a default
    name taken from ``group_key`` must be one too; the full path stays in ``identity``. Pure.
    """
    return key.rstrip('/').rsplit('/', 1)[-1] or key


def whole_members(reader: SourceReader, paths: Iterable[str], role_of) -> tuple[list[PackageMember], dict]:
    """Make one member per whole file, in path order, and the package fingerprint from storage metadata only.

    Inputs: the reader, the member paths and ``role_of(path) -> str``. Output: (members, fingerprint), where the
    fingerprint holds ``files``, ``bytes`` and, for a one-file package, that file's ``size`` and whichever of
    ``sha256``, ``sha1``, ``md5``, ``etag`` and ``version_id`` the storage or catalog already knows. Reads no
    file bytes: one ``stat`` per member, which the member URI needs anyway. Never opens a ZIP or a record, and
    never sets a record pointer: every member is a whole file.
    """
    members, total, infos = [], 0, []
    for path in sorted(set(paths)):
        info = reader.store.stat(path)
        size = info.size if info else None
        total += size or 0
        infos.append(info)
        members.append(PackageMember(info.uri if info else 'unresolved:' + path, role_of(path), path,
                                     sha256=getattr(info, 'sha256', None), metadata={'size': size}))
    fingerprint = {'files': len(members), 'bytes': total}
    if len(infos) == 1 and infos[0] is not None:
        one = infos[0]
        meta = dict(getattr(one, 'metadata', None) or {})
        fingerprint.update({k: v for k, v in (('size', one.size), ('sha256', one.sha256), ('sha1', meta.get('sha1')),
                                              ('md5', meta.get('md5')), ('etag', one.etag),
                                              ('version_id', one.version_id)) if v is not None})
    return members, fingerprint
