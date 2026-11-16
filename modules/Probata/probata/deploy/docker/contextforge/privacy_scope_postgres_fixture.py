"""Prove bootstrap ownership races using two real isolated PostgreSQL connections.

Requires an explicitly marked disposable fixture database on fixture-postgres,
never a production DSN. Uses actual pinned bootstrap code and PostgreSQL lock
inspection; no mocked database or production identity is involved.
"""

from __future__ import annotations

import asyncio
import json
import os
import secrets
import threading
import time
from urllib.parse import urlsplit

ADMIN = "admin@example.com"
OWNER = "owner@example.com"
TEAM = "a" * 32


def run() -> None:
    """Run admin-wins-before-lock and admin-waits-after-lock race orderings."""
    url = urlsplit(os.environ.get("DATABASE_URL", ""))
    if os.environ.get("PRIVACY_PG_FIXTURE") != "1" or url.hostname != "fixture-postgres" or url.path != "/privacy_scope_fixture" or url.username != "fixture" or not __debug__:
        raise SystemExit("PostgreSQL fixture guard failed")
    os.environ["PLATFORM_ADMIN_EMAIL"] = ADMIN
    for key in ("PLATFORM_ADMIN_PASSWORD", "DEFAULT_USER_PASSWORD", "BASIC_AUTH_PASSWORD"):
        os.environ.setdefault(key, "Aa1!" + secrets.token_urlsafe(32))

    from sqlalchemy import event, inspect, text
    from mcpgateway.bootstrap_db import bootstrap_resource_assignments
    from mcpgateway.db import Base, EmailTeam, EmailUser, Prompt, SessionLocal, engine

    if engine.dialect.name != "postgresql" or inspect(engine).get_table_names():
        raise SystemExit("Fixture must be PostgreSQL with no application tables; refusing reset")
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        db.add_all([EmailUser(email=ADMIN, password_hash=None, is_admin=True, is_active=True),
                    EmailUser(email=OWNER, password_hash=None, is_admin=False, is_active=True)])
        db.commit()
        db.add(EmailTeam(id=TEAM, name="Fixture admin", slug="fixture-admin", created_by=ADMIN, is_personal=True, is_active=True))
        db.commit()

    results = {}

    def one_race(order: str) -> None:
        """Interleave the real bootstrap and an authorized fixture SQL update with bounded waits."""
        with SessionLocal() as db:
            row = Prompt(name="race_" + order, original_name="race_" + order, template="fixture", argument_schema={},
                         owner_email=None, team_id=None, visibility="public", created_by="system")
            db.add(row)
            db.commit()
            row_id = row.id
        batch_read = threading.Event()
        locked = threading.Event()
        admin_entered = threading.Event()
        admin_done = threading.Event()
        shared = {}
        failures = []
        bootstrap_name = "bootstrap-" + order
        admin_name = "admin-" + order

        def before_execute(conn, cursor, statement, parameters, context, executemany):
            """Signal the actual admin UPDATE dispatch, without inspecting its parameter values."""
            sql = " ".join(statement.lower().split())
            if threading.current_thread().name == admin_name and sql.startswith("update prompts"):
                admin_entered.set()

        def after_execute(conn, cursor, statement, parameters, context, executemany):
            """Pause at actual bootstrap SELECT boundaries and observe a genuine PG row-lock wait."""
            if threading.current_thread().name != bootstrap_name:
                return
            sql = " ".join(statement.lower().split())
            if "from prompts" not in sql or "owner_email is null" not in sql:
                return
            if order == "admin_before_lock" and "for update" not in sql and not batch_read.is_set():
                batch_read.set()
                if not admin_done.wait(8):
                    failures.append("admin-before-lock wait expired")
                    raise TimeoutError(failures[-1])
            if order == "admin_after_lock" and "for update" in sql and not locked.is_set():
                locked.set()
                if not admin_entered.wait(8):
                    failures.append("admin UPDATE was not dispatched")
                    raise TimeoutError(failures[-1])
                deadline = time.monotonic() + 4
                while time.monotonic() < deadline:
                    blockers = conn.execute(text("SELECT pg_blocking_pids(:pid)"), {"pid": shared["admin_pid"]}).scalar_one()
                    if shared["bootstrap_pid"] in blockers:
                        shared["actual_lock_wait_observed"] = True
                        return
                    time.sleep(0.05)
                failures.append("PostgreSQL did not report the expected row-lock wait")
                raise TimeoutError(failures[-1])

        def bootstrap():
            """Run the real migration with statement/lock deadlines on the first connection."""
            try:
                with engine.connect() as conn:
                    conn.execute(text("SET lock_timeout='5s'"))
                    conn.execute(text("SET statement_timeout='12s'"))
                    shared["bootstrap_pid"] = conn.execute(text("SELECT pg_backend_pid()")).scalar_one()
                    conn.commit()
                    asyncio.run(bootstrap_resource_assignments(conn))
            except BaseException as exc:
                failures.append(type(exc).__name__)

        def admin_update():
            """Commit the fixture owner's explicit PRIVATE scope using a separate real connection."""
            try:
                signal = batch_read if order == "admin_before_lock" else locked
                if not signal.wait(8):
                    raise TimeoutError("bootstrap boundary not reached")
                with engine.begin() as conn:
                    conn.execute(text("SET LOCAL lock_timeout='8s'"))
                    conn.execute(text("SET LOCAL statement_timeout='10s'"))
                    shared["admin_pid"] = conn.execute(text("SELECT pg_backend_pid()")).scalar_one()
                    conn.execute(text("UPDATE prompts SET owner_email=:owner, team_id=NULL, visibility='private' WHERE id=:id"), {"owner": OWNER, "id": row_id})
            except BaseException as exc:
                failures.append(type(exc).__name__)
            finally:
                admin_done.set()

        event.listen(engine, "before_cursor_execute", before_execute)
        event.listen(engine, "after_cursor_execute", after_execute)
        threads = [threading.Thread(target=bootstrap, name=bootstrap_name, daemon=True),
                   threading.Thread(target=admin_update, name=admin_name, daemon=True)]
        try:
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(20)
            if any(thread.is_alive() for thread in threads) or failures:
                raise AssertionError({"order": order, "failures": failures, "alive": [t.name for t in threads if t.is_alive()]})
            with SessionLocal() as db:
                row = db.get(Prompt, row_id)
                assert (row.owner_email, row.team_id, row.visibility) == (OWNER, None, "private")
            if order == "admin_after_lock":
                assert shared.get("actual_lock_wait_observed") is True
            results[order] = {"private_owner_update_preserved": True, "actual_lock_wait_observed": shared.get("actual_lock_wait_observed", False)}
        finally:
            event.remove(engine, "before_cursor_execute", before_execute)
            event.remove(engine, "after_cursor_execute", after_execute)

    one_race("admin_before_lock")
    one_race("admin_after_lock")
    print(json.dumps({"database_dialect": "postgresql", "passed": 2, "failed": 0, "races": results,
                      "real_connections": True, "production_data_used": False, "sqlite_concurrency_claim": False}), flush=True)


if __name__ == "__main__":
    run()
