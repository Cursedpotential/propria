"""Verify v2 partial-result persistence in the existing synthetic graph database.

Inputs: exact U12 fixture and a new local receipt path. Outputs: write and separate
process cold-read receipts. Effects: two new synthetic projections in the fixed
test database only; no DDL, cleanup, other database access or production mapping.
Choose this bounded follow-up rather than rerunning the original broad v1 probe.
"""

from dataclasses import asdict, replace
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

from neo4j import GraphDatabase
from server.analysis.retained_graph import (
    FAMILIES,
    VERSION,
    LaneMapping,
    ResultPin,
    RetainedGraph,
    prepare,
    wrap_driver,
)

DATABASE = "wb-graph-early-20261024"
OLD_ID = "3f6fb182b7050dc5882a1fea930eec1ef00f6cc3385a02a6682d7ccbe614de5d"
MAPPING = LaneMapping("evidence", DATABASE, "go-kimi-k3", "retained-window/v2", "synthetic-only-v1")


def encode(value):
    """Encode exact synthetic JSON bytes; no I/O or normalization of source files."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def old_snapshot(driver, adapter):
    """Read and verify the retained v1 plan in the same test database, without writes."""
    with driver.session(database=DATABASE) as session:
        payload = session.run("MATCH (b:ContextProjection {id:$id}) RETURN b.payload AS payload", id=OLD_ID).single()[
            "payload"
        ]
    plan = json.loads(payload)
    assert plan["pin"]["adapter"] == "retained-graph/v1"
    assert adapter.verify(plan)["status"] == "verified"
    return plan, hashlib.sha256(payload.encode()).hexdigest()


def cold(state_path):
    """Reopen persisted test expectations in a new process and verify exact database reads.

    Input: local synthetic receipt path. Output: cold JSON receipt on stdout.
    Effects: read-only access to the fixed test database; never project or migrate.
    """
    state = json.loads(state_path.read_text())
    assert os.getpid() != state["writer_pid"]
    raw = bytes.fromhex(state["raw_hex"])
    body = json.loads(raw)
    metadata = {key: value for key, value in body.items() if key not in FAMILIES}
    checks = []
    with GraphDatabase.driver("bolt://100.91.190.107:7687", auth=None) as driver:
        adapter = RetainedGraph(wrap_driver(driver), MAPPING)
        for pin_data in state["pins"]:
            pin = ResultPin(**pin_data)
            plan = prepare(pin, raw, MAPPING)
            assert plan["pin"]["adapter"] == "retained-graph/v2" == VERSION
            rows, cursor, pages = [], "", 0
            while True:
                page = adapter.page(pin, plan["id"], after=cursor, limit=3)
                assert page["metadata"] == metadata
                rows.extend(page["items"])
                pages += 1
                if page["next"] is None:
                    assert page["remaining"] == 0
                    break
                cursor = page["next"]
            assert rows == sorted(plan["rows"], key=lambda row: row["locator"])
            endpoints = 0
            for row in rows:
                inspected = adapter.inspect(pin, plan["id"], row["id"])
                assert inspected["candidate"] == row
                expected_roles = ["object", "subject"] if row["family"] == "relationships" else []
                assert [e["role"] for e in inspected["endpoints"]] == expected_roles
                for endpoint in inspected["endpoints"]:
                    assert endpoint["payload"] == row["candidate"][endpoint["role"]]
                    assert endpoint["resolution"] == "unresolved"
                endpoints += len(inspected["endpoints"])
            checks.append(
                {
                    "receipt": adapter.verify(plan),
                    "pages": pages,
                    "inspected": len(rows),
                    "literal_endpoints": endpoints,
                    "exact_metadata": metadata,
                }
            )
        old, old_digest = old_snapshot(driver, adapter)
        assert old_digest == state["old_payload_sha256"]
        old_pin = ResultPin(**{k: old["pin"][k] for k in ResultPin.__dataclass_fields__})
        errors = {}
        for method in ("page", "inspect"):
            try:
                if method == "page":
                    adapter.page(old_pin, OLD_ID)
                else:
                    adapter.inspect(old_pin, OLD_ID, old["rows"][0]["id"])
            except ValueError as error:
                errors[method] = str(error)
            else:
                raise AssertionError("v2 unexpectedly accepted a legacy v1 pin")
        assert set(errors.values()) == {"projection does not match the authorized immutable selection"}
    print(
        json.dumps(
            {
                "reader_pid": os.getpid(),
                "writer_pid": state["writer_pid"],
                "cold_process": True,
                "checks": checks,
                "v1_rejection": errors,
                "v1_payload_sha256_unchanged": old_digest,
                "v1_candidates_endpoints_verified_unchanged": True,
            },
            indent=2,
        )
    )


def main(state_path):
    """Write new partial-result projections, reconcile one lost acknowledgment, then cold-read.

    Input: unused receipt path. Output: JSON evidence and saved synthetic expectations.
    Effects: fixed synthetic database writes and local receipt only; no schema changes.
    """
    assert not state_path.exists(), "preserve existing receipts"
    body = json.loads((Path(__file__).parent / "fixtures/retained-graph-result-u12.json").read_bytes())
    body.update(status="partial", reason="result_support_budget", attempts=2, ungrounded=1)
    body["outcomes"][1].update(status="partial", code="prefix_only", shown_codepoints=12)
    body["outcomes"][2].update(status="failed", code="provider_failed", shown_codepoints=0)
    raw = encode(body)
    token = str(uuid.uuid4())
    pin = ResultPin(
        "wb_graph_early_20261024",
        "synthetic-collection",
        "fixture://u16/v2-partial/" + token,
        "synthetic-v2-partial-" + token,
        hashlib.sha256(raw).hexdigest(),
        "v2-cold-" + token,
    )
    successor = replace(pin, generation=pin.generation + "-lost-ack")
    with GraphDatabase.driver("bolt://100.91.190.107:7687", auth=None) as driver:
        with driver.session(database=DATABASE) as session:
            assert session.run("CALL db.info() YIELD name RETURN name").single()["name"] == DATABASE
        wrapper = wrap_driver(driver)
        adapter = RetainedGraph(wrapper, MAPPING)
        _, old_digest = old_snapshot(driver, adapter)
        plan = prepare(pin, raw, MAPPING)
        first = adapter.project(plan)
        assert first["status"] == "verified"
        assert adapter.project(plan) == first
        calls = {"write_transactions": 0, "lost_acknowledgments": 0}

        class LostSession:
            """Inject acknowledgment loss only after the real synthetic transaction commits."""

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
                calls["write_transactions"] += 1
                self.session.write_transaction(function)
                calls["lost_acknowledgments"] += 1
                raise TimeoutError("synthetic lost acknowledgment after v2 commit")

        class LostDriver:
            """Wrap only the synthetic session; count actual injected commit acknowledgments."""

            def session(self, **kwargs):
                assert kwargs == {"database": DATABASE}
                return LostSession(wrapper.session(**kwargs))

        lost_adapter = RetainedGraph(LostDriver(), MAPPING)
        successor_plan = prepare(successor, raw, MAPPING)
        recovered = lost_adapter.project(successor_plan)
        assert recovered["status"] == "verified"
        assert lost_adapter.project(successor_plan) == recovered
        assert calls == {"write_transactions": 1, "lost_acknowledgments": 1}
    state = {
        "writer_pid": os.getpid(),
        "raw_hex": raw.hex(),
        "pins": [asdict(pin), asdict(successor)],
        "old_payload_sha256": old_digest,
    }
    state_path.write_text(json.dumps(state, indent=2))
    # Original driver is closed; the child imports code and reconstructs expectations afresh.
    child = subprocess.run(
        [sys.executable, __file__, "--cold", str(state_path)], capture_output=True, text=True, check=True
    )
    print(
        json.dumps(
            {
                "database": DATABASE,
                "adapter_version": VERSION,
                "first_write": first,
                "exact_retry_verified": True,
                "lost_ack_recovered": recovered,
                "injection_counts": calls,
                "cold": json.loads(child.stdout),
                "other_databases_accessed": [],
                "schema_changes": False,
                "production_mapping_verified": False,
                "cleanup": "none; prior and new synthetic data retained",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    if sys.argv[1] == "--cold":
        cold(Path(sys.argv[2]))
    else:
        main(Path(sys.argv[1]))
