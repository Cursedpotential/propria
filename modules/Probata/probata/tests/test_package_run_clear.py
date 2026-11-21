"""The run clear step: what it counts and deletes, and what it keeps (task runclear).

Byline: Claude Code · Opus 5.5 · 2026-11-21. The SurrealDB client is a recording stand-in that answers by statement;
the live proof is the clear of a real run on the VPS after deploy.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from temporalio.exceptions import ApplicationError

from server.temporal import package_run_clear as clear

RUN = "package-process-" + "a" * 64
DRAFT, PUBLISHED, SHARED = "1" * 64, "2" * 64, "3" * 64


class _Answer:
    """One query's answer: ``first()`` and ``execute()`` as the SDK's sync builder gives them."""

    def __init__(self, value: Any) -> None:
        self.value = value

    def first(self) -> Any:
        return self.value

    def execute(self) -> list[Any]:
        return [self.value]


class FakeClient:
    """Answers the clear's SELECTs from fixed rows and records every statement."""

    def __init__(self) -> None:
        self.statements: list[tuple[str, dict]] = []
        catalog_versions = {"v1": {"metadata_state": clear.ENRICHED, "selection": {"generation_id": PUBLISHED}},
                            "v2": {"metadata_state": "registered_before_extraction", "selection": {"generation_id": ""}}}
        self.catalog = [{"payload_json": json.dumps({"versions": catalog_versions})}]

    def query(self, sql: str, variables: dict | None = None) -> _Answer:
        variables = variables or {}
        self.statements.append((sql, variables))
        if "FROM context_unit_catalog" in sql:
            return _Answer(self.catalog)
        if "FROM context_record" in sql and "count()" in sql:
            return _Answer([{"count": 225 * len(variables["gkeys"])}])
        if "FROM context_generation WHERE id IN" in sql:
            return _Answer([f"context_generation:{i}" for i in range(len(variables["gids"]))])
        if "FROM context_generation" in sql:
            return _Answer([{"key": "k" + g[:4], "generation_id": g} for g in (DRAFT, PUBLISHED, SHARED)])
        if "FROM package_chunk_plan" in sql and "count()" in sql:
            return _Answer([])
        return _Answer(None)


def request(**changes: Any) -> dict[str, Any]:
    """A valid run-mode request with three files: a draft, a published and a shared generation."""
    files = [{"file_key": f"f{i}", "occurrence_id": "occ", "version_id": "ver", "generation_id": g}
             for i, g in enumerate((DRAFT, PUBLISHED, SHARED))]
    base = {"mode": "run", "dry_run": True, "platform_store": "propria/platform", "matter_id": "matter",
            "workflow_id": RUN, "package_id": "pkg_b0acbecdf0d6dcf6ec5f3edd", "files": files,
            "protected_generation_ids": [SHARED]}
    return base | changes


@pytest.fixture(autouse=True)
def _keys(monkeypatch: pytest.MonkeyPatch) -> None:
    """Intake's generation key is a hash of the four IDs; a readable stand-in keeps the assertions plain."""
    monkeypatch.setattr(clear, "_generation_key", lambda m, o, v, g: "k" + g[:4])


@pytest.mark.parametrize("bad", [{"mode": "all"}, {"dry_run": "yes"}, {"workflow_id": "agent-run"},
                                 {"platform_store": "platform"}, {"protected_generation_ids": ["x"]}, {"x": 1}])
def test_validate_refuses_a_bad_request(bad: dict) -> None:
    with pytest.raises(ApplicationError) as caught:
        clear.validate(request(**bad))
    assert caught.value.type == clear.ERROR_INVALID and caught.value.non_retryable


def test_published_generations_reads_only_enriched_versions() -> None:
    assert clear.published_generations(FakeClient().catalog) == {PUBLISHED}
    assert clear.published_generations([{"payload_json": "not json"}]) == set()


