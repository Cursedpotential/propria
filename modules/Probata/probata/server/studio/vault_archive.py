"""Stream an explicitly approved ZIP to its sibling directory, with native readback."""
import asyncio
import hashlib
import re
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
    if data.get("archive_members"):
        return await extract_selected(vault, data, original, record_parts, record_failure)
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


def validate_selection(scope):
    """Canonical exact member selection, independently validated at preview and extraction."""
    if not scope:
        raise ValueError("Select at least one archive member")
    paths = set()
    for row in scope:
        name = row["member"]
        if (type(row["size"]) is not int or row["size"] < 0
                or not re.fullmatch("[0-9a-f]{64}", row["sha256"])
                or not re.fullmatch("[0-9a-f]{8}", row["crc32"])):
            raise ValueError("Archive selection needs exact size, CRC and SHA256")
        archive_member_fields({"path": "/archive.zip", "operation": ""}, name, row["size"], row["sha256"])
        key = name.casefold()
        if key in paths:
            raise ValueError("Archive selection contains duplicate or colliding members")
        paths.add(key)
    if any(str(parent) in paths for p in paths for parent in PurePosixPath(p).parents):
        raise ValueError("Archive selection contains a file-directory collision")
    return sorted(scope, key=lambda row: row["member"])


def selected_members(archive, scope):
    """Resolve only explicit entries; reject ambiguous names, symlinks and conflicting ancestors."""
    result = {}
    entries = archive.infolist()
    for row in scope:
        name = row["member"]
        key = name.casefold()
        matched = [info for info in entries if info.filename.rstrip("/").casefold() == key]
        if len(matched) != 1:
            raise ValueError("Selected archive member is missing or ambiguous")
        info = matched[0]
        if (info.filename != name or info.is_dir() or stat.S_ISLNK(info.external_attr >> 16)
                or info.file_size != row["size"] or f"{info.CRC:08x}" != row["crc32"]):
            raise ValueError("Selected archive member metadata differs")
        ancestors = {str(parent) for parent in PurePosixPath(key).parents}
        if any(not item.is_dir() and (item.filename.casefold() in ancestors
                                     or item.filename.casefold().startswith(key + "/"))
               for item in entries):
            raise ValueError("Selected archive path conflicts with another entry")
        result[name] = info
    return result


