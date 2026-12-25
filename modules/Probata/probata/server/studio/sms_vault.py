"""File-host side of the SMS activities. Only control metadata crosses the tailnet."""

import asyncio
import fcntl
import hashlib
import json
import os
import sys
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from urllib.parse import quote

import httpx

from server.studio.seafile_client import VaultClient


def require(condition, message):
    if not condition:
        raise ValueError(message)


async def current_move(pin, *, studio=False, retained=False):
    base = os.environ["PROPRIA_WORKER_PLATFORM_URL"].rstrip("/")
    require(base.startswith("https://"), "Worker requires the private HTTPS Platform endpoint")
    cell, package = (quote(pin[k], safe="") for k in ("cell", "package"))
    token = Path(os.environ["PROPRIA_VAULT_WORKER_TOKEN_FILE"]).read_text().strip()
    async with httpx.AsyncClient(timeout=45, trust_env=False) as client:
        response = await client.get(f"{base}/v1/studio/cells/{cell}/packages/{package}/completed-move",
                                    params={"retained_sms": "true"} if retained else None,
                                    headers={"Authorization": "Bearer " + token})
        response.raise_for_status()
        move = response.json()
    require(move["contract"] == "studio.vault-move/v1" and move["event"] == "completed move"
            and all(move[k] == pin[k] for k in ("cell", "package", "operation", "membership_revision", "library"))
            and move["manifest"]["sha256"] == pin["manifest_sha256"], "Stale Cell move")
    if studio:
        return move
    require(move.get("backup_holder") == pin["holder"] and pin["holder"] in ("matt", "katrina"),
            "Cell holder changed")
    original, = [m for m in move["members"] if m["operation"] == pin["member_operation"]]
    root = PurePosixPath(move["manifest"]["path"]).parent.parent
    if pin.get("archive_lineage"):
        from server.studio.vault_archive import archive_processing_lineage

        require(pin["holder"] == "matt" and archive_processing_lineage(move, original) == pin["archive_lineage"]
                and all(original[k] == pin[k] for k in ("commit", "size", "sha256", "path"))
                and root in PurePosixPath(original["path"]).parents
                and ("/" + pin["key"]).endswith(str(original["path"])), "Archive member does not match Package")
        return move
    require(original.get("association_ids") and original["role"] == "original"
            and all(original[k] == pin[k] for k in ("commit", "size", "sha256", "path"))
            and root in PurePosixPath(original["path"]).parents
            and ("/" + pin["key"]).endswith(str(original["path"])), "Source does not match Package")
    return move


async def checked_bytes(vault, path, commit, expected=None):
    async with vault.read(path, commit) as response:
        data = await response.aread()
    if expected:
        require(len(data) == expected["size"] and hashlib.sha256(data).hexdigest() == expected["sha256"],
                "Package metadata digest mismatch")
    return data


async def read_source(vault, pin, out):
    digest = hashlib.sha256()
    count = 0
    async with vault.read(pin["path"], pin["commit"]) as response:
        async for chunk in response.aiter_bytes():
            count += len(chunk)
            require(count <= pin["size"], "Oversize source")
            digest.update(chunk)
            out.write(chunk)
    require(count == pin["size"] and digest.hexdigest() == pin["sha256"], "Wrong source revision")


@contextmanager
def exclusive(move):
    root = Path(os.environ["PROPRIA_VAULT_JOURNAL"])
    identity = hashlib.sha256((move["library"] + move["manifest"]["path"]).encode()).hexdigest()
    with (root / (identity + ".jsonl")).open("a+", encoding="utf8") as journal:
        fcntl.flock(journal.fileno(), fcntl.LOCK_EX)
        journal.seek(0)
        latest = None
        for line in journal:
            latest = json.loads(line)
        yield journal, latest


def record(journal, entry, event, **extra):
    row = dict(entry, event=event, time=datetime.now(timezone.utc).isoformat(), **extra)
    journal.write(json.dumps(row, separators=(",", ":")) + "\n")
    journal.flush()
    os.fsync(journal.fileno())


async def one(data):
    yield data


def derivative_operation(move, relative, digest):
    return hashlib.sha256(json.dumps([move["operation"], relative, digest]).encode()).hexdigest()


