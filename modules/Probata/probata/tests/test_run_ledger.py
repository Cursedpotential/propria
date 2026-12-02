# Byline: Claude Code · Opus 5.5 · 2026-09-27 (DF-10: retry fixtures carry the NOT NULL workflow column)
"""Unit tests for the C0 operator-console run ledger.

Two things under test, both DB-free (fake-engine doubles, same style as
test_custody.py):

  1. server/evidence/run_ledger.py — the SQL round-trips (create_run,
     seed_stages, stage_start/finish, finish_run, get_run, list_runs).
  2. server/evidence/workflows.py — the ledger instrumentation added to
     run_chat_transcript/run_sms_xml: `run_id=None` must be a strict no-op
     (zero behavior change, the ledger is never imported/touched), and
     `run_id=<id>` must wrap every step + call finish_run in a `finally`.

No live Postgres, no real agno Workflow execution (that would fire agno's
telemetry HTTP call and needs Step executors that hit custody/registry/store)
— the Workflow class itself is monkeypatched with a lightweight fake so the
runner's own control flow (wrap-if-run_id / try-finally / summary shape) is
exercised without the spine underneath it.
"""
# Byline: Claude Code · Sonnet (agent) · 2026-07-20
# Byline: Codex · GPT-5 · 2026-08-13 (durable reports and review actions)

from __future__ import annotations

import json
from pathlib import Path

import pytest

from server.evidence import run_ledger

# --- sql/0005_workflow_run_ledger.sql -----------------------------------------

_SQL_PATH = Path(__file__).resolve().parents[1] / "sql" / "0005_workflow_run_ledger.sql"

# 0005 was retired into sql/_stale/migrations-retired-20260907/ on 2026-09-07
# ("the snapshot is the database" — D-142 §3, D-152); that directory's README
# says retired migrations are never referenced by code or tests. These three
# tests were previously masked by a *different* bug (sqlparse was used but
# never declared as a dependency — see pyproject.toml's `dev` extra and
# docs/URGENT-TODO.md): test_migration_sql_parses's own
# `pytest.importorskip("sqlparse")` skipped it silently, while the other two
# have no sqlparse dependency and were already failing for this same
# retired-file reason. Fixing the dependency gap surfaced all three
# consistently. Better fix: rewrite against
# sql/bootstrap/schema_snapshot_20260907.sql (or a live migrated database)
# instead of the retired numbered file — tracked in docs/URGENT-TODO.md.
_MIGRATION_0005_RETIRED = not _SQL_PATH.is_file()
_MIGRATION_0005_REASON = (
    "sql/0005_workflow_run_ledger.sql was retired into "
    "sql/_stale/migrations-retired-20260907/ on 2026-09-07; retired migrations "
    "are never referenced by tests (see that directory's README). Needs a "
    "rewrite against sql/bootstrap/schema_snapshot_20260907.sql instead — "
    "tracked in docs/URGENT-TODO.md."
)


@pytest.mark.skipif(_MIGRATION_0005_RETIRED, reason=_MIGRATION_0005_REASON)
def test_migration_file_exists():
    assert _SQL_PATH.is_file()


@pytest.mark.skipif(_MIGRATION_0005_RETIRED, reason=_MIGRATION_0005_REASON)
def test_migration_sql_parses():
    """SQL file parses — sqlparse if available, else skip (per task spec)."""
    sqlparse = pytest.importorskip("sqlparse")
    sql_text = _SQL_PATH.read_text(encoding="utf-8")
    statements = [s for s in sqlparse.parse(sql_text) if str(s).strip()]
    # 2x CREATE TABLE + 2x CREATE INDEX, at minimum.
    assert len(statements) >= 4


@pytest.mark.skipif(_MIGRATION_0005_RETIRED, reason=_MIGRATION_0005_REASON)
def test_migration_defines_both_tables_idempotently_with_uuidv7_pk():
    sql_text = _SQL_PATH.read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS analysis.workflow_run " in sql_text
    assert "CREATE TABLE IF NOT EXISTS analysis.workflow_run_stage " in sql_text
    assert "DEFAULT uuidv7()" in sql_text
    assert "REFERENCES analysis.workflow_run(run_id)" in sql_text


# TEST-DOUBLE: minimal fake SQLAlchemy engine used as a test double (no real DB) ---
# Mirrors tests/test_custody.py's _FakeEngine/_FakeConn/_FakeResult pattern.


