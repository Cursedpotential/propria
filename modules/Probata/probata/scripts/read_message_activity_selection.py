"""Read a previously approved native-message manifest through Workbench's reader.

Run only on the authorized data-local runtime. Output is an in-memory pipe
to the offline extraction process; never log or transmit selected bodies.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
from pathlib import Path

PIN_FIELDS = ("record", "version", "location", "member", "position")


def load_manifest(path: Path, expected_sha256: str, expected_count: int) -> list[dict]:
    """Verify the explicit, previously approved selector manifest bytes."""
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected_sha256:
        raise ValueError("Approved manifest digest changed")
    pins = json.loads(data)
    if expected_count <= 0 or not isinstance(pins, list) or len(pins) != expected_count:
        raise ValueError("Approved manifest count changed")
    ids = set()
    for pin in pins:
        if not isinstance(pin, dict) or not isinstance(pin.get("id"), str) or not pin["id"]:
            raise ValueError("Expected explicit message ID")
        if pin["id"] in ids:
            raise ValueError("Duplicate approved message ID")
        ids.add(pin["id"])
        if not re.fullmatch(r"[a-f0-9]{64}", pin.get("body_sha256", "")):
            raise ValueError("Expected approved body SHA-256")
        if not isinstance(pin.get("source"), dict) or not all(pin["source"].get(k)
                for k in ("record", "version", "location")):
            raise ValueError("Expected original record, version and location pins")
        if not isinstance(pin.get("direction"), str) or not pin["direction"]:
            raise ValueError("Expected approved direction")
    return pins


def verify_selected(pins: list[dict], rows: list[dict]) -> dict:
    """Reject changed or absent sources individually; preserve unrelated selections."""
    by_id = {row["id"]: row for row in rows}
    if len(by_id) != len(rows) or set(by_id) - {pin["id"] for pin in pins}:
        raise ValueError("Unexpected source selection")
    accepted, failures = [], []
    for pin in pins:
        row = by_id.get(pin["id"])
        valid = (row is not None and isinstance(row.get("body"), str)
                 and hashlib.sha256(row["body"].encode("utf-8")).hexdigest() == pin["body_sha256"]
                 and row.get("direction") == pin["direction"]
                 and isinstance(row.get("source"), dict)
                 and all(row.get("source", {}).get(key) == pin["source"].get(key)
                         for key in PIN_FIELDS))
        if valid:
            accepted.append(row)
        else:
            failures.append({
                "message_id": pin["id"], "source": pin["source"],
                "body_sha256": pin["body_sha256"],
                "reason": "source_unavailable" if row is None else "source_pin_mismatch",
            })
    return {"rows": accepted, "source_failures": failures}


async def read_selection(pins: list[dict]) -> dict:
    """Use the exact shared projection; no ad-hoc database or filesystem reader."""
    from server.api.sms_routes import (
        NORMALIZED_MESSAGE_TABLE, NORMALIZED_TIMELINE_COLUMNS, _sql, _timeline_items,
    )

    ids = [pin["id"] for pin in pins]
    if any(not value.startswith(f"{NORMALIZED_MESSAGE_TABLE}:") for value in ids):
        raise ValueError("Only normalized message selectors are supported")
    rows, = await _sql(
        f"SELECT {NORMALIZED_TIMELINE_COLUMNS} FROM $ids.map(|$id| type::record($id))",
        ids=ids,
    )
    return verify_selected(pins, _timeline_items(rows, NORMALIZED_MESSAGE_TABLE))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--expected-count", required=True, type=int)
    args = parser.parse_args()
    pins = load_manifest(args.manifest, args.manifest_sha256, args.expected_count)
    try:
        outcome = asyncio.run(read_selection(pins))
    except Exception:
        # Do not render a backend exception containing message text or credentials.
        outcome = {"rows": [], "source_failures": [
            {"message_id": pin["id"], "source": pin["source"], "body_sha256": pin["body_sha256"],
             "reason": "source_lookup_failed"} for pin in pins]}
    print(json.dumps(outcome, ensure_ascii=True, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
