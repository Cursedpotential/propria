"""Resume a Studio Package transfer on the file host through the Platform journal."""
import argparse
import asyncio
import json
import os
from functools import partial
from pathlib import Path
from time import monotonic

import httpx
from server.studio.filestash_source import DriveSource
from casebible_index.object_store import StoreCredentials
from casebible_index.investigation.container_move import CaseVaultStore
from propria_containerkit.workspace import digest_id, utcnow
from server.studio.vault_cell import publish_metadata, select, verify_metadata_receipt
from server.studio.vault_tree import check_tree
from propria_containerkit.metadata_paths import CELL_METADATA, PACKAGE_METADATA
from server.studio.vault_manifest import publish_manifest
from server.studio.vault_retire import finish
from server.studio.vault_retained import recover
from server.studio.seafile_client import VaultClient, copy_verified


def source_store(client, source, profile):
    config = Path(os.environ["PROPRIA_FILESTASH_PROFILES"])
    entries = json.loads(config.read_text())
    bucket = source["bucket"]
    if source["storage_scheme"] == "gdrive":
        # The native source pin names the exact account. Never fall back to another Drive's profile.
        matches = [e for e in entries if e["Bucket"] == bucket and e["Backend"] == "gdrive"]
        if len(matches) != 1:
            raise ValueError("Drive source account has no unique native profile")
        return DriveSource(client, bucket, source)
    entry, = [e for e in entries if e["Bucket"] == profile]
    if source["storage_scheme"] == "linode" and entry["Root"] == bucket:
        credentials = config.parent / Path(entry["Credentials"]).name
        return CaseVaultStore(StoreCredentials.from_document(json.loads(credentials.read_text())), bucket, client)
    raise ValueError("Unsupported migration source")


async def current(store, source):
    if isinstance(store, DriveSource):
        return await store.head_optional(source["key"]) is not None
    info = await store.head_object(source["key"])
    return info["version_id"] == source["version"] and info["size"] == source["size"]