async def publish(vault, move, relative, source, size, digest):
    manifest = move["manifest"]
    root = PurePosixPath(manifest["path"]).parent.parent
    target = root / relative
    require(str(target) == f"{root}/{relative}" and ".." not in target.parts
            and (relative in {".PACK/threads.json", ".PACK/selected.json", ".PACK/attachments.json", ".PACK/lint.json"}
                 or relative.startswith("attachments/")), "Output outside approved Package paths")
    require(all(m["path"] != str(target) or m["role"] in ("metadata", "derivative")
                for m in move["members"]), "Original and dependency files are immutable")
    op = derivative_operation(move, relative, digest)
    entry = dict(operation=op, move=move["operation"], actor="sms-vault-worker",
                 library=vault.library, package=move["package"], cell=move["cell"],
                 path=str(target), size=size, sha256=digest)
    with exclusive(move) as (journal, last):
        head = (await vault.api())["head_commit_id"]
        raw = await checked_bytes(vault, manifest["path"], head)
        current_hash = hashlib.sha256(raw).hexdigest()
        data = json.loads(raw)
        files = {r["path"]: r for r in data.get("derivatives", [])}
        if last and last["move"] == move["operation"]:
            if last["event"] != "published":
                require(last["operation"] == op, "Previous derivative needs reconciliation")
                if last.get("manifest_digest") == current_hash and files.get(str(target), {}).get("operation") == op:
                    require(await vault.checksum(target, head) == (digest, size), "Changed derivative")
                    record(journal, entry, "published", manifest_digest=current_hash, manifest_commit=head)
                    return files[str(target)]["commit"]
                expected = last["before"]
            else:
                expected = last["manifest_digest"]
        else:
            expected = manifest["sha256"]
        require(current_hash == expected, "Package manifest changed outside this operation")
        old = files.get(str(target))
        if old and old.get("operation") == op:
            require(await vault.checksum(target, head) == (digest, size), "Changed derivative")
            return old["commit"]
        record(journal, entry, "intent", before=expected)
        exists = await vault.prepare(target)
        if exists and await vault.checksum(str(target), head) == (digest, size):
            saved = dict(path=str(target), commit=head, size=size, sha256=digest)
        else:
            require(not exists or relative.startswith(".PACK/"), "An attachment already has different bytes")
            # prepare() may have created the parent directory, advancing HEAD.
            latest = (await vault.api())["head_commit_id"]
            if latest != head:
                require(await checked_bytes(vault, manifest["path"], latest) == raw, "Package changed")
            saved = await vault.publish(target, source, size, expected_commit=latest)
        require(saved["sha256"] == digest and saved["size"] == size, "Derivative verification failed")
        files[str(target)] = dict(path=str(target), operation=op, commit=saved["commit"], size=size,
                                  sha256=digest, role="metadata" if relative.startswith(".PACK/") else "derivative")
        data["derivatives"] = [files[p] for p in sorted(files)]
        update = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()
        expected_update = hashlib.sha256(update).hexdigest()
        record(journal, entry, "verified derivative", before=expected, commit=saved["commit"],
               manifest_digest=expected_update)
        final = await vault.publish(manifest["path"], one(update), len(update), expected_commit=saved["commit"])
        require(final["sha256"] == expected_update, "Manifest verification failed")
        record(journal, entry, "published", manifest_digest=final["sha256"], manifest_commit=final["commit"])
        return saved["commit"]


async def inventory(vault, move, *, use_move_members=False):
    with exclusive(move) as (_, last):
        manifest = move["manifest"]
        if last and last["move"] == move["operation"]:
            require(last["event"] == "published", "Publication needs reconciliation")
            raw = await checked_bytes(vault, manifest["path"], last["manifest_commit"])
            require(hashlib.sha256(raw).hexdigest() == last["manifest_digest"], "Manifest changed")
            derivatives = json.loads(raw).get("derivatives", [])
        elif use_move_members:
            # The completed move already enumerates the verified manifest's members.
            derivatives = []
        else:
            raw = await checked_bytes(vault, manifest["path"], manifest["commit"], manifest)
            derivatives = json.loads(raw).get("derivatives", [])
        return {member["path"]: member for member in [*move["members"], *derivatives]}


