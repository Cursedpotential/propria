"""Matt's processing queue: a mark on a package he adopted, which the engine's queue loop reads.

> _Byline: Claude Code · Opus 5.5 · 2026-11-20 (task queuebuild). Matt 2026-11-20 16:42-16:43: the agent should "check
> for packages Matt has approved and queued for processing, process them"; option A: the queue mark is a field on
> the adopted package record, set only by his action._

The mark is three fields on the ``package`` document (the adopted-package table; a candidate lives only in
``cs_package`` and has no ``package`` document, so it can never be queued):

- ``processing_queued_by``: Matt's signed-in subject;
- ``processing_queue_order``: the place in the queue (smaller runs first);
- ``processing_queued_at``: when he queued it (a database datetime).

Like the processing fields (``documents.PROCESSING_FIELDS``) they are not in ``documents.PACKAGE_FIELDS``, so a
membership commit, rename or rescan never clears them. Releasing a package deletes its document and the mark with it.

Writes (``MembershipStore.queue_for_processing`` / ``unqueue_from_processing``, membership.py, the only writer of the
``package`` table) need Matt's identity, checked by the route (membership_api.py). The read here
(``queued_packages``) is what the Go queue loop reads through the child step ``container_studio_membership_read_step``
(modules/Probata/probata/server/studio/steps.py).

``QUEUE_DDL`` defines the three fields. It is NOT run by ``SurrealWorkspace.connect`` on purpose: the DDL goes to the
Surreal adviser and Matt first (proposal file ``schema/2026-11-20-processing-queue.surql``). Until it is applied the
writes fail (the ``package`` table is SCHEMAFULL) and the read answers an empty queue.
"""
from __future__ import annotations

from typing import Any

from . import documents as docs

# Identifiers first, then the time (brief 2026-11-20: a row reads identifiers, then times together).
QUEUE_FIELDS = docs.QUEUE_FIELDS

# The three fields, all set or all NONE: each one that is set asserts the other two are set too, so the check sits
# on every field. Every ASSERT passes NONE explicitly ($value = NONE OR ...), whether or not the engine runs an ASSERT
# on NONE (Surreal adviser review, 2026-11-21). Not applied by connect(); see the module docstring and
# the proposal file.
QUEUE_DDL = (
    ("DEFINE FIELD OVERWRITE processing_queued_by ON package TYPE option<string> "
     "ASSERT $value = NONE OR (string::len($value) > 0 AND $this.processing_queue_order != NONE "
     "AND $this.processing_queued_at != NONE);"),
    ("DEFINE FIELD OVERWRITE processing_queue_order ON package TYPE option<int> "
     "ASSERT $value = NONE OR ($value >= 1 AND $this.processing_queued_by != NONE "
     "AND $this.processing_queued_at != NONE);"),
    ("DEFINE FIELD OVERWRITE processing_queued_at ON package TYPE option<datetime> "
     "ASSERT $value = NONE OR ($this.processing_queued_by != NONE AND $this.processing_queue_order != NONE);"),
    # The system's one write to the mark (Matt 2026-11-20 23:40, "Yes, automatically"): when a queued package's run
    # completes, the queue loop clears the mark and records the run that did it, and when.
    ("DEFINE FIELD OVERWRITE processing_cleared_by_run ON package TYPE option<string> "
     "ASSERT $value = NONE OR string::starts_with($value, 'package-process-');"),
    "DEFINE FIELD OVERWRITE processing_cleared_at ON package TYPE option<datetime>;",
    # The last closed run of the mark (any outcome), so the loop never starts that package again for the same queue
    # time, whatever Temporal still remembers (history is kept 30 days).
    ("DEFINE FIELD OVERWRITE processing_last_run_id ON package TYPE option<string> "
     "ASSERT $value = NONE OR string::starts_with($value, 'package-process-');"),
    "DEFINE FIELD OVERWRITE processing_last_status ON package TYPE option<string> ASSERT $value = NONE OR string::len($value) > 0;",
    "DEFINE FIELD OVERWRITE processing_last_closed_at ON package TYPE option<datetime>;",
    "DEFINE INDEX IF NOT EXISTS package_processing_queue ON package FIELDS processing_queue_order;",
)

