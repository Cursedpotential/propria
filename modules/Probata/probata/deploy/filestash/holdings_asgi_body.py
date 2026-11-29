"""Read an ASGI HTTP request body from a synchronous Holdings worker.

The caller admits the request and supplies the running ASGI event loop, the
request's exclusive receive callable, and trusted ingress bounds. Keep the
loop and receive callable alive until the actual worker exits. On cancellation,
close the reader, join the worker before releasing its admission or spool
resources, and verify loop-side receive settlement before reusing or releasing
the request's receive scope. That settlement belongs to the ASGI composition.
The server is responsible for HTTP framing and Content-Length correctness.
Cancelling ingress says nothing about a provider effect already dispatched.
"""

from __future__ import annotations

import asyncio
from concurrent.futures import CancelledError, Future, TimeoutError
from threading import TIMEOUT_MAX, RLock, Thread, current_thread
from time import monotonic
from typing import Awaitable, Callable

from holdings_access import AccessError


_Receive = Callable[[], Awaitable[dict[str, object]]]
_Event = tuple[bytes, bool, str | None]


async def _receive_event(receive: _Receive, remaining: int, event_limit: int) -> _Event:
    # Inspect the message on the event loop before transferring its bytes to
    # the worker. The upstream ASGI server controls its own receive buffering.
    try:
        message = await receive()
    except asyncio.CancelledError:
        raise
    except Exception:
        return b"", False, "body_receive_failed"

    if type(message) is not dict:
        return b"", False, "invalid_request"
    kind = message.get("type")
    if type(kind) is not str:
        return b"", False, "invalid_request"
    if kind == "http.disconnect":
        return b"", False, "body_disconnected"
    if kind != "http.request":
        return b"", False, "invalid_request"
    body = message.get("body", b"")
    more = message.get("more_body", False)
    if type(body) is not bytes or type(more) is not bool:
        return b"", False, "invalid_request"
    if len(body) > remaining:
        return b"", False, "upload_too_large"
    if len(body) > event_limit:
        return b"", False, "body_event_too_large"
    return body, not more, None


class ASGIBodyReader:
    """Expose bounded, possibly short `read(size)` calls to one worker.

    The first read binds ownership to its calling thread, including a zero-byte
    read. Supply an absolute deadline in the `time.monotonic()` time base. Keep
    a single reader per ASGI receive stream. Reads can return less than size
    and only signal EOF after parsing and draining the terminal request event.
    The deadline applies to every positive-sized read, including the read that
    confirms EOF. A zero-byte read never receives an event and cannot prove EOF.
    """

    def __init__(
        self,
        *,
        loop: asyncio.AbstractEventLoop,
        receive: _Receive,
        deadline: float,
        max_total_bytes: int,
        max_event_bytes: int,
    ) -> None:
        if (
            type(max_total_bytes) is not int
            or max_total_bytes < 0
            or type(max_event_bytes) is not int
            or max_event_bytes < 0
        ):
            raise ValueError("invalid body byte limits")
        now = monotonic()
        if type(deadline) not in (int, float) or not (
            now - TIMEOUT_MAX <= deadline <= now + TIMEOUT_MAX
        ):
            raise ValueError("invalid body deadline")
        if not loop.is_running() or loop.is_closed():
            raise ValueError("body reader requires a running event loop")
        self._loop = loop
        self._receive = receive
        self._deadline = deadline
        self._total_limit = max_total_bytes
        self._event_limit = max_event_bytes
        self._lock = RLock()
        self._owner: Thread | None = None
        self._read_active = False
        self._pending: Future[_Event] | None = None
        self._stopped: str | None = None
        self._buffer = b""
        self._offset = 0
        self._received = 0
        self._terminal = False

    def close(self) -> None:
        """Cancel an outstanding receive and prevent new reads from any thread.

        This requests task cancellation and wakes the synchronous reader.
        Receive can still enter before the loop delivers cancellation.
        The caller observes receive settlement and joins the worker separately.
        """
        self._stop("body_cancelled")

    def _stop(self, code: str) -> str:
        with self._lock:
            if self._stopped is None:
                self._stopped = code
            stopped = self._stopped
            pending = self._pending
            if not self._read_active:
                self._clear_buffer()
        if pending is not None:
            pending.cancel()
        return stopped

    def _check_open(self) -> None:
        with self._lock:
            if self._stopped is not None:
                raise AccessError(self._stopped)

    def _remaining_time(self) -> float:
        remaining = self._deadline - monotonic()
        if remaining <= 0:
            raise AccessError(self._stop("body_timeout"))
        return remaining

    def _next_event(self) -> tuple[bytes, bool]:
        self._remaining_time()
        with self._lock:
            if self._stopped is not None:
                raise AccessError(self._stopped)
            if not self._loop.is_running() or self._loop.is_closed():
                self._stopped = "body_receive_failed"
                raise AccessError(self._stopped)
            coroutine = _receive_event(
                self._receive, self._total_limit - self._received, self._event_limit
            )
            try:
                pending = asyncio.run_coroutine_threadsafe(coroutine, self._loop)
            except Exception:
                coroutine.close()
                self._stopped = "body_receive_failed"
                raise AccessError(self._stopped) from None
            self._pending = pending

        try:
            self._check_open()
            body, terminal, error = pending.result(timeout=self._remaining_time())
        except TimeoutError:
            code = "body_timeout" if self._loop.is_running() else "body_receive_failed"
            raise AccessError(self._stop(code)) from None
        except (CancelledError, asyncio.CancelledError):
            raise AccessError(self._stop("body_cancelled")) from None
        except AccessError:
            raise
        except Exception:
            raise AccessError(self._stop("body_receive_failed")) from None
        finally:
            pending.cancel()
            with self._lock:
                self._pending = None

        self._check_open()
        self._remaining_time()
        if error is not None:
            raise AccessError(self._stop(error))
        return body, terminal

    def _clear_buffer(self) -> None:
        self._buffer = b""
        self._offset = 0

    def read(self, size: int) -> bytes:
        """Return at most size bytes. Unbounded reads are unsupported."""
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass
        else:
            raise AccessError("body_owner_mismatch")
        if type(size) is not int or size < 0:
            raise ValueError("body read requires a nonnegative integer size")
        worker = current_thread()
        started = False
        try:
            with self._lock:
                if self._owner is None:
                    self._owner = worker
                if self._owner is not worker:
                    raise AccessError("body_owner_mismatch")
                if self._read_active:
                    raise AccessError("body_read_active")
                if self._stopped is not None:
                    raise AccessError(self._stopped)
                started = True
                self._read_active = True
            return self._read_body(size) if size else b""
        finally:
            if started:
                with self._lock:
                    if self._stopped is not None:
                        self._clear_buffer()
                    self._read_active = False

    def _read_body(self, size: int) -> bytes:
        while not self._buffer:
            if self._terminal:
                self._check_open()
                self._remaining_time()
                return b""
            body, self._terminal = self._next_event()
            self._received += len(body)
            self._buffer = body

        self._remaining_time()
        self._check_open()
        end = self._offset + min(size, len(self._buffer) - self._offset)
        chunk = self._buffer[self._offset:end]
        if end == len(self._buffer):
            self._clear_buffer()
        else:
            self._offset = end
        return chunk
