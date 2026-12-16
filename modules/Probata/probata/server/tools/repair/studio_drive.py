"""Publish a verified Drive copy of one historical Studio placement."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re

from propria_containerkit.locations import primary_storage_bucket
from propria_containerkit.membership import MembershipStore
from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig, digest_id, utcnow

from server.studio.live import with_password_file
from server.studio.placement import PlacementService
from server.studio.placement_locations import RECOVERY_KIND, recovered_locations, recovery_key


def published_member(membership, container_id, package_id, key):
    publications, _ = membership.placement_records(container_id)
    for row in sorted(publications, key=lambda item: item["published_at"], reverse=True):
        for member in json.loads(row["receipt_json"])["members"]:
            if member.get("package_id") == package_id and member["destination"] == key:
                return row["plan_id"], member
    raise ValueError("No historical placement receipt matches this Package and key")


async def recover(args, env):
    ws = SurrealWorkspace(WorkspaceConfig.load(env))
    ws.connect()
    try:
        membership = MembershipStore(ws)
        service = PlacementService(ws, env)
        plan_id, previous = published_member(membership, args.cell, args.package, args.key)
        status = await service.placement_status(package_id=args.package, limit=500)
        if (status["container_id"] != args.cell
                or not any(row["expected_destination"] == args.key and row["plan_id"] == plan_id for row in status["files"])):
            raise ValueError("Historical placement is outside the Package's current membership")
        if previous.get("destination_sha256") and previous["destination_sha256"] != args.sha256:
            raise ValueError("The recovery checksum differs from the historical placement checksum")
        prior_version = previous["destination_version"]
        bucket = primary_storage_bucket(env)
        async with service.object_store("gdrive", bucket) as objects:
            drive = await objects.head_optional(args.key)
            if args.source_key:
                source = await objects.head_optional(args.source_key)
                if (not source or source["version"] != args.source_version
                        or source["size"] != previous["size"] or source["sha256"] != args.sha256):
                    raise ValueError("Drive source does not match the verified revision, checksum and size")
                if drive is None:
                    await objects.copy_object(args.source_key, args.source_version, source["size"],
                                              args.key, source["copy_metadata"])
                    drive = await objects.head_optional(args.key)
            if not drive or drive["size"] != previous["size"] or drive["sha256"] != args.sha256:
                raise ValueError("Drive file does not match the verified checksum and original size")
            await objects.verified_placement(args.key, drive["version"], drive["size"], args.key)
        if published_member(membership, args.cell, args.package, args.key)[0] != plan_id:
            raise ValueError("The Package placement changed during verification")
        latest = await service.placement_status(package_id=args.package, limit=500)
        if latest["container_id"] != args.cell or latest["membership_revision"] != status["membership_revision"]:
            raise ValueError("The Package membership changed during verification")
        location = {"bucket": bucket, "storage_scheme": "gdrive", "key": args.key,
                    "version": drive["version"], "size": drive["size"], "sha256": args.sha256}
        existing = recovered_locations(membership, args.cell)
        for association_id in previous["association_ids"]:
            ref = recovery_key(association_id, args.key, prior_version)
            if existing.get(ref) == location:
                continue
            if existing.get(ref):
                raise ValueError("A different recovery has already been published for this source")
            receipt = {"association_id": association_id, "previous_key": args.key, "previous_version": prior_version,
                       "location": location, "package_id": args.package, "actor": args.actor}
            if args.source_key:
                receipt.update(source_key=args.source_key, source_version=args.source_version)
            row_id = digest_id(RECOVERY_KIND, args.cell, *ref)
            row = {"unit_id": row_id, "kind": RECOVERY_KIND, "plan_id": plan_id, "container_id": args.cell,
                   "receipt_json": json.dumps(receipt, sort_keys=True), "published_at": utcnow()}
            ws._query("CREATE $rid CONTENT $doc;", {"rid": ws._rid("cs_audit", row_id), "doc": row})
        readback = await service.placement_status(package_id=args.package, limit=500)
        assert any(row["placed"] and row["location"] == location for row in readback["files"]), "No active Drive placement readback"
        print(json.dumps({"package_id": args.package, "storage_scheme": location["storage_scheme"], "sha256": args.sha256}))
    finally:
        ws.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cell", "package", "key", "sha256", "actor"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--source-key")
    parser.add_argument("--source-version")
    args = parser.parse_args()
    if bool(args.source_key) != bool(args.source_version):
        parser.error("Supply both the Drive source key and its exact revision")
    if not re.fullmatch(r"[0-9a-f]{64}", args.sha256):
        parser.error("Supply the SHA-256 of the independently verified original")
    env = with_password_file(os.environ)
    if isinstance(env, str):
        parser.error(env)
    asyncio.run(recover(args, env))


if __name__ == "__main__":
    main()