class _FakeResult:
    def __init__(self, row):
        self._row = row

    def mappings(self):
        return self

    def first(self):
        return self._row

    def all(self):
        return self._row if isinstance(self._row, list) else []

    def scalar(self):
        return self._row


class _FakeConn:
    def __init__(self, engine):
        self._engine = engine

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, stmt, params=None):
        self._engine.calls.append((str(stmt), params))
        return _FakeResult(self._engine._next_row())


class _FakeEngine:
    """Returns the queued rows in order, one per execute() call, and records
    every (sql_text, params) pair it was asked to run."""

    def __init__(self, rows):
        self._rows = list(rows)
        self._i = 0
        self.calls: list[tuple[str, object]] = []

    def _next_row(self):
        row = self._rows[self._i]
        self._i += 1
        return row

    def connect(self):
        return _FakeConn(self)

    def begin(self):
        return _FakeConn(self)


# --- run_ledger.py -----------------------------------------------------------


def test_run_ledger_importable():
    for name in ("create_run", "seed_stages", "stage_start", "stage_finish", "finish_run", "get_run", "list_runs"):
        assert callable(getattr(run_ledger, name))


def test_create_run_returns_run_id(monkeypatch):
    fake = _FakeEngine(["11111111-1111-1111-1111-111111111111"])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    run_id = run_ledger.create_run("chat-transcript", mode="auto", source_name="f.txt", domain="platform_design")

    assert run_id == "11111111-1111-1111-1111-111111111111"
    _, params = fake.calls[0]
    assert params["workflow"] == "chat-transcript"
    assert params["mode"] == "auto"
    assert params["source_name"] == "f.txt"


def test_seed_stages_empty_is_noop(monkeypatch):
    fake = _FakeEngine([])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    run_ledger.seed_stages("run-1", [])

    assert fake.calls == []  # never touches the engine for an empty stage list


def test_seed_stages_seeds_one_row_per_name_in_order(monkeypatch):
    fake = _FakeEngine([None])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    run_ledger.seed_stages("run-1", ["custody", "parse", "store", "knowledge"])

    assert len(fake.calls) == 1  # one bulk insert
    _, rows = fake.calls[0]
    assert [r["seq"] for r in rows] == [1, 2, 3, 4]  # 1-based (matches workflows.py's enumerate(..., start=1))
    assert [r["name"] for r in rows] == ["custody", "parse", "store", "knowledge"]
    assert all(r["run_id"] == "run-1" for r in rows)


def test_stage_start_sets_running(monkeypatch):
    fake = _FakeEngine([None])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    run_ledger.stage_start("run-1", 2)

    stmt, params = fake.calls[0]
    assert "running" in stmt
    assert params == {"run_id": "run-1", "seq": 2}


def test_stage_finish_serializes_output_and_content(monkeypatch):
    fake = _FakeEngine([None])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    run_ledger.stage_finish("run-1", 2, "success", content="parse: 3 records", output={"record_count": 3})

    _, params = fake.calls[0]
    assert params["status"] == "success"
    assert params["content"] == "parse: 3 records"
    assert json.loads(params["output"]) == {"record_count": 3}
    assert params["reason_code"] == "completed"


def test_stage_finish_none_output_stays_none(monkeypatch):
    fake = _FakeEngine([None])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    run_ledger.stage_finish("run-1", 1, "failed", content="boom", output=None)

    _, params = fake.calls[0]
    assert params["output"] is None


def test_finish_run_serializes_summary(monkeypatch):
    fake = _FakeEngine([None])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    run_ledger.finish_run("run-1", "completed", summary={"records_stored": 5}, sha256="abc", artifact_id="7")

    _, params = fake.calls[0]
    assert params["status"] == "completed"
    assert json.loads(params["summary"]) == {"records_stored": 5}
    assert params["sha256"] == "abc"
    assert params["artifact_id"] == "7"


def test_get_run_missing_returns_none(monkeypatch):
    fake = _FakeEngine([None])  # run lookup -> no row
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    assert run_ledger.get_run("nope") is None


