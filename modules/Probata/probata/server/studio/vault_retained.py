"""Restore retained SMS media from the verified vault XML without importing messages."""

import asyncio
import hashlib
import json
import os
from pathlib import PurePosixPath

from propria_containerkit.workspace import digest_id


def retained_plan(data, library):
    selection = data["retained_sms"]
    src = selection["source"]
    if (any(selection[k] != data[k] for k in ("cell", "package", "membership_revision"))
            or data["items"].get(src["key"]) != src):
        raise ValueError("Retained parts do not match this Package version")
    original, = [row for row in data["verified"].values()
                 if row["source"] == src and row["library"] == library]
    if not original["path"].lower().endswith(".xml") or not src.get("sha256") == original["sha256"]:
        raise ValueError("Retained parts require a verified XML digest")
    root = PurePosixPath(original["path"]).parent
    expected = {}
    paths = set()
    for seq, entry in selection["records"].items():
        for part in entry["parts"]:
            if part.get("missing"):
                continue
            pair = f'{seq}:{part["slot"]}'
            relative = selection["paths"][pair]
            path = root / relative
            sequence, slot, _ = path.name.split("_", 2)
            if (not relative.startswith("attachments/") or str(path) != f"{root}/{relative}"
                    or ".." in path.parts or path in paths or pair in expected
                    or (int(sequence), int(slot)) != (int(seq), part["slot"])):
                raise ValueError("Invalid retained attachment path")
            paths.add(path)
            op = digest_id("retained", original["operation"], selection["run_id"], str(path),
                           entry["record_hash"], part["sha256"])
            expected[pair] = dict(operation=op, path=str(path), size=part["bytes"],
                                  source=None, sha256=part["sha256"], xml_operation=original["operation"],
                                  record_hash=entry["record_hash"], run_id=selection["run_id"])
    if expected.keys() != selection["paths"].keys():
        raise ValueError("Incomplete retained attachment mapping")
    return original, expected


async def publish_part(vault, data, reader, fields, record):
    op = fields["operation"]
    prior = data["latest"].get(op)
    if prior and (prior["library"] != vault.library or any(prior[k] != v for k, v in fields.items())):
        raise ValueError("Changed retained attachment identity")
    target = vault._path(fields["path"])
    size = fields["size"]
    digest = hashlib.sha256()

    async def chunks():
        remaining = size
        while remaining:
            chunk = await reader.readexactly(min(remaining, 65536))
            remaining -= len(chunk)
            digest.update(chunk)
            yield chunk

    if not prior or prior["event"] == "failed":
        await record("transfer intent", **fields)
    elif prior["event"] not in ("transfer intent", "verified copy"):
        raise ValueError("Invalid retained attachment state")
    if op in data["verified"] or await vault.prepare(target):
        async for _ in chunks():
            pass
    else:
        await vault.upload(target, chunks(), size)
    if digest.hexdigest() != fields["sha256"]:
        raise ValueError("Attachment stream digest mismatch")
    if op not in data["verified"]:
        commit = (await vault.api())["head_commit_id"]
        if await vault.checksum(target, commit) != (fields["sha256"], size):
            raise ValueError("Attachment revision mismatch")
        await record("verified copy", commit=commit, **fields)


async def read_window(vault, original, start, end):
    """Release the HTTP stream before SBV backpressure, without caching a response body."""
    size = original["size"]
    length = end - start + 1
    buf = bytearray()
    async with vault.read(original["path"], original["commit"], f"bytes={start}-{end}") as response:
        if response.headers.get("content-range") != f"bytes {start}-{end}/{size}":
            raise ValueError("Unexpected XML range")
        async for piece in response.aiter_bytes():
            if len(buf) + len(piece) > length:
                raise ValueError("Oversized XML range")
            buf.extend(piece)
    if len(buf) != length:
        raise ValueError("Short XML range")
    return buf


async def recover(vault, data, record, concurrency):
    original, expected = retained_plan(data, vault.library)
    records = data["retained_sms"]["records"]
    if not records:
        return
    window = int(os.environ["PROPRIA_VAULT_RANGE_BYTES"])
    if window <= 0:
        raise ValueError("Vault range size must be positive")
    process = await asyncio.create_subprocess_exec(
        os.environ["PROPRIA_SBV_RETAINED_COMMAND"], "-emit",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)

    async def send():
        try:
            process.stdin.write(json.dumps(records, separators=(",", ":")).encode() + b"\n")
            await process.stdin.drain()
            digest = hashlib.sha256()
            # Close each HTTP response before SBV can block on an attachment upload.
            size = original["size"]
            for start in range(0, size, window):
                end = min(start + window, size) - 1
                buf = await read_window(vault, original, start, end)
                digest.update(buf)
                _, block = process.stdin.transport.get_write_buffer_limits()
                for offset in range(0, len(buf), block):
                    process.stdin.write(memoryview(buf)[offset:offset + block])
                    await process.stdin.drain()
                del buf
            if digest.hexdigest() != original["sha256"]:
                raise ValueError("XML changed during attachment recovery")
        finally:
            process.stdin.close()

    async def receive(group):
        pending = dict(expected)
        slots = asyncio.Semaphore(concurrency)

        async def publish(fields, payload):
            try:
                await publish_part(vault, data, payload, fields, record)
            finally:
                slots.release()
        while True:
            frame = json.loads(await process.stdout.readline())
            if frame["kind"] == "summary":
                break
            if frame["kind"] != "part":
                raise ValueError("Invalid retained media frame")
            fields = pending.pop(f'{frame["seq"]}:{frame["slot"]}')
            if (frame["bytes"], frame["sha256"]) != (fields["size"], fields["sha256"]):
                raise ValueError("Unexpected retained part")
            await slots.acquire()
            if fields["size"] > window or concurrency == 1:
                # Large frames stay on the pipe. Finish them before reading another header.
                await publish(fields, process.stdout)
            else:
                payload = asyncio.StreamReader()
                payload.feed_data(await process.stdout.readexactly(fields["size"]))
                payload.feed_eof()
                group.create_task(publish(fields, payload))
                del payload
        count = sum(len(r["parts"]) for r in records.values())
        if (pending or frame["matched"] != len(records) or frame["decoded"] != len(expected)
                or frame["empty"] != count - len(expected)
                or frame["bytes"] != sum(f["size"] for f in expected.values())
                or await process.stdout.read(1)):
            raise ValueError("Incomplete retained media extraction")

    try:
        async with asyncio.TaskGroup() as group:
            group.create_task(send())
            group.create_task(receive(group))
        if await process.wait():
            raise ValueError("SBV retained extraction failed")
    finally:
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            while await process.stdout.read(65536):
                pass
            await process.wait()
