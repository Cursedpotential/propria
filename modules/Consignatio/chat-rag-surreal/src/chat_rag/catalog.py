"""Source file identity and the `si` Superindex catalog link.

Every source gets md5/sha1/sha256 of its bytes. When SI_DSN is set (read-only role on casebible-pg, schema `si`), the
file is looked up in si.si_copy by md5 or sha1 and the copy id and content id are stored on the source record, so a
court-relevant fact can later be traced to the original by catalog hash. Without SI_DSN the link is simply empty; an
uncatalogued local file is the normal case for desktop session logs.

Byline: Claude Code · Sonnet 5.5 · 2026-11-04
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass


@dataclass
class SourceIdentity:
    md5: str
    sha1: str
    sha256: str
    size: int
    si_copy_id: str | None = None
    si_content_id: str | None = None


def identify(path: str, si_dsn: str = "") -> SourceIdentity:
    md5, sha1, sha256 = hashlib.md5(), hashlib.sha1(), hashlib.sha256()
    size = 0
    with open(path, "rb") as fh:
        while block := fh.read(1 << 20):
            md5.update(block); sha1.update(block); sha256.update(block); size += len(block)
    ident = SourceIdentity(md5.hexdigest(), sha1.hexdigest(), sha256.hexdigest(), size)
    if si_dsn:
        import psycopg  # optional extra: chat-rag-surreal[catalog]

        with psycopg.connect(si_dsn, connect_timeout=10) as conn:
            row = conn.execute(
                "select id, content_id from si.si_copy where md5 = %s or sha1 = %s limit 1", (ident.md5, ident.sha1)
            ).fetchone()
        if row:
            ident.si_copy_id, ident.si_content_id = row
    return ident
