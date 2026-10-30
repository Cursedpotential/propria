"""Read the three retained fixture histories without dispatching or altering execution.

Inputs: existing private fixture queue and an exclusive proof directory. Output: exact
histories and summary. Effects: read-only Temporal calls and retained local receipts.
Adapted from the independently successful capture_workspace_history.py, 2026-10-28.
"""
import asyncio
import hashlib
import json
from datetime import timedelta

from temporalio.client import Client, WorkflowHistory

QUEUE = "pivot-surrealfs-proof-20261028-689b-go"
WORKSPACE = "unit-workspace-cc3a81c296e8b590fbc709b34fe25f537efe6be3fe1808776d16cd73c0715158"
EXPECTED = {
    "01a1833c-0080-7330-881b-38859bad8472": (WORKSPACE, 11, 7845, "35f4f7a1c9910c41542b4650209d077de54630d514e0e8f4d842b8611eff6801"),
    "01a1833b-cc36-78e7-9969-d0d45b6f7e56": (WORKSPACE, 11, 7844, "ffd0f960208ab516f19eb78e57c3d71b8e1a942db3eddd34d52d800499549b18"),
    "01a1833b-b2ed-757f-90fd-a0ab1777187c": ("pivot-fixture-placement-pivot-fixture-689b-operation-v1", 41, 26878, "cf4859f934ae4e0d7b8fb06a2e5dbe9e6ad9f2901e764bfa0347d487ccbacd31"),
}


async def capture(directory):
    """Require the same completed run IDs and bytes before or after browser reads.

    Inputs: new private directory. Output: comparable execution summary. Effects: GET-like
    SDK reads only, with 15-second RPC and 90-second caller deadline; no workflow commands.
    """
    directory.mkdir(mode=0o700)
    client = await asyncio.wait_for(Client.connect("100.91.190.107:7233", namespace="default"), 15)
    found = {}
    async for execution in client.list_workflows(
        query="TaskQueue = '" + QUEUE + "'", limit=4, page_size=4,
        rpc_timeout=timedelta(seconds=15),
    ):
        expected = EXPECTED.get(execution.run_id)
        if not expected or execution.id != expected[0] or execution.status is None or execution.status.name != "COMPLETED":
            raise RuntimeError("retained fixture execution set/state changed")
        if execution.run_id in found:
            raise RuntimeError("duplicate execution in visibility readback")
        events = []
        handle = client.get_workflow_handle(execution.id, run_id=execution.run_id)
        async for event in handle.fetch_history_events(page_size=100, rpc_timeout=timedelta(seconds=15)):
            if len(events) >= 1000:
                raise RuntimeError("fixture history exceeds reviewed bound")
            events.append(event)
        raw = WorkflowHistory(execution.id, events).to_json().encode()
        actual = (execution.id, len(events), len(raw), hashlib.sha256(raw).hexdigest())
        with (directory / (execution.run_id + ".json")).open("xb") as stream:
            stream.write(raw)
        if actual != expected:
            raise RuntimeError("retained completed history bytes changed")
        found[execution.run_id] = {"workflow_id": execution.id, "status": "COMPLETED",
                                   "events": len(events), "bytes": len(raw), "sha256": actual[3]}
    if set(found) != set(EXPECTED):
        raise RuntimeError("all three retained executions must be visible")
    with (directory / "summary.json").open("x") as stream:
        json.dump(found, stream, indent=2, sort_keys=True)
    return found
