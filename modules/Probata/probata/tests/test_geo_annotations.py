"""Run annotation routing without real exports or graph writes."""

from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from server.geo import GEO_RECORD_ID, source_sha
from server.geo.annotations import CHECK, LIST, SAVE, register_annotation_routes

SHA = "a" * 64
URL = f"/api/geo/sources/{SHA}/annotations"
POINT = f"geo_point:['{SHA}', 21, 0]"
PATH = f"geo_path:['{SHA}', 21]"


def fake_api(valid=True):
    writes = []

    async def reader(sql, params, database=None):
        if sql == CHECK:
            assert database is None
            return {"rows": [dict(t, valid=valid, at="2031-01-01 12:01:45") for t in params["targets"]]}
        assert database == "geo2"
        if sql == LIST:
            return {"rows": writes}
        assert sql == SAVE
        writes.append(params)
        return {"saved": True, "raised_at": "2031-01-01T17:01:45Z"}

    app = FastAPI()
    register_annotation_routes(app, reader, "geo2", source_sha, GEO_RECORD_ID)
    return TestClient(app), writes


def test_manual_assignment_can_stand_alone():
    client, writes = fake_api()
    data = {"entry": str(uuid4()), "category": "Note", "device": "Device 2", "ids": [POINT, POINT]}
    response = client.post(URL, json=data)
    assert response.status_code == 200
    assert len(writes[0]["targets"]) == 1
    assert client.get(URL).json()[0]["device"] == "Device 2"
    assert response.json()["targets"][0]["id"] == POINT


def test_manual_annotation_accepts_mixed_group_and_evidence_review():
    client, writes = fake_api()
    data = {
        "entry": str(uuid4()),
        "category": "Anomaly",
        "ids": [PATH, POINT],
        "person": "Case A",
        "evidence": True,
        "note": "  Follow up  ",
    }
    assert client.post(URL, json=data).status_code == 200
    assert writes[0]["note"] == "Follow up" and writes[0]["evidence"]
    assert [t["kind"] for t in writes[0]["targets"]] == ["path", "point"]


def test_reject_foreign_missing_or_invalid_targets_before_writing():
    client, writes = fake_api(False)
    data = {"entry": str(uuid4()), "category": "Review", "ids": [POINT]}
    assert client.post(URL, json=data).status_code == 409
    for record in [PATH, POINT.replace(SHA, "b" * 64), "bad-id", f"geo_point:['{SHA}', 21]"]:
        assert client.post(URL, json={**data, "ids": [POINT, record], "device": "Device 2"}).status_code == 400
    assert not writes


