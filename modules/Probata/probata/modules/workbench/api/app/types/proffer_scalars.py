"""Shared bounded scalar types for the Workbench Proffer boundary models.

Inputs: none (pure type aliases). Outputs: `Annotated` string/literal aliases reused by
`app.types.proffer` and `app.types.proffer_preview`. Effects: none. Split out so the
preview models can share the aliases without a circular import.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import StringConstraints

NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
OpaquePreviewHandle = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9_-]{32,128}$"),
]
Sha256Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
BoundedReason = Annotated[str, StringConstraints(max_length=4000)]
OpaqueCursor = Annotated[str, StringConstraints(min_length=1, max_length=512)]
BoundedActorIdentity = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=512, pattern=r"^[^\x00\r\n]+$"),
]
BoundedToolID = Annotated[str, StringConstraints(strip_whitespace=True, max_length=256)]
ProfferOperationLifecycle = Literal[
    "running",
    "awaiting_repair_decision",
    "awaiting_preview_decision",
    "completed",
    "failed",
    "rerun_required",
    "cancelled",  # D05-C06, Claude Code · Opus 5.5 · 2026-09-28
    "unavailable",
]
ProfferOperationWait = Literal["repair_decision", "preview_decision"]
