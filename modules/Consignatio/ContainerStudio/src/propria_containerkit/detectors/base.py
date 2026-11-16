"""Provider hook interface and the shared whole-export helpers every detector uses.

> **HARD RULE: DETECTORS ONLY DETECT. PACKAGES STAY WHOLE** (Matt, 2026-11-16 00:22; full text at the top of
> ``docs/OWNER-RULES.md``). A detector reads a file, fingerprints it, says what it is and recommends a package,
> then it stops. It never splits a file, never extracts members, never stores normalized messages, parsed text
> or chunks. A package keeps its files, folders, ZIPs and folder structure together, exactly as they arrived.
> One source file or one export is one package, never one per thread, contact, conversation or message.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (whole-export helpers and fingerprint, task S5)_
"""
from __future__ import annotations
from typing import Iterable, Protocol
from ..models import Container, Package, PackageMember
from ..reader import SourceReader

#: Short form of the owner's rule, quoted in every detector's docstring and capabilities.
RULE = ('HARD RULE (Matt, 2026-11-16): detectors only detect. Read, fingerprint, say what it is, recommend a '
        'package, stop. Never split a file, extract members, or store normalized messages, parsed text or chunks. '
        'One source file or export is one package. See docs/OWNER-RULES.md.')

#: Bytes a detector may read from the start of a file to recognize it (a bounded prefix, never the whole file).
HEAD_BYTES = 16384


class Detector(Protocol):
    """A provider detector: recognizes one export and recommends its package. It never changes a source."""
    name: str
    version: str
    def detect(self, container: Container, reader: SourceReader) -> tuple[list[Package],list[dict]]:
        """Return (recommended packages, findings) for one candidate container. Follows ``RULE``."""
        ...


def uri(reader: SourceReader, key: str) -> str:
    """The URI the storage reports for a member key, or ``unresolved:<key>`` when it cannot see the file."""
    info=reader.store.stat(key)
    return info.uri if info else 'unresolved:'+key


def head(reader: SourceReader, key: str, n: int = HEAD_BYTES) -> bytes:
    """Read at most ``n`` bytes from the start of one file (signature and header only). Raises on an unreadable file."""
    with reader.store.open(key) as handle:
        return handle.read(n)


def whole_members(reader: SourceReader, paths: Iterable[str], role_of) -> tuple[list[PackageMember], dict]:
    """Make one member per whole file, in path order, and the package fingerprint from storage metadata only.

    Inputs: the reader, the member paths and ``role_of(path) -> str``. Output: (members, fingerprint), where the
    fingerprint holds ``files``, ``bytes`` and, for a one-file package, that file's ``size`` and whichever of
    ``sha256``, ``sha1``, ``md5``, ``etag`` and ``version_id`` the storage or catalog already knows. Reads no
    file bytes: one ``stat`` per member, which the member URI needs anyway. Never opens a ZIP or a record.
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
