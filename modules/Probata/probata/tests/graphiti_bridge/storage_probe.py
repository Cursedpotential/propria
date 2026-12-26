"""Relate 1.0.1 native file/directory coexistence, synthetic only; no live follow claim."""

import asyncio
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import relate
from graphiti_core.driver.relate_driver import RelateDriver
from graphiti_core.edges import EntityEdge
from graphiti_core.nodes import EntityNode

READ_ONLY_CHILD = """import json,sys,relate
try:
    with relate.connect(sys.argv[1], read_only=True) as r:
        n=r.execute('MATCH (n:Entity) RETURN count(n) AS n').fetchone()['n']
        try:
            r.execute("CREATE (:Entity {uuid:'forbidden'})")
        except relate.exceptions.OperationalError as e:
            result={'state':'opened','count':n,'write_denied':'WriteOnReadOnlyAccessDatabase' in str(e)}
        else:
            result={'state':'opened','count':n,'write_denied':False}
except relate.exceptions.OperationalError as e:
    result={'state':'locked','storage_locked':'storage locked' in str(e)}
print(json.dumps(result))
"""
EDGE_CHILD = """import json,sys,relate
with relate.connect(sys.argv[1], read_only=True) as r:
    print(json.dumps(r.execute(
        'MATCH (a:Entity)-[e:RELATES_TO]->(b:Entity) RETURN e.uuid AS uuid, a.uuid AS source, b.uuid AS target, e.source_occurrence AS occurrence, e.source_revision AS revision'
    ).fetchall()))
"""


def child(code, path):
    output = subprocess.run(
        [sys.executable, "-c", code, str(path)], capture_output=True, text=True, check=True, timeout=15
    )
    return json.loads(output.stdout)


def storage_modes(root):
    for name in ("fixture.rl", "directory"):
        path = root / name
        directory = name == "directory"
        if directory:
            path.mkdir()
        with relate.connect(str(path)) as writer:
            writer.execute("CREATE (:Entity {uuid:'a'})")
            writer.commit()
            first = child(READ_ONLY_CHILD, path)
            if directory:
                assert first == {"state": "opened", "count": 1, "write_denied": True}, first
                frozen = relate.connect(str(path), read_only=True)
                try:
                    writer.execute("CREATE (:Entity {uuid:'b'})")
                    writer.commit()
                    assert frozen.execute("MATCH (n:Entity) RETURN count(n) AS n").fetchone()["n"] == 1
                finally:
                    frozen.close()
            else:
                assert first == {"state": "locked", "storage_locked": True}, first
                writer.execute("CREATE (:Entity {uuid:'b'})")
                writer.commit()
            second = child(READ_ONLY_CHILD, path)
            assert second == (
                {"state": "opened", "count": 2, "write_denied": True}
                if directory
                else {"state": "locked", "storage_locked": True}
            ), second
        assert child(READ_ONLY_CHILD, path) == {"state": "opened", "count": 2, "write_denied": True}
    print("PASS bundle reader refuses active writer; directory snapshots coexist, freeze and reopen")


async def graphiti_directory(root):
    path = root / "graphiti-directory"
    path.mkdir()
    driver = await RelateDriver.open(str(path))
    try:
        await driver.build_indices_and_constraints()
        for uuid in ("a", "b"):
            await driver.entity_node_ops.save(driver, EntityNode(uuid=uuid, name=uuid, group_id="synthetic"))
        await driver.entity_edge_ops.save(
            driver,
            EntityEdge(
                uuid="e",
                group_id="synthetic",
                source_node_uuid="a",
                target_node_uuid="b",
                created_at=datetime(2019, 1, 1, tzinfo=UTC),
                name="CLAIMS",
                fact="fixture",
                attributes={"source_occurrence": "occ-e", "source_revision": "r1"},
            ),
        )
        rows = child(EDGE_CHILD, path)
        assert rows == [{"uuid": "e", "source": "a", "target": "b", "occurrence": "occ-e", "revision": "r1"}]
        assert (path / "wal").exists()
    finally:
        await driver.close()
    print(
        "PASS independent native directory reader verified source occurrence/revision and endpoints beside Graphiti writer"
    )


if __name__ == "__main__":
    with TemporaryDirectory(prefix="relate-storage-probe-") as tmp:
        root = Path(tmp)
        storage_modes(root)
        asyncio.run(graphiti_directory(root))
