"""Process-wide SurrealDB session management for Container Studio.

Ported verbatim from the desktop app (E:/AI_Workspace/Projects/ContainerStudio, 2026-11-01 local fix)
by owner order 2026-11-04 ("don't leave any code behind"). Byline: Claude Code · Opus 5.5 · 2026-11-04.

The two connection modes have opposite concurrency shapes and this module hides
the difference behind one lease API.

* **Embedded** (``surrealkv://``) is a single-datastore engine holding an
  exclusive file lock. Exactly one session per datastore path may exist per
  process; opening a second connection to the same path fails with a file-lock
  error even inside that same process. So embedded sessions are never pooled:
  they are shared and reference counted.
* **Hosted** (``ws://``/``wss://``) accepts many independent connections, so it
  gets a small bounded pool.

Each session also carries the datastore-wide read/write lock. Two
``SurrealWorkspace`` objects over the same datastore must serialise their writes
against each other, so the lock cannot live on the workspace object.
"""

from __future__ import annotations

import queue
import threading
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Any, ClassVar, Self

__all__ = [
    "DatastoreBusy",
    "ReentrantReadWriteLock",
    "SessionLease",
    "SessionManager",
    "SessionUnavailable",
]


class SessionUnavailable(RuntimeError):
    """The SurrealDB SDK is missing or the session could not be opened."""


class DatastoreBusy(SessionUnavailable):
    """Another process already holds the embedded datastore's exclusive lock."""


class ReentrantReadWriteLock:
    """Reader/writer lock that a thread may re-enter.

    Readers run concurrently; a writer runs alone. Re-entrancy is required
    because compound writes (a scan persist, a triage pass) call the primitive
    read and write helpers while already holding the write lock.

    A thread holding the write lock may take it again, and may also take read
    locks. A thread holding a *read* lock may not escalate to a write lock: that
    would deadlock against the readers it is waiting for, so it raises instead
    of hanging.
    """

    def __init__(self) -> None:
        self._cond = threading.Condition(threading.Lock())
        self._readers: dict[int, int] = {}
        self._writer: int | None = None
        self._write_depth = 0
        self._waiting_writers = 0

    # -- readers ---------------------------------------------------------
    def acquire_read(self) -> None:
        me = threading.get_ident()
        with self._cond:
            if self._writer == me or self._readers.get(me):
                # Re-entrant: the owning thread already holds a lock.
                self._readers[me] = self._readers.get(me, 0) + 1
                return
            # Writer-preferring: a pending writer blocks new readers so writes
            # cannot be starved by a steady stream of GET requests.
            while self._writer is not None or self._waiting_writers:
                self._cond.wait()
            self._readers[me] = self._readers.get(me, 0) + 1

    def release_read(self) -> None:
        me = threading.get_ident()
        with self._cond:
            depth = self._readers.get(me, 0)
            if depth <= 0:
                raise RuntimeError("release_read without a matching acquire_read")
            if depth == 1:
                self._readers.pop(me, None)
            else:
                self._readers[me] = depth - 1
            self._cond.notify_all()

    # -- writers ---------------------------------------------------------
    def acquire_write(self) -> None:
        me = threading.get_ident()
        with self._cond:
            if self._writer == me:
                self._write_depth += 1
                return
            if self._readers.get(me):
                raise RuntimeError("cannot upgrade a read lock to a write lock")
            self._waiting_writers += 1
            try:
                while self._writer is not None or self._readers:
                    self._cond.wait()
            finally:
                self._waiting_writers -= 1
            self._writer = me
            self._write_depth = 1

    def release_write(self) -> None:
        me = threading.get_ident()
        with self._cond:
            if self._writer != me:
                raise RuntimeError("release_write without a matching acquire_write")
            self._write_depth -= 1
            if self._write_depth == 0:
                self._writer = None
            self._cond.notify_all()

    # -- scoped helpers ---------------------------------------------------
    def reading(self) -> _Scoped:
        return _Scoped(self.acquire_read, self.release_read)

    def writing(self) -> _Scoped:
        return _Scoped(self.acquire_write, self.release_write)


class _Scoped:
    def __init__(self, acquire: Callable[[], None], release: Callable[[], None]) -> None:
        self._acquire = acquire
        self._release = release

    def __enter__(self) -> None:
        self._acquire()

    def __exit__(self, *_exc: object) -> None:
        self._release()


