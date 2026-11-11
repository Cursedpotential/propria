"""Unit 5: stamp a package as processed by the Brain (``brain_processed_at`` + ``brain_document_ids``).

Byline: Claude Code · Opus 5.5 · 2026-11-11

# MVP SHORTCUT: this writes the package document directly in SurrealDB (``container_studio.workspace``) with the
# root ``propria_admin`` login whose password file lives on ovh-files (``/root/.secrets/surreal-case-propria-admin.pass``,
# so the runner runs there under sudo). Container Studio has no write route for the processing stamp yet; the
# replacement is a Studio route (or Studio method behind a Temporal Activity) that owns this write. Tracked in
# ``modules/Consignatio/docs/URGENT-TODO.md`` ("AI-chat pilot stamp writes SurrealDB directly").
"""

from __future__ import annotations

import base64
import json
import re
from typing import Any

from server.ai_chat_pilot.models import StampResult, SurrealEndpoint
from server.ai_chat_pilot.transport import join_url, read_secret, request_json

_SAFE_ID = re.compile(r"^[A-Za-z0-9_\-.:]{1,200}$")


def stamp_statement(package_id: str, document_ids: list[str]) -> str:
    """The SurrealQL that stamps one existing package (UPDATE never creates a row in SurrealDB 2+/3).

    Ids are checked against a strict character set and written as JSON string literals, which SurrealQL reads
    verbatim; ``brain_processed_at`` is the database's own ``time::now()`` (the field is ``option<datetime>``).
    """
    for value in [package_id, *document_ids]:
        if not _SAFE_ID.match(value):
            raise ValueError(f"refusing to stamp with an unexpected id {value!r}")
    if not document_ids:
        raise ValueError(f"package {package_id}: no Brain document ids, nothing to stamp")
    return (
        f"UPDATE type::record('package', {json.dumps(package_id)}) "
        f"SET brain_processed_at = time::now(), brain_document_ids = {json.dumps(document_ids)} "
        "RETURN brain_processed_at, brain_document_ids;"
    )


def _rows(answer: Any) -> list[dict[str, Any]]:
    """Rows of the single statement in a ``/sql`` answer; raises with SurrealDB's own message on ERR."""
    if not isinstance(answer, list) or len(answer) != 1:
        raise RuntimeError(f"unexpected /sql answer shape: {str(answer)[:300]}")
    result = answer[0]
    if result.get("status") != "OK":
        raise RuntimeError(f"SurrealDB refused the stamp: {str(result.get('result'))[:400]}")
    rows = result.get("result")
    return rows if isinstance(rows, list) else []


def stamp_processed(surreal: SurrealEndpoint, package_id: str, document_ids: list[str]) -> StampResult:
    """Set ``brain_processed_at`` (now) and ``brain_document_ids`` on one package document.

    Inputs: the SurrealDB endpoint (root login, password file), the package id, every Brain document id its chunks
    produced (deduplicated ones included). Output: ``StampResult`` as the database returned it. Side effects: one
    UPDATE on ``package:<id>``; nothing else is touched, and an unknown package is an error, never a new row.
    Call it only after every chunk of the package returned a document id. Re-processing a package = clearing the
    stamp; this is the batch's only state.
    """
    password = read_secret(surreal.password_file)
    token = base64.b64encode(f"{surreal.username}:{password}".encode()).decode("ascii")
    headers = {
        "Authorization": f"Basic {token}",
        "Surreal-NS": surreal.namespace,
        "Surreal-DB": surreal.database,
        "Content-Type": "text/plain; charset=utf-8",
    }
    answer = request_json(
        "POST",
        join_url(surreal.url, "/sql"),
        raw_body=stamp_statement(package_id, document_ids).encode("utf-8"),
        headers=headers,
        timeout_s=surreal.timeout_s,
    )
    rows = _rows(answer)
    if len(rows) != 1:
        raise RuntimeError(f"package {package_id}: the stamp touched {len(rows)} rows (expected 1; unknown package?)")
    row = rows[0]
    return StampResult(
        package_id=package_id,
        brain_processed_at=str(row.get("brain_processed_at")),
        brain_document_ids=[str(x) for x in row.get("brain_document_ids") or []],
    )
