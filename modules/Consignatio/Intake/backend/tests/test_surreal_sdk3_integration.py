"""Verify the existing graph adapter against a real isolated SDK 3/server process.

Inputs: PROPRIA_TEST_SURREAL_BINARY on the test VPS. Outputs: pytest assertions.
Side effects: synthetic database and logs retained under pytest's temporary path;
only the child test server is terminated. No production URL or secrets are used.
"""
import asyncio
import os
import secrets
import socket
import subprocess
import time
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from surrealdb import AsyncSurreal

from casebible_index.projections.surreal import (
    REQUIRED_TABLES,
    OperationRunWrite,
    SurrealGraphClient,
    SurrealGraphConfig,
)


@pytest.mark.skipif(not os.environ.get("PROPRIA_TEST_SURREAL_BINARY"),
                    reason="requires isolated Surreal executable on the VPS")
def test_real_sdk3_nulls_query_shape_and_immutable_replay(tmp_path):
    """Exercise real query decoding, explicit NULL, CAS and exact replay on SDK 3.

    Inputs: a synthetic test directory and explicit binary. Outputs: assertions.
    Side effects: retained test data only; choose this over mocks for SDK upgrades.
    """
    binary = Path(os.environ["PROPRIA_TEST_SURREAL_BINARY"])
    assert binary.is_absolute() and binary.is_file()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    password = secrets.token_urlsafe(32)
    endpoint = f"ws://127.0.0.1:{port}/rpc"
    env = {**os.environ, "SURREAL_USER": "test_root", "SURREAL_PASS": password,
           "SURREAL_ROCKSDB_BLOCK_CACHE_SIZE": "67108864",
           "SURREAL_DS_ROCKSDB_BLOCK_CACHE_SIZE": "67108864"}
    with (tmp_path / "server.log").open("wb") as log:
        process = subprocess.Popen([str(binary), "start", "--bind", f"127.0.0.1:{port}",
                                    f"rocksdb:{tmp_path / 'database'}"],
                                   env=env, stdout=log, stderr=log)
        try:
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                assert process.poll() is None
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=1):
                        break
                except OSError:
                    time.sleep(0.1)
            else:
                raise AssertionError("test database did not start")

            async def exercise():
                async with AsyncSurreal(endpoint) as db:
                    await db.signin({"username": "test_root", "password": password})
                    await db.use("consignatio", "intake")
                    # DDL requires a literal; token_urlsafe emits no quote or escape characters.
                    await db.query(f"DEFINE USER intake_runtime ON DATABASE PASSWORD '{password}' ROLES EDITOR;")
                    for table in REQUIRED_TABLES:
                        await db.query(f"DEFINE TABLE {table} SCHEMALESS;")
                config = SurrealGraphConfig(endpoint, "consignatio", "intake", "intake_runtime", password)
                client = await SurrealGraphClient.connect(config)
                async with client:
                    now = datetime(2026, 10, 28, tzinfo=UTC)
                    run = OperationRunWrite("sdk3", "probe", now, "running",
                                            metadata={"unknown": None, "nested": [None]})
                    stored = await client.write_operation_run(run)
                    assert stored["metadata"] == {"unknown": None, "nested": [None]}
                    complete = replace(run, status="completed", completed_at=now)
                    first = await client.write_operation_run(complete)
                    assert first == await client.write_operation_run(complete)
                    assert first["status"] == "completed"

            asyncio.run(exercise())
        finally:
            process.terminate()
            try:
                process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
