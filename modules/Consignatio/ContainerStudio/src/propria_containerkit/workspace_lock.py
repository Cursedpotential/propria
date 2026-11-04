"""Advisory cross-process ownership for one embedded database directory.

The file is deliberately NOT deleted on release: deleting a lockfile can create
an inode race in which two processes lock two different files at the same path.
The operating system releases the lock after a crash. PID metadata is diagnostic,
not the authority; file existence alone never means that a workspace is busy.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import BinaryIO


class WorkspaceLocked(RuntimeError):
    pass


class EmbeddedWorkspaceLock:
    def __init__(self, database_path: Path):
        self.database_path = database_path.expanduser().resolve()
        self.path = self.database_path.parent / ("." + self.database_path.name + ".container-studio.lock")
        self._file: BinaryIO | None = None

    @property
    def held(self) -> bool:
        return self._file is not None

    def acquire(self) -> None:
        if self.held:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(self.path, flags, 0o600)
        handle = os.fdopen(fd, "r+b", buffering=0)
        try:
            # Windows byte-range locking needs a byte to lock; never truncate
            # before acquiring ownership, including when another process owns it.
            if os.fstat(fd).st_size == 0:
                handle.write(b"\0")
                handle.flush()
            handle.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (OSError, BlockingIOError) as exc:
            handle.close()
            raise WorkspaceLocked(
                "Embedded workspace already in use. Close its other owner, use "
                "that owner's API, or select a different workspace. No fallback was used."
            ) from exc
        self._file = handle
        try:
            handle.seek(1)
            handle.write(json.dumps({"pid": os.getpid(), "owner": "container-studio",
                                     "protocol": "workspace-owner/v1"}).encode("utf-8"))
            handle.truncate()
            handle.flush()
        except BaseException:
            self.release()
            raise

    def release(self) -> None:
        handle = self._file
        if handle is None:
            return
        try:
            handle.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        finally:
            handle.close()
            self._file = None

    def __enter__(self) -> "EmbeddedWorkspaceLock":
        self.acquire()
        return self

    def __exit__(self, *_args) -> None:
        self.release()