def test_a_run_clear_keeps_published_and_shared_generations() -> None:
    client = FakeClient()
    plan = clear.plan_targets(client, clear.validate(request()))
    assert [t["generation_id"] for t in plan["targets"]] == [DRAFT]
    assert plan["kept"] == {"published_generation_ids": [PUBLISHED], "protected_generation_ids": [SHARED]}
    assert plan["tables"] == {"context_record": 225, "context_generation": 1, "package_chunk_plan": 0,
                              "context_stream_receipt": 0}
    assert not any(sql.lstrip().startswith(("DELETE", "BEGIN")) for sql, _ in client.statements)


def test_the_delete_names_only_the_draft_generation() -> None:
    client = FakeClient()
    checked = clear.validate(request(dry_run=False))
    plan = clear.plan_targets(client, checked)
    clear.delete_targets(client, checked, plan)
    deletes = [(sql, v) for sql, v in client.statements if "DELETE" in sql]
    assert len(deletes) == 1
    sql, variables = deletes[0]
    assert sql == clear.DELETE_SQL
    assert variables["gkeys"] == ["k" + DRAFT[:4]] and variables["gens"] == [DRAFT]
    assert variables["package"] == "pkg_b0acbecdf0d6dcf6ec5f3edd"
    assert "context_source" not in sql and "context_unit_catalog" not in sql


def test_nothing_left_means_nothing_deleted() -> None:
    client = FakeClient()
    checked = clear.validate(request(dry_run=False, files=[]))
    plan = clear.plan_targets(client, checked)
    clear.delete_targets(client, checked, plan)
    assert plan["targets"] == [] and not any("DELETE" in sql for sql, _ in client.statements)


def test_the_clean_slate_starts_from_every_generation_and_keeps_published_ones() -> None:
    client = FakeClient()
    checked = clear.validate({"mode": "clean_slate", "dry_run": True, "platform_store": "propria/platform",
                              "matter_id": "matter", "protected_generation_ids": []})
    plan = clear.plan_targets(client, checked)
    assert sorted(t["generation_id"] for t in plan["targets"]) == sorted([DRAFT, SHARED])
    assert plan["kept"]["published_generation_ids"] == [PUBLISHED]
    assert plan["keep"] == [PUBLISHED]
    assert "package_chunk_plan_orphaned" in plan["tables"]


# ------------------------------------------------------------------------------------------ against a real engine
def _embedded():
    """An embedded in-memory SurrealDB (the worker's SDK and engine), seeded with two generations: DRAFT (records, a
    chunk plan, an SBV stream receipt) and PUBLISHED (records, a plan and the enriched catalog version)."""
    from surrealdb import RecordID, Surreal

    from server.temporal.package_chunk_plan_activities import TABLE_DDL

    client = Surreal("mem://")
    client.__enter__()
    client.use("propria", "platform")
    for table in ("context_generation", "context_record", "context_unit_catalog", "context_stream_receipt",
                  "context_source"):
        client.query(f"DEFINE TABLE IF NOT EXISTS {table} SCHEMALESS;").execute()
    for statement in TABLE_DDL:
        client.query(statement).execute()
    for generation in (DRAFT, PUBLISHED):
        key = "k" + generation[:4]
        client.query("CREATE $id CONTENT $doc;", {"id": RecordID("context_generation", key),
                                                  "doc": {"payload": {"generation_id": generation}}}).execute()
        for ordinal in range(3):
            client.query("CREATE context_record CONTENT $doc;",
                         {"doc": {"generation_key": key, "ordinal": ordinal, "generation_id": generation}}).execute()
        client.query(
            "CREATE package_chunk_plan CONTENT {plan_ref: 'p', matter_id: 'matter', package_id: $pkg, file_key: 'f', "
            "generation_id: $g, revision: 1, created_at: time::now(), contract: 'c', digest: 'd', payload_json: '{}'};",
            {"g": generation, "pkg": "pkg_b0acbecdf0d6dcf6ec5f3edd"}).execute()
    client.query("CREATE context_stream_receipt:sbv1 CONTENT {payload_json: $p};",
                 {"p": json.dumps({"selection": {"generation_id": DRAFT}})}).execute()
    client.query("CREATE context_source:src1 CONTENT {unit_id: 'pkg_b0acbecdf0d6dcf6ec5f3edd'};").execute()
    client.query("CREATE context_unit_catalog:cat1 CONTENT {payload_json: $p};",
                 {"p": FakeClient().catalog[0]["payload_json"]}).execute()
    return client