async def retained_media(vault, move):
    """Only the local SMS activity receives the private attachment paths and hashes."""
    from server.studio.vault_tree import check_tree

    info = move["retained_sms"]
    manifest = move["manifest"]
    root = PurePosixPath(manifest["path"]).parent.parent
    data = json.loads(await checked_bytes(vault, manifest["path"], manifest["commit"], manifest))
    require(data["container_id"] == move["cell"] and data["package_id"] == move["package"],
            "Manifest belongs to another Package")
    entries = data["files"] + data["derivatives"]
    items = {m["path"]: m for m in entries}
    require(len(items) == len(entries), "Duplicate Package path")
    selected = [m for m in move["members"] if m["operation"] in info["hashes"]]
    require(selected and len(selected) == len(info["hashes"]), "Invalid attachment receipt")
    original, = [m for m in move["members"] if m["role"] == "original"]
    for item in [original, *selected]:
        stored = items[item["path"]]
        require(all(stored[k] == item[k] for k in ("operation", "commit", "size", "sha256")),
                "Published inventory changed")
    head = (await vault.api())["head_commit_id"]
    # vault_retire.finish checked every individual revision against this one
    # commit before retiring originals. Compare that verified snapshot with
    # today's head, sharing directory reads across all the attachment paths.
    snapshot = [dict(m, commit=move["commit"]) for m in selected]
    check_tree(vault.library, head, [manifest, original, *snapshot])
    return {"run_id": info["run_id"], "folder": root.name + "/",
            "parts": [[str(PurePosixPath(m["path"]).relative_to(root)), info["hashes"][m["operation"]],
                       m["sha256"], m["size"]] for m in selected]}


async def metadata(vault, move, name):
    require(name in ("threads.json", "lint.json"), "Invalid metadata request")
    path = str(PurePosixPath(move["manifest"]["path"]).parent / name)
    found = (await inventory(vault, move)).get(path)
    if not found:
        return None
    require(found["size"] < 1_750_000, "Metadata exceeds single workflow result")
    return json.loads(await checked_bytes(vault, path, found["commit"], found))


async def signed_member(vault, item):
    from server.studio.vault_links import link_cipher, transfer_path

    path = str(vault._path(item["path"]))
    link = await vault.api("file/revision/", p=path, commit_id=item["commit"])
    return link_cipher().encrypt(transfer_path(vault.transfer(link)).encode()).decode()


async def studio_members(vault, move, req):
    """Match the approved object at both its original commit and the current library head."""
    from server.studio.vault_tree import check_tree

    members = {m["operation"]: m for m in move["members"]}
    if req["action"] == "vault_file":
        manifest = move["manifest"]
        members[manifest["operation"]] = manifest
    ids = req.get("members") or []
    require(ids and len(set(ids)) == len(ids) and set(ids) <= members.keys(), "Unknown member")
    selected = [members[op] for op in ids]
    head = (await vault.api())["head_commit_id"]
    check_tree(vault.library, head, selected)
    if req["action"] == "head":
        return True
    item, = selected
    if req["action"] == "member":
        require(item.get("association_ids") and item["role"] in ("original", "dependency"),
                "Only a current Studio file can be opened here")
    else:
        require(item is move["manifest"] or item.get("role") in ("metadata", "derivative"),
                "Only a verified vault file can be opened here")
    return await signed_member(vault, item)


async def zip_attachment(vault, move, pin, member):
    """Materialize a referenced companion once, from the exact processed archive."""
    import stat
    import tempfile
    import zipfile

    from propria_containerkit.preview import MAX_ZIP_ENTRY

    parts = member.split("/")
    require(pin["path"].lower().endswith(".zip") and "attachments" in parts[:-1]
            and all(p not in ("", ".", "..") for p in parts)
            and not any(c in member for c in ("\\", ":", "\x00")), "Invalid ZIP reference")
    relative = member if parts[0] == "attachments" else "attachments/" + member
    path = str(PurePosixPath(move["manifest"]["path"]).parent.parent / relative)
    item = (await inventory(vault, move, use_move_members=True)).get(path)
    if item:
        require(item["role"] == "derivative" and item["operation"] == derivative_operation(
            move, relative, item["sha256"]), "Unrelated companion")
        return await signed_member(vault, item)
    with tempfile.TemporaryFile() as source:
        await read_source(vault, pin, source)
        with zipfile.ZipFile(source) as archive:
            info, = [i for i in archive.infolist() if i.filename == member]
            require(0 < info.file_size <= MAX_ZIP_ENTRY and not info.is_dir()
                    and stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG), "Invalid companion")
            data = archive.read(info)
    commit = await publish(vault, move, relative, one(data), len(data), hashlib.sha256(data).hexdigest())
    return await signed_member(vault, {"path": path, "commit": commit})


