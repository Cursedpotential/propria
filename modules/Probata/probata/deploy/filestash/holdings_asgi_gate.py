"""Track the loop-side lifetime of one Holdings ASGI request's receive.

Create the gate on the request loop and give it exclusively to the body
reader as its receive callable. For teardown, close the gate on that loop,
close the reader to wake the worker, and await both the actual worker's exit
and gate settlement while the loop stays running. A timed-out or cancelled
settlement wait leaves teardown unconfirmed. Keep the scope, admission slot
and spool resources until both checks succeed. Receive cancellation provides
no evidence about a provider effect already dispatched by the worker.
"""

from __future__ import annotations

import asyncio
from threading import TIMEOUT_MAX
from time import monotonic
from typing import Awaitable, Callable

from holdings_access import AccessError


_Receive = Callable[[], Awaitable[dict[str, object]]]


class ASGIReceiveGate:
    """Keep one request receive on its owning loop with at most one active call.

    The gate owns the only application call path to the raw ASGI receive.
    The worker can submit the gate coroutine to the loop. The worker cannot
    execute it or transfer the underlying receive, scope or file descriptors.
    The server's receive must support execution in a task on that loop.
    Settlement covers that task, including awaited cleanup in receive.
    """

    def __init__(self, receive: _Receive) -> None:
        self._loop = asyncio.get_running_loop()
        self._receive = receive
        self._closed = False
        self._active: asyncio.Task[dict[str, object]] | None = None
        self._waiting = False
        self._cancel_requested = False

    def _require_owner(self) -> None:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            raise AccessError("body_owner_mismatch") from None
        if loop is not self._loop:
            raise AccessError("body_owner_mismatch")

    async def __call__(self) -> dict[str, object]:
        self._require_owner()
        if self._closed:
            raise asyncio.CancelledError
        if self._active is not None:
            raise AccessError("body_receive_active")

        # Register the task before it can enter raw receive, including on a
        # loop using Python's eager task factory.
        start = self._loop.create_future()
        coroutine = self._receive_once(start)
        try:
            task = self._loop.create_task(coroutine)
        except BaseException:
            coroutine.close()
            raise
        self._active = task
        self._waiting = True
        self._cancel_requested = False
        task.add_done_callback(self._receive_done)
        start.set_result(None)
        try:
            # Both gate close and reader/proxy cancellation can reach this
            # call. Shield the raw task and send it just one cancel request.
            message = await asyncio.shield(task)
            if self._closed:
                raise asyncio.CancelledError
            return message
        except asyncio.CancelledError:
            self._cancel_active()
            raise
        finally:
            self._waiting = False
            if task.done():
                self._active = None

    async def _receive_once(self, start: asyncio.Future[None]) -> dict[str, object]:
        await start
        if self._closed:
            raise asyncio.CancelledError
        return await self._receive()

    def _receive_done(self, task: asyncio.Task[dict[str, object]]) -> None:
        # A cancelled wrapper can leave the next exception without an awaiter.
        if not task.cancelled():
            task.exception()
        if self._active is task and not self._waiting:
            self._active = None

    def _cancel_active(self) -> None:
        task = self._active
        if task is not None and not task.done() and not self._cancel_requested:
            self._cancel_requested = True
            task.cancel()

    def close(self) -> None:
        """Seal entry and request cancellation of the active receive once."""
        self._require_owner()
        if self._closed:
            return
        self._closed = True
        self._cancel_active()

    async def wait_settled(self, *, deadline: float) -> None:
        """Confirm a closed gate has no running receive.

        Supply an absolute deadline in the `time.monotonic()` time base and
        within `threading.TIMEOUT_MAX` seconds of the current time. An
        already settled gate needs no wait, even if that deadline has elapsed.
        When waiting, failure to observe exit by the deadline raises
        `AccessError("body_receive_not_settled")`. Cancelling a waiter leaves
        the receive task in place for another wait.
        """
        self._require_owner()
        now = monotonic()
        if type(deadline) not in (int, float) or not (
            now - TIMEOUT_MAX <= deadline <= now + TIMEOUT_MAX
        ):
            raise ValueError("invalid receive settlement deadline")
        if not self._closed:
            raise AccessError("body_receive_not_closed")
        task = self._active
        if task is None or task.done():
            return
        remaining = deadline - monotonic()
        if remaining <= 0 or task is asyncio.current_task():
            raise AccessError("body_receive_not_settled")
        done, _ = await asyncio.wait((task,), timeout=remaining)
        if not done or monotonic() > deadline:
            raise AccessError("body_receive_not_settled")
