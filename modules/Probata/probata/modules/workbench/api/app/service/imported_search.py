"""Search conversation chunks and read previews waiting for review.

Byline: Codex · GPT-6.1-Sol · 2026-10-05.
Provenance: behavior-preserving split of the 2026-10-02 Imported read facade.

The facade owns shared cache, configuration and upstream injection seams.
Inputs/outputs remain the existing Imported read contract; no writes occur here.
"""

from __future__ import annotations

import asyncio
import re
from typing import Any

from app.service import imported


async def review_queue() -> dict[str, Any]:
    """Previews waiting for a decision. Read-only: the decision itself is the existing Review route."""
    matter = imported.live_matter()
    people = await asyncio.to_thread(imported._people)
    rows = await asyncio.to_thread(imported.pg.review_queue, matter)
    items = []
    for row in rows:
        desc = imported.describe_export(row["export_key"], people)
        conv = row["conv"]
        items.append({
            "preview_handle": row["preview_handle"],
            "title": imported._pretty_phone(conv) if re.fullmatch(r"\d{10}", conv) else conv,
            "file_name": desc["file_name"], "format": desc["format"], "device": desc["device"], "owner": desc["owner"],
            "records": row["records"], "waiting_since": imported._iso(row["waiting_since"]),
        })
    return {"items": items, "total": len(items)}