async def stage(args, vault, client):
    operation = getattr(args, "operation_id", None)
    base = os.environ["PROPRIA_WORKER_PLATFORM_URL"].rstrip("/") + "/v1/studio"
    if operation:
        url = f"{base}/placement/pending/{operation}"
    else:
        scope = f"/packages/{args.package}" if args.package else ""
        url = f"{base}/cells/{args.cell}{scope}/move-receipts"
    token = Path(os.environ["PROPRIA_VAULT_WORKER_TOKEN_FILE"]).read_text().strip()
    headers = {"Authorization": "Bearer " + token}

    async def inventory(full=True):
        params = {"inventory": str(full).lower()}
        if args.retained_sms and full:
            params["retained_sms"] = "true"
        response = await client.get(url, headers=headers, params=params)
        response.raise_for_status()
        result = response.json()
        if operation and result["operation_id"] != operation:
            raise ValueError("Unexpected pending placement")
        return result

    data = await inventory(not args.retire_manifest)
    if operation:
        args.cell, args.package, args.actor = data["cell"], data["package"], data["actor"]
        if data.get("completed") and not data.get("activated"):
            response = await client.post(url, headers=headers, json=data["completed"])
            response.raise_for_status()
            data = await inventory(False)
            if not data.get("activated"):
                raise ValueError("Membership activation pending")
    if data.get("completed"):
        print("Already completed")
        return
    home = data["home"]
    revision = data["membership_revision"]
    if getattr(args, "expected_revision", revision) != revision:
        raise ValueError("Cell revision changed before transfer")
    if args.move_at_revision is not None:
        if revision != args.move_at_revision:
            raise ValueError("Cell revision changed before transfer")
        cell_url = url.split("/packages/")[0] + "/move-receipts"
        response = await client.get(cell_url, headers=headers)
        response.raise_for_status()
        cell = response.json()
        if cell["membership_revision"] != revision or args.package not in cell["package_ids"]:
            raise ValueError("Package is outside the reviewed Cell revision")
        metadata = [row for row in cell["verified"].values()
                    if row["membership_revision"] == revision and row["library"] == vault.library]
        root = "/" + home["folder"] + "/" + CELL_METADATA + "/"
        if {row["path"] for row in metadata} != {root + name for name in (
                "manifest.json", "inventory.parquet", "container.yaml")}:
            raise ValueError("Missing current Cell metadata in the vault")
        check_tree(vault.library, (await vault.api())["head_commit_id"], metadata)
    stores = {}
    block_limit = int(os.environ["PROPRIA_VAULT_RANGE_BYTES"])
    if block_limit <= 0:
        raise ValueError("Vault range size must be positive")
    block_readback = asyncio.Lock()

    def receipt(event, fields):
        return dict(cell=args.cell, package=args.package, membership_revision=revision,
                    time=utcnow(), actor=args.actor, library=vault.library, event=event, **fields)

    async def record_parts(event, parts):
        events = [receipt(event, fields) for fields in parts]
        response = await client.post(url + "/batch", headers=headers, json={"events": events})
        response.raise_for_status()
        result = response.json()
        if (result["recorded"] is not True or len(result["results"]) != len(events)
                or any(saved["recorded"] is not True or saved["event"] != event
                       or saved["operation"] != sent["operation"]
                       for sent, saved in zip(events, result["results"]))):
            raise ValueError("Unconfirmed retained media journal batch")

    async def record(event, **fields):
        response = await client.post(url, headers=headers, json=receipt(event, fields))
        response.raise_for_status()
        if not response.json()["recorded"]:
            raise ValueError("Unconfirmed journal write")

    def store_for(src):
        key = (src["storage_scheme"], src["bucket"])
        if src["storage_scheme"] == "gdrive":
            key += (src["key"], src["version"], src["size"], src["sha256"], src.get("provider_md5"), src.get("retain_source"))
        if key not in stores:
            stores[key] = source_store(client, src, args.profile[src["storage_scheme"]])
        return stores[key]

    async def complete(operation_id, state):
        operation = await finish(vault, state, operation_id, record, store_for)
        after = await inventory(False)
        result = after["completed"]
        if getattr(args, "operation_id", None) and not after.get("activated"):
            raise ValueError("Membership activation pending")
        if not result or result["operation"] != operation:
            raise ValueError("Completed move not confirmed")
        print("Completed move verified", operation, flush=True)

    if args.retire_manifest:
        if not any(e["event"].startswith("source removal") for e in data["latest"].values()):
            data = await inventory()
            if revision != data["membership_revision"]:
                raise ValueError("Membership changed")
        return await complete(args.retire_manifest, data)

    tasks = []
    items = data["items"] if args.package else await select(data, store_for)
    if args.inspect_cell:
        return
    if args.move_at_revision is not None:
        folders = {f["path"].split("/", 1)[0] for f in data["files"]}
        folder, = folders
        prefix = home["prefix"] + folder + "/"
        if not all(prefix + PACKAGE_METADATA + "/" + name in items for name in ("package.yaml", "manifest.json")):
            raise ValueError("Missing Package metadata")
        if any(not k.startswith(prefix) or src["storage_scheme"] not in args.profile for k, src in items.items()):
            raise ValueError("Inventory differs from selected Package or storage profiles")
    for key, src in sorted(items.items(), key=lambda pair: (pair[0].endswith("/manifest.json"), pair[1]["size"])):
        if not key.startswith(home["prefix"]) or (not operation and key != src["key"]):
            raise ValueError("Invalid placement")
        path = "/" + home["folder"] + "/" + key.removeprefix(home["prefix"])
        target = vault._path(path)
        op = digest_id("seafile", args.cell, key, src["version"], vault.library, path)
        previous = data["latest"].get(op)
        if previous and any(previous[k] != v for k, v in
                            dict(library=vault.library, source=src, path=path).items()):
            raise ValueError("Mismatched prior intent")
        if op in data["verified"]:
            if args.package is None and not operation:
                await verify_metadata_receipt(vault, src, target, data["verified"][op], revision)
            continue
        if src["storage_scheme"] == "seafile":
            if (not operation or src["bucket"] != vault.library or "/" + src["key"] != path
                    or not src.get("native_file_id")):
                raise ValueError("Native selection is not in place")
            tasks.append((op, src, target, previous, None))
        else:
            tasks.append((op, src, target, previous, store_for(src)))
    print(len(items), "inventory", len(tasks), "pending", flush=True)
    async def committed_checksum(path, revision, *, size):
        async with block_readback:
            return await vault.checksum_blocks(path, revision, size,
                                               concurrency=args.concurrency, limit=block_limit)

    async def transfer(op, src, target, previous, store):
        async def log(event, **fields):
            await record(event, operation=op, source=src, path=str(target), **fields)

        if store is not None and not await current(store, src):
            raise ValueError("Source no longer current")
        if not previous or previous["event"] == "failed":
            await log("transfer intent")
        elif previous["event"] != "transfer intent":
            raise ValueError("Unexpected operation state")
        try:
            verify = None
            if src["size"] > block_limit:
                verify = partial(committed_checksum, size=src["size"])
            started = monotonic()
            if store is None:
                pin = {"path": str(target), "commit": src["version"], "size": src["size"]}
                head = (await vault.api())["head_commit_id"]
                await asyncio.to_thread(check_tree, vault.library, head, [pin])
                info = await vault.client.get(vault.base + vault.repo + "file/revision/",
                                              headers=vault.headers,
                                              params={"p": str(target), "commit_id": src["version"]})
                info.raise_for_status()
                if info.headers.get("oid") != src["native_file_id"]:
                    raise ValueError("Native file identity changed")
                checksum, size = await (verify or vault.checksum)(target, src["version"])
                if size != src["size"]:
                    raise ValueError("Native file size changed")
                await asyncio.to_thread(check_tree, vault.library, (await vault.api())["head_commit_id"], [pin])
                result = {"commit": src["version"], "sha256": checksum, "size": size}
            else:
                if args.package is None and not operation:
                    async def revalidate_metadata():
                        fresh = await inventory(False)
                        if any(fresh[k] != data[k] for k in (
                                "cell", "home", "membership_revision", "membership_revision_id",
                                "membership_digest", "package_ids")) or not await current(store, src):
                            raise ValueError("Cell membership or metadata source changed")
                    result = await publish_metadata(vault, store, src, target, data, revalidate_metadata)
                else:
                    result = await copy_verified(vault, store, src, target, checksum_reader=verify)
                if not await current(store, src):
                    raise ValueError("Source changed during transfer")
            print(op, 'verification seconds', round(monotonic() - started, 3), flush=True)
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
    # Cell metadata is one derived projection. Publish its members serially
    # (manifest last) so each replacement observes the last verified head.
    lanes = 1 if args.package is None and not operation else args.concurrency
    await asyncio.gather(*(consume() for _ in range(lanes)))
    if errors:
        raise ExceptionGroup("Package transfer failed", errors)
    final = await inventory()
    if any(data[k] != final[k] for k in ("home", "membership_revision", "items")):
        raise ValueError("Package changed during transfer")
    if args.package is None and not operation:
        if any(final[k] != data[k] for k in ("membership_revision_id", "membership_digest", "package_ids")):
            raise ValueError("Cell membership changed during metadata publication")
        head = (await vault.api())["head_commit_id"]
        for key, src in items.items():
            path = "/" + home["folder"] + "/" + key.removeprefix(home["prefix"])
            target = vault._path(path)
            op = digest_id("seafile", args.cell, key, src["version"], vault.library, path)
            await verify_metadata_receipt(vault, src, target, final["verified"].get(op), revision, head=head)
    if final.get("extract_archive"):
        from server.studio.vault_archive import extract

        expected = await extract(vault, final, record_parts, args.concurrency, record_failure=record)
        checked = await inventory()
        if any(checked.get(k) != final.get(k) for k in ("home", "membership_revision", "items", "archive_members")):
            raise ValueError("Package changed during extraction")
        actual = {op for op, row in checked["verified"].items() if row.get("archive_operation")}
        failed = {op for op, row in checked["latest"].items()
                  if row.get("archive_operation") and row["event"] == "failed"}
        if actual & failed or actual | failed != expected:
            raise ValueError("Archive extraction receipt inventory differs")
        print("Archive extraction verified", len(actual), "skipped", len(failed), flush=True)
        final = checked
    if args.retained_sms:
        if final["retained_sms"] != data["retained_sms"]:
            raise ValueError("Retained selection changed during transfer")
        await recover(vault, final, record_parts, args.concurrency,
                      repair_operation=args.repair_retained_operation)
        checked = await inventory()
        if any(checked[k] != final[k] for k in ("home", "membership_revision", "items", "retained_sms")):
            raise ValueError("Retained selection changed during recovery")
        final = checked
    if args.publish_manifest or args.move_at_revision is not None:
        manifest, members = await publish_manifest(vault, final, record)
        print("Manifest verified", manifest["operation"], len(members), "members")
        if operation or args.move_at_revision is not None:
            state = await inventory(False)
            if state["membership_revision"] != revision or state["files"] != final["files"]:
                raise ValueError("Placement changed before retirement")
            if args.retained_sms:
                state["retained_sms"] = final["retained_sms"]
            return await complete(manifest["operation"], dict(state, items=final["items"]))
    print("Staged. Source retirement pending.")


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cell", "actor"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--package", action="append", dest="packages")
    parser.add_argument("--profile", action="append", required=True, metavar="SCHEME=ALIAS")
    parser.add_argument("--inspect-cell", action="store_true")
    parser.add_argument("--concurrency", type=int, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--publish-manifest", action="store_true")
    mode.add_argument("--move-at-revision", type=int, metavar="CELL_REVISION",
                      help="Verify, publish and retire each explicitly selected Package in order")
    mode.add_argument("--retire-manifest", metavar="VERIFIED_OPERATION")
    parser.add_argument("--retained-sms", action="store_true",
                        help="Recover only the retained RAW parts of the selected XML before publication")
    parser.add_argument("--repair-retained-operation", metavar="OPERATION",
                        help="Replace one reviewed pending attachment with a trailing multipart CR")
    args = parser.parse_args()
    if args.repair_retained_operation and not args.retained_sms:
        parser.error("Repair requires --retained-sms")
    if args.retained_sms and not args.packages:
        parser.error("Retained SMS requires Package inventory")
    args.profile = dict(value.split("=", 1) for value in args.profile)
    if args.move_at_revision is not None and not args.packages:
        parser.error("Select the Packages to move")
    if args.packages and len(args.packages) > 1 and args.move_at_revision is None:
        parser.error("Multiple Packages require --move-at-revision")
    if not args.packages and (args.publish_manifest or args.retire_manifest or args.concurrency != 1):
        parser.error("Publish Cell metadata serially with its manifest last")
    if args.packages and args.inspect_cell:
        parser.error("Cell inspection takes only a Cell")
    async with VaultClient.from_env() as vault, httpx.AsyncClient(timeout=None) as client:
        vault.base = os.environ["PROPRIA_SEAFILE_ORIGIN"].rstrip("/")
        for index, package in enumerate(args.packages or [None]):
            print("Starting", package or "Cell metadata", flush=True)
            package_args = argparse.Namespace(**vars(args), package=package)
            if index:
                package_args.repair_retained_operation = None
            await stage(package_args, vault, client)


if __name__ == "__main__":
    asyncio.run(main())
