"""POST /api/unit-catalog/commands/purge against a real embedded SurrealDB engine (mem://).

Byline: Claude Code · Opus 5.5 · 2026-11-04. The SurrealDB side is the real engine; the journal is an in-process
recorder because the PostgreSQL receipt is proven live on the platform database (no test databases).
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from server.catalog.purge import CATALOG, SCOPE, catalog_key, read, register_unit_purge

surrealdb = pytest.importorskip("surrealdb")
from surrealdb import AsyncSurreal, RecordID  # noqa: E402

MATTER = "01a0f751-e07b-75cc-9ad5-63ad9449a8ba"


class Recorder:
    """Journal stand-in: records receipts; answers process_run from a set."""

    def __init__(self, runs: set[str] | None = None) -> None:
        self.runs = runs or set()
        self.receipts: list[dict[str, Any]] = []

    async def process_run(self, unit_id: str) -> str | None:
        return "process-x" if unit_id in self.runs else None

    async def write_receipt(self, receipt: dict[str, Any]) -> dict[str, Any]:
        self.receipts.append(receipt)
        return {"receipt_id": len(self.receipts), "purged_at": "2026-11-04T00:00:00+00:00"}


@pytest.fixture
def harness():
    """A shared embedded engine, the purge route and a seeder."""
    state: dict[str, Any] = {"journal": Recorder()}

    @asynccontextmanager
    async def client():
        async with AsyncSurreal("mem://") as db:
            await db.use("intake", "context")
            if "seed" in state:
                await state["seed"](db)
            state["db_check"] = None
            try:
                yield db
            finally:
                if "check" in state:
                    state["db_check"] = await state["check"](db)

    app = FastAPI()
    register_unit_purge(
        app, client=client, journal=lambda: state["journal"], identity=lambda request: (MATTER, "owner")
    )
    return state, TestClient(app)


def _seed(unit: str, revision: int, lookups: int, *, record: bool = False):
    async def seed(db):
        key = catalog_key(MATTER, unit)
        await db.query(
            "UPSERT $id CONTENT $doc;",
            {
                "id": RecordID(CATALOG, key),
                "doc": {"scope": SCOPE, "matter_id": MATTER, "unit_id": unit, "revision": revision},
            },
        )
        for i in range(lookups):
            await db.query(
                "CREATE context_unit_source_lookup CONTENT $doc;",
                {"doc": {"scope": SCOPE, "matter_id": MATTER, "unit_id": unit, "source_key": f"s{i}", "active": True}},
            )
        await db.query(
            "CREATE context_unit_source_lookup CONTENT $doc;",
            {"doc": {"scope": SCOPE, "matter_id": MATTER, "unit_id": "other", "source_key": "o"}},
        )
        if record:
            await db.query("CREATE context_record CONTENT {unit_id: $u, ordinal: 0, generation_key: 'g'};", {"u": unit})

    return seed


async def _remaining(db):
    rows = await read(db, "SELECT VALUE unit_id FROM context_unit_source_lookup;", {}) or []
    catalog = await read(db, "SELECT VALUE unit_id FROM context_unit_catalog;", {}) or []
    return sorted(rows), sorted(catalog)


def test_purge_deletes_row_and_lookups_and_journals(harness):
    state, http = harness
    state["seed"], state["check"] = _seed("u1", 3, 2), _remaining
    response = http.post(
        "/api/unit-catalog/commands/purge",
        json={"unit_id": "u1", "expected_revision": 3, "reason": "live test cleanup"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "purged" and body["lookup_count"] == 2 and body["receipt_id"] == 1
    assert state["db_check"] == (["other"], [])
    assert state["journal"].receipts[0]["catalog_key"] == catalog_key(MATTER, "u1")
    assert state["journal"].receipts[0]["actor"] == "owner"


def test_revision_mismatch_is_409_and_deletes_nothing(harness):
    state, http = harness
    state["seed"], state["check"] = _seed("u1", 3, 1), _remaining
    response = http.post(
        "/api/unit-catalog/commands/purge", json={"unit_id": "u1", "expected_revision": 2, "reason": "x"}
    )
    assert response.status_code == 409
    assert state["db_check"] == (["other", "u1"], ["u1"])
    assert state["journal"].receipts == []


def test_absent_unit_is_404_without_receipt(harness):
    state, http = harness
    response = http.post(
        "/api/unit-catalog/commands/purge", json={"unit_id": "gone", "expected_revision": 1, "reason": "x"}
    )
    assert response.status_code == 404
    assert state["journal"].receipts == []


def test_processed_records_refuse(harness):
    state, http = harness
    state["seed"], state["check"] = _seed("u1", 1, 1, record=True), _remaining
    response = http.post(
        "/api/unit-catalog/commands/purge", json={"unit_id": "u1", "expected_revision": 1, "reason": "x"}
    )
    assert response.status_code == 409 and "processed records" in response.json()["detail"]
    assert state["db_check"][1] == ["u1"]


def test_process_run_refuses(harness):
    state, http = harness
    state["journal"] = Recorder(runs={"u1"})
    state["seed"], state["check"] = _seed("u1", 1, 0), _remaining
    response = http.post(
        "/api/unit-catalog/commands/purge", json={"unit_id": "u1", "expected_revision": 1, "reason": "x"}
    )
    assert response.status_code == 409 and "process run" in response.json()["detail"]
    assert state["db_check"][1] == ["u1"]


def test_extra_fields_are_refused(harness):
    _, http = harness
    response = http.post(
        "/api/unit-catalog/commands/purge",
        json={"unit_id": "u1", "expected_revision": 1, "reason": "x", "matter_id": "m"},
    )
    assert response.status_code == 422


def test_catalog_key_matches_intake():
    """The key must equal Intake's identity([SCOPE, matter, unit]) or purge never finds the row."""
    import hashlib
    import json

    expected = hashlib.sha256(
        json.dumps(
            [SCOPE, MATTER, "u1"], sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()
    assert catalog_key(MATTER, "u1") == expected


def _seed_processed(unit: str, *, shared: bool = False):
    """A unit with one lookup source s0, its source row, one generation and two records (as Intake writes them)."""
    base = _seed(unit, 3, 1)

    async def seed(db):
        await base(db)
        await db.query("CREATE $id CONTENT {digest: 'd'};", {"id": RecordID("context_source", "s0")})
        await db.query("CREATE $id CONTENT {source_key: 's0'};", {"id": RecordID("context_generation", "g0")})
        for n in range(2):
            await db.query(
                "CREATE context_record CONTENT {unit_id: $u, ordinal: $n, generation_key: 'g0'};", {"u": unit, "n": n}
            )
        await db.query("CREATE context_source:o CONTENT {digest: 'keep'};")
        if shared:
            await db.query(
                "CREATE context_unit_source_lookup CONTENT $doc;",
                {"doc": {"scope": SCOPE, "matter_id": MATTER, "unit_id": "twin", "source_key": "s0"}},
            )

    return seed


async def _processed_left(db):
    tables = ("context_record", "context_generation", "context_source")
    left = {t: len(await read(db, f"SELECT VALUE id FROM {t};", {}) or []) for t in tables}
    return left, await _remaining(db)


def test_include_processed_dry_run_counts_and_deletes_nothing(harness):
    state, http = harness
    state["seed"], state["check"] = _seed_processed("u1"), _processed_left
    body = {"unit_id": "u1", "expected_revision": 3, "reason": "x", "include_processed": True, "dry_run": True}
    response = http.post("/api/unit-catalog/commands/purge", json=body)
    assert response.status_code == 200, response.text
    assert response.json()["processed"] == {"records": 2, "generations": 1, "sources": 1, "stream_receipts": 0}
    assert state["db_check"][0] == {"context_record": 2, "context_generation": 1, "context_source": 2}
    assert state["journal"].receipts == []


def test_include_processed_deletes_only_this_units_rows(harness):
    state, http = harness
    state["seed"], state["check"] = _seed_processed("u1"), _processed_left
    body = {"unit_id": "u1", "expected_revision": 3, "reason": "owner purge", "include_processed": True}
    response = http.post("/api/unit-catalog/commands/purge", json=body)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "purged"
    # The unrelated context_source:o and the other unit's lookup stay.
    assert state["db_check"] == ({"context_record": 0, "context_generation": 0, "context_source": 1}, (["other"], []))
    assert "2 records, 1 generations, 1 sources" in state["journal"].receipts[0]["reason"]


def test_include_processed_refuses_shared_sources(harness):
    state, http = harness
    state["seed"], state["check"] = _seed_processed("u1", shared=True), _processed_left
    body = {"unit_id": "u1", "expected_revision": 3, "reason": "x", "include_processed": True}
    response = http.post("/api/unit-catalog/commands/purge", json=body)
    assert response.status_code == 409 and "twin" in response.json()["detail"]
    assert state["db_check"][0]["context_record"] == 2
