"""server/context_chunks — conversation chunking, the chunk text rendering, and the NIM passage embedder.

Byline: Claude Code · Sonnet 5.5 · 2026-10-02; Claude Code · Opus 5.5 · 2026-11-25 (the chunk publication path
— store, service, source, rechunk, removal and the chunk ids of its objects — removed: its store is dead, owner
2026-11-24, and vectors live in SurrealDB)

One unit, one job (the ATOMICITY section of the repository AGENTS.md):

    chunker.py        text lines -> message spans (Chonkie; the default is the Neural distilbert chunker)
    render.py         one line per message and the NIM input guards
    embed.py          the NVIDIA NIM passage embedder (model from the shared registry/embedding.yaml), batched
    package_plan.py   the package chunk plan (package_chunk_plan_activity)
    brain_handoff.py  the Brain handoff of planned chunks
"""

# The public API other systems import (Intake's conversation chunker imports chunker, config and render).
from server.context_chunks.chunker import chunk_spans, chunker_version
from server.context_chunks.config import DEFAULT_CHUNKER, DEFAULT_OVERLAP
from server.context_chunks.render import nim_input, render_line

__all__ = [
    "DEFAULT_CHUNKER",
    "DEFAULT_OVERLAP",
    "chunk_spans",
    "chunker_version",
    "nim_input",
    "render_line",
]
