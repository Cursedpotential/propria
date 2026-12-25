"""Revalidate an unchanged Package's immutable vault inventory at a newer Cell revision."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
from pathlib import Path
from urllib.parse import quote

from propria_containerkit.membership import relative_path
from propria_containerkit.placement import in_package_folder, package_folder_of
from propria_containerkit.workspace import digest_id, utcnow


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


def _target(entries, packages, package):
    require(package in packages, "Package was removed")
    return packages[package], sorted(
        (entry for entry in entries if entry.get("package_id") == package),
        key=lambda entry: entry["association_id"],
    )


def unchanged_target(vault, package, previous_revision):
    """Check ordered immutable snapshots, allowing unrelated Package changes only."""
    require(type(previous_revision) is int and 0 < previous_revision < vault.revision, "Expected an older move")
    header, entries, packages = vault._snapshot(previous_revision)
    baseline = _target(entries, packages, package)
    require(header["revision"] == previous_revision, "Invalid historical revision")
    for number in range(previous_revision + 1, vault.revision + 1):
        next_header, entries, packages = vault._snapshot(number)
        require(
            next_header["revision"] == number and next_header["parent_revision_id"] == header["unit_id"],
            "Membership history is not contiguous",
        )
        require(_target(entries, packages, package) == baseline, "Package membership or source changed")
        header = next_header
    return header, baseline


def _source_identity(source):
    return tuple(source.get(k) for k in ("storage_scheme", "bucket", "key", "version", "size"))


def recovered_locations(store, cell):
    # Storage location authority lives in the Platform image, not the file-host worker.
    from server.studio.placement_locations import recovered_locations as load

    return load(store, cell)


def pending_original_placements(vault, move):
    """Recover exact source authority from an activated, immutable Cell Apply plan."""
    from server.api.cell_apply import read_pending_vault_apply
    from server.studio.move_journal import pending_items

    package = move["package"]
    ws = vault.store.ws
    operations = ws._query(
        "SELECT VALUE operation_id FROM cs_meta WHERE kind = 'cell_apply_vault_pending' "
        "AND container_id = $cell AND package_id = $package LIMIT 2;",
        {"cell": vault.cell, "package": package},
    )
    if not operations:
        return {}
    require(len(operations) == 1, "Ambiguous approved Cell Apply plan")
    plan = read_pending_vault_apply(ws, operations[0])
    require(
        plan
        and plan["cell"] == vault.cell
        and plan["package"] == package
        and plan["home"] == vault.home["prefix"]
        and plan["cell_folder"] == vault.home["folder"]
        and 0 < plan["membership_revision"] <= move["membership_revision"] < vault.revision,
        "Approved Cell Apply plan differs from historical move",
    )
    revision = plan["membership_revision"]
    historical, entries, packages = vault._snapshot(revision)
    historical_target = _target(entries, packages, package)
    require(
        historical["digest"] == plan["membership_digest"]
        and historical["parent_revision_id"] == plan["base_revision_id"]
        and historical_target[0]["definition"] == plan["definition"]
        and historical_target[1] == sorted(plan["associations"], key=lambda row: row["association_id"]),
        "Approved Cell Apply plan was not activated as recorded",
    )
    unchanged_target(vault, package, revision)
    pins = pending_items(plan)
    return {
        (aid, "/" + vault.home["folder"] + "/" + row["destination"].removeprefix(plan["home"])): pins[
            row["destination"]
        ]
        for row in plan["files"]
        if row["destination"] in pins and row["package_id"] == package
        for aid in row["association_ids"]
    }


def verify_original_placements(vault, move):
    """Match each original to a published placement or exact authorized recovery."""
    publications, _ = vault.store.placement_records(vault.cell)
    recoveries = recovered_locations(vault.store, vault.cell)
    pending = None
    for item in move["members"]:
        if not item.get("association_ids"):
            continue
        source = vault.verified[item["operation"]]["source"]
        require(source and item["role"] == "original", "Original lacks a verified source")
        for aid in item["association_ids"]:
            candidates = []
            for publication in publications:
                for member in json.loads(publication["receipt_json"])["members"]:
                    if member["package_id"] != move["package"] or aid not in member["association_ids"]:
                        continue
                    previous = {
                        "storage_scheme": member.get("storage_scheme") or "b2",
                        "bucket": member["bucket"],
                        "key": member["destination"],
                        "version": member["destination_version"],
                        "size": member["size"],
                        "sha256": member.get("destination_sha256"),
                    }
                    recovered = recoveries.get((aid, previous["key"], previous["version"]))
                    for pin in (previous, recovered):
                        if pin and _source_identity(pin) == _source_identity(source):
                            if pin.get("sha256") and pin["sha256"] != item["sha256"]:
                                continue
                            if pin is recovered and pin.get("sha256") != item["sha256"]:
                                continue
                            candidates.append(_source_identity(pin))
            if not candidates:
                if pending is None:
                    pending = pending_original_placements(vault, move)
                pin = pending.get((aid, item["path"]))
                if pin == source and (not pin.get("sha256") or pin["sha256"] == item["sha256"]):
                    candidates.append(_source_identity(pin))
            require(bool(candidates), "Original has no exact approved placement or recovery")


def manifest_snapshot(vault, move, doc):
    """Bind the manifest's own frozen revision, which may predate the move receipt."""
    revision = doc.get("membership_revision")
    require(
        (doc.get("container_id"), doc.get("package_id")) == (vault.cell, move["package"])
        and type(revision) is int
        and 0 < revision <= move["membership_revision"] < vault.revision,
        "Manifest identity or historical revision differs",
    )
    historical, _, _ = vault._snapshot(revision)
    require(
        historical["revision"] == revision
        and doc.get("membership_revision_id") == historical["unit_id"]
        and doc.get("membership_digest") == historical["digest"],
        "Manifest historical membership pins differ",
    )
    current, target = unchanged_target(vault, move["package"], revision)
    pins = {
        "manifest_revision": revision,
        "manifest_revision_id": historical["unit_id"],
        "manifest_membership_digest": historical["digest"],
    }
    return current, target, pins


