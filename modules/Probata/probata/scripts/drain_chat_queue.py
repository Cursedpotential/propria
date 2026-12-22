"""Drain an owner's private JSONL manifest through the existing Workbench API.

Each line is a ConversationExtractionInput or {"extraction_run_id": "..."}.
Keep the manifest and receipt file outside Git. Resume with the same files.
Use --submit only for approved new inputs. Use a new journal for a new recipe.
"""
import argparse
import asyncio
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

import httpx


def valid(run):
    return isinstance(run, str) and re.fullmatch(r"chat-conversation-[0-9a-f]{64}", run)


async def drain(args):
    endpoint = args.workbench.rstrip("/") + "/v1/extraction/conversations"
    journal = args.receipts
    if journal.resolve() == args.manifest.resolve():
        raise SystemExit('Use a separate receipt file')
    saved = json.loads(journal.read_text(encoding="utf8")) if journal.exists() else {}
    jobs = {}
    for number, line in enumerate(args.manifest.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        body = json.loads(line)
        fingerprint = hashlib.sha256(json.dumps([endpoint, body], sort_keys=True).encode()).hexdigest()
        run = saved.get(fingerprint, body.get("extraction_run_id"))
        if fingerprint in saved and run is None:
            raise SystemExit(f"Check ambiguous submission at line {number} before resuming")
        if run is not None:
            if not valid(run):
                raise SystemExit(f"Invalid run at line {number}")
        elif not args.submit or not body.get("citation") or not body.get("mode_id"):
            raise SystemExit(f"Line {number} needs a saved run or --submit with citation and mode_id")
        jobs.setdefault(run or fingerprint, (number, fingerprint, body, run))

    def record(key, run):
        saved[key] = run
        with tempfile.NamedTemporaryFile("w", dir=journal.parent, delete=False, encoding="utf8") as out:
            tmp = Path(out.name)
            json.dump(saved, out)
            out.flush()
            os.fsync(out.fileno())
        tmp.replace(journal)

    pending = iter(jobs.values())
    failures = 0
    async with httpx.AsyncClient(timeout=120, trust_env=False) as client:
        async def feed():
            nonlocal failures
            for number, key, body, run in pending:
                try:
                    if not run:
                        record(key, None)
                        response = await client.post(endpoint, json=body)
                        response.raise_for_status()
                        run = response.json()["extraction_run_id"]
                        if not valid(run):
                            raise ValueError("invalid receipt")
                    if saved.get(key) != run:
                        record(key, run)
                    delay = 2
                    while True:
                        response = await client.get(f"{endpoint}/{run}")
                        response.raise_for_status()
                        state = response.json()
                        if state["extraction_run_id"] != run:
                            raise ValueError("receipt mismatch")
                        if state["state"] != "running":
                            break
                        await asyncio.sleep(delay)
                        delay = min(delay * 2, 15)
                    ok = (state["state"] == "completed" and not state["failed"]
                          and state["completed"] == state["windows"] > 0)
                    failures += int(not ok)
                    print(number, "complete" if ok else "incomplete", state["completed"],
                          "of", state["windows"], "candidates", state["candidates"], flush=True)
                except (httpx.HTTPError, ValueError, KeyError) as exc:
                    # An ambiguous POST may already have reached Temporal. Never retry it blindly.
                    failures += 1
                    print(number, type(exc).__name__, "check Workbench before resuming", flush=True)
                    return

        await asyncio.gather(feed(), feed())
    return int(bool(failures))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbench")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("receipts", type=Path)
    parser.add_argument("--submit", action="store_true")
    raise SystemExit(asyncio.run(drain(parser.parse_args())))
