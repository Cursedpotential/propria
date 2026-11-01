"""Verify revision-bound v3 persistence using only the existing synthetic graph database.

Inputs: fixed synthetic fixture and unused receipt path. Outputs: write/cold-read
receipts. Effects: two new synthetic revision projections; no DDL, other databases,
legacy mutation or production mapping. This does not establish registry authority.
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
MAPPING = LaneMapping("evidence", DATABASE, "go-kimi-k3", "retained-window/v2", "synthetic-only-v1")
LEGACY_IDS = {
    "retained-graph/v1": "3f6fb182b7050dc5882a1fea930eec1ef00f6cc3385a02a6682d7ccbe614de5d",
    "retained-graph/v2": "f858bf45e6a4cb8a4b981b537f765b03e3ec399e5f509a2351ac450e82833877",
}


def encode(value):
    """Return deterministic synthetic JSON bytes without changing the source fixture."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def legacy_snapshot(driver, adapter):
    """Verify legacy payloads and candidates read-only in the fixed synthetic database."""
    snapshots = {}
    for version, identity in LEGACY_IDS.items():
        with driver.session(database=DATABASE) as session:
            payload = session.run(
                "MATCH (b:ContextProjection {id:$id}) RETURN b.payload AS payload", id=identity
            ).single()["payload"]
        plan = json.loads(payload)
        assert plan["pin"]["adapter"] == version
        assert "collection_revision" not in plan["pin"]
        assert adapter.verify(plan)["status"] == "verified"
        fields = {k: v for k, v in plan["pin"].items() if k in ResultPin.__dataclass_fields__}
        try:
            ResultPin(**fields)
        except TypeError:
            pass
        else:
            raise AssertionError("missing revision accepted")
        # An injected revision claim must not relabel or open an older saved plan.
        injected = ResultPin(**fields, collection_revision="1")
        refused = []
        for method in ("page", "inspect"):
            try:
                if method == "page":
                    adapter.page(injected, identity)
                else:
                    adapter.inspect(injected, identity, plan["rows"][0]["id"])
            except ValueError as error:
                assert str(error) == "projection does not match the authorized immutable selection"
                refused.append(method)
            else:
                raise AssertionError("legacy plan relabeled")
        snapshots[version] = {
            "projection_id": identity,
            "payload_sha256": hashlib.sha256(payload.encode()).hexdigest(),
            "missing_revision_refused": True,
            "injected_revision_refused": refused,
            "exact_candidates_endpoints_verified": True,
        }
    return snapshots


def cold(state_path):
    """Reopen exact revision expectations in a fresh process; perform only bounded reads."""
    state = json.loads(state_path.read_text())
    assert os.getpid() != state["writer_pid"]
    raw = bytes.fromhex(state["raw_hex"])
    metadata = {k: v for k, v in json.loads(raw).items() if k not in FAMILIES}
    pins = [ResultPin(**pin) for pin in state["pins"]]
    plans = [prepare(pin, raw, MAPPING) for pin in pins]
    checks = []
    with GraphDatabase.driver("bolt://100.91.190.107:7687", auth=None) as driver:
        adapter = RetainedGraph(wrap_driver(driver), MAPPING)
        for index, (pin, plan) in enumerate(zip(pins, plans)):
            assert plan["pin"]["adapter"] == VERSION == "retained-graph/v3"
            seen, cursor, pages, endpoints = [], "", 0, 0
            while True:
                page = adapter.page(pin, plan["id"], after=cursor, limit=3)
                assert page["metadata"] == metadata
                assert page["pin"]["collection_revision"] == pin.collection_revision
                seen.extend(page["items"])
                pages += 1
                if page["next"] is None:
                    assert page["remaining"] == 0
                    break
                cursor = page["next"]
            assert seen == sorted(plan["rows"], key=lambda row: row["locator"])
            for row in seen:
                inspection = adapter.inspect(pin, plan["id"], row["id"])
                assert inspection["candidate"] == row
                roles = ["object", "subject"] if row["family"] == "relationships" else []
                assert [e["role"] for e in inspection["endpoints"]] == roles
                for endpoint in inspection["endpoints"]:
                    assert endpoint["payload"] == row["candidate"][endpoint["role"]]
                    assert endpoint["resolution"] == "unresolved"
                endpoints += len(roles)
            other = 1 - index
            for method in ("page", "inspect"):
                try:
                    if method == "page":
                        adapter.page(pins[other], plan["id"])
                    else:
                        adapter.inspect(pins[other], plan["id"], plan["rows"][0]["id"])
                except ValueError as error:
                    assert str(error) == "projection does not match the authorized immutable selection"
                else:
                    raise AssertionError("cross-revision result opened")
            try:
                adapter.inspect(pin, plan["id"], plans[other]["rows"][0]["id"])
            except ValueError as error:
                assert str(error) == "exact candidate is absent or ambiguous"
            else:
                raise AssertionError("cross-revision candidate opened")
            checks.append(
                {
                    "receipt": adapter.verify(plan),
                    "pages": pages,
                    "inspected": len(seen),
                    "literal_endpoints": endpoints,
                    "exact_metadata": metadata,
                    "cross_revision_page_inspect_candidate_refused": True,
                }
            )
        legacy = legacy_snapshot(driver, adapter)
        assert legacy == state["legacy_before"]
    print(
        json.dumps(
            {
                "reader_pid": os.getpid(),
                "writer_pid": state["writer_pid"],
                "cold_process": True,
                "checks": checks,
                "legacy_unchanged": legacy,
            },
            indent=2,
        )
    )


