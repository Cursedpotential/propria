"""Reconcile a verified Studio inventory with the existing Seafile Package manifest."""
import hashlib
import json
from pathlib import PurePosixPath

from propria_containerkit.metadata_paths import PACKAGE_METADATA
from propria_containerkit.workspace import digest_id


def members_for(data, library):
    prefix = data["home"]["prefix"]
    folder = "/" + data["home"]["folder"] + "/"
    paths = {}
    for f in data["files"]:
        paths.setdefault(folder + f["path"], []).append(f["association_id"])
    members = []
    baseline = None
    for key, src in sorted(data["items"].items()):
        path = folder + key.removeprefix(prefix)
        op = digest_id("seafile", data["cell"], key, src["version"], library, path)
        verified = data["verified"][op]
        if (verified["source"] != src or verified["path"] != path or verified["library"] != library
                or verified["size"] != src["size"] or verified["package"] != data["package"]
                or src.get("sha256") and verified["sha256"] != src["sha256"]):
            raise ValueError("Unexpected verification receipt")
        item = {k: verified[k] for k in ("path", "operation", "commit", "size", "sha256")}
        if path.endswith(f"/{PACKAGE_METADATA}/manifest.json"):
            if baseline:
                raise ValueError("More than one Package manifest")
            baseline = item
            continue
        ids = paths.pop(path, [])
        role = "metadata" if PACKAGE_METADATA in PurePosixPath(path).parts else "derivative"
        members.append(dict(item, association_ids=ids, role="original" if ids else role))
    if paths or not baseline or not members:
        raise ValueError("Missing associations or Package manifest")
    return baseline, members


async def manifest_bytes(vault, data, baseline, members):
    async with vault.read(baseline["path"], baseline["commit"]) as response:
        raw = await response.aread()
    if hashlib.sha256(raw).hexdigest() != baseline["sha256"]:
        raise ValueError("Unverified baseline manifest")
    doc = json.loads(raw)
    if (doc["container_id"], doc["package_id"]) != (data["cell"], data["package"]):
        raise ValueError("Manifest belongs to a different Package")
    derived = [m for m in members if m["role"] != "original"]
    if doc.get("derivatives") and doc["derivatives"] != derived:
        raise ValueError("Existing derivative inventory needs reconciliation")
    doc["derivatives"] = derived
    return (json.dumps(doc, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


async def publish_manifest(vault, data, record):
    baseline, members = members_for(data, vault.library)
    path = baseline["path"]
    raw = await manifest_bytes(vault, data, baseline, members)
    sha = hashlib.sha256(raw).hexdigest()
    op = digest_id("manifest", vault.library, path, baseline["operation"], sha)
    fields = dict(operation=op, source=None, path=path, size=len(raw), sha256=sha,
                  replaces=baseline, inventory_operations=[m["operation"] for m in members])
    previous = data["latest"].get(op)
    head = (await vault.api())["head_commit_id"]
    checksum, size = await vault.checksum(path, head)
    if previous and previous["event"] == "verified copy":
        if (checksum, size) != (sha, len(raw)):
            raise ValueError("Manifest changed after verification")
        return previous, members
    if not previous or previous["event"] == "failed":
        if (checksum, size) != (baseline["sha256"], baseline["size"]):
            raise ValueError("Vault manifest has changed")
        await record("transfer intent", **fields)
    elif previous["event"] != "transfer intent":
        raise ValueError("Unexpected manifest state")
    if (checksum, size) != (sha, len(raw)):
        if (checksum, size) != (baseline["sha256"], baseline["size"]):
            raise ValueError("Unexpected manifest revision")

        async def chunks():
            yield raw

        published = await vault.publish(path, chunks(), len(raw), expected_commit=head)
        head = published["commit"]
    fields["commit"] = head
    await record("verified copy", **fields)
    return fields, members
