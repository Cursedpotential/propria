"""Compose the real workspace router and Activity on an isolated, finite fixture queue.

Inputs: exact fixture environment and existing private credentials. Outputs: loopback
API and durable Activity readbacks. Effects: retained fixture projections only; no DDL.
This explicit test composition does not claim a production Superindex image deployment.
"""

import asyncio
import os
import signal

import uvicorn
from fastapi import FastAPI
from temporalio.client import Client
from temporalio.worker import Worker

from casebible_index.surrealfs_activity import prepare_unit_workspace_activity
from casebible_index.surrealfs_api import router

PREFIX = "/data/probata/secrets/workspace-placement-test-20261028/"
EXPECTED = {
    "PROPRIA_WORKSPACE_NAMESPACE": "intake",
    "PROPRIA_WORKSPACE_DATABASE": "workspaces_fixture_20261028",
    "PROPRIA_WORKSPACE_USERNAME": "workspace_fixture",
    "PROPRIA_WORKSPACE_PASSWORD_FILE": PREFIX + "surreal-password",
    "PROPRIA_WORKSPACE_SERVICE_TOKEN_FILE": PREFIX + "workspace-service-token",
    "PROPRIA_WORKSPACE_LOCK_DIR": "/var/tmp/propria-pivot-20261028/coexistence-locks",
    "PROPRIA_WORKSPACE_WORKFLOW_QUEUE": "pivot-surrealfs-proof-20261028-689b-go",
    "TEMPORAL_TASK_QUEUE": "pivot-surrealfs-proof-20261028-689b-python",
    "TEMPORAL_ADDRESS": "100.91.190.107:7233",
    "TEMPORAL_NAMESPACE": "default",
    "PROFFER_PLACEMENT_URL": "http://100.91.190.107:18791",
    "PROFFER_PLACEMENT_SERVICE_TOKEN_FILE": PREFIX + "fixture-placement-token",
}


async def main():
    """Start bounded real workspace handlers only after exact fixture configuration checks.

    Inputs: fixture environment. Output: completion; effects: owned loopback server and
    Temporal poller for at most fifteen minutes, retaining database/files on shutdown.
    """
    if any(os.environ.get(key) != value for key, value in EXPECTED.items()):
        raise RuntimeError("exact isolated workspace configuration required")
    if os.environ.get("PROPRIA_WORKSPACE_ENDPOINT") not in {
        "ws://127.0.0.1:8472/rpc",
        "ws://100.91.190.107:8472/rpc",
    }:
        raise RuntimeError("existing fixture SurrealDB endpoint required")
    client = await Client.connect(EXPECTED["TEMPORAL_ADDRESS"], namespace="default")
    app = FastAPI()
    app.include_router(router)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=18765, access_log=False))
    done = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, done.set)
    async with Worker(
        client,
        task_queue=EXPECTED["TEMPORAL_TASK_QUEUE"],
        activities=[prepare_unit_workspace_activity],
        max_concurrent_activities=2,
    ):
        task = asyncio.create_task(server.serve())
        stop = asyncio.create_task(done.wait())
        try:
            await asyncio.wait({task, stop}, timeout=15 * 60, return_when=asyncio.FIRST_COMPLETED)
        finally:
            server.should_exit = True
            await asyncio.wait_for(task, timeout=15)
            stop.cancel()


if __name__ == "__main__":
    asyncio.run(main())