def main(state_path):
    """Write two revision-isolated v3 plans then cold-read, with one actual lost acknowledgment.

    Input: unused local receipt path. Output: exact JSON evidence. Effects: only
    fixed synthetic graph and local receipt, no registry or case authorization claim.
    """
    assert not state_path.exists(), "preserve prior receipt"
    body = json.loads((Path(__file__).parent / "fixtures/retained-graph-result-u12.json").read_bytes())
    body.update(status="partial", reason="result_support_budget", attempts=2, ungrounded=1)
    body["outcomes"][1].update(status="partial", code="prefix_only", shown_codepoints=12)
    body["outcomes"][2].update(status="failed", code="provider_failed", shown_codepoints=0)
    raw = encode(body)
    token = str(uuid.uuid4())
    pin = ResultPin(
        "wb_graph_early_20261024",
        "synthetic-collection-v3-" + token,
        "fixture://u16/v3/" + token,
        "synthetic-v3-" + token,
        hashlib.sha256(raw).hexdigest(),
        "v3-cold-" + token,
        "9007199254740992",
    )
    pins = [pin, replace(pin, collection_revision="9007199254740993")]
    plans = [prepare(p, raw, MAPPING) for p in pins]
    assert plans[0]["id"] != plans[1]["id"]
    assert not {r["id"] for r in plans[0]["rows"]} & {r["id"] for r in plans[1]["rows"]}
    calls = {"write_transactions": 0, "lost_acknowledgments": 0}
    with GraphDatabase.driver("bolt://100.91.190.107:7687", auth=None) as driver:
        with driver.session(database=DATABASE) as session:
            assert session.run("CALL db.info() YIELD name RETURN name").single()["name"] == DATABASE
        wrapper = wrap_driver(driver)
        adapter = RetainedGraph(wrapper, MAPPING)
        legacy = legacy_snapshot(driver, adapter)
        first = adapter.project(plans[0])
        assert first["status"] == "verified"
        assert adapter.project(plans[0]) == first

        class LostSession:
            """Lose one acknowledgment after committing an actual v3 test transaction."""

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
                raise TimeoutError("synthetic v3 lost acknowledgment after commit")

        class LostDriver:
            """Wrap only the fixed authorized test database session."""

            def session(self, **kwargs):
                assert kwargs == {"database": DATABASE}
                return LostSession(wrapper.session(**kwargs))

        lost = RetainedGraph(LostDriver(), MAPPING)
        recovered = lost.project(plans[1])
        assert recovered["status"] == "verified"
        assert lost.project(plans[1]) == recovered
        assert calls == {"write_transactions": 1, "lost_acknowledgments": 1}
    state_path.write_text(
        json.dumps(
            {
                "writer_pid": os.getpid(),
                "raw_hex": raw.hex(),
                "pins": [asdict(p) for p in pins],
                "legacy_before": legacy,
            },
            indent=2,
        )
    )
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
                "only_selection_difference": "collection_revision",
                "cold": json.loads(child.stdout),
                "other_databases_accessed": [],
                "schema_changes": False,
                "registry_authorization_verified": False,
                "production_mapping_verified": False,
                "cleanup": "none; old and new synthetic records retained",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    if sys.argv[1] == "--cold":
        cold(Path(sys.argv[2]))
    else:
        main(Path(sys.argv[1]))
