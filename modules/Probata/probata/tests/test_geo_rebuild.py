"""Recorded source catalog regression against a disposable embedded SurrealDB."""

import asyncio
from contextlib import asynccontextmanager
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from surrealdb import AsyncSurreal
from surrealdb.errors import UnsupportedEngineError

from server.geo import register_geo
from server.geo import rebuild

SHA = "a" * 64
OTHER = "b" * 64
SCOPE = {"PROPRIA_GEO_SURREAL_NAMESPACE": "synthetic", "PROPRIA_GEO_SURREAL_DATABASE": "ledger"}
SCHEMA = """
DEFINE TABLE source_asset SCHEMALESS;
DEFINE TABLE segment SCHEMALESS;
DEFINE TABLE provider_event SCHEMALESS;
DEFINE TABLE path_point SCHEMALESS;
CREATE source_asset:one SET source_sha256=$sha, contract=$contract, locator='urn:fixture:one',
    size_bytes=42, expected={segments:2,points:2,children:2};
CREATE source_asset:two SET source_sha256=$other, contract=$contract, locator='urn:fixture:two',
    size_bytes=10, expected={segments:1,points:0,children:1};
CREATE segment:s1 SET source_sha256=$sha, time_ns=100,
    normalized={start:{utc:'2024-01-02T02:00:00.123Z'}, end:{utc:'2024-01-02T02:01:00Z',epoch_ns:'9'}};
CREATE segment:s2 SET source_sha256=$sha, time_ns=200,
    normalized={start:{utc:'2024-01-02T02:01:00Z'}, end:{utc:'2024-01-02T02:03:00Z',epoch_ns:'100'}};
CREATE segment:other SET source_sha256=$other, time_ns=300,
    normalized={start:{utc:'2024-02-02T00:00:00Z'},end:{utc:'2024-02-02T00:01:00Z',epoch_ns:'500'}};
CREATE provider_event:e1 SET source_sha256=$sha, kind='visit';
CREATE provider_event:e2 SET source_sha256=$sha, kind='timelinePath';
CREATE provider_event:e3 SET source_sha256=$other, kind='activity';
CREATE path_point:p1 SET source_sha256=$sha;
CREATE path_point:p2 SET source_sha256=$sha;
"""


class TestGeoLedger(unittest.TestCase):
    def test_embedded_scoped_source_reads_and_contract_validation(self):
        async def exercise():
            async with AsyncSurreal("mem://") as db:
                await db.use("synthetic", "ledger")
                await db.query(SCHEMA, {"sha": SHA, "other": OTHER, "contract": rebuild.CONTRACT})

                @asynccontextmanager
                async def connection():
                    yield db

                with patch.dict("os.environ", SCOPE), patch("server.geo.geo_client", connection):
                    sources = await rebuild.sources()
                    self.assertEqual({r["sha256"] for r in sources}, {SHA, OTHER})
                    self.assertEqual(sources[0]["contract"], rebuild.CONTRACT)
                    self.assertNotIn("subject", sources[0])
                    summary = await rebuild.summary(SHA)
                    self.assertEqual(summary["segment_count"], 2)
                    self.assertEqual(summary["points"], 2)
                    self.assertEqual(summary["paths"], 1)
                    self.assertEqual(summary["recorded_visits"], 1)
                    self.assertEqual(summary["activities"], 0)
                    self.assertNotIn("visits_top_level", summary)
                    self.assertNotIn("review_open", summary)
                    self.assertEqual(summary["first_utc"], "2024-01-02T02:00:00.123Z")
                    self.assertEqual(summary["last_utc"], "2024-01-02T02:03:00Z")
                    self.assertEqual(summary["first_et"], "2024-01-01T21:00:00.123000-05:00")
                    with self.assertRaises(HTTPException) as missing:
                        await rebuild.summary("c" * 64)
                    self.assertEqual(missing.exception.status_code, 404)
                    await db.query("UPDATE source_asset:one SET contract='wrong-contract';")
                    with self.assertRaises(HTTPException) as mismatch:
                        await rebuild.sources()
                    self.assertEqual(mismatch.exception.status_code, 503)
                    self.assertEqual((await rebuild.summary(OTHER))["activities"], 1)
                    # Schema-only wrong target must fail rather than reporting no source.
                    await db.use("synthetic", "empty")
                    with self.assertRaises(HTTPException) as wrong_target:
                        await rebuild.sources()
                    self.assertEqual(wrong_target.exception.status_code, 503)

        try:
            asyncio.run(exercise())
        except UnsupportedEngineError:
            self.skipTest("Install the optional surrealdb embedded engine for the real fixture.")

    def test_current_contract_routes_do_not_register_legacy_capabilities(self):
        app = FastAPI()
        with patch.dict("os.environ", {"PROPRIA_GEO_READ_CONTRACT": rebuild.CONTRACT}):
            register_geo(app)
        with (
            TestClient(app) as client,
            patch("server.geo.rebuild.sources", AsyncMock(return_value=[])),
            patch("server.geo.rebuild.summary", AsyncMock(return_value={"contract": rebuild.CONTRACT})),
        ):
            self.assertEqual(client.get("/api/geo/sources").json(), {"contract": rebuild.CONTRACT, "items": []})
            self.assertEqual(client.get(f"/api/geo/sources/{SHA}/summary").status_code, 200)
            self.assertEqual(client.get("/api/geo/sources/bad/summary").status_code, 400)
            for legacy in (
                "/api/geo/homes",
                f"/api/geo/sources/{SHA}/verified-locations/status",
                f"/api/geo/sources/{SHA}/points",
                "/api/geo/reports/runs",
            ):
                self.assertEqual(client.get(legacy).status_code, 501)
            self.assertEqual(client.post(f"/api/geo/sources/{SHA}/annotations", json={}).status_code, 501)

        for contract in ("", "unknown"):
            unknown = FastAPI()
            with patch.dict("os.environ", {"PROPRIA_GEO_READ_CONTRACT": contract}):
                register_geo(unknown)
            with TestClient(unknown) as client, patch("server.geo.geo_client") as connection:
                response = client.get("/api/geo/sources")
                self.assertEqual(response.status_code, 503)
                self.assertIn("Configure the supported Geo ledger", response.json()["detail"])
                self.assertEqual(client.get("/api/geo/homes").status_code, 503)
                connection.assert_not_called()


if __name__ == "__main__":
    unittest.main()
