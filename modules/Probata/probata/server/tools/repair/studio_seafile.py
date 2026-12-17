"""Stage a Studio Cell through its active store and verify a pinned Seafile revision.

Source retirement is a separate step after all consumers resolve the new receipt.
"""
import argparse
import asyncio
import hashlib
import json
import os
import secrets
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from casebible_index.object_store import ObjectStoreError
from propria_containerkit.locations import primary_storage_scheme
from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig, digest_id, utcnow

from server.studio.cell_vault import CellVault
from server.studio.live import with_password_file
from server.studio.placement import PlacementService


class Library:
    def __init__(self, client, config, library):
        self.client = client
        self.base = config["base_url"].rstrip("/")
        self.headers = {"Authorization": "Token " + config["api_token"]}
        self.repo = f"/api2/repos/{UUID(library)}/"

    async def api(self, endpoint="", **params):
        response = await self.client.get(self.base + self.repo + endpoint,
                                         headers=self.headers, params=params)
        response.raise_for_status()
        return response.json()

    def transfer(self, link):
        parts = urlsplit(link)
        if not parts.path.startswith("/seafhttp/"):
            raise ValueError("Unexpected Seafile transfer path")
        return self.base + parts.path + ("?" + parts.query if parts.query else "")

    async def prepare(self, path):
        for parent in reversed(path.parents):
            if parent == PurePosixPath("/"):
                continue
            listing = await self.api("dir/", p=str(parent.parent))
            if not any(f["name"] == parent.name and f["type"] == "dir" for f in listing):
                result = await self.client.post(self.base + self.repo + "dir/", headers=self.headers,
                                                params={"p": str(parent)}, data={"operation": "mkdir"})
                result.raise_for_status()
        return any(f["name"] == path.name for f in await self.api("dir/", p=str(path.parent)))

    async def upload(self, path, source, size):
        link = await self.api("upload-link/", p=str(path.parent))
        boundary = secrets.token_hex(24)
        start = (f'--{boundary}\r\nContent-Disposition: form-data; name="parent_dir"\r\n\r\n{path.parent}\r\n'
                 f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
                 'Content-Type: application/octet-stream\r\n\r\n').encode()
        end = f"\r\n--{boundary}--\r\n".encode()

        async def body():
            yield start
            async for part in source:
                yield part
            yield end

        response = await self.client.post(
            self.transfer(link), content=body(),
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}",
                     "Content-Length": str(len(start) + size + len(end))})
        if not response.is_success:
            raise ValueError(f"Upload returned {response.status_code}")

    async def checksum(self, path, revision):
        link = await self.api("file/revision/", p=str(path), commit_id=revision)
        digest, count = hashlib.sha256(), 0
        async with self.client.stream("GET", self.transfer(link)) as response:
            if response.status_code != 200:
                raise ValueError(f"Revision read returned {response.status_code}")
            async for part in response.aiter_bytes():
                digest.update(part)
                count += len(part)
        return digest.hexdigest(), count


async def inventory(service, cell, package=None):
    scope = {"package_id": package} if package else {"container_id": cell}
    batch = await service.placement_status(**scope, verify="head")
    if batch["container_id"] != cell:
        raise ValueError("Package is outside the requested Cell")
    home = batch["home"]
    items = {}
    while True:
        for row in batch["files"]:
            if not row["placed"] or not all(row["verified"].values()):
                raise ValueError("Cell contains unresolved placements")
            items[row["expected_destination"]] = row["location"]
        if not batch["next_cursor"]:
            break
        batch = await service.placement_status(**scope, verify="head", after=batch["next_cursor"])
    scheme, bucket = primary_storage_scheme(service.env), home["bucket"]
    prefix = home["prefix"]
    if package:
        if not items:
            raise ValueError("No approved files for this Package")
        roots = set()
        for key, source in items.items():
            relative = key.removeprefix(prefix)
            folder, sep, rest = relative.partition("/")
            if not key.startswith(prefix) or not sep or not rest or folder in ("", ".", ".."):
                raise ValueError("Invalid Package home")
            roots.add((source["storage_scheme"], source["bucket"], prefix + folder + "/"))
        if len(roots) != 1:
            raise ValueError("Multiple Package homes require reconciliation")
        scheme, bucket, prefix = roots.pop()
    async with service.object_store(scheme, bucket) as store:
        marker = version = None
        while True:
            page = await store.list_versions(prefix, delimiter=None, key_marker=marker,
                                             version_id_marker=version, max_keys=1000)
            for obj in page.versions:
                if obj.key in items:
                    continue
                pin = await store.head_optional(obj.key)
                if pin and pin["version"] == obj.version_id:
                    items[obj.key] = dict(storage_scheme=scheme,
                                          bucket=bucket, key=obj.key, version=obj.version_id,
                                          size=pin["size"], sha256=pin.get("sha256"))
            marker, version = page.next_key_marker, page.next_version_marker
            if not marker:
                break
    return home, batch["membership_revision"], items