async def attachment(vault, move, req):
    rel = req["relative"]
    root = PurePosixPath(move["manifest"]["path"]).parent.parent
    path = str(vault._path(f"{root}/{rel}"))
    require(rel.startswith("attachments/"), "Expected an attachment")
    item = (await inventory(vault, move, use_move_members=True)).get(path)
    require(item and item["role"] == "derivative" and item["size"] == req["size"]
            and item["sha256"] == req["sha256"], "Attachment is outside the verified inventory")
    return await signed_member(vault, item)


async def main():
    stream = sys.stdin.buffer
    req = json.loads(stream.readline(65536))
    action = req["action"]
    if action == "check":
        async with VaultClient.from_env() as vault:
            root = await vault.api("dir/", p="/")
            require(isinstance(root, list), "Invalid library")
            return {"directories": sum(item["type"] == "dir" for item in root)}
    if action == "search":
        async with VaultClient.from_env() as vault:
            return await vault.search(req["query"], req["limit"], names=req.get("names", False))
    if action == "cached":
        from server.api.sms_preview import cached_sources
        return sorted(cached_sources(os.environ["SMSRAW_CACHE_ROOT"]))
    pin = req["pin"]
    studio = action in ("head", "member", "vault_file")
    move = await current_move(pin, studio=studio, retained=action == "retained")
    async with VaultClient.from_env() as vault:
        require(vault.library == move["library"], "Wrong Cell library")
        if studio:
            return await studio_members(vault, move, req)
        if pin.get("archive_lineage"):
            from server.studio.vault_tree import check_tree

            require(action in ("verify", "read"), "Archive derivative is a read-only native template source")
            wanted = {pin["member_operation"], pin["archive_lineage"]["original"]["operation"]}
            selected = [row for row in move["members"] if row["operation"] in wanted]
            require(len(selected) == 2, "Archive member or original receipt missing")
            head = (await vault.api())["head_commit_id"]
            check_tree(vault.library, head, selected)
        if action == "retire_duplicate":
            from server.studio.sms_recovery import finish
            return await finish(vault, move, req)
        if action == "retained":
            return await retained_media(vault, move)
        if action == "verify":
            return True
        if action == "attachment":
            if req['relative'].startswith('zip/'):
                return await zip_attachment(vault, move, pin, req['relative'][4:])
            return await attachment(vault, move, req)
        if action == "read":
            await read_source(vault, pin, sys.stdout.buffer)
            return
        if action in ("threads.json", "lint.json"):
            return await metadata(vault, move, action)
        if action == "lint":
            import time
            from server.tools.repair.sms_backup import lint_backup
            started = time.monotonic()
            with tempfile.TemporaryFile() as xml:
                await read_source(vault, pin, xml)
                xml.seek(0)
                result = lint_backup(xml)
            data = dict(result, schema="propria.lint/v1", file=PurePosixPath(pin["path"]).name,
                        format="smsbackuprestore-xml", b2_version_id=pin["commit"], size=pin["size"],
                        seconds=round(time.monotonic() - started, 1), checked_at=datetime.now(timezone.utc).isoformat())
            raw = json.dumps(data).encode()
            await publish(vault, move, ".PACK/lint.json", one(raw), len(raw), hashlib.sha256(raw).hexdigest())
            return data
        require(action == "publish", "Unknown vault operation")

        async def chunks():
            while part := stream.read(1024 * 256):
                yield part

        commit = await publish(vault, move, req["relative"], chunks(), req["size"], req["sha256"])
        # An identical replay can skip the upload. Finish the pipe in that case too.
        while stream.read(262144):
            pass
        return commit


if __name__ == "__main__":
    try:
        result = asyncio.run(asyncio.wait_for(main(), timeout=float(os.environ["SMSRAW_IO_SECONDS"])))
        if result is not None:
            print(json.dumps(result, separators=(",", ":")))
    except Exception as error:
        # Do not log signed links, source text, or provider credentials.
        if isinstance(error, httpx.HTTPStatusError):
            print(f"Vault request returned {error.response.status_code}", file=sys.stderr)
        else:
            print(type(error).__name__, file=sys.stderr)
        sys.exit(1)
