"""Synthetic compatibility: real Graphiti Relate driver and in-memory Surreal 4, zero model calls."""

import asyncio
import contextlib
import fcntl
import hashlib
import importlib.metadata
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from graphiti_core.driver.relate_driver import RelateDriver
from graphiti_core.edges import EntityEdge
from graphiti_core.nodes import EntityNode
from surrealdb import Surreal
from surrealdb.errors import QueryError


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=lambda d: d.isoformat()).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


@contextlib.asynccontextmanager
async def session(root, workspace, run):
    key = digest(canon([workspace, run]))
    path = root / key
    path.mkdir(exist_ok=True)
    with (path / "owner.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        d = await RelateDriver.open(str(path / "graph.rl"))
        try:
            await d.build_indices_and_constraints()
            yield d, path, key
        finally:
            await d.close()


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    os.fsync(fd)
    os.close(fd)


def publish(db, sql, path, key, batch):
    pending = path / "pending.json"
    wire = canon(batch)
    wire_digest = digest(wire)
    if pending.exists():
        assert pending.read_bytes() == wire, "pending payload differs"
    else:
        temp = path / "pending.tmp"
        with temp.open("wb") as f:
            f.write(wire)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, pending)
        fsync_dir(path)
    bind = {"scope": key, "digest": wire_digest, "batch": json.loads(wire)}
    db.query(sql, bind).execute()
    receipt = db.query(
        'SELECT * FROM ONLY type::record("rb_batch", [$scope,$sequence]);',
        {"scope": key, "sequence": batch["sequence"]},
    ).execute()[0]
    assert receipt["digest"] == wire_digest and receipt["payload"] == json.loads(wire), "receipt mismatch"
    pending.unlink()
    fsync_dir(path)
    return receipt


async def snapshot(d, workspace, run, sequence):
    async with d.transaction() as tx:
        n = (
            await tx.run(
                "MATCH (n:Entity) RETURN n.uuid AS uuid, labels(n) AS labels, properties(n) AS properties ORDER BY uuid"
            )
        )[0]
        e = (
            await tx.run(
                "MATCH (a:Entity)-[e:RELATES_TO]->(b:Entity) RETURN e.uuid AS uuid, a.uuid AS source, b.uuid AS target, e.name AS predicate, properties(e) AS properties ORDER BY uuid"
            )
        )[0]
    for edge in e:
        assert edge["properties"]["group_id"] == run
        assert edge["properties"]["source_occurrence"] and edge["properties"]["source_revision"]
    return {"workspace": workspace, "session": run, "sequence": sequence, "nodes": n, "edges": e}


async def main():
    with TemporaryDirectory(prefix="bridge-fixture-") as tmp, Surreal("mem://") as db:
        root = Path(tmp)
        sql = Path(__file__).with_name("publish.surql").read_text()
        db.use("fixture", "bridge")
        db.query(Path(__file__).with_name("schema.surql").read_text()).execute()
        seen = []
        for run in ("blind", "hindsight"):
            async with session(root, "synthetic", run) as (d, path, key):
                # Graphiti API used directly; these are already extracted/synthetic typed inputs.
                ts = datetime(2019, 1, 1, tzinfo=UTC)
                for x in ["a", "b"]:
                    await d.entity_node_ops.save(d, EntityNode(uuid=x, name=x, group_id=run, created_at=ts))
                await d.entity_edge_ops.save(
                    d,
                    EntityEdge(
                        uuid="same-edge",
                        group_id=run,
                        source_node_uuid="a",
                        target_node_uuid="b",
                        created_at=ts,
                        name="CLAIMS",
                        fact="Synthetic statement",
                        episodes=["occ-one"],
                        attributes={"source_revision": "fixture-r1", "source_occurrence": "occ-one"},
                    ),
                )
                if run == "hindsight":
                    await d.entity_edge_ops.save(
                        d,
                        EntityEdge(
                            uuid="late-edge",
                            group_id=run,
                            source_node_uuid="a",
                            target_node_uuid="b",
                            created_at=ts,
                            name="CLAIMS",
                            fact="Synthetic late statement",
                            episodes=["occ-late"],
                            attributes={"source_revision": "fixture-r2", "source_occurrence": "occ-late"},
                        ),
                    )
                batch = await snapshot(d, "synthetic", run, 1)
                # Publish and read back a matching committed batch receipt.
                receipt = publish(db, sql, path, key, batch)
                replay = publish(db, sql, path, key, batch)
                assert replay["digest"] == receipt["digest"]
                seen.append((run, key, len(batch["edges"])))
                assert not (path / "pending.json").exists()
                # Simulate crash before sending. Stage identical wire bytes, then replay.
                (path / "pending.json").write_bytes(canon(batch))
                assert publish(db, sql, path, key, batch)["digest"] == receipt["digest"]
                # Negative: distinct bytes for an already committed sequence rejected.
                conflict = {**batch, "nodes": [dict(batch["nodes"][0], labels=["Different"]), *batch["nodes"][1:]]}
                try:
                    publish(db, sql, path, key, conflict)
                except QueryError:
                    assert (path / "pending.json").read_bytes() == canon(conflict)
                else:
                    raise AssertionError("same sequence with different digest accepted")
                # Explicit fixture cleanup, not a production recovery policy.
                (path / "pending.json").unlink()
                # Sequence 2 adds an independent receipt, then an old matching replay
                # still succeeds without advancing the checkpoint or duplicating edges.
                second = {**batch, "sequence": 2}
                publish(db, sql, path, key, second)
                assert publish(db, sql, path, key, batch)["digest"] == receipt["digest"]
                checkpoint = db.query(
                    'SELECT * FROM ONLY type::record("rb_checkpoint",$scope)', {"scope": key}
                ).execute()[0]
                assert checkpoint["sequence"] == 2
            # Physical separate run reopened, no late edge appears in blind session.
            async with session(root, "synthetic", run) as (d, _, _):
                reopened = await snapshot(d, "synthetic", run, 1)
                assert len(reopened["edges"]) == (1 if run == "blind" else 2)
        assert seen[0][1] != seen[1][1] and seen[0][2] == 1 and seen[1][2] == 2
        assert db.query("SELECT count() FROM rb_batch GROUP ALL").execute()[0][0]["count"] == 4
        assert db.query("SELECT count() FROM rb_edge GROUP ALL").execute()[0][0]["count"] == 3
        print(
            "PASS",
            {
                "versions": {
                    x: importlib.metadata.version(x)
                    for x in ["graphiti-core", "relate-db", "surrealdb", "surrealdb-embedded"]
                },
                "engine": db.version(),
                "run_edge_counts": [x[2] for x in seen],
                "persisted_edge_count": 3,
                "receipt_replays": 6,
                "conflicting_replays_rejected": 2,
                "persisted_receipts": 4,
            },
        )


if __name__ == "__main__":
    asyncio.run(main())