class _EmbeddedSession:
    """The single shared session for one embedded datastore path."""

    def __init__(self, open_client: Callable[[], Any]) -> None:
        self._open = open_client
        self._serial = threading.Lock()
        self._client: Any = None
        self._refs = 0
        self.lock = ReentrantReadWriteLock()

    def acquire(self) -> Any:
        with self._serial:
            if self._client is None:
                self._client = self._open()
            self._refs += 1
            return self._client

    def release(self) -> None:
        with self._serial:
            if self._refs == 0:
                return
            self._refs -= 1
            if self._refs == 0 and self._client is not None:
                try:
                    self._client.close()
                finally:
                    self._client = None

    def force_close(self) -> None:
        """Close regardless of outstanding leases. Explicit shutdown only."""
        with self._serial:
            self._refs = 0
            if self._client is not None:
                try:
                    self._client.close()
                finally:
                    self._client = None


class _HostedPool:
    """A bounded pool of independent connections to a SurrealDB server."""

    def __init__(self, open_client: Callable[[], Any], size: int = 8) -> None:
        self._open = open_client
        self._size = max(1, size)
        self._slots = threading.BoundedSemaphore(self._size)
        self._idle: queue.LifoQueue[Any] = queue.LifoQueue()
        self.lock = ReentrantReadWriteLock()

    def acquire(self, timeout: float | None = None) -> Any:
        if not self._slots.acquire(timeout=timeout):
            raise SessionUnavailable("timed out waiting for a pooled database session")
        try:
            return self._idle.get_nowait()
        except queue.Empty:
            try:
                return self._open()
            except Exception:
                self._slots.release()
                raise

    def release(self, client: Any) -> None:
        try:
            self._idle.put_nowait(client)
        finally:
            self._slots.release()

    def close(self) -> None:
        while True:
            try:
                client = self._idle.get_nowait()
            except queue.Empty:
                return
            # Best-effort tidy-up during shutdown: one client that refuses to
            # close must not stop the rest from closing.
            with suppress(Exception):
                client.close()


@dataclass
class SessionLease:
    """A borrowed database session. Call :meth:`release` when done."""

    client: Any
    record_factory: Any
    lock: ReentrantReadWriteLock
    _session: Any = None
    _pooled: bool = False
    _released: bool = field(default=False, init=False)

    def release(self) -> None:
        if self._released:
            return
        self._released = True
        if self._pooled:
            self._session.release(self.client)
        else:
            self._session.release()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.release()


class SessionManager:
    """Owns the sessions for one datastore URL across the whole process.

    Managers are cached per ``(url, namespace, database)`` so a second
    ``SurrealWorkspace`` pointed at the same embedded path reuses the existing
    session instead of hitting the exclusive file lock. A hosted caller with
    distinct credentials can add its authentication level and account name.
    """

    _registry: ClassVar[dict[tuple[str, ...], SessionManager]] = {}
    _registry_lock = threading.Lock()

    def __init__(
        self,
        *,
        url: str,
        namespace: str,
        database: str,
        pooled: bool,
        open_client: Callable[[], Any],
        record_factory: Any,
        pool_size: int = 8,
    ) -> None:
        self.url = url
        self.namespace = namespace
        self.database = database
        self.pooled = pooled
        self._session = (
            _HostedPool(open_client, pool_size) if pooled else _EmbeddedSession(open_client)
        )
        self._record_factory = record_factory

    @classmethod
    def for_datastore(
        cls,
        *,
        url: str,
        namespace: str,
        database: str,
        pooled: bool,
        open_client: Callable[[], Any],
        record_factory: Any,
        pool_size: int = 8,
        login_scope: tuple[str, str] | None = None,
    ) -> SessionManager:
        key: tuple[str, ...] = (url, namespace, database)
        if pooled and login_scope is not None:
            key += login_scope
        with cls._registry_lock:
            existing = cls._registry.get(key)
            if existing is not None:
                return existing
            manager = cls(
                url=url,
                namespace=namespace,
                database=database,
                pooled=pooled,
                open_client=open_client,
                record_factory=record_factory,
                pool_size=pool_size,
            )
            cls._registry[key] = manager
            return manager

    @classmethod
    def reset(cls) -> None:
        """Drop cached managers. Intended for tests and explicit shutdown."""
        with cls._registry_lock:
            managers = list(cls._registry.values())
            cls._registry.clear()
        for manager in managers:
            manager.close_all()

    def acquire(self, timeout: float | None = None) -> SessionLease:
        client = self._session.acquire(timeout=timeout) if self.pooled else self._session.acquire()
        return SessionLease(
            client=client,
            record_factory=self._record_factory,
            lock=self._session.lock,
            _session=self._session,
            _pooled=self.pooled,
        )

    def close_all(self) -> None:
        if self.pooled:
            self._session.close()
        else:
            self._session.force_close()