async def stage(service, args, library):
    home, revision, items = await inventory(service, args.cell, args.package)
    if not items:
        raise ValueError("Empty Cell")
    ledger = args.ledger
    ledger.mkdir(mode=0o700, parents=True, exist_ok=True)
    for key, src in sorted(items.items()):
        relative = key.removeprefix(home["prefix"])
        if (not key.startswith(home["prefix"]) or any(p in {"", ".", ".."} for p in relative.split("/"))
                or any(c in relative for c in (chr(13), chr(10), chr(34), chr(92))) or "/" in home["folder"] or home["folder"] in ("", ".", "..")):
            raise ValueError("Invalid managed path")
        target = PurePosixPath("/") / home["folder"] / relative
        op = digest_id("seafile", args.cell, key, src["version"], args.library, str(target))

        def log(event, **fields):
            with (ledger / (op + ".jsonl")).open("a", encoding="utf8") as out:
                print(json.dumps(dict(operation=op, time=utcnow(), actor=args.actor, cell=args.cell, package=args.package,
                                      membership_revision=revision, source=src, library=args.library,
                                      path=str(target), event=event, **fields)), file=out, flush=True)
                os.fsync(out.fileno())

        if args.resume:
            journal = ledger / (op + ".jsonl")
            if journal.is_file():
                with journal.open(encoding="utf8") as records:
                    latest = next((json.loads(line) for line in reversed(records.readlines())
                                   if line.endswith("\n")), None)
                if (latest and latest["event"] == "verified copy" and latest["library"] == args.library
                        and latest["path"] == str(target) and latest["source"] == src
                        and latest["membership_revision"] == revision):
                    with CellVault.open(latest):
                        print(op, latest["size"], "verified on resume", flush=True)
                    continue
        log("transfer intent")
        try:
            digest = hashlib.sha256()
            count = 0
            async with service.object_store(src["storage_scheme"], src["bucket"]) as store:
                async def chunks():
                    nonlocal count
                    async for part in store.stream(src["key"], version_id=src["version"]):
                        count += len(part)
                        digest.update(part)
                        yield part

                if await library.prepare(target):
                    async for _ in chunks():
                        pass
                else:
                    await library.upload(target, chunks(), src["size"])
                current = await store.head_optional(src["key"])
                if not current or current["version"] != src["version"]:
                    raise ValueError("Source changed during staging")
            commit = (await library.api())["head_commit_id"]
            checksum, length = await library.checksum(target, commit)
            if (count != src["size"] or length != count or checksum != digest.hexdigest()
                    or src.get("sha256") and checksum != src["sha256"]):
                raise ValueError("Source and destination verification failed")
            log("verified copy", commit=commit, sha256=checksum, size=length, source_state="present")
            print(op, length, "verified", flush=True)
        except Exception as error:
            log("failed", error=type(error).__name__, source_state="unconfirmed")
            raise
    if (home, revision, items) != await inventory(service, args.cell, args.package):
        raise ValueError("Cell changed during staging. Reconcile before publication.")


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("cell", "library", "actor"):
        parser.add_argument("--" + arg, required=True)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--placed-packages", action="store_true",
                        help="Stage complete placed Packages, recording unresolved ones separately")
    choice.add_argument("--package", help="Stage a complete placed Package in a partially recovered Cell")
    parser.add_argument("--resume", action="store_true",
                        help="Recheck already verified copies from the mounted library before continuing")
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--connection", type=argparse.FileType("r"), required=True)
    args = parser.parse_args()
    env = with_password_file(os.environ)
    ws = SurrealWorkspace(WorkspaceConfig.load(env))
    ws.connect()
    try:
        async with httpx.AsyncClient(timeout=None) as client:
            service = PlacementService(ws, env)
            library = Library(client, json.load(args.connection), args.library)
            if not args.placed_packages:
                await stage(service, args, library)
                return
            status = await service.placement_status(container_id=args.cell)
            failures = 0
            for package in status["packages"]:
                pid = package["package_id"]
                if package["status"] != "placed" or pid == "unpackaged":
                    print(pid, "requires recovery", flush=True)
                    continue
                try:
                    await stage(service, argparse.Namespace(**(vars(args) | {"package": pid})), library)
                except (ValueError, OSError, httpx.HTTPError, ObjectStoreError) as exc:
                    failures += 1
                    print(pid, "incomplete", type(exc).__name__, flush=True)
                else:
                    print(pid, "verified package", flush=True)
            if failures:
                raise RuntimeError(f"{failures} Packages failed verification")
    finally:
        ws.close()


if __name__ == "__main__":
    asyncio.run(main())
