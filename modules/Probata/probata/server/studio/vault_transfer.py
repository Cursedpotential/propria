"""Resume a Studio Package transfer on the file host through the Platform journal."""
import argparse
import asyncio
import json
import os
from pathlib import Path

import httpx
from casebible_index.gdrive_store import GDriveCredentials, GoogleDriveStore, parse_version_id
from casebible_index.object_store import ObjectStore, StoreCredentials
from propria_containerkit.workspace import digest_id, utcnow
from server.studio.seafile_client import VaultClient, copy_verified


def source_store(client, source, profile):
    config = Path(os.environ["PROPRIA_FILESTASH_PROFILES"])
    entry, = [e for e in json.loads(config.read_text()) if e["Bucket"] == profile]
    credentials = config.parent / Path(entry["Credentials"]).name
    bucket = source["bucket"]
    if source["storage_scheme"] == "gdrive":
        return GoogleDriveStore(GDriveCredentials.from_path(str(credentials)), bucket, client)
    if source["storage_scheme"] == "linode" and entry["Root"] == bucket:
        return ObjectStore(StoreCredentials.from_document(json.loads(credentials.read_text())), bucket, client)
    raise ValueError("Unsupported migration source")


async def current(store, source):
    if isinstance(store, GoogleDriveStore):
        file_id, revision = parse_version_id(source["version"])
        meta = await store._get_file_by_id(file_id)
        return bool(revision and not meta.get("trashed") and meta["headRevisionId"] == revision
                    and int(meta["size"]) == source["size"])
    info = await store.head_object(source["key"])
    return info["version_id"] == source["version"] and info["size"] == source["size"]


async def stage(args, vault, client):
    url = (os.environ["PROPRIA_PLATFORM_API"].rstrip("/") +
           f"/v1/studio/cells/{args.cell}/packages/{args.package}/move-receipts")
    token = Path(os.environ["PROPRIA_VAULT_WORKER_TOKEN_FILE"]).read_text().strip()
    headers = {"Authorization": "Bearer " + token}

    async def inventory():
        response = await client.get(url, headers=headers, params={"inventory": "true"})
        response.raise_for_status()
        return response.json()

    data = await inventory()
    if data["completed"]:
        print("Already completed")
        return
    home = data["home"]
    revision = data["membership_revision"]
    stores = {}
    tasks = []
    for key, src in sorted(data["items"].items(), key=lambda pair: pair[1]["size"]):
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
        store_key = (src["storage_scheme"], src["bucket"])
        if store_key not in stores:
            stores[store_key] = source_store(client, src, args.profile)
        tasks.append((op, src, target, previous, stores[store_key]))
    print(len(data["items"]), "inventory", len(tasks), "pending", flush=True)
    for op, src, target, previous, store in tasks:
        async def log(event, **fields):
            body = dict(cell=args.cell, package=args.package, membership_revision=revision,
                        time=utcnow(), actor=args.actor, operation=op, source=src,
                        path=str(target), library=vault.library, event=event, **fields)
            response = await client.post(url, headers=headers, json=body)
            response.raise_for_status()
            if not response.json()["recorded"]:
                raise ValueError("Unconfirmed journal write")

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
    final = await inventory()
    if any(data[k] != final[k] for k in ("home", "membership_revision", "items")):
        raise ValueError("Package changed during transfer")
    print("Staged. Source retirement pending.")


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cell", "package", "actor", "profile"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    async with VaultClient.from_env() as vault, httpx.AsyncClient(timeout=None) as client:
        vault.base = os.environ["PROPRIA_SEAFILE_ORIGIN"].rstrip("/")
        await stage(args, vault, client)


if __name__ == "__main__":
    asyncio.run(main())
