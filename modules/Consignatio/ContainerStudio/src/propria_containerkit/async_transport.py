"""One AsyncSurreal context, owned by one event loop in this process.

The existing repository and CLI expose synchronous methods. This small bridge
keeps those interfaces stable while all SDK operations (including lazy builders)
are awaited on the connection's own event loop. It does not run a DB server.
"""
from __future__ import annotations

import asyncio
import inspect
from dataclasses import dataclass
from threading import Event, RLock, Thread, current_thread
from typing import Any, Callable


_AUTH_LOST = ('anonymous access not allowed', 'token has expired', 'session has expired', 'expired session')


def _auth_lost(exc: BaseException) -> bool:
    """True when the server refused a statement because the connection is no longer signed in."""
    text = str(exc).lower()
    return any(marker in text for marker in _AUTH_LOST)


@dataclass(frozen=True)
class ExecutedQuery:
    """SDK 3.0 query() returns one result per statement, not just its first row."""
    results: list[Any]

    def first(self) -> Any:
        return self.results[0] if self.results else []


class AsyncSurrealBridge:
    """Blocking repository adapter around an application-scoped AsyncSurreal.

    A factory is injectable for tests; the default is the official AsyncSurreal.
    No SDK object or awaitable is created on a caller's thread. The workspace
    serializes repository operations, and this bridge serializes the transport.
    """

    def __init__(self, url: str, *, factory: Callable[[str], Any] | None = None):
        self.url = url
        self._factory = factory
        self._lock = RLock()
        self._ready = Event()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: Thread | None = None
        self._manager: Any = None
        self._client: Any = None
        self._connected = False
        # Saved so a session the server dropped can be restored (see _call); never logged or returned.
        self._credentials: dict[str, Any] | None = None
        self._scope: tuple[str, str] | None = None

    def _run_loop(self) -> None:
        loop = asyncio.new_event_loop()
        self._loop = loop
        asyncio.set_event_loop(loop)
        loop.call_soon(self._ready.set)
        try:
            loop.run_forever()
        finally:
            tasks = asyncio.all_tasks(loop)
            for task in tasks:
                task.cancel()
            if tasks:
                loop.run_until_complete(asyncio.gather(*tasks, return_exceptions=True))
            loop.run_until_complete(loop.shutdown_asyncgens())
            loop.run_until_complete(loop.shutdown_default_executor())
            loop.close()

    def _submit(self, coroutine):
        if current_thread() is self._thread:
            coroutine.close()
            raise RuntimeError('Synchronous database bridge cannot run on its own event loop')
        if self._loop is None or not self._loop.is_running():
            coroutine.close()
            raise RuntimeError('Database connection is not open')
        return asyncio.run_coroutine_threadsafe(coroutine, self._loop).result()

    async def _open(self) -> None:
        factory = self._factory
        if factory is None:
            from surrealdb import AsyncSurreal
            factory = AsyncSurreal
        # Equivalent to: async with AsyncSurreal(url) as db.
        manager = factory(self.url)
        self._manager = manager
        try:
            self._client = await manager.__aenter__()
        except BaseException:
            try:
                value = manager.close()
                if inspect.isawaitable(value):
                    await value
            finally:
                self._manager = None
                self._client = None
            raise

    def connect(self) -> None:
        with self._lock:
            if self._connected:
                return
            self._ready.clear()
            self._thread = Thread(target=self._run_loop, name='container-studio-db', daemon=True)
            self._thread.start()
            self._ready.wait()
            try:
                self._submit(self._open())
            except BaseException:
                self._stop_loop()
                raise
            self._connected = True

    async def _invoke(self, name: str, args: tuple[Any, ...], kwargs: dict[str, Any]) -> Any:
        result = getattr(self._client, name)(*args, **kwargs)
        # Async SDK 3.0 CRUD builders implement __await__.
        return await result if inspect.isawaitable(result) else result

    def _call(self, name: str, *args: Any, **kwargs: Any) -> Any:
        """Run one SDK call on the connection's loop; re-sign in once if the server lost the session.

        A long-lived hosted connection can come back from the server as anonymous (the SDK reconnected
        without auth, or the session expired): every statement then fails with "Anonymous access not
        allowed" while the workspace still reports connected (live, Platform API 2026-11-06 to 11-09).
        The server rejects such a statement before running it, so signing in again with the saved
        credentials, restoring the namespace/database and retrying once cannot apply a write twice.
        """
        with self._lock:
            if not self._connected:
                raise RuntimeError('Database connection is not open')
            try:
                return self._submit(self._invoke(name, args, kwargs))
            except Exception as exc:
                if name in ('signin', 'use') or self._credentials is None or not _auth_lost(exc):
                    raise
                self._submit(self._invoke('signin', (self._credentials,), {}))
                if self._scope is not None:
                    self._submit(self._invoke('use', self._scope, {}))
                return self._submit(self._invoke(name, args, kwargs))

    def use(self, namespace: str, database: str) -> Any:
        result = self._call('use', namespace, database)
        self._scope = (namespace, database)
        return result

    def run(self, work: Callable[[Any], Any]) -> Any:
        """Run ``work(async_client)`` on this connection's loop and return its result.

        For async-only libraries that take an ``AsyncSurreal`` handle (SurrealFS): they share this signed-in
        session and its namespace/database. Byline: Claude Code · Opus 5.5 · 2026-11-11.
        """
        return self._submit(work(self._client))

    def signin(self, credentials: dict[str, Any]) -> Any:
        if self.url.split(':', 1)[0].lower() in ('file', 'surrealkv'):
            raise ValueError('Embedded SurrealKV has no server signin; use filesystem permissions')
        result = self._call('signin', credentials)
        self._credentials = dict(credentials)
        return result

    def version(self) -> str:
        return str(self._call('version'))

    def upsert(self, record: Any, content: dict[str, Any]) -> Any:
        return self._call('upsert', record, content)

    def select(self, record: Any) -> Any:
        return self._call('select', record)

    def query(self, sql: str, variables: dict[str, Any] | None = None) -> ExecutedQuery:
        results = self._call('query', sql, variables or {})
        if not isinstance(results, list):
            raise TypeError('Expected SDK 3.0 query results as a statement-result list')
        return ExecutedQuery(results)

    async def _close(self) -> None:
        try:
            if self._manager is not None:
                await self._manager.__aexit__(None, None, None)
        finally:
            self._client = None
            self._manager = None

    def _stop_loop(self) -> None:
        loop, thread = self._loop, self._thread
        if loop is not None and loop.is_running():
            loop.call_soon_threadsafe(loop.stop)
        if thread is not None and thread is not current_thread():
            thread.join()
        self._loop = None
        self._thread = None

    def close(self) -> None:
        with self._lock:
            try:
                if self._connected:
                    self._submit(self._close())
            finally:
                self._connected = False
                self._stop_loop()