def preview(vault, package, previous_operation):
    move = vault.moves.get(package)
    require(
        move and move.get("event") == "completed move" and move["operation"] == previous_operation,
        "Historical completed move changed",
    )
    # Verify only the small immutable manifest through the existing safe vault metadata read.
    # The file-host separately verifies the same hash and every pinned object at current HEAD.
    with vault.open(move["manifest"]) as stream:
        raw = stream.read(move["manifest"]["size"] + 1)
    require(
        len(raw) == move["manifest"]["size"] and hashlib.sha256(raw).hexdigest() == move["manifest"]["sha256"],
        "Verified manifest hash or size differs",
    )
    doc = json.loads(raw)
    header, (definition, entries), manifest_pins = manifest_snapshot(vault, move, doc)
    expected = {entry["association_id"] for entry in entries if entry["decision"] == "include"}
    require(
        expected and expected == {aid for aid, pid in vault.members.items() if pid == package},
        "Current Package membership differs",
    )
    vault._check_move(move, expected, allow_removal_rollover=True)
    folder = package_folder_of(definition.get("definition") or {})
    associations = {
        entry["association_id"]: in_package_folder(relative_path(entry["container_relative_path"]), folder)
        for entry in entries
        if entry["decision"] == "include"
    }
    require(
        all(
            item["path"] == "/" + vault.home["folder"] + "/" + associations[aid]
            for item in move["members"]
            for aid in item.get("association_ids", [])
        ),
        "Original path differs from current Package",
    )
    verify_original_placements(vault, move)
    inventory = [move["manifest"], *move["members"]]
    plan = {
        "cell": vault.cell,
        "package": package,
        "library": move["library"],
        "previous_operation": previous_operation,
        "previous_revision": move["membership_revision"],
        **({"placement_mode": move["placement_mode"]} if move.get("placement_mode") in ("in_place", "copy_retained") else {}),
        **manifest_pins,
        "membership_revision": vault.revision,
        "membership_revision_id": header["unit_id"],
        "membership_digest": header["digest"],
        "manifest": move["manifest"],
        "members": move["members"],
        "folder": folder,
        "associations": associations,
        "inventory_digest": digest(inventory),
        "object_count": len(inventory),
        "bytes": sum(row["size"] for row in inventory),
    }
    validate_manifest(plan, doc)
    plan["operation"] = digest_id(
        "move-revalidation",
        plan["cell"],
        package,
        previous_operation,
        plan["membership_revision_id"],
        plan["membership_digest"],
        plan["inventory_digest"],
    )
    return plan