def test_get_run_found_parses_jsonb_and_orders_stages(monkeypatch):
    run_row = {
        "run_id": "11111111-1111-1111-1111-111111111111",
        "workflow": "chat-transcript",
        "status": "completed",
        "summary": '{"records_stored": 3}',  # raw jsonb text (some drivers hand back text)
    }
    stage_rows = [
        {
            "run_id": "11111111-1111-1111-1111-111111111111",
            "seq": 1,
            "name": "custody",
            "status": "success",
            "output": {"sha256": "abc"},  # already-parsed dict (other drivers do this)
        },
        {
            "run_id": "11111111-1111-1111-1111-111111111111",
            "seq": 2,
            "name": "parse",
            "status": "success",
            "output": None,
        },
    ]
    fake = _FakeEngine([run_row, stage_rows])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    result = run_ledger.get_run("11111111-1111-1111-1111-111111111111")

    assert result["run_id"] == "11111111-1111-1111-1111-111111111111"
    assert result["summary"] == {"records_stored": 3}
    assert [s["name"] for s in result["stages"]] == ["custody", "parse"]
    assert result["stages"][0]["output"] == {"sha256": "abc"}
    assert result["stages"][1]["output"] is None


def test_list_runs_groups_stages_per_run(monkeypatch):
    rows = [
        {
            "run_id": "run-1",
            "workflow": "chat-transcript",
            "mode": "auto",
            "source_name": "a.txt",
            "source_path": "/tmp/a.txt",
            "sha256": "aa",
            "artifact_id": "1",
            "domain": "platform_design",
            "status": "completed",
            "summary": {"x": 1},
            "error": None,
            "created_at": "t1",
            "updated_at": "t1",
            "seq": 1,
            "stage_name": "custody",
            "stage_status": "success",
        },
        {
            "run_id": "run-1",
            "workflow": "chat-transcript",
            "mode": "auto",
            "source_name": "a.txt",
            "source_path": "/tmp/a.txt",
            "sha256": "aa",
            "artifact_id": "1",
            "domain": "platform_design",
            "status": "completed",
            "summary": {"x": 1},
            "error": None,
            "created_at": "t1",
            "updated_at": "t1",
            "seq": 2,
            "stage_name": "parse",
            "stage_status": "success",
        },
    ]
    fake = _FakeEngine([rows])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    out = run_ledger.list_runs(limit=10)

    assert len(out) == 1
    assert out[0]["run_id"] == "run-1"
    assert [s["name"] for s in out[0]["stages"]] == ["custody", "parse"]


# --- workflows.py: stage-name/seq contract ------------------------------------


# --- workflows.py: _wrap_step_for_ledger / _ledger_stage_output / _terminal_status


# --- runners: run_id=None is a strict no-op; run_id=<id> wraps + finishes ----


# --- run_routes.py: importability ---------------------------------------------


def test_run_routes_importable():
    from server.api.run_routes import register_run_routes

    assert callable(register_run_routes)


# =============================================================================
# C2 — supervised gates + retry/abort + two-tier custody
# (sql/0006_run_gates_and_custody_tier.sql)
# =============================================================================

# --- sql/0006_run_gates_and_custody_tier.sql -----------------------------------

_SQL_0006_PATH = Path(__file__).resolve().parents[1] / "sql" / "0006_run_gates_and_custody_tier.sql"

# 0006 was retired into sql/_stale/migrations-retired-20260907/ on 2026-09-07;
# same treatment and reasoning as the 0005 block above.
_MIGRATION_0006_RETIRED = not _SQL_0006_PATH.is_file()
_MIGRATION_0006_REASON = (
    "sql/0006_run_gates_and_custody_tier.sql was retired into "
    "sql/_stale/migrations-retired-20260907/ on 2026-09-07; retired migrations "
    "are never referenced by tests (see that directory's README). Needs a "
    "rewrite against sql/bootstrap/schema_snapshot_20260907.sql instead — "
    "tracked in docs/URGENT-TODO.md."
)


@pytest.mark.skipif(_MIGRATION_0006_RETIRED, reason=_MIGRATION_0006_REASON)
def test_migration_0006_file_exists():
    assert _SQL_0006_PATH.is_file()


@pytest.mark.skipif(_MIGRATION_0006_RETIRED, reason=_MIGRATION_0006_REASON)
def test_migration_0006_sql_parses():
    sqlparse = pytest.importorskip("sqlparse")
    sql_text = _SQL_0006_PATH.read_text(encoding="utf-8")
    statements = [s for s in sqlparse.parse(sql_text) if str(s).strip()]
    # 1x ALTER TABLE (3 columns) + 2x CREATE INDEX, at minimum.
    assert len(statements) >= 3


