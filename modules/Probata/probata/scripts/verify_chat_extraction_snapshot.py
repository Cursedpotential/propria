"""Read back an existing approved whole-chat workflow without starting model work."""
import asyncio
import os
import sys
import time
from datetime import timedelta

import httpx

from server.analysis.chat_claim_snapshot import drop_chat_extraction_snapshot, read_snapshot
from server.studio.chat_passage_routes import _saved_extraction_windows
from server.temporal_bridge import connect


def canonical(opened):
    fields = ("conversation_id", "turn_id", "turn", "role", "author", "time", "field_pointer",
              "start", "end", "turn_start", "turn_end", "chunk_start", "chunk_end", "side", "at", "text")
    return (
        opened["source"], opened["export_sha256"], opened["matter_id"], opened["container_id"],
        *[tuple(tuple(piece.get(name) for name in fields) for piece in opened[bucket])
          for bucket in ("pieces", "neighbors")],
    )


async def main(run_id, origin):
    client = await connect()
    description = await client.get_workflow_handle(run_id).describe(rpc_timeout=timedelta(seconds=15))
    if description.status.name not in {"COMPLETED", "FAILED", "TIMED_OUT", "CANCELED", "TERMINATED"}:
        raise RuntimeError("Readback only uses an existing terminal run")
    windows = await _saved_extraction_windows(run_id)
    first = windows[0]
    if read_snapshot(run_id, first) is not None:
        raise RuntimeError("Choose a historical run without an active cached snapshot")
    resource = origin.rstrip('/') + f"/v1/ai-chats/{first['package_id']}/passages"
    try:
        async with httpx.AsyncClient(timeout=150, trust_env=False) as http:
            start = time.monotonic()
            restored = await http.post(resource + "/extraction-snapshot", json={
                "run_id": run_id, "citation": first, "scope": first["scope"],
            })
            if restored.status_code != 204:
                raise RuntimeError(f"Snapshot restore returned HTTP {restored.status_code}")
            cold_ms = round((time.monotonic() - start) * 1000)
            start = time.monotonic()
            cached = [read_snapshot(run_id, citation) for citation in windows]
            warm_ms = round((time.monotonic() - start) * 1000)
            if any(result is None for result in cached):
                raise RuntimeError("Snapshot did not restore every admitted window")
            reference = await http.post(resource + "/open", json={"citation": first, "scope": first["scope"]})
            if reference.status_code != 200:
                raise RuntimeError(f"Exact passage route returned HTTP {reference.status_code}")
            if canonical(reference.json()) != canonical(cached[0]):
                raise RuntimeError("Snapshot differs from the original source route")
            check = await http.post(resource + "/extraction-snapshot", json={
                "run_id": run_id, "citation": first, "scope": first["scope"], "binding": cached[0]["binding"],
            })
            if check.status_code != 204:
                raise RuntimeError(f"Independent publication pin check returned HTTP {check.status_code}")
            print({"windows": len(cached), "cold_restore_ms": cold_ms, "all_warm_window_reads_ms": warm_ms,
                   "exact_reference_match": True, "publication_pin_http": check.status_code})
    finally:
        print(drop_chat_extraction_snapshot({"run_id": run_id}))


if __name__ == "__main__":
    asyncio.run(main(os.environ["REAL_TERMINAL_CHAT_RUN_ID"], sys.argv[1]))