def validate_manifest(plan, doc):
    require(
        (doc.get("container_id"), doc.get("package_id")) == (plan["cell"], plan["package"])
        and (doc.get("membership_revision"), doc.get("membership_revision_id"), doc.get("membership_digest"))
        == (plan["manifest_revision"], plan["manifest_revision_id"], plan["manifest_membership_digest"])
        and type(plan["manifest_revision"]) is int
        and 0 < plan["manifest_revision"] <= plan["previous_revision"] < plan["membership_revision"],
        "Manifest identity or historical membership pins changed",
    )
    originals = {aid: item for item in plan["members"] for aid in item.get("association_ids", [])}
    observed = {row["association_id"]: row for row in doc["files"]}
    pins = ("path", "operation", "commit", "sha256", "size")
    require(
        len(observed) == len(doc["files"])
        and observed.keys() == originals.keys()
        and all(all(observed[aid][key] == originals[aid][key] for key in pins) for aid in originals),
        "Original manifest pins differ",
    )
    derived = {row["path"]: row for row in plan["members"] if not row.get("association_ids")}
    seen = {row["path"]: row for row in doc.get("derivatives", [])}
    require(
        len(seen) == len(doc.get("derivatives", []))
        and seen.keys() == derived.keys()
        and all(all(seen[path][key] == derived[path][key] for key in pins) for path in derived),
        "Manifest derivative inventory differs",
    )


async def verify_on_file_host(vault, plan):
    """Existing content-addressed Seafile tree verification; no reads of old providers."""
    from server.studio.vault_tree import check_tree

    require(vault.library == plan["library"], "Wrong vault library")
    head = (await vault.api())["head_commit_id"]
    async with vault.read(plan["manifest"]["path"], head) as response:
        raw = await response.aread()
    manifest = plan["manifest"]
    require(
        len(raw) == manifest["size"] and hashlib.sha256(raw).hexdigest() == manifest["sha256"],
        "Current manifest hash or size differs",
    )
    validate_manifest(plan, json.loads(raw))
    inventory = [manifest, *plan["members"]]
    require(
        digest(inventory) == plan["inventory_digest"] and len(inventory) == plan["object_count"],
        "Inventory digest differs",
    )
    await asyncio.to_thread(check_tree, vault.library, head, inventory)
    require((await vault.api())["head_commit_id"] == head, "Vault head changed during verification")
    return {
        "operation": plan["operation"],
        "inventory_digest": plan["inventory_digest"],
        "object_count": len(inventory),
        "manifest_sha256": manifest["sha256"],
        "manifest_revision": plan["manifest_revision"],
        "manifest_revision_id": plan["manifest_revision_id"],
        "manifest_membership_digest": plan["manifest_membership_digest"],
        "head": head,
    }


def event_for(plan, proof, actor):
    require(isinstance(actor, str) and actor.strip(), "Explicit revalidation actor required")
    require(
        proof
        == {
            "operation": plan["operation"],
            "inventory_digest": plan["inventory_digest"],
            "object_count": plan["object_count"],
            "manifest_sha256": plan["manifest"]["sha256"],
            "manifest_revision": plan["manifest_revision"],
            "manifest_revision_id": plan["manifest_revision_id"],
            "manifest_membership_digest": plan["manifest_membership_digest"],
            "head": proof.get("head"),
        }
        and re.fullmatch(r"[0-9a-f]{40}", proof.get("head") or ""),
        "Verified tree proof differs",
    )
    return {
        "contract": "studio.vault-move/v1",
        "event": "completed move",
        "cell": plan["cell"],
        "package": plan["package"],
        "library": plan["library"],
        "operation": plan["operation"],
        "membership_revision": plan["membership_revision"],
        "actor": actor,
        "time": utcnow(),
        "commit": proof["head"],
        "members": plan["members"],
        "manifest": plan["manifest"],
        **({"placement_mode": plan["placement_mode"]} if plan.get("placement_mode") in ("in_place", "copy_retained") else {}),
        "revalidation": {
            key: plan[key]
            for key in (
                "previous_operation",
                "previous_revision",
                "manifest_revision",
                "manifest_revision_id",
                "manifest_membership_digest",
                "membership_revision_id",
                "membership_digest",
                "inventory_digest",
                "object_count",
            )
        }
        | {"proof": proof},
    }


