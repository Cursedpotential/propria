"""Store Matt's review decisions in the PostgreSQL process journal before they are sent to the run.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 task S2, the review decision API)

Table ``intake.package_review_decision`` (``sql/bootstrap/package_review_decision_20261116.sql``, applied by a DBA;
nothing here creates it). PostgreSQL holds process journaling (owner 2026-10-30); the decision record outlives the
run (E1 §2c, the engine's ``RepairDecision{DecisionRef}`` pattern). Every call opens its own connection and commits
before returning, so a stored decision is durable before any Temporal Update is attempted.

Pick ``PostgresDecisionJournal`` in production; tests pass any object with the ``DecisionJournal`` methods.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Protocol

TABLE = "intake.package_review_decision"
COLUMNS = (
    "decision_id",
    "workflow_id",
    "pause",
    "update_name",
    "target_key",
    "revision",
    "request_key",
    "payload",
    "payload_sha256",
    "decided_by",
    "decided_principal",
    "is_test",
    "delivery_state",
    "attempts",
    "run_id",
    "outcome",
    "last_error",
    "decided_at",
    "last_attempt_at",
    "applied_at",
)
DELIVERY_STATES = frozenset({"stored", "applied", "rejected", "send_failed"})

INSERT_SQL = f"""
INSERT INTO {TABLE}
 (decision_id, workflow_id, pause, update_name, target_key, revision, request_key, payload, payload_sha256,
  decided_by, decided_principal, is_test)
VALUES (%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s)
ON CONFLICT (decision_id) DO NOTHING
RETURNING {", ".join(COLUMNS)}"""
SELECT_SQL = f"SELECT {', '.join(COLUMNS)} FROM {TABLE} WHERE decision_id = %s"
# The newest applied decision on one target of a run (a P3 batch; task brainwire, 2026-11-22). Read-only; served by
# package_review_decision_run_idx (workflow_id, decided_at DESC).
SELECT_APPLIED_SQL = (
    f"SELECT {', '.join(COLUMNS)} FROM {TABLE} WHERE workflow_id = %s AND pause = %s AND target_key = %s "
    "AND delivery_state = 'applied' ORDER BY decided_at DESC LIMIT 1"
)
ATTEMPT_SQL = f"""
UPDATE {TABLE} SET
 delivery_state = CASE WHEN delivery_state = 'applied' THEN delivery_state ELSE %s END,
 attempts = attempts + 1,
 run_id = COALESCE(run_id, %s),
 outcome = COALESCE(outcome, %s::jsonb),
 last_error = CASE WHEN delivery_state = 'applied' THEN last_error ELSE %s END,
 last_attempt_at = clock_timestamp(),
 applied_at = CASE WHEN %s = 'applied' THEN COALESCE(applied_at, clock_timestamp()) ELSE applied_at END
WHERE decision_id = %s
RETURNING {", ".join(COLUMNS)}"""


class JournalUnavailable(RuntimeError):
    """The journal is not configured or cannot be reached; the route answers 503 and sends nothing."""


class DecisionJournal(Protocol):
    """What the decision routes need from the journal."""

    async def insert(self, row: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        """Store a new decision or return the one already stored under its ID; True when this call created it."""
        ...

    async def get(self, decision_id: str) -> dict[str, Any] | None:
        """Return one stored decision, or None."""
        ...

    async def latest_applied(self, workflow_id: str, pause: str, target_key: str) -> dict[str, Any] | None:
        """Return the newest applied decision on one target of a run, or None."""
        ...

    async def record_attempt(
        self,
        decision_id: str,
        *,
        state: str,
        run_id: str | None = None,
        outcome: Any = None,
        error: str | None = None,
    ) -> dict[str, Any]:
        """Record one send attempt's result on the stored decision and return the updated row."""
        ...


def _row(names: list[str], values: tuple[Any, ...]) -> dict[str, Any]:
    """Zip a fetched row with its column names."""
    return dict(zip(names, values, strict=True))


