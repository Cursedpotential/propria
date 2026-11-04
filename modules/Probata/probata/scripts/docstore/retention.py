"""Guard the CocoIndex SurrealDB connector's writes at the canonical write boundary.

A source that disappears is held (its document, chunks and chunk_of edges stay; the run fails with
RetractionHeld) unless its path is named in the run's retract_paths; a named document is retracted
(`status = "retracted"`) with its body kept, never deleted. Any unrecognised document deletion or
schema removal fails closed before submission.

Two write paths, both guarded:
  * `query(sql)`: text statements. A generated `DELETE document:<id>;` becomes a retraction update;
    any other document deletion or `REMOVE TABLE` raises.
  * `query_raw(sql, vars)`: CocoIndex >= 1.0.25 batches record writes as one parameterised
    transaction (`FOR $d IN $dels { DELETE $d }`). The original batch is checked by
    retention_policy.prepare_retained_batch (dot's tested policy, 2026-11-04) before anything is
    sent: unnamed missing-source deletions of documents, chunks or chunk_of edges are held
    (RetractionHeld, the run fails); named documents move to `unf` with `{"status": "retracted"}`.
    Any other `query_raw` statement that deletes or removes raises, so a future change in the
    connector's write path fails loudly instead of passing through.

Byline: Claude Code · Opus 5.5 · 2026-11-04 (query_raw guard for CocoIndex 1.1.0; text guard
from the 0.8.1-r3 release).
"""
from __future__ import annotations

import re

_DELETE = re.compile(r'^DELETE (document:(?:[a-zA-Z0-9_]+|`[^`\n]+`));$')
_DESTRUCTIVE = re.compile(r'\b(DELETE|REMOVE)\b', re.I)
RETRACTED = {"status": "retracted"}


def retained_sql(sql: str) -> str:
    output = []
    for line in sql.splitlines():
        statement = line.strip()
        match = _DELETE.fullmatch(statement)
        if match:
            rid = match[1]
            output.append(f'UPDATE {rid} SET status = "retracted";')
        elif re.match(r'(DELETE\s+(?:FROM\s+)?document\b|REMOVE\s+TABLE)', statement, re.I):
            raise ValueError('Canonical document deletion/schema removal prohibited')
        else:
            output.append(line)
    return '\n'.join(output)


def _batch_surql() -> str | None:
    try:
        from cocoindex.connectors.surrealdb import _target
    except ImportError:
        return None
    return getattr(_target, "_BATCH_SURQL", None)


def check_raw(sql: str) -> bool:
    """True for the connector's known typed batch; raise for any other destructive raw statement."""
    if sql == _batch_surql():
        return True
    if _DESTRUCTIVE.search(sql):
        raise ValueError("Unrecognised destructive query_raw statement; Docstore retention refuses it")
    return False


class RetainingConnection:
    """The connector's view of a SurrealDB connection, with Docstore's retention rules applied.

    `source_present(path)` says whether a stored canonical source path still has an eligible
    original (source_presence.DeclaredSourcePresence); `retract_paths` is this run's exact set of
    paths named for retirement (DOCSTORE_RETRACT_PATHS). Batched deletes go through
    retention_policy.prepare_retained_batch on the ORIGINAL parameters, before any write: an
    unnamed missing-source document, chunk or chunk_of delete raises RetractionHeld and nothing
    from the batch is submitted; named documents become status="retracted" with their body kept.
    """

    def __init__(self, connection, source_present=None, retract_paths: frozenset[str] = frozenset()):
        self.connection = connection
        self.source_present = source_present
        self.retract_paths = retract_paths

    async def query(self, sql, *args, **kwargs):
        return await self.connection.query(retained_sql(sql), *args, **kwargs)

    async def query_raw(self, sql, vars=None, *args, **kwargs):
        if check_raw(sql):
            if self.source_present is None:
                raise ValueError("Docstore retention needs a source-presence check for batched writes")
            from retention_policy import prepare_retained_batch
            vars = await prepare_retained_batch(self.connection, vars, self.source_present, self.retract_paths)
        return await self.connection.query_raw(sql, vars, *args, **kwargs)

    def __getattr__(self, key):
        return getattr(self.connection, key)