def guard_append(vault, event, plan):
    """Recheck immutable head and prior operation inside the existing append lock."""
    header, _, _ = vault._snapshot(vault.revision)
    require(
        vault.revision == plan["membership_revision"]
        and header["unit_id"] == plan["membership_revision_id"]
        and header["digest"] == plan["membership_digest"],
        "Cell membership changed after preview",
    )
    manifest_header, _, _ = vault._snapshot(plan["manifest_revision"])
    require(
        manifest_header["unit_id"] == plan["manifest_revision_id"]
        and manifest_header["digest"] == plan["manifest_membership_digest"],
        "Manifest historical membership changed after preview",
    )
    latest = vault.moves.get(plan["package"])
    if latest and latest["operation"] == event["operation"]:
        require(
            latest.get("revalidation") == event["revalidation"]
            and latest["members"] == event["members"]
            and latest["manifest"] == event["manifest"],
            "Revalidation replay differs",
        )
        vault.require_completed(plan["package"])
        return True
    require(
        latest
        and latest["operation"] == plan["previous_operation"]
        and digest([latest["manifest"], *latest["members"]]) == plan["inventory_digest"],
        "Historical move changed after preview",
    )
    return False


async def run_cli(args):
    import httpx

    from server.studio.seafile_client import VaultClient

    base = os.environ["PROPRIA_WORKER_PLATFORM_URL"].rstrip("/")
    require(base.startswith("https://"), "Worker requires private HTTPS Platform endpoint")
    token = Path(os.environ["PROPRIA_VAULT_WORKER_TOKEN_FILE"]).read_text().strip()
    url = f"{base}/v1/studio/cells/{quote(args.cell, safe='')}/packages/{quote(args.package, safe='')}/revalidation"
    async with httpx.AsyncClient(timeout=600, trust_env=False, headers={"Authorization": "Bearer " + token}) as client:
        response = await client.get(url, params={"previous_operation": args.previous_operation})
        response.raise_for_status()
        plan = response.json()
        require(plan["membership_revision"] == args.revision, "Cell revision differs from request")
        if plan.get("already_completed"):
            require(not args.apply or args.inventory_digest == plan["inventory_digest"], "Completed proof differs")
            print(json.dumps(plan), flush=True)
            return
        async with VaultClient.from_env() as vault:
            proof = await verify_on_file_host(vault, plan)
        print(
            json.dumps(
                {
                    "operation": proof["operation"],
                    "object_count": proof["object_count"],
                    "bytes": plan["bytes"],
                    "inventory_digest": proof["inventory_digest"],
                    "manifest_sha256": proof["manifest_sha256"],
                    "manifest_revision": proof["manifest_revision"],
                    "manifest_revision_id": proof["manifest_revision_id"],
                    "manifest_membership_digest": proof["manifest_membership_digest"],
                    "head": proof["head"],
                }
            ),
            flush=True,
        )
        if args.apply:
            require(
                args.inventory_digest == plan["inventory_digest"] and args.actor,
                "Apply requires exact reviewed digest and actor",
            )
            result = await client.post(url, json={"plan": plan, "proof": proof, "actor": args.actor})
            result.raise_for_status()
            print(json.dumps(result.json()), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cell", required=True)
    parser.add_argument("--package", required=True)
    parser.add_argument("--previous-operation", required=True)
    parser.add_argument("--revision", type=int, required=True)
    parser.add_argument("--inventory-digest")
    parser.add_argument("--actor")
    parser.add_argument("--apply", action="store_true")
    asyncio.run(run_cli(parser.parse_args()))