# The queue read: adopted packages with a mark, in queue order (then by ID, so a tie is stable). The filter is on
# processing_queue_order (set exactly when the mark is), so the package_processing_queue index serves both it and the
# ORDER BY (Surreal adviser review, 2026-11-21). The time is cast to
# the database's own string form, so the engine names a queue run by the same text every time it reads it.
QUEUE_SELECT = (
    "SELECT id, owner, group_key, kind, processing_queued_by, processing_queue_order, processing_last_run_id, "
    "processing_last_status, <string> processing_queued_at AS processing_queued_at, "
    "IF processing_last_closed_at != NONE THEN <string> processing_last_closed_at END AS processing_last_closed_at "
    f"FROM package WHERE processing_queue_order >= 1 AND {docs.ADOPTED} "
    "ORDER BY processing_queue_order, id LIMIT $limit;"
)
# One package's mark (the same fields), for the queue write's answer.
QUEUE_ONE = (
    "SELECT id, owner, group_key, kind, processing_queued_by, processing_queue_order, "
    "<string> processing_queued_at AS processing_queued_at FROM ONLY $r "
    f"WHERE processing_queued_at != NONE AND {docs.ADOPTED};"
)


def queue_entry(row: dict[str, Any]) -> dict[str, Any]:
    """Shape one ``QUEUE_SELECT`` row: identifiers first, then the time. Pure.

    Output: ``{package_id, container_id, group_key, kind, processing_queued_by, processing_queue_order,
    processing_last_run_id, processing_last_status, processing_queued_at, processing_last_closed_at}``.
    """
    return {"package_id": docs.record_key(row.get("id")), "container_id": docs.record_key(row.get("owner")),
            "group_key": row.get("group_key"), "kind": row.get("kind"),
            "processing_queued_by": row.get("processing_queued_by"),
            "processing_queue_order": row.get("processing_queue_order"),
            "processing_last_run_id": row.get("processing_last_run_id"),
            "processing_last_status": row.get("processing_last_status"),
            "processing_queued_at": row.get("processing_queued_at"),
            "processing_last_closed_at": row.get("processing_last_closed_at")}


def queue_defined(workspace) -> bool:
    """Whether ``QUEUE_DDL`` has been applied to this workspace's ``package`` table. Read-only (INFO FOR TABLE)."""
    info = workspace._query("INFO FOR TABLE package;") or {}
    fields = info.get("fields") or {} if isinstance(info, dict) else {}
    return all(name in fields for name in QUEUE_FIELDS + docs.QUEUE_CLEAR_FIELDS)


def queued_packages(workspace, *, limit: int = 1000) -> dict[str, Any]:
    """List the adopted packages Matt queued for processing, in queue order.

    Inputs: a connected hosted workspace (documents ready) and ``limit`` 1-1000. Output: ``{defined, packages:
    [queue_entry], truncated}``; ``defined`` False (and no packages) while ``QUEUE_DDL`` is not applied. Read-only.
    Raises WorkspaceUnavailable when the documents are not readable (embedded desktop store). Pick it for the engine's
    queue loop and for Matt's queue page; it never reads a candidate.
    """
    workspace._require_documents()
    if not 1 <= limit <= 1000:
        raise ValueError("limit must be 1-1000")
    if not queue_defined(workspace):
        return {"defined": False, "packages": [], "truncated": False}
    rows = workspace._query(QUEUE_SELECT, {"limit": limit + 1}) or []
    return {"defined": True, "packages": [queue_entry(r) for r in rows[:limit]], "truncated": len(rows) > limit}


__all__ = ["QUEUE_DDL", "QUEUE_FIELDS", "QUEUE_ONE", "QUEUE_SELECT","queue_defined", "queue_entry", "queued_packages"]