def _count_rows(client: Any, table: str, where: str = "true") -> int:
    rows = client.query(f"SELECT count() FROM {table} WHERE {where} GROUP ALL;").first()
    rows = rows if isinstance(rows, list) else [rows] if rows else []
    return int(rows[0]["count"]) if rows else 0


def test_on_a_real_engine_the_run_clear_deletes_the_draft_and_keeps_the_published_generation() -> None:
    client = _embedded()
    try:
        checked = clear.validate(request(dry_run=False, protected_generation_ids=[]))
        plan = clear.plan_targets(client, checked)
        assert plan["tables"] == {"context_record": 3, "context_generation": 1, "package_chunk_plan": 1,
                                  "context_stream_receipt": 1}
        assert plan["kept"]["published_generation_ids"] == [PUBLISHED]
        clear.delete_targets(client, checked, plan)
        assert _count_rows(client, "context_record", f"generation_id = '{DRAFT}'") == 0
        assert _count_rows(client, "context_record", f"generation_id = '{PUBLISHED}'") == 3
        assert _count_rows(client, "context_generation") == 1 and _count_rows(client, "package_chunk_plan") == 1
        assert _count_rows(client, "context_stream_receipt") == 0
        assert _count_rows(client, "context_source") == 1 and _count_rows(client, "context_unit_catalog") == 1
        again = clear.plan_targets(client, checked)  # idempotent: a second clear finds nothing to delete
        assert again["tables"]["context_record"] == 0 and again["tables"]["context_generation"] == 0
    finally:
        client.__exit__(None, None, None)


def test_on_a_real_engine_the_clean_slate_keeps_published_data() -> None:
    client = _embedded()
    try:
        checked = clear.validate({"mode": "clean_slate", "dry_run": False, "platform_store": "propria/platform",
                                  "matter_id": "matter", "protected_generation_ids": []})
        plan = clear.plan_targets(client, checked)
        assert [t["generation_id"] for t in plan["targets"]] == [DRAFT]
        assert plan["tables"]["context_record"] == 3 and plan["tables"]["package_chunk_plan_orphaned"] == 0
        clear.delete_targets(client, checked, plan)
        assert _count_rows(client, "context_record") == 3 and _count_rows(client, "context_generation") == 1
        assert _count_rows(client, "package_chunk_plan", f"generation_id = '{PUBLISHED}'") == 1
    finally:
        client.__exit__(None, None, None)


class FakeConn:
    """Answers the journal's SELECTs: one receipt naming the given generations, two stored decisions."""

    def __init__(self, generations: list[str]) -> None:
        self.generations = generations

    def execute(self, sql: str, params: Any = None) -> FakeConn:
        return self

    def fetchall(self) -> list[tuple]:
        return [(RUN, json.dumps([{"generation_id": g} for g in self.generations]))]

    def fetchone(self) -> tuple:
        return (2,)


def test_a_receipt_naming_a_published_generation_is_kept() -> None:
    checked = clear.validate(request())
    kept = clear.journal_plan(FakeConn([DRAFT, PUBLISHED]), checked, {PUBLISHED})
    assert kept["runs"] == [] and kept["package_process_receipt_kept"] == 1 and kept["package_review_decision_kept"] == 2
    gone = clear.journal_plan(FakeConn([DRAFT]), checked, {PUBLISHED})
    assert gone["runs"] == [RUN] and gone["package_process_receipt"] == 1
