"""Compare current Studio placements to verified vault copies, without provider reads."""

import asyncio
import json
import os
from collections import Counter

from propria_containerkit.preview import PinnedPreviewUnavailable
from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig

from server.studio.cell_vault import CellVault
from server.studio.live import with_password_file
from server.studio.placement import PlacementService


async def coverage(service, cell):
    """Count current associations separately from sidecars, histories and copies."""
    vault = await asyncio.to_thread(CellVault, service.workspace, cell)
    counts = Counter()
    cursor = ""
    while True:
        page = await service.placement_status(container_id=cell, after=cursor)
        if page["membership_revision"] != vault.revision:
            raise RuntimeError("Cell membership changed during inventory")
        for item in page["files"]:
            if not item["placed"]:
                counts["recovery" if item["recovery_required"] else "unplaced"] += 1
                continue
            try:
                vault.resolve(item["location"], [item["association_id"]], item["package_id"])
            except PinnedPreviewUnavailable:
                counts["without_matching_receipt"] += 1
            else:
                counts["with_matching_receipt"] += 1
        cursor = page["next_cursor"]
        if not cursor:
            return counts


async def main():
    env = with_password_file(os.environ)
    ws = SurrealWorkspace(WorkspaceConfig.load(env))
    ws.connect()
    try:
        service = PlacementService(ws, env)
        total = Counter()
        for head in ws.list_created_containers():
            cell = head["container_id"]
            counts = await coverage(service, cell)
            total.update(counts)
            print(json.dumps({"cell": cell, "members": counts}), flush=True)
        print(json.dumps({"total": total}), flush=True)
    finally:
        ws.close()


if __name__ == "__main__":
    asyncio.run(main())