@pytest.mark.skipif(_MIGRATION_0006_RETIRED, reason=_MIGRATION_0006_REASON)
def test_migration_0006_adds_gate_state_parent_run_id_custody_tier_idempotently():
    sql_text = _SQL_0006_PATH.read_text(encoding="utf-8")
    assert "ALTER TABLE analysis.workflow_run" in sql_text
    assert "ADD COLUMN IF NOT EXISTS gate_state text" in sql_text
    assert "CHECK (gate_state IN ('waiting','released','abort') OR gate_state IS NULL)" in sql_text
    assert "ADD COLUMN IF NOT EXISTS parent_run_id uuid REFERENCES analysis.workflow_run(run_id)" in sql_text
    assert "ADD COLUMN IF NOT EXISTS custody_tier text NOT NULL DEFAULT 'full'" in sql_text
    assert "CHECK (custody_tier IN ('full','light'))" in sql_text


# --- run_ledger.py: create_run threads parent_run_id/custody_tier -------------


def test_create_run_defaults_custody_tier_full_and_no_parent(monkeypatch):
    fake = _FakeEngine(["11111111-1111-1111-1111-111111111111"])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    run_ledger.create_run("chat-transcript")

    _, params = fake.calls[0]
    assert params["custody_tier"] == "full"
    assert params["parent_run_id"] is None


def test_create_run_threads_parent_run_id_and_custody_tier(monkeypatch):
    fake = _FakeEngine(["22222222-2222-2222-2222-222222222222"])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    run_ledger.create_run(
        "chat-transcript",
        mode="supervised",
        parent_run_id="11111111-1111-1111-1111-111111111111",
        custody_tier="light",
    )

    _, params = fake.calls[0]
    assert params["parent_run_id"] == "11111111-1111-1111-1111-111111111111"
    assert params["custody_tier"] == "light"


# --- run_ledger.py: set_gate / read_gate / skip_remaining_stages --------------


def test_set_gate_state_only(monkeypatch):
    fake = _FakeEngine([None])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    run_ledger.set_gate("run-1", "waiting")

    stmt, params = fake.calls[0]
    assert "gate_state = :state" in stmt
    assert "status = :status" not in stmt  # no status param given -> status untouched
    assert params == {"run_id": "run-1", "state": "waiting"}


def test_set_gate_with_status_updates_both_in_one_statement(monkeypatch):
    fake = _FakeEngine([None])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    run_ledger.set_gate("run-1", "waiting", status="paused")

    stmt, params = fake.calls[0]
    assert "gate_state = :state" in stmt and "status = :status" in stmt
    assert params == {"run_id": "run-1", "state": "waiting", "status": "paused"}


def test_set_gate_none_clears_gate(monkeypatch):
    fake = _FakeEngine([None])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    run_ledger.set_gate("run-1", None, status="running")

    _, params = fake.calls[0]
    assert params["state"] is None
    assert params["status"] == "running"


def test_read_gate_returns_value(monkeypatch):
    fake = _FakeEngine([("waiting",)])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    assert run_ledger.read_gate("run-1") == "waiting"


def test_read_gate_missing_run_returns_none(monkeypatch):
    fake = _FakeEngine([None])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    assert run_ledger.read_gate("nope") is None


def test_skip_remaining_stages_filters_pending_after_seq(monkeypatch):
    fake = _FakeEngine([None])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    run_ledger.skip_remaining_stages("run-1", from_seq=2)

    stmt, params = fake.calls[0]
    assert "status = 'skipped'" in stmt
    assert "status = 'pending'" in stmt
    assert params == {
        "run_id": "run-1",
        "from_seq": 2,
        "reason_code": "run_aborted",
        "reason_detail": None,
    }


def test_skip_remaining_stages_default_from_seq_zero(monkeypatch):
    fake = _FakeEngine([None])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    run_ledger.skip_remaining_stages("run-1")

    _, params = fake.calls[0]
    assert params["from_seq"] == 0


# --- run_ledger.py: get_run / list_runs surface gate_state/parent_run_id/custody_tier


def test_get_run_casts_parent_run_id_to_str_when_present(monkeypatch):
    run_row = {
        "run_id": "11111111-1111-1111-1111-111111111111",
        "workflow": "chat-transcript",
        "status": "failed",
        "gate_state": None,
        "parent_run_id": "22222222-2222-2222-2222-222222222222",  # e.g. a uuid.UUID in real driver output
        "custody_tier": "light",
        "summary": None,
    }
    fake = _FakeEngine([run_row, []])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    result = run_ledger.get_run("11111111-1111-1111-1111-111111111111")

    assert result["parent_run_id"] == "22222222-2222-2222-2222-222222222222"
    assert result["custody_tier"] == "light"


