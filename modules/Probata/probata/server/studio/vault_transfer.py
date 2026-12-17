"""Resume a Studio Package transfer on the file host through the Platform journal."""
import argparse
import asyncio
import json
import os
from pathlib import Path

import httpx
from casebible_index.gdrive_store import GDriveCredentials, GoogleDriveStore
from casebible_index.object_store import StoreCredentials
from casebible_index.investigation.container_move import CaseVaultStore
from propria_containerkit.workspace import digest_id, utcnow
from server.studio.vault_cell import select
from server.studio.vault_manifest import publish_manifest
from server.studio.vault_retire import finish
from server.studio.seafile_client import VaultClient, copy_verified


def source_store(client, source, profile):
    config = Path(os.environ["PROPRIA_FILESTASH_PROFILES"])
    entry, = [e for e in json.loads(config.read_text()) if e["Bucket"] == profile]
    credentials = config.parent / Path(entry["Credentials"]).name
    bucket = source["bucket"]
    if source["storage_scheme"] == "gdrive":
        return GoogleDriveStore(GDriveCredentials.from_path(str(credentials)), bucket, client)
    if source["storage_scheme"] == "linode" and entry["Root"] == bucket:
        return CaseVaultStore(StoreCredentials.from_document(json.loads(credentials.read_text())), bucket, client)
    raise ValueError("Unsupported migration source")


async def current(store, source):
    if isinstance(store, GoogleDriveStore):
        await store.recovery_source(source["version"], source["size"], source["sha256"])
        return True
    info = await store.head_object(source["key"])
    return info["version_id"] == source["version"] and info["size"] == source["size"]


async def stage(args, vault, client):
    scope = f"/packages/{args.package}" if args.package else ""
    url = (os.environ["PROPRIA_WORKER_PLATFORM_URL"].rstrip("/") +
           f"/v1/studio/cells/{args.cell}{scope}/move-receipts")
    token = Path(os.environ["PROPRIA_VAULT_WORKER_TOKEN_FILE"]).read_text().strip()
    headers = {"Authorization": "Bearer " + token}

    async def inventory(full=True):
        response = await client.get(url, headers=headers, params={"inventory": str(full).lower()})
        response.raise_for_status()
        return response.json()

    data = await inventory(not args.retire_manifest)
    if data.get("completed"):
        print("Already completed")
        return
    home = data["home"]
    revision = data["membership_revision"]
    stores = {}

    async def record(event, **fields):
        body = dict(cell=args.cell, package=args.package, membership_revision=revision,
                    time=utcnow(), actor=args.actor, library=vault.library, event=event, **fields)
        response = await client.post(url, headers=headers, json=body)
        response.raise_for_status()
        if not response.json()["recorded"]:
            raise ValueError("Unconfirmed journal write")

    def store_for(src):
        key = (src["storage_scheme"], src["bucket"])
        if key not in stores:
            stores[key] = source_store(client, src, args.profile[src["storage_scheme"]])
        return stores[key]

    if args.retire_manifest:
        if not any(e["event"].startswith("source removal") for e in data["latest"].values()):
            data = await inventory()
            if revision != data["membership_revision"]:
                raise ValueError("Membership changed")
        operation = await finish(vault, data, args, record, store_for)
        result = (await inventory(False))["completed"]
        if not result or result["operation"] != operation:
            raise ValueError("Completed move not confirmed")
        print("Completed move verified", operation)
        return

    tasks = []
    items = data["items"] if args.package else await select(data, store_for)
    if args.inspect_cell:
        return
    for key, src in sorted(items.items(), key=lambda pair: (pair[0].endswith("/manifest.json"), pair[1]["size"])):
        if not key.startswith(home["prefix"]) or key != src["key"]:
            raise ValueError("Invalid placement")
        path = "/" + home["folder"] + "/" + key.removeprefix(home["prefix"])
        target = vault._path(path)
        op = digest_id("seafile", args.cell, key, src["version"], vault.library, path)
        previous = data["latest"].get(op)
        if previous and any(previous[k] != v for k, v in
                            dict(library=vault.library, source=src, path=path).items()):
            raise ValueError("Mismatched prior intent")
        if op in data["verified"]:
            continue
        tasks.append((op, src, target, previous, store_for(src)))
    print(len(items), "inventory", len(tasks), "pending", flush=True)
    async def transfer(op, src, target, previous, store):
        async def log(event, **fields):
            await record(event, operation=op, source=src, path=str(target), **fields)

        if not await current(store, src):
            raise ValueError("Source no longer current")
        if not previous or previous["event"] == "failed":
            await log("transfer intent")
        elif previous["event"] != "transfer intent":
            raise ValueError("Unexpected operation state")
        try:
            result = await copy_verified(vault, store, src, target)
            if not await current(store, src):
                raise ValueError("Source changed during transfer")
        except Exception as exc:
            await log("failed", error=type(exc).__name__, source_state="unconfirmed")
            raise
        await log("verified copy", source_state="present", **result)
        print(op, result["size"], "verified", flush=True)
    # Finish in-flight operations before surfacing a failure. Each path has one writer.
    pending = iter(tasks)
    errors = []

    async def consume():
        while not errors:
            item = next(pending, None)
            if item is None:
                return
            try:
                await transfer(*item)
            except Exception as exc:
                errors.append(exc)

    if args.concurrency < 1:
        raise ValueError("A positive concurrency is required")
    await asyncio.gather(*(consume() for _ in range(args.concurrency)))
    if errors:
        raise ExceptionGroup("Package transfer failed", errors)
    final = await inventory()
    if any(data[k] != final[k] for k in ("home", "membership_revision", "items")):
        raise ValueError("Package changed during transfer")
    if args.publish_manifest:
        manifest, members = await publish_manifest(vault, final, record)
        print("Manifest verified", manifest["operation"], len(members), "members")
    print("Staged. Source retirement pending.")


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cell", "actor"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--package")
    parser.add_argument("--profile", action="append", required=True, metavar="SCHEME=ALIAS")
    parser.add_argument("--inspect-cell", action="store_true")
    parser.add_argument("--concurrency", type=int, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--publish-manifest", action="store_true")
    mode.add_argument("--retire-manifest", metavar="VERIFIED_OPERATION")
    args = parser.parse_args()
    args.profile = dict(value.split("=", 1) for value in args.profile)
    if not args.package and (args.publish_manifest or args.retire_manifest or args.concurrency != 1):
        parser.error("Publish Cell metadata serially with its manifest last")
    if args.package and args.inspect_cell:
        parser.error("Cell inspection takes only a Cell")
    async with VaultClient.from_env() as vault, httpx.AsyncClient(timeout=None) as client:
        vault.base = os.environ["PROPRIA_SEAFILE_ORIGIN"].rstrip("/")
        await stage(args, vault, client)


if __name__ == "__main__":
    asyncio.run(main())
