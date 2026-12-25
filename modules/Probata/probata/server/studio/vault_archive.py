"""Stream an explicitly approved ZIP to its sibling directory, with native readback."""
import asyncio
import hashlib
import stat
import tempfile
import zipfile
from collections import defaultdict
from pathlib import PurePosixPath

from propria_containerkit.workspace import digest_id


def archive_member_fields(original, name, size, sha256):
    archive = PurePosixPath(original["path"])
    parts = name.split("/")
    if (archive.suffix.lower() != ".zip" or not parts or any(p in {"", ".", ".."} for p in parts)
            or any(ord(c) < 32 or c in '\\"' for c in name)
            or any(p.casefold() in {".pack", ".cell"} for p in parts)):
        raise ValueError("Unsafe ZIP member path")
    path = str(archive.with_suffix("").joinpath(*parts))
    return {"operation": digest_id("archive-member", original["operation"], name), "source": None,
            "path": path, "archive_operation": original["operation"], "archive_member": name,
            "size": size, "sha256": sha256}


def archive_files(archive, original):
    """Validate all paths before publishing any derivative; retain the nested archive as a file."""
    paths = set()
    files = []
    for item in archive.infolist():
        if item.is_dir():
            continue
        if stat.S_ISLNK(item.external_attr >> 16):
            raise ValueError("ZIP contains a symbolic link")
        fields = archive_member_fields(original, item.filename, item.file_size, "")
        key = fields["path"].casefold()
        if key in paths:
            raise ValueError("ZIP contains colliding file paths")
        paths.add(key)
        files.append(item)
    if not files:
        raise ValueError("ZIP contains no regular files")
    for path in paths:
        if any(str(parent) in paths for parent in PurePosixPath(path).parents):
            raise ValueError("ZIP file conflicts with a directory")
    return files


def member_digest(archive, item):
    digest = hashlib.sha256()
    length = 0
    with archive.open(item) as stream:
        while part := stream.read(1024 * 1024):
            length += len(part)
            digest.update(part)
    if length != item.file_size:
        raise ValueError("Uncompressed length differs")
    return digest.hexdigest()


async def trailing_cr(vault, fields, commit):
    """Prove the staged object is exactly the expected bytes plus one multipart CR."""
    digest = hashlib.sha256()
    length = 0
    suffix = b""
    async with vault.read(fields["path"], commit) as response:
        async for chunk in response.aiter_bytes():
            prefix = chunk[:max(0, fields["size"] - length)]
            digest.update(prefix)
            suffix += chunk[len(prefix):]
            length += len(chunk)
            if length > fields["size"] + 1:
                return False
    return length == fields["size"] + 1 and suffix == b"\r" and digest.hexdigest() == fields["sha256"]


async def extract(vault, data, record_parts, concurrency, *, record_failure):
    original, = [row for row in data["verified"].values() if row.get("source")]
    with tempfile.TemporaryFile() as temporary:
        digest = hashlib.sha256()
        size = 0
        async with vault.read(original["path"], original["commit"]) as response:
            async for chunk in response.aiter_bytes():
                temporary.write(chunk)
                digest.update(chunk)
                size += len(chunk)
        if (size, digest.hexdigest()) != (original["size"], original["sha256"]):
            raise ValueError("Archive changed after verification")
        temporary.seek(0)
        with zipfile.ZipFile(temporary) as archive:
            members = archive_files(archive, original)
            groups = defaultdict(list)
            for item in members:
                fields = archive_member_fields(original, item.filename, item.file_size, "")
                groups[str(PurePosixPath(fields["path"]).parent)].append(item)
            expected = set()
            slots = asyncio.Semaphore(concurrency)
            for items in groups.values():
                for start in range(0, len(items), 32):
                    batch = items[start:start + 32]
                    intents, work = [], []
                    for item in batch:
                        fields = archive_member_fields(original, item.filename, item.file_size,
                                                       member_digest(archive, item))
                        op = fields["operation"]
                        expected.add(op)
                        prior = data["latest"].get(op)
                        if prior and any(prior.get(k) != v for k, v in fields.items()):
                            raise ValueError("Archive member differs from earlier intent")
                        if op in data["verified"] or (prior and prior["event"] == "failed"):
                            continue
                        if not prior:
                            intents.append(fields)
                        work.append((item, fields))
                    if intents:
                        await record_parts("transfer intent", intents)
                    async def chunks(item):
                        with archive.open(item) as stream:
                            while part := stream.read(1024 * 1024):
                                yield part
                    if not work:
                        continue
                    paths = [(vault._path(fields["path"]), item, fields) for item, fields in work]
                    existing = await vault.directory_names(paths[0][0])
                    uploads = [(path, chunks(item), fields["size"]) for path, item, fields in paths
                               if path.name not in existing]
                    if uploads:
                        await vault.upload_many(uploads)
                    head = (await vault.api())["head_commit_id"]
                    async def verify(item, fields):
                        async with slots:
                            actual = await vault.checksum(fields["path"], head)
                            return item, fields, actual

                    results = await asyncio.gather(*(verify(item, fields) for item, fields in work))
                    verified = []
                    for item, fields, actual in results:
                        expected_pin = (fields["sha256"], fields["size"])
                        if actual == expected_pin:
                            verified.append(fields | {"commit": head})
                            continue
                        # Only an exact trailing multipart CR is safe to repair automatically.
                        # Do not overwrite a verified member or an unrelated staged payload.
                        observed = dict(commit=head, sha256=actual[0], size=actual[1])
                        if actual[1] == fields["size"] + 1 and await trailing_cr(vault, fields, head):
                            current = (await vault.api())["head_commit_id"]
                            if await vault.checksum(fields["path"], current) == actual:
                                await vault.upload(vault._path(fields["path"]), chunks(item), fields["size"], replace=True)
                                repaired = (await vault.api())["head_commit_id"]
                                actual = await vault.checksum(fields["path"], repaired)
                                if actual == expected_pin:
                                    verified.append(fields | {"commit": repaired, "repair_from": observed})
                                    continue
                                observed = dict(commit=repaired, sha256=actual[0], size=actual[1])
                        await record_failure("failed", **fields, error="Extracted member readback differs",
                                             observed=observed)
                        print(fields["operation"], "archive member skipped: readback mismatch", flush=True)
                    if verified:
                        await record_parts("verified copy", verified)
            return expected
