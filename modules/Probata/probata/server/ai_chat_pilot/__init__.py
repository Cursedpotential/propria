"""AI-chat pilot runner: container packages -> Chonkie chunks -> Brain extraction -> per-package stamp.

Byline: Claude Code · Opus 5.5 · 2026-11-11

Plan: ``make-it-work/CHAT-INFRA-plan.md`` Step 12 (owner 14:22: pilot runner today, Go Temporal wrap next).
Five activity-shaped units, each one plain function with typed, JSON-serialisable inputs and outputs, so a Go
Temporal Activity (or any other caller) can invoke them one at a time:

1. ``select_unprocessed``  -- packages in one container with no ``brain_processed_at`` (or owner-picked ids).
2. ``read_conversation``   -- one package's turns through Container Studio's package-turns route.
3. ``chunk_conversation``  -- Chonkie through the tool facade; every chunk keeps its turn ids.
4. ``brain_extract``       -- one chunk to the Brain's document route, ``mode: 'sync'``.
5. ``stamp_processed``     -- ``brain_processed_at`` + ``brain_document_ids`` on the package (MVP SHORTCUT).

``driver`` sequences them (the stand-in for the workflow) and ``report`` reads every resulting fact back with its
turn, chunk, package and container. Standard library only (urllib), so the folder runs with the host's plain
``python3`` on ovh-files (``python3 -m server.ai_chat_pilot.driver`` beside an empty ``server/__init__.py``). Batch state is ONLY the per-package stamp: no cursor, watermark or changefeed.
"""

from server.ai_chat_pilot.brain_extract import brain_extract, build_document_request
from server.ai_chat_pilot.chunk_conversation import chunk_conversation
from server.ai_chat_pilot.read_conversation import read_conversation
from server.ai_chat_pilot.select_unprocessed import select_unprocessed
from server.ai_chat_pilot.stamp_processed import stamp_processed

__all__ = [
    "brain_extract",
    "build_document_request",
    "chunk_conversation",
    "read_conversation",
    "select_unprocessed",
    "stamp_processed",
]