def test_get_run_parent_run_id_none_stays_none(monkeypatch):
    run_row = {
        "run_id": "11111111-1111-1111-1111-111111111111",
        "workflow": "chat-transcript",
        "status": "running",
        "gate_state": "waiting",
        "parent_run_id": None,
        "custody_tier": "full",
        "summary": None,
    }
    fake = _FakeEngine([run_row, []])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    result = run_ledger.get_run("11111111-1111-1111-1111-111111111111")

    assert result["parent_run_id"] is None
    assert result["gate_state"] == "waiting"


def test_list_runs_surfaces_gate_state_parent_and_tier(monkeypatch):
    rows = [
        {
            "run_id": "run-1",
            "workflow": "chat-transcript",
            "mode": "supervised",
            "source_name": "a.txt",
            "source_path": "/tmp/a.txt",
            "sha256": "aa",
            "artifact_id": "1",
            "domain": "platform_design",
            "status": "paused",
            "gate_state": "waiting",
            "parent_run_id": None,
            "custody_tier": "light",
            "summary": {"x": 1},
            "error": None,
            "created_at": "t1",
            "updated_at": "t1",
            "seq": 1,
            "stage_name": "custody",
            "stage_status": "success",
        },
    ]
    fake = _FakeEngine([rows])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    out = run_ledger.list_runs(limit=10)

    assert out[0]["gate_state"] == "waiting"
    assert out[0]["parent_run_id"] is None
    assert out[0]["custody_tier"] == "light"


def test_list_runs_defaults_missing_c2_columns_gracefully(monkeypatch):
    # Simulate a row shape from before this task's edits (no gate_state/
    # parent_run_id/custody_tier keys) — list_runs must not KeyError.
    rows = [
        {
            "run_id": "run-1",
            "workflow": "chat-transcript",
            "mode": "auto",
            "source_name": "a.txt",
            "source_path": "/tmp/a.txt",
            "sha256": "aa",
            "artifact_id": "1",
            "domain": "platform_design",
            "status": "completed",
            "summary": {"x": 1},
            "error": None,
            "created_at": "t1",
            "updated_at": "t1",
            "seq": 1,
            "stage_name": "custody",
            "stage_status": "success",
        },
    ]
    fake = _FakeEngine([rows])
    monkeypatch.setattr(run_ledger, "_get_engine", lambda: fake)

    out = run_ledger.list_runs(limit=10)

    assert out[0]["gate_state"] is None
    assert out[0]["parent_run_id"] is None
    assert out[0]["custody_tier"] == "full"


# --- workflows.py: ArtifactRef custody_tier default + custody_step threading --


# --- workflows.py: _terminal_status honors gate_aborted -----------------------


# --- workflows.py: _wrap_step_for_run_control ---------------------------------


# --- runners: mode threads through to _wrap_step_for_run_control --------------


# =============================================================================
# C2 — run_routes.py endpoints (continue / abort / retry) via TestClient
# =============================================================================


@pytest.fixture
def run_routes_client(monkeypatch):
    """A FastAPI app with only the run-ledger routes registered, run-ledger
    functions monkeypatched at the run_routes module level (this module does
    `from server.evidence.run_ledger import ...`, so patching run_ledger.X
    would NOT affect run_routes's already-bound name — patch run_routes.X)."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    import server.api.run_routes as run_routes

    monkeypatch.setattr(
        run_routes,
        "record_review_action",
        lambda run_id, action_type, reason, **kwargs: {
            "action_id": "action-1",
            "run_id": run_id,
            "action_type": action_type,
            "actor": "owner",
            "reason": reason,
            **kwargs,
        },
    )
    from server.decider import Decider, require_decider

    app = FastAPI()
    run_routes.register_run_routes(app)
    # Matt decides (the one owner check, server/decider.py, is tested on its own).
    app.dependency_overrides[require_decider] = lambda: Decider("matt", "matt")
    return run_routes, TestClient(app)


def test_run_gate_without_identity_is_403(monkeypatch):
    """With no identity set by the middleware, the decider refuses the gate (TASK-299 part C)."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    import server.api.run_routes as run_routes

    app = FastAPI()
    run_routes.register_run_routes(app)
    assert TestClient(app).post("/v1/runs/run-1/continue").status_code == 403


