"""Temporal workflows hosted by the Python worker.

``ChatTranscriptIngest`` and its custody/parse/store/knowledge Activities were removed on 2026-10-31:
ingestion is context-first and the Go engine owns it. Only the worker durability probe remains here.

Byline: Claude Code · Opus 5.5 · 2026-10-31
"""

from __future__ import annotations

from temporalio import workflow


@workflow.defn(name="P0DurabilityProbe")
class P0DurabilityProbe:
    """Sleep ``ticks`` x ``tick_seconds`` on workflow timers and return the tick log.

    Inputs: tick count and tick length. Output: one log line per tick. Side effects: none (timers only).
    Pick it to prove a worker restart resumes from history instead of restarting the count.
    """

    @workflow.run
    async def run(self, ticks: int = 6, tick_seconds: int = 10) -> list[str]:
        """Run the timer loop and return the tick log."""
        log: list[str] = []
        for i in range(ticks):
            await workflow.sleep(tick_seconds)
            log.append(f"tick {i + 1}/{ticks} at {workflow.now().isoformat()}")
        return log
