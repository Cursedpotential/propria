"""Exercise actual Neo4j persistence in the explicitly authorized U16 test database.

Inputs: fixed synthetic U12 bytes and existing tailnet Neo4j service. Outputs:
JSON receipt and assertions. Effects: only wb-graph-early-20261024, its explicitly
authorized uniqueness constraint and synthetic rows. Never creates databases,
changes credentials/roles, deletes data or writes any other database. Run on VPS.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import copy
import hashlib
import json
from pathlib import Path

from neo4j import GraphDatabase
from server.analysis.retained_graph import GraphConflict, LaneMapping, ResultPin, RetainedGraph, prepare, wrap_driver

DATABASE = "wb-graph-early-20261024"
SCOPE = "wb_graph_early_20261024"
ROOT = Path(__file__).parent
RAW = (ROOT / "fixtures/retained-graph-result-u12.json").read_bytes()
SOURCE = json.loads((ROOT / "fixtures/retained-graph-source-u12.json").read_bytes())
PIN = ResultPin(
    SCOPE,
    "synthetic-collection",
    "fixture://u12/retained-graph-result",
    "8f7722de386bfe0ae8c936edb690850823472894",
    hashlib.sha256(RAW).hexdigest(),
    "live-fixture-final-v3",
)
MAPPING = LaneMapping("evidence", DATABASE, "go-kimi-k3", "retained-window/v2", "synthetic-only-v1")


def main():
    """Write synthetic projections then independently verify identities and scope.

    No arguments; output is a machine-readable receipt. Production mappings and
    reader/Temporal integration are not established by this isolated probe.
    """
    driver = GraphDatabase.driver("bolt://100.91.190.107:7687", auth=None)
    with driver:
        with driver.session(database=DATABASE) as session:
            actual = session.run("CALL db.info() YIELD name RETURN name").single()["name"]
            assert actual == DATABASE, actual
            session.run(
                "CREATE CONSTRAINT u16_context_projection_id IF NOT EXISTS "
                "FOR (n:ContextProjection) REQUIRE n.id IS UNIQUE"
            ).consume()
        wrapper = wrap_driver(driver)
        adapter = RetainedGraph(wrapper, MAPPING)
        before = {}
        for database in ("evidence", "memory", "neo4j", "sat-temporal"):
            with driver.session(database=database) as session:
                before[database] = session.run(
                    "MATCH (n:ContextProjection {scope:$scope}) RETURN count(n) AS count", scope=SCOPE
                ).single()["count"]
        assert all(v == 0 for v in before.values()), before
        plan = prepare(PIN, RAW, MAPPING)
        with ThreadPoolExecutor(max_workers=4) as pool:
            receipts = list(pool.map(lambda _: adapter.project(plan), range(4)))
        assert all(r["status"] == "verified" and r["projected"] == 8 for r in receipts), receipts
        seen, cursor = [], ""
        while True:
            page = adapter.page(PIN, plan["id"], after=cursor, limit=3)
            seen.extend(page["items"])
            if not page["next"]:
                assert page["remaining"] == 0
                break
            cursor = page["next"]
        assert len(seen) == len({r["id"] for r in seen}) == 8
        assert all(row in plan["rows"] for row in seen)
        source_bodies = {unit["support"]["unit_id"]: unit["body"] for unit in SOURCE}
        reopened = 0
        for row in seen:
            candidate = row["candidate"]
            objects = []
            if row["family"] == "relationships":
                objects = [
                    (candidate["support_quote"], candidate["source_spans"]),
                    (candidate["subject"]["text"], candidate["subject"]["source_spans"]),
                    (candidate["object"]["text"], candidate["object"]["source_spans"]),
                ]
                inspection = adapter.inspect(PIN, plan["id"], row["id"])
                assert len(inspection["endpoints"]) == 2
            elif row["family"] == "statements":
                objects = [(candidate["text"], candidate["source_spans"])]
            else:
                objects = [(m["text"], m["source_spans"]) for m in candidate["mentions"]]
            for text, spans in objects:
                for span in spans:
                    assert source_bodies[span["unit_id"]][span["start"] : span["end"]] == text
                    reopened += 1
        # Exact immutable revision mismatch cannot open a stale result.
        try:
            adapter.page(replace(PIN, result_version="not-this-version"), plan["id"])
            raise AssertionError("stale pin accepted")
        except ValueError:
            pass
        conflict = copy.deepcopy(plan)
        conflict["rows"][0]["candidate"]["name"] = "must not overwrite"
        try:
            adapter.project(conflict)
            raise AssertionError("immutable conflict overwritten")
        except GraphConflict:
            pass

        # Lost acknowledgment after a real commit must reconcile, not write twice.
        class LostAcknowledgmentSession:
            def __init__(self, session):
                self.session = session

            def __enter__(self):
                self.session.__enter__()
                return self

            def __exit__(self, *args):
                return self.session.__exit__(*args)

            def read_transaction(self, function):
                return self.session.read_transaction(function)

            def write_transaction(self, function):
                self.session.write_transaction(function)
                raise TimeoutError("synthetic lost acknowledgment after actual commit")

        class LostAcknowledgmentDriver:
            def session(self, **kwargs):
                return LostAcknowledgmentSession(wrapper.session(**kwargs))

        successor_pin = replace(PIN, generation="live-fixture-final-v4", result_version="synthetic-successor")
        successor = prepare(successor_pin, RAW, MAPPING)
        recovered = RetainedGraph(LostAcknowledgmentDriver(), MAPPING).project(successor)
        assert recovered["status"] == "verified", recovered
        assert adapter.verify(plan)["status"] == "verified"
        other_mapping = replace(MAPPING, lane="sat-temporal")
        other_adapter = RetainedGraph(wrapper, other_mapping)
        other = prepare(PIN, RAW, other_mapping)
        assert other_adapter.project(other)["status"] == "verified"
        assert not set(r["id"] for r in other["rows"]) & set(r["id"] for r in plan["rows"])
        sentinel_pin = replace(PIN, collection_id="unrelated-synthetic-sentinel")
        sentinel = prepare(sentinel_pin, RAW, MAPPING)
        adapter.project(sentinel)
        assert not set(r["id"] for r in adapter.page(PIN, plan["id"])["items"]) & set(r["id"] for r in sentinel["rows"])
        after = {}
        for database in before:
            with driver.session(database=database) as session:
                after[database] = session.run(
                    "MATCH (n:ContextProjection {scope:$scope}) RETURN count(n) AS count", scope=SCOPE
                ).single()["count"]
        assert after == before
        receipt = {
            "database": DATABASE,
            "logical_scope": SCOPE,
            "driver": "neo4j==5.26.0",
            "projected": 8,
            "concurrent_retries": 4,
            "unicode_spans_reopened": reopened,
            "lost_acknowledgment_reconciled": recovered,
            "original": receipts[0],
            "synthetic_lane_identity_isolation": True,
            "production_lane_mapping_verified": False,
            "other_databases_before": before,
            "other_databases_after": after,
            "stale_pin_rejected": True,
            "immutable_conflict_rejected": True,
            "prior_generation_retained": True,
            "unrelated_collection_excluded": True,
            "cleanup": "none; synthetic database and rows retained",
        }
        print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