def test_source_timestamps_and_flags_against_embedded_surreal(monkeypatch):
    import asyncio
    import pytest
    from surrealdb import AsyncSurreal
    from surrealdb.errors import UnsupportedEngineError
    from contextlib import asynccontextmanager
    from server.geo import GAP_POINTS_SQL, _geo_raw_call, source_clock_sql

    async def exercise():
        async with AsyncSurreal("mem://") as db:
            await db.use("test", "geo")

            @asynccontextmanager
            async def connection(database=None):
                yield db

            monkeypatch.setattr("server.geo.geo_client", connection)
            await db.query("DEFINE FUNCTION fn::geo_et($at: datetime) { RETURN <string>$at; };")
            # Match the relevant constraints in Vestigia's 001_types_and_nodes.surql.
            await db.query("""
                DEFINE TABLE OVERWRITE rule SCHEMAFULL;
                DEFINE FIELD OVERWRITE value           ON rule TYPE any;
                DEFINE FIELD OVERWRITE description     ON rule TYPE string;
                DEFINE FIELD OVERWRITE plausible_range ON rule TYPE option<string>;
                DEFINE TABLE OVERWRITE review_flag SCHEMAFULL;
                DEFINE FIELD OVERWRITE rule      ON review_flag TYPE record<rule> REFERENCE ON DELETE REJECT ASSERT record::exists($value);
                DEFINE FIELD OVERWRITE about     ON review_flag TYPE record;
                DEFINE FIELD OVERWRITE detail    ON review_flag TYPE object FLEXIBLE;
                DEFINE FIELD OVERWRITE raised_at ON review_flag TYPE datetime DEFAULT time::now();
                DEFINE FIELD OVERWRITE reviewed  ON review_flag TYPE bool DEFAULT false;
                DEFINE FIELD OVERWRITE note      ON review_flag TYPE option<string>;
            """)
            await db.query("CREATE type::record('export', $sha);", {"sha": SHA})
            await db.query(
                "CREATE type::record('geo_point', [$sha,21,0]) SET source = type::record('geo_source',$sha),"
                " time_utc = d'2031-01-01T17:01:45.123Z', location = (6.2,4.1);",
                {"sha": SHA},
            )
            await db.query(
                "CREATE geo_visit:demo SET location = (2.3, 4.5), raw = {startTime: '2031-01-01T12:01:45.788-05:00'};"
            )
            await db.query("CREATE geo_event:demo SET kind = 'visit', ref = geo_visit:demo;")
            points = await _geo_raw_call(
                source_clock_sql("RETURN fn::geo_window_points(", "RETURN {rows:(SELECT id FROM geo_point)};"), {}
            )
            assert "123" in str(points["rows"][0]["time_utc"])
            assert points["rows"][0]["recorded_xy"] == [6.2, 4.1]
            events = await _geo_raw_call(
                source_clock_sql("RETURN fn::geo_events(", "RETURN (SELECT ref, kind FROM geo_event);"), {}
            )
            assert events[0]["start_recorded"].endswith(".788-05:00")
            scoped = await _geo_raw_call(
                source_clock_sql(
                    "RETURN fn::geo_scoped_events(", "RETURN {rows:(SELECT ref, kind FROM geo_event),total:1};"
                ),
                {},
            )
            assert scoped["total"] == 1 and scoped["rows"] == events
            assert events[0]["recorded_xy"] == [2.3, 4.5]
            await db.query("CREATE geo_activity:demo SET start_location = (0.0, 6.2);")
            activity = await _geo_raw_call(
                source_clock_sql("RETURN fn::geo_events(", "RETURN [{kind:'activity',ref:geo_activity:demo}];"), {}
            )
            assert activity[0]["recorded_start_xy"] == [0, 6.2]
            assert activity[0].get("recorded_end_xy") is None
            for fn, table, key, expected in (
                ("geo_query", "geo_visit", "recorded_xy", [2.3, 4.5]),
                ("geo_window_visits", "geo_visit", "recorded_xy", [2.3, 4.5]),
                ("geo_window_activities", "geo_activity", "recorded_start_xy", [0, 6.2]),
            ):
                page = await _geo_raw_call(
                    source_clock_sql(f"RETURN fn::{fn}(", f"RETURN {{rows:(SELECT id FROM {table})}};"), {}
                )
                assert page["rows"][0][key] == expected
            await db.query(
                """
                CREATE geo_point:later SET time_utc = d'2031-01-02T01:00:00Z', location = (-5.1,1.2);
                CREATE geo_point:inner SET time_utc = d'2031-01-01T18:00:00Z', location = (-8,4);
                INSERT INTO geo_point_t [
                    {id:[$sha,d'2031-01-01T17:01:45.123Z',21,0],of:type::record('geo_point',[$sha,21,0])},
                    {id:[$sha,d'2031-01-01T18:00:00Z',22,0],of:geo_point:inner},
                    {id:[$sha,d'2031-01-02T01:00:00Z',23,0],of:geo_point:later},
                    {id:['other',d'2031-01-02T01:00:00Z',24,1],of:geo_point:inner}
                ];
            """,
                {"sha": SHA},
            )
            times = {"sha": SHA, "start": "2031-01-01T17:01:45.123Z", "end": "2031-01-02T01:00:00Z"}
            sides = await _geo_raw_call(GAP_POINTS_SQL, times)
            assert sides["before"]["xy"] == [6.2, 4.1]
            assert sides["after"]["xy"] == [-5.1, 1.2]
            missing = await _geo_raw_call(GAP_POINTS_SQL, {**times, "sha": "absent"})
            assert not missing["before"].get("xy") and not missing["after"].get("xy")
            await db.query("DELETE geo_point:later; DELETE geo_point:inner;")
            result = await _geo_raw_call(
                CHECK, {"sha": SHA, "targets": [{"kind": "point", "segment": 21, "seq": 0, "id": POINT}]}
            )
            assert result["rows"][0]["valid"]
            args = {
                "sha": SHA,
                "entry": str(uuid4()),
                "label": "sample",
                "device": "Device 2",
                "category": "Note",
                "person": "",
                "note": "fixture",
                "evidence": False,
                "targets": [{"id": POINT, "kind": "point", "at": "sample"}],
            }
            for _ in range(2):
                assert (await _geo_raw_call(SAVE, args))["saved"]
            saved = await _geo_raw_call(LIST, {"sha": SHA})
            assert len(saved["rows"]) == 1 and saved["rows"][0]["targets"][0]["id"] == POINT
            assert saved["rows"][0]["raised_at"]
            changed = {**args, "entry": str(uuid4()), "device": "Device 1"}
            assert (await _geo_raw_call(SAVE, changed))["saved"]
            history = (await _geo_raw_call(LIST, {"sha": SHA}))["rows"]
            assert [entry["device"] for entry in history] == ["Device 1", "Device 2"]
            assert (await _geo_raw_call(LIST, {"sha": "b" * 64}))["rows"] == []
            assert (await _geo_raw_call("RETURN {rows:(SELECT id FROM geo_point)};", {})) == {
                "rows": [{"id": points["rows"][0]["id"]}]
            }

    try:
        asyncio.run(exercise())
    except UnsupportedEngineError:
        pytest.skip("Install surrealdb[embedded] for the isolated database test.")