async def extract_selected(vault, data, original, record_parts, record_failure):
    """Read the verified ZIP central directory and selected members by bounded pinned ranges."""
    from casebible_index.archive_members import RangedFile

    loop = asyncio.get_running_loop()
    scope = validate_selection(data["archive_members"])
    expected = set()

    async def range_read(start, length):
        result = bytearray()
        end = start + length
        for offset in range(start, end, 1024 * 1024):
            last = min(end, offset + 1024 * 1024) - 1
            async with vault.read(original["path"], original["commit"],
                                  byte_range=f"bytes={offset}-{last}") as response:
                if response.headers.get("content-range") != f"bytes {offset}-{last}/{original['size']}":
                    raise ValueError("Archive range identity differs")
                piece = await response.aread()
            if len(piece) != last - offset + 1:
                raise ValueError("Archive range length differs")
            result.extend(piece)
        return bytes(result)

    class PinnedArchive(RangedFile):
        def _get_range(self, start, length):
            return asyncio.run_coroutine_threadsafe(range_read(start, length), loop).result()

    def open_archive():
        stream = PinnedArchive(original["size"])
        try:
            archive = zipfile.ZipFile(stream)
        except BaseException:
            stream.close()
            raise
        return stream, archive

    # Reuse one central-directory reader; only member payload is temporarily spooled.
    stream, archive = await asyncio.to_thread(open_archive)
    try:
        for row in scope:
            fields = archive_member_fields(original, row["member"], row["size"], row["sha256"])
            fields["archive_crc32"] = row["crc32"]
            op = fields["operation"]
            expected.add(op)
            prior = data["latest"].get(op)
            if prior and any(prior.get(k) != v for k, v in fields.items()):
                raise ValueError("Archive member differs from earlier intent")
            if op in data["verified"] or (prior and prior["event"] == "failed"):
                continue
            if not prior:
                await record_parts("transfer intent", [fields])
            observed = {}
            with tempfile.SpooledTemporaryFile(max_size=1024 * 1024) as selected:
                def spool():
                    info = selected_members(archive, [row])[row["member"]]
                    digest = hashlib.sha256()
                    size = 0
                    with archive.open(info) as part:
                        while chunk := part.read(1024 * 1024):
                            size += len(chunk)
                            if size > fields["size"]:
                                raise ValueError("Selected member exceeds approved size")
                            digest.update(chunk)
                            selected.write(chunk)
                    if (digest.hexdigest(), size) != (fields["sha256"], fields["size"]):
                        raise ValueError("Selected member bytes differ from approved checksum")

                async def chunks():
                    selected.seek(0)
                    while chunk := selected.read(1024 * 1024):
                        yield chunk

                try:
                    await asyncio.to_thread(spool)
                    target = vault._path(fields["path"])
                    if not await vault.prepare(target):
                        await vault.upload(target, chunks(), fields["size"])
                    head = (await vault.api())["head_commit_id"]
                    actual = await vault.checksum(fields["path"], head)
                    observed = dict(commit=head, sha256=actual[0], size=actual[1])
                    if actual != (fields["sha256"], fields["size"]):
                        raise ValueError("Extracted member readback differs")
                except (ValueError, zipfile.BadZipFile, RuntimeError) as exc:
                    await record_failure("failed", **fields, error=str(exc), observed=observed)
                    continue
                await record_parts("verified copy", [fields | {"commit": head}])
    finally:
        archive.close()
        stream.close()
    return expected


def archive_processing_lineage(move, derivative):
    """Bind an exact selected derivative to its verified retained provider original."""
    if move.get("placement_mode") != "copy_retained" or derivative.get("role") != "derivative":
        raise ValueError("Processing requires a retained archive derivative")
    if derivative.get("association_ids") or not re.fullmatch("[0-9a-f]{8}", derivative.get("archive_crc32") or ""):
        raise ValueError("Derivative is not a selected verified archive member")
    originals = [row for row in move["members"] if row.get("operation") == derivative.get("archive_operation")]
    if len(originals) != 1:
        raise ValueError("Archive derivative original is absent")
    original, = originals
    source = original.get("provider_source") or {}
    if (original.get("role") != "original" or not original.get("association_ids")
            or source.get("storage_scheme") != "gdrive" or source.get("retain_source") is not True
            or source.get("size") != original["size"] or ":" not in (source.get("version") or "")
            or not source.get("bucket") or not source.get("key")
            or source.get("sha256") and source["sha256"] != original["sha256"]
            or source.get("provider_md5") != original.get("provider_md5")
            or source["version"] != original.get("provider_version")
            or not (re.fullmatch("[0-9a-f]{64}", source.get("sha256") or "")
                    or re.fullmatch("[0-9a-f]{32}", source.get("provider_md5") or ""))):
        raise ValueError("Retained provider original differs from approved pin")
    bound = archive_member_fields(original, derivative.get("archive_member") or "",
                                  derivative["size"], derivative["sha256"])
    if any(derivative.get(key) != bound[key] for key in ("operation", "path", "archive_operation", "archive_member")):
        raise ValueError("Derivative differs from selected original member")
    if (not re.fullmatch("[0-9a-f]{64}", derivative["sha256"]) or not derivative.get("commit")
            or type(derivative["size"]) is not int or derivative["size"] <= 0):
        raise ValueError("Derivative has no verified source digest or bytes")
    return {
        "archive_member_operation": derivative["operation"],
        "archive_member": derivative["archive_member"],
        "archive_crc32": derivative["archive_crc32"],
        "original": {k: original[k] for k in ("operation", "path", "commit", "size", "sha256", "provider_source")},
    }
