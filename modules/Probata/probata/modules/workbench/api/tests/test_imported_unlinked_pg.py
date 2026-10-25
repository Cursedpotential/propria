"""Verify the actual unknown-number SQL and GET on an isolated synthetic database.

Requires WB_U11_TEST_HOST and WB_U11_TEST_PASSWORD_FILE. The database name is
fixed to wb_u11_20261025; never point this fixture at canonical application data.
Tables remain available for readback; this suite neither drops nor deletes them.
"""

import os
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.repo import imported_pg as pg
from app.runtime import imported as runtime
from app.service import imported as service


@pytest.fixture(scope="module")
def synthetic_database():
    """Populate an empty, dedicated U11 database and retain it for readback."""
    host = os.environ.get("WB_U11_TEST_HOST")
    password_file = os.environ.get("WB_U11_TEST_PASSWORD_FILE")
    if not host or not password_file:
        pytest.skip("requires the isolated U11 PostgreSQL fixture")
    import psycopg

    with psycopg.connect(host=host, dbname="wb_u11_20261025", user="postgres",
                         password=Path(password_file).read_text().strip(), autocommit=True) as conn:
        assert conn.execute("SELECT current_database()").fetchone()[0] == "wb_u11_20261025"
        conn.execute("""
            CREATE SCHEMA working;
            CREATE SCHEMA registry;
            CREATE TABLE working.call_log (
                from_e164 text, from_raw text, from_entity_id text,
                to_e164 text, to_raw text, to_entity_id text, started_at timestamptz);
            CREATE TABLE working.message_participant (
                message_id text, participant_e164 text, participant_raw text, entity_id text);
            CREATE TABLE working.third_party_message_participant (
                message_id text, participant_e164 text, participant_raw text, entity_id text);
            CREATE TABLE registry.entity (id text, display_name text, merged_into_id text);
            CREATE TABLE registry.person (id text, short_name text, role_in_case text, verification_state text);
            CREATE TABLE registry.entity_alias (
                entity_id text, normalized text, alias_text text, alias_kind text, status text);
            CREATE FUNCTION registry.norm_identifier(text) RETURNS text LANGUAGE sql IMMUTABLE AS 'SELECT lower($1)';
            INSERT INTO registry.entity VALUES ('confirmed', 'Fixture Confirmed', NULL), ('pending', 'Fixture Pending', NULL);
            INSERT INTO registry.person VALUES ('confirmed', 'Confirmed', 'unknown', 'confirmed'), ('pending', 'Pending', 'unknown', 'proposed');
            INSERT INTO registry.entity_alias VALUES
                ('confirmed', '2025550190', '2025550190', 'phone', 'confirmed'),
                ('pending', '2025550191', '2025550191', 'phone', 'confirmed');
            INSERT INTO working.call_log VALUES
                ('+12025550100', NULL, NULL, '', '(202) 555-0100', NULL, NULL),
                ('', '202.555.0100', NULL, '+12025550102', NULL, NULL, NULL),
                ('+12025550100', NULL, 'confirmed', NULL, NULL, NULL, NULL),
                ('+12025550191', NULL, 'pending', NULL, NULL, NULL, NULL);
            INSERT INTO working.message_participant VALUES
                ('same-message', '+12025550100', NULL, NULL),
                ('same-message', '', '(202) 555-0100', NULL),
                ('message-only', NULL, '2025550101', NULL),
                ('linked-excluded', '+12025550100', NULL, 'confirmed'),
                ('carried-confirmed', '+12025550190', NULL, NULL),
                ('carried-pending', '+12025550191', NULL, NULL),
                ('short-invalid', NULL, '1115', NULL),
                ('prefix-invalid', NULL, '1115550100', NULL),
                ('e164-preferred', '+12025550103', '2025550199', NULL),
                ('pending-duplicate', '+12025550191', NULL, 'pending'),
                ('pending-duplicate', '+12025550191', NULL, 'pending');
            INSERT INTO working.third_party_message_participant VALUES
                ('same-third-party-message', '+12025550100', NULL, NULL),
                ('same-third-party-message', '', '2025550100', NULL),
                ('third-party-linked', '+12025550100', NULL, 'confirmed'),
                ('pending-third-party', '+12025550191', NULL, 'pending');
        """)
    return host, password_file


@pytest.fixture
def real_queries(synthetic_database, monkeypatch):
    """Configure the production read-only repository against the synthetic server."""
    host, password_file = synthetic_database
    for name, value in {
        "imported_pg_host": host, "imported_pg_port": 5432,
        "imported_pg_database": "wb_u11_20261025", "imported_pg_user": "postgres",
        "imported_pg_password_file": password_file,
    }.items():
        monkeypatch.setattr(pg.settings, name, value)
    service._cache.clear()


def test_four_branch_aggregate_preserves_occurrences_and_normalization(real_queries):
    """Both call slots and repeated first/third-party participants contribute."""
    rows = {row["number"]: row for row in pg.working_unlinked_numbers()}
    assert rows["2025550100"] == {"number": "2025550100", "calls": 3, "messages": 4, "n": 7}
    assert rows["2025550101"] == {"number": "2025550101", "calls": 0, "messages": 1, "n": 1}
    assert rows["2025550102"] == {"number": "2025550102", "calls": 1, "messages": 0, "n": 1}
    assert rows["2025550103"]["messages"] == 1
    assert "2025550199" not in rows  # E164 takes precedence over raw.
    assert "1115" not in rows
    assert "1115550100" in rows  # Prefix filtering remains in the service.
    assert all(row["n"] == row["messages"] + row["calls"] for row in rows.values())


def test_actual_get_with_real_repository_preserves_people_perspective(real_queries):
    """Read the existing GET through real SQL; app-wide authentication is separate."""
    app = FastAPI()
    app.include_router(runtime.router)
    client = TestClient(app)
    response = client.get("/api/imported/unknown-numbers")
    assert response.status_code == 200
    items = response.json()["items"]
    assert [(r["number"], r["messages"], r["calls"], r["total"]) for r in items] == [
        ("2025550100", 4, 3, 7), ("2025550191", 2, 1, 3),
        ("2025550101", 1, 0, 1), ("2025550102", 0, 1, 1), ("2025550103", 1, 0, 1),
    ]
    assert items[1]["kind"] == "unconfirmed"
    only = client.get("/api/imported/unknown-numbers", params={"kind": "no_person", "limit": 2, "offset": 1}).json()
    assert (only["total"], only["next_offset"]) == (4, 3)
    assert [r["number"] for r in only["items"]] == ["2025550101", "2025550102"]
    reopened = TestClient(app).get("/api/imported/unknown-numbers").json()
    assert reopened["items"] == items