class PostgresDecisionJournal:
    """``intake.package_review_decision`` in the platform database, reached with PLATFORM_DATABASE_URL(_FILE)."""

    def __init__(self, url: str) -> None:
        """Keep the connection URL; connect per call (decisions are rare)."""
        self._url = url

    @classmethod
    def from_environment(cls, env: dict[str, str] | None = None) -> PostgresDecisionJournal:
        """Build the journal from PLATFORM_DATABASE_URL or the file PLATFORM_DATABASE_URL_FILE names.

        Inputs: the environment (default ``os.environ``). Output: the journal. Effects: reads the URL file. Raises
        JournalUnavailable naming the setting to fix, the same settings ``server/catalog/purge.py`` uses.
        """
        env = dict(os.environ) if env is None else env
        url = (env.get("PLATFORM_DATABASE_URL") or "").strip()
        path = env.get("PLATFORM_DATABASE_URL_FILE") or ""
        if not url and path:
            try:
                url = Path(path).read_text(encoding="utf-8").strip()
            except OSError as exc:
                raise JournalUnavailable(f"PLATFORM_DATABASE_URL_FILE is unreadable: {exc}") from None
        if not url:
            raise JournalUnavailable("Set PLATFORM_DATABASE_URL_FILE so review decisions can be stored before sending")
        return cls(url)

    async def _one(self, sql: str, params: tuple[Any, ...]) -> dict[str, Any] | None:
        """Run one statement, commit, and return its first row as a dict (None when it returned none)."""
        import psycopg

        try:
            async with await psycopg.AsyncConnection.connect(self._url) as conn:
                cur = await conn.execute(sql, params)
                fetched = await cur.fetchone()
                names = [d.name for d in cur.description or []]
                await conn.commit()
        except psycopg.errors.UndefinedTable:
            raise JournalUnavailable(
                f"{TABLE} is missing: a DBA applies sql/bootstrap/package_review_decision_20261116.sql"
            ) from None
        except psycopg.OperationalError as exc:
            raise JournalUnavailable(f"the platform database is unreachable: {exc}") from None
        return _row(names, fetched) if fetched is not None else None

    async def insert(self, row: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        """Insert the decision (ON CONFLICT DO NOTHING) or read the stored one; True when this call created it.

        Inputs: the new row's fields. Output: (stored row, created). Effects: one committed INSERT, plus one SELECT
        when the ID already existed.
        """
        params = (
            row["decision_id"],
            row["workflow_id"],
            row["pause"],
            row["update_name"],
            row["target_key"],
            row["revision"],
            row["request_key"],
            json.dumps(row["payload"], sort_keys=True),
            row["payload_sha256"],
            row["decided_by"],
            row["decided_principal"],
            row["is_test"],
        )
        created = await self._one(INSERT_SQL, params)
        if created is not None:
            return created, True
        stored = await self.get(row["decision_id"])
        if stored is None:
            raise JournalUnavailable(f"decision {row['decision_id']} was neither inserted nor found")
        return stored, False

    async def get(self, decision_id: str) -> dict[str, Any] | None:
        """Return one stored decision by ID, or None. Effects: one SELECT."""
        return await self._one(SELECT_SQL, (decision_id,))

    async def latest_applied(self, workflow_id: str, pause: str, target_key: str) -> dict[str, Any] | None:
        """Return the newest applied decision on one target of a run (its ``outcome`` is the run's result), or None.

        Inputs: the run, the pause (``candidates`` for a P3 batch) and the target key. Effects: one SELECT. The P3
        held-batch read uses it so a decided batch stays readable after Temporal forgets the run (task brainwire).
        """
        return await self._one(SELECT_APPLIED_SQL, (workflow_id, pause, target_key))

    async def record_attempt(
        self,
        decision_id: str,
        *,
        state: str,
        run_id: str | None = None,
        outcome: Any = None,
        error: str | None = None,
    ) -> dict[str, Any]:
        """Record one send attempt: the delivery state, the run that took it, its outcome or error.

        Inputs: decision ID, new state (applied, rejected or send_failed), optional run ID, outcome and error.
        Output: the updated row. Effects: one committed UPDATE; ``attempts`` goes up by one.
        """
        if state not in DELIVERY_STATES:
            raise ValueError(f"unknown delivery state {state!r}")
        outcome_json = None if outcome is None else json.dumps(outcome, sort_keys=True, default=str)
        stored = await self._one(
            ATTEMPT_SQL, (state, run_id, outcome_json, (error or None) and error[:4000], state, decision_id)
        )
        if stored is None:
            raise JournalUnavailable(f"decision {decision_id} vanished before its send was recorded")
        return stored
