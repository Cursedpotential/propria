"""Disk-spooled message threads for the conversation chunker. No parsing here.

> Byline: Claude Code · Sonnet 5.5 · 2026-10-02; the SMS Backup & Restore XML reader
> (``parse_message_xml``) moved to Intake/to_be_deleted/sms-readers-20261123 on 2026-11-23
> (Claude Code · Opus 5.5; Matt: one SMS parser, the Go SBV streaming parser).

``SourceMessage`` is one source-stated message and ``MessageSpool`` keeps them in a SQLite file
on the spool disk, keyed by thread, so the chunker reads ONE thread at a time in order. Nothing
in this package fills the spool any more: SMS Backup & Restore XML is parsed only by SBV.
"""

from __future__ import annotations

import sqlite3
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

CALLS_THREAD = "[calls]"


@dataclass(frozen=True)
class SourceMessage:
    at: datetime | None
    sender: str
    body: str
    kind: str  # sms | mms | call


class MessageSpool:
    """Read disk-spooled messages by thread and retain the spool in quarantine on close."""

    def __init__(self, directory: Path, name: str = "messages") -> None:
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / f"{name}.sqlite"
        if self.path.exists():
            raise FileExistsError(f"Spool already exists: {self.path}")
        # Used from worker threads one call at a time (asyncio.to_thread); never concurrently.
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.execute("PRAGMA journal_mode=OFF")
        self._db.execute("PRAGMA synchronous=OFF")
        self._db.execute(
            "CREATE TABLE m (thread TEXT NOT NULL, at REAL, ord INTEGER NOT NULL,"
            " sender TEXT NOT NULL,"
            " body TEXT NOT NULL, kind TEXT NOT NULL)"
        )
        self._ord = 0
        self._pending = 0
        self.count = 0

    def add(self, thread: str, message: SourceMessage) -> None:
        self._ord += 1
        self.count += 1
        at = message.at.timestamp() if message.at is not None else None
        self._db.execute(
            "INSERT INTO m VALUES (?,?,?,?,?,?)",
            (thread, at, self._ord, message.sender, message.body, message.kind),
        )
        self._pending += 1
        if self._pending >= 20_000:
            self._db.commit()
            self._pending = 0

    def finish(self) -> None:
        self._db.commit()
        self._db.execute("CREATE INDEX m_thread ON m (thread, at, ord)")
        self._db.commit()

    def threads(self) -> list[str]:
        return [row[0] for row in self._db.execute("SELECT DISTINCT thread FROM m ORDER BY thread")]

    def messages(self, thread: str) -> Iterator[SourceMessage]:
        # Undated messages sort last, in file order, so a thread's order is stable and total.
        cursor = self._db.execute(
            "SELECT at, sender, body, kind FROM m WHERE thread = ? ORDER BY at IS NULL, at, ord",
            (thread,),
        )
        for at, sender, body, kind in cursor:
            yield SourceMessage(
                datetime.fromtimestamp(at, tz=UTC) if at is not None else None, sender, body, kind
            )

    def close(self) -> None:
        """Close the SQLite connection and quarantine its derived spool file.

        Inputs: this spool instance. Output: None.
        Side effects: moves the file beneath the owning directory's to_be_deleted tree.
        Pick this when parsing ends to release resources while retaining recoverable data.
        Byline: Codex, 2026-10-04.
        """
        self._db.close()
        if self.path.exists():
            retained = self.path.parent / "to_be_deleted" / "message-spool" / uuid.uuid4().hex
            retained.mkdir(parents=True, exist_ok=False)
            self.path.rename(retained / self.path.name)
