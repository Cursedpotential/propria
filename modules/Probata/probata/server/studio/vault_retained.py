"""Restore retained SMS media from the verified vault XML without importing messages."""

import asyncio
import hashlib
import json
import os
from contextlib import aclosing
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


async def payload_chunks(payload, fields):
    size = fields["size"]
    if isinstance(payload, bytes):
        yield payload
        return
    digest = hashlib.sha256()
    remaining = size
    while remaining:
        chunk = await payload.readexactly(min(remaining, 65536))
        remaining -= len(chunk)
        digest.update(chunk)
        yield chunk
    if digest.hexdigest() != fields["sha256"]:
        raise ValueError("Attachment stream digest mismatch")


async def publish_parts(vault, data, frames, record, concurrency, repair_operation):
    """One directory listing and one commit lookup per group. Journal every path."""
    active = []
    for fields, payload in frames:
        op = fields["operation"]
        prior = data["latest"].get(op)
        if prior and (prior["library"] != vault.library or any(prior[k] != v for k, v in fields.items())):
            raise ValueError("Changed retained attachment identity")
        if op in data["verified"]:
            async for _ in payload_chunks(payload, fields):
                pass
            continue
        if prior and prior["event"] not in ("transfer intent", "failed"):
            raise ValueError("Invalid retained attachment state")
        active.append((vault._path(fields["path"]), fields, payload))
    if not active:
        return

    intents = [fields for _, fields, _ in active
               if data["latest"].get(fields["operation"], {}).get("event") != "transfer intent"]
    if intents:
        await record("transfer intent", intents)
    groups = {}
    for item in active:
        groups.setdefault(item[0].parent, []).append(item)
    for entries in groups.values():
        await upload_directory(vault, entries, repair_operation)
    commit = (await vault.api())["head_commit_id"]

    async def verify(fields):
        if await vault.checksum(fields["path"], commit) != (fields["sha256"], fields["size"]):
            raise ValueError("Attachment revision mismatch")

    for offset in range(0, len(active), concurrency):
        async with asyncio.TaskGroup() as tasks:
            for _, fields, _ in active[offset:offset + concurrency]:
                tasks.create_task(verify(fields))
    await record("verified copy", [dict(fields, commit=commit) for _, fields, _ in active])
    print("Retained attachments verified", len(active), flush=True)


async def upload_directory(vault, active, repair_operation):
    names = await vault.directory_names(active[0][0])
    uploads = []
    for target, fields, payload in active:
        chunks = payload_chunks(payload, fields)
        if fields["operation"] == repair_operation:
            if target.name not in names or not isinstance(payload, bytes):
                raise ValueError("Repair requires the reviewed staged file and buffered source")
            commit = (await vault.api())["head_commit_id"]
            async with vault.read(fields["path"], commit) as response:
                end = 0
                async for chunk in response.aiter_bytes():
                    offset, end = end, end + len(chunk)
                    expected = payload[offset:end]
                    if end == fields["size"] + 1:
                        expected += b"\r"
                    if chunk != expected:
                        raise ValueError("Staged repair bytes differ from the reviewed trailing CR")
                if end != fields["size"] + 1:
                    raise ValueError("Staged repair length changed")
            if (await vault.api())["head_commit_id"] != commit:
                raise ValueError("Vault head changed during staged repair")
            print("Repairing staged attachment", repair_operation, "from", commit, flush=True)
            await vault.upload(target, chunks, fields["size"], replace=True)
            print("Replaced invalid staged attachment", repair_operation, "from", commit, flush=True)
        elif target.name in names:
            async for _ in chunks:
                pass
        else:
            uploads.append((target, chunks, fields["size"]))
    if uploads:
        await vault.upload_many(uploads)


async def recover(vault, data, record, concurrency, *, repair_operation=None):
    original, expected = retained_plan(data, vault.library)
    if repair_operation:
        intent = data["latest"].get(repair_operation, {})
        if (intent.get("event") != "transfer intent" or repair_operation in data["verified"]
                or not any(f["operation"] == repair_operation for f in expected.values())):
            raise ValueError("Repair requires an unverified retained attachment intent")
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
            stream = vault.revision_blocks(original["path"], original["commit"], original["size"],
                                           concurrency=concurrency, limit=window)
            async with aclosing(stream):
                async for buf in stream:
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

    async def receive():
        pending = dict(expected)
        batch = []
        buffered = 0

        async def flush():
            if batch:
                await publish_parts(vault, data, batch, record, concurrency, repair_operation)
                batch.clear()

        while True:
            frame = json.loads(await process.stdout.readline())
            if frame["kind"] == "summary":
                break
            if frame["kind"] != "part":
                raise ValueError("Invalid retained media frame")
            fields = pending.pop(f'{frame["seq"]}:{frame["slot"]}')
            if (frame["bytes"], frame["sha256"]) != (fields["size"], fields["sha256"]):
                raise ValueError("Unexpected retained part")
            if buffered + fields["size"] > window:
                await flush()
                buffered = 0
            if fields["size"] > window:
                await publish_parts(vault, data, [(fields, process.stdout)], record, concurrency, repair_operation)
            else:
                payload = await process.stdout.readexactly(fields["size"])
                if hashlib.sha256(payload).hexdigest() != fields["sha256"]:
                    raise ValueError("Attachment stream digest mismatch")
                batch.append((fields, payload))
                buffered += len(payload)
                del payload
        await flush()
        count = sum(len(r["parts"]) for r in records.values())
        if (pending or frame["matched"] != len(records) or frame["decoded"] != len(expected)
                or frame["empty"] != count - len(expected)
                or frame["bytes"] != sum(f["size"] for f in expected.values())
                or await process.stdout.read(1)):
            raise ValueError("Incomplete retained media extraction")

    try:
        async with asyncio.TaskGroup() as group:
            group.create_task(send())
            group.create_task(receive())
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
