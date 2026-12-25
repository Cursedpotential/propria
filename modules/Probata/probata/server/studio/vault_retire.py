"""Finish a reviewed Studio move against the same verified inventory, including on resume."""

import hashlib
from xml.etree import ElementTree

from propria_containerkit.workspace import digest_id
from server.studio.vault_manifest import manifest_bytes, members_for, metadata_fields, metadata_member
from server.studio.vault_tree import check_tree


async def finish(vault, data, operation_id, record, store_for):
    manifest = data["verified"][operation_id]
    if manifest["source"] is not None or data["latest"][manifest["operation"]] != manifest:
        raise ValueError("Expected the verified generated manifest")
    ops = list(manifest["inventory_operations"])
    if not data.get("operation_id"):
        ops.append(manifest["replaces"]["operation"])
    sources = [data["verified"][op] for op in ops]
    if len(set(ops)) != len(ops) or any(r["library"] != vault.library for r in sources):
        raise ValueError("Invalid move inventory")
    sources = [r for r in sources if r["source"] is not None]
    pins = {r["source"]["key"]: r["source"] for r in sources}
    if data.get("operation_id"):
        pins = data["items"]
        if len(sources) != len(pins) or any(row["source"] not in pins.values() for row in sources):
            raise ValueError("Unexpected source in pending Package")
    if len(pins) != len(sources) or data.get("items", pins) != pins:
        raise ValueError("Studio source inventory changed")
    state = dict(data, items=pins)
    if any(data["latest"][op]["event"].startswith("source removal") for op in ops):
        state["retiring_manifest"] = manifest
    baseline, members = members_for(state, vault.library)
    if baseline is None:
        fields = metadata_fields(data, vault.library, "package.yaml", data["package_metadata"]["package.yaml"].encode())
        saved = data["verified"][fields["operation"]]
        if any(saved[k] != v for k, v in fields.items()):
            raise ValueError("Unexpected Package definition")
        members.append(metadata_member(saved))
    if baseline != manifest.get("replaces") or manifest["inventory_operations"] != [m["operation"] for m in members]:
        raise ValueError("Mismatch between original manifest and move receipts")
    if manifest["membership_revision"] != data["membership_revision"]:
        raise ValueError("Membership changed after manifest publication")
    expected = await manifest_bytes(vault, data, baseline, members)
    if hashlib.sha256(expected).hexdigest() != manifest["sha256"]:
        raise ValueError("Manifest does not describe the verified vault originals and derivatives")
    head = (await vault.api())["head_commit_id"]
    if await vault.checksum(manifest["path"], head) != (manifest["sha256"], manifest["size"]):
        raise ValueError("Manifest changed before retirement")
    check_tree(vault.library, head, [manifest, *members])
    checked_buckets = set()
    for row in sources:
        src = row["source"]
        if src["storage_scheme"] == "seafile":
            if (src["bucket"] != vault.library or "/" + src["key"] != row["path"]
                    or src["version"] != row["commit"] or data["latest"][row["operation"]] != row):
                raise ValueError("In-place original differs from its verified source")
            continue
        if src["storage_scheme"] == "linode" and src["bucket"] not in checked_buckets:
            status = await store_for(src).request("GET", "", params={"versioning": ""})
            status.raise_for_status()
            if ElementTree.fromstring(status.content).findtext("{*}Status") != "Enabled":
                raise ValueError("Removal requires recoverable object versions")
            checked_buckets.add(src["bucket"])
        if data["latest"][row["operation"]]["event"] in ("source removal intent", "source removal verified"):
            continue
        store = store_for(src)
        pin = await store.head_optional(src["key"])
        if (not pin or pin["version"] != src["version"] or pin["size"] != row["size"]
                or (src.get("provider_md5") and pin.get("provider_md5") != src["provider_md5"])
                or (not src.get("retain_source") and pin.get("can_trash") is False)):
            raise ValueError("Source changed or unavailable for removal")
    if (await vault.api())["head_commit_id"] != head:
        raise ValueError("Vault revision changed during preflight")
    for row in sources:
        op = row["operation"]
        src = row["source"]
        if src["storage_scheme"] == "seafile" or src.get("retain_source"):
            continue
        store = store_for(src)
        latest = data["latest"][op]["event"]
        if latest == "source removal verified":
            if await store.head_optional(src["key"]) is not None:
                raise ValueError("Source path has reappeared")
            continue
        fields = {k: row[k] for k in ("path", "operation", "source", "size", "sha256", "commit")}
        if latest != "source removal intent":
            await record("source removal intent", source_state="present", **fields)
        disposition = await store.hide_version(src["key"], src["version"])
        if await store.head_optional(src["key"]) is not None:
            raise ValueError("Source removal not confirmed")
        if src["storage_scheme"] == "linode":
            retained = await store.head_optional(src["key"], src["version"])
            if not retained or retained["size"] != row["size"]:
                raise ValueError("Removed source version could not be verified")
        await record("source removal verified", source_state="absent", disposition=disposition, **fields)
        print(op, "source removal verified", flush=True)
    operation = digest_id("move", data["cell"], data["package"], manifest["operation"], data["membership_revision"])
    receipt = {k: manifest[k] for k in ("operation", "commit", "path", "sha256", "size", "inventory_operations")}
    native = bool(sources) and all(row["source"]["storage_scheme"] == "seafile" for row in sources)
    retained = bool(sources) and all(row["source"].get("retain_source") for row in sources)
    await record("completed move", contract="studio.vault-move/v1", operation=operation,
                 members=members, manifest=receipt, commit=head,
                 **({"placement_mode": "in_place"} if native else {"placement_mode": "copy_retained"} if retained else {}))
    return operation