def test_continue_404_unknown_run(run_routes_client, monkeypatch):
    run_routes, client = run_routes_client
    monkeypatch.setattr(run_routes, "get_run", lambda run_id: None)

    resp = client.post("/v1/runs/nope/continue")
    assert resp.status_code == 404


def test_run_report_endpoint_itemizes_stage_reasons(run_routes_client, monkeypatch):
    from server.evidence import run_ledger, run_report

    _, client = run_routes_client
    monkeypatch.setattr(run_report, "_audit_report_read", lambda run_id, report: None)
    monkeypatch.setattr(
        run_ledger,
        "get_run",
        lambda run_id: {
            "run_id": run_id,
            "workflow": "chat-transcript",
            "status": "completed",
            "stages": [
                {
                    "seq": 1,
                    "name": "custody",
                    "status": "skipped",
                    "outcome_reason_code": "duplicate_input",
                    "outcome_reason_detail": "Already ingested.",
                }
            ],
        },
    )
    monkeypatch.setattr(run_ledger, "list_review_actions", lambda run_id: [])

    resp = client.get("/v1/runs/run-1/report")

    assert resp.status_code == 200
    assert resp.json()["data"]["stages"][0]["reason"]["code"] == "duplicate_input"


def test_review_action_endpoint_requires_reason_and_returns_action(run_routes_client, monkeypatch):
    run_routes, client = run_routes_client
    monkeypatch.setattr(run_routes, "get_run", lambda run_id: {"status": "completed", "stages": []})

    missing = client.post("/v1/runs/run-1/review-actions", json={"action_type": "approve", "reason": ""})
    whitespace = client.post("/v1/runs/run-1/review-actions", json={"action_type": "approve", "reason": "   "})
    spoofed = client.post(
        "/v1/runs/run-1/review-actions",
        json={"action_type": "approve", "reason": "Validated output.", "actor": "spoofed-admin"},
    )
    created = client.post(
        "/v1/runs/run-1/review-actions",
        json={"action_type": "approve", "reason": "Validated output."},
    )

    assert missing.status_code == 422
    assert whitespace.status_code == 422
    assert spoofed.status_code == 422
    assert created.status_code == 201
    assert created.json()["action_type"] == "approve"
    assert created.json()["actor"] == "matt"
    assert created.json()["reason"] == "Validated output."


def test_continue_409_when_not_paused(run_routes_client, monkeypatch):
    run_routes, client = run_routes_client
    monkeypatch.setattr(run_routes, "get_run", lambda run_id: {"status": "running"})

    resp = client.post("/v1/runs/run-1/continue")
    assert resp.status_code == 409


def test_continue_200_releases_gate_and_sets_running(run_routes_client, monkeypatch):
    run_routes, client = run_routes_client
    monkeypatch.setattr(run_routes, "get_run", lambda run_id: {"status": "paused"})
    set_gate_calls = []
    monkeypatch.setattr(
        run_routes, "set_gate", lambda run_id, state, status=None: set_gate_calls.append((run_id, state, status))
    )

    resp = client.post("/v1/runs/run-1/continue")

    assert resp.status_code == 200
    assert resp.json() == {"run_id": "run-1", "status": "running"}
    assert set_gate_calls == [("run-1", "released", "running")]


@pytest.mark.parametrize("status", ["completed", "failed"])
def test_abort_409_on_terminal_runs(run_routes_client, monkeypatch, status):
    run_routes, client = run_routes_client
    monkeypatch.setattr(run_routes, "get_run", lambda run_id: {"status": status})

    resp = client.post("/v1/runs/run-1/abort")
    assert resp.status_code == 409


@pytest.mark.parametrize("status", ["paused", "running"])
def test_abort_200_on_paused_or_running(run_routes_client, monkeypatch, status):
    run_routes, client = run_routes_client
    monkeypatch.setattr(run_routes, "get_run", lambda run_id: {"status": status})
    set_gate_calls = []
    monkeypatch.setattr(
        run_routes, "set_gate", lambda run_id, state, status=None: set_gate_calls.append((run_id, state))
    )

    resp = client.post("/v1/runs/run-1/abort")

    assert resp.status_code == 200
    assert resp.json() == {"run_id": "run-1", "status": "failed"}
    assert set_gate_calls == [("run-1", "abort")]


def test_abort_404_unknown_run(run_routes_client, monkeypatch):
    run_routes, client = run_routes_client
    monkeypatch.setattr(run_routes, "get_run", lambda run_id: None)

    resp = client.post("/v1/runs/nope/abort")
    assert resp.status_code == 404
