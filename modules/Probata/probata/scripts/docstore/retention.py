"""Guard the CocoIndex SurrealDB connector's writes at the canonical write boundary.

A document the source no longer declares is retracted (`status = "retracted"`), never deleted.
Any unrecognised document deletion or schema removal fails closed before submission.

Two write paths, both guarded:
  * `query(sql)`: text statements. A generated `DELETE document:<id>;` becomes a retraction update;
    any other document deletion or `REMOVE TABLE` raises.
  * `query_raw(sql, vars)`: CocoIndex >= 1.0.25 batches record writes as one parameterised
    transaction (`FOR $d IN $dels { DELETE $d }`). Document record IDs are moved from `dels` into
    `unf` (`UPDATE $r.id MERGE $r.c`) with `{"status": "retracted"}`. Any other `query_raw`
    statement that deletes or removes raises, so a future change in the connector's write path
    fails loudly instead of passing through.

Byline: Claude Code · Opus 5.5 · 2026-11-04 (query_raw guard for CocoIndex 1.1.0; text guard
from the 0.8.1-r3 release).
"""
from __future__ import annotations

import re
from typing import Any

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


def _is_document(rid: Any) -> bool:
    table = getattr(rid, "table_name", None)
    if table is None and isinstance(rid, str):
        table = rid.split(":", 1)[0]
    return table == "document"


def retained_batch(sql: str, vars: dict[str, Any] | None) -> dict[str, Any] | None:
    """Return the batch parameters with every document deletion turned into a retraction.

    Raises ValueError for a destructive statement that is not the connector's known batch.
    """
    if not _DESTRUCTIVE.search(sql):
        return vars
    if sql != _batch_surql():
        raise ValueError("Unrecognised destructive query_raw statement; Docstore retention refuses it")
    dels = list((vars or {}).get("dels") or [])
    retract = [rid for rid in dels if _is_document(rid)]
    if not retract:
        return vars
    out = dict(vars or {})
    out["dels"] = [rid for rid in dels if not _is_document(rid)]
    out["unf"] = list(out.get("unf") or []) + [{"id": rid, "c": dict(RETRACTED)} for rid in retract]
    return out


class RetainingConnection:
    def __init__(self, connection):
        self.connection = connection

    async def query(self, sql, *args, **kwargs):
        return await self.connection.query(retained_sql(sql), *args, **kwargs)

    async def query_raw(self, sql, vars=None, *args, **kwargs):
        return await self.connection.query_raw(sql, retained_batch(sql, vars), *args, **kwargs)

    def __getattr__(self, key):
        return getattr(self.connection, key)
