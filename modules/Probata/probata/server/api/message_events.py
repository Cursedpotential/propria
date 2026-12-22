"""Read selected SMS events and optionally append per-message attempt receipts."""
import asyncio
import json
import os
from uuid import uuid4

from server.analysis.message_events import RECIPE, extract_message_events


async def selected_messages(ids: list[str]) -> list[dict]:
    """Read a selected set directly from the same versioned SMS projection as Workbench."""
    from server.api.sms_routes import NORMALIZED_TIMELINE_COLUMNS, _sql, _timeline_items

    if not ids or any(not isinstance(key, str) or not key.startswith("message:") for key in ids):
        raise ValueError("Expected normalized message IDs")
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate message selector")
    rows, = await _sql(
        f"SELECT {NORMALIZED_TIMELINE_COLUMNS} FROM $ids.map(|$id| type::record($id))",
        ids=ids,
    )
    by_id = {r["id"]: r for r in _timeline_items(rows)}
    if set(by_id) != set(ids):
        raise ValueError("A selected message is unavailable")
    return [by_id[key] for key in ids]


async def read_message_events(ids: list[str], *, provider: str, model: str, structured: bool = False,
                              ledger=None) -> list[dict]:
    attempt = uuid4().hex
    rows = []
    records = {}
    outcome = "unavailable"
    try:
        rows = await selected_messages(ids)
        eligible = [r for r in rows if (r.get("body") or "").strip()]
        outcome = "provider_error"
        results = await asyncio.to_thread(extract_message_events, eligible, provider=provider,
                                          model=model, structured=structured)
        records = {r["message_id"]: r for r in results}
        return results
    except TimeoutError:
        outcome = "timeout"
        raise
    except ValueError as exc:
        outcome = {"Invalid message event output": "malformed",
                   "Incomplete or repeated message result": "incomplete",
                   "A selected message is unavailable": "unavailable"}.get(str(exc), "rejected")
        raise
    finally:
        if ledger is not None:
            by_id = {row["id"]: row for row in rows}
            for index, key in enumerate(ids):
                row = by_id.get(key, {})
                record = records.get(key)
                state = outcome
                if record is not None:
                    state = "success" if record["events"] or record["mentions"] else "empty"
                elif row and not (row.get("body") or "").strip():
                    state = "skipped"
                ledger.write(json.dumps({"attempt": attempt, "position": index, "message_id": key,
                                         "source": row.get("source"), "thread": row.get("thread"),
                                         "said_at": row.get("date"), "recipe": RECIPE, "provider": provider,
                                         "model": model, "structured": structured, "outcome": state,
                                         "result": record}) + "\n")
            ledger.flush()
            os.fsync(ledger.fileno())


async def _main():
    """Read one JSON array of IDs per line, write one checked result per line, never modify evidence."""
    import argparse
    import sys

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--structured", action="store_true", help="Request provider JSON schema enforcement")
    parser.add_argument("--ledger", help="Private append-only JSONL path for results and failed attempts")
    args = parser.parse_args()
    from contextlib import nullcontext

    with (open(args.ledger, "a", encoding="utf-8") if args.ledger else nullcontext()) as ledger:
        await _run(sys.stdin, args, ledger)


async def _run(lines, args, ledger):
    for line in lines:
        ids = json.loads(line)
        if not isinstance(ids, list):
            raise ValueError("Expected an array of message IDs")
        records = await read_message_events(ids, provider=args.provider, model=args.model,
                                            structured=args.structured, ledger=ledger)
        print(json.dumps(records, ensure_ascii=True), flush=True)


if __name__ == "__main__":
    asyncio.run(_main())
