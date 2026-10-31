"""The one operating mode: Live.

Dev mode was removed (owner, 2026-10-31). The wire value "LIVE" still travels to the engine, which echoes it;
it is a constant, never a choice. A stray ``mode`` parameter from an old client is ignored.

Byline: Codex · GPT-6.1-Sol · 2026-10-05.
Byline amendment: Claude Code · Opus 5.5 · 2026-10-31 (Dev removed; only Live remains)
"""

from typing import Literal

MatterMode = Literal["LIVE"]
CanonicalMatterMode = MatterMode
LIVE: MatterMode = "LIVE"
