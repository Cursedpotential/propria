"""Shared Temporal heartbeat helper for synchronous Python activities."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from threading import Event, Thread
from typing import Any

from temporalio import activity
from temporalio.exceptions import CancelledError


@contextmanager
def _heartbeats(label: str = "Activity running", interval_seconds: float = 20.0) -> Iterator[Any]:
    """Keep a bounded synchronous operation heartbeating while its Temporal Activity is active."""
    active = activity.in_activity()
    stop = Event()

    def beat(detail: str) -> None:
        if active:
            if activity.is_cancelled():
                raise CancelledError("Activity cancellation was requested")
            activity.heartbeat(detail)

    def pulse() -> None:
        while not stop.wait(interval_seconds):
            beat(label)

    thread = Thread(target=pulse, daemon=True) if active else None
    if thread is not None:
        thread.start()
    try:
        yield beat
    finally:
        stop.set()
        if thread is not None:
            thread.join(timeout=2)
