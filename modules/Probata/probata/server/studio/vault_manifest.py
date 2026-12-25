"""Reconcile a verified Studio inventory with the existing Seafile Package manifest."""
import hashlib
import json
from pathlib import PurePosixPath
from urllib.parse import quote

from propria_containerkit.metadata_paths import PACKAGE_METADATA
from propria_containerkit.workspace import digest_id
from server.studio.vault_retained import retained_plan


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
        if src.get("retain_source"):
            item["source_retained"] = True
            item["provider_md5"] = src.get("provider_md5")
            item["provider_version"] = src["version"]
            item["provider_source"] = dict(src)
        members.append(dict(item, association_ids=ids, role="original" if ids else role))
    if data.get("operation_id"):
        if paths or baseline or not members or any(m["role"] != "original" for m in members):
            raise ValueError("Pending Package inventory differs from reviewed originals")
        if data.get("extract_archive"):
            extracted = [row for row in data["verified"].values() if row.get("archive_operation")]
            originals = {item["operation"] for item in members}
            failures = [row for row in data["latest"].values()
                        if row.get("archive_operation") and row["event"] == "failed"]
            if not (extracted or failures) or any(row["archive_operation"] not in originals
                    for row in [*extracted, *failures]) or any(
                        row != data["latest"][row["operation"]] for row in extracted):
                raise ValueError("Archive extraction receipts are incomplete")
            for row in sorted(extracted, key=lambda row: row["path"]):
                members.append({k: row[k] for k in ("path", "operation", "commit", "size", "sha256",
                                                    "archive_operation", "archive_member")}
                               | ({"archive_crc32": row["archive_crc32"]} if row.get("archive_crc32") else {})
                               | {"association_ids": [], "role": "derivative"})
        return None, members
    if paths or not baseline or not members:
        raise ValueError("Missing associations or Package manifest")
    recovered = []
    if data.get("retained_sms"):
        _, expected = retained_plan(data, library)
        for pair in sorted(expected):
            fields = expected[pair]
            row = data["verified"][fields["operation"]]
            if any(row[k] != v for k, v in fields.items()):
                raise ValueError("Retained part does not match verified copy")
            recovered.append(row)
    elif data.get("retiring_manifest"):
        # Once removal starts the source inventory is incomplete. Replay the signed-off order.
        recovered = [data["verified"][op] for op in data["retiring_manifest"]["inventory_operations"]
                     if data["verified"][op]["source"] is None]
    elif any(row.get("xml_operation") for row in data["latest"].values()):
        raise ValueError("Retained SMS inventory is required for this Package")
    originals = {m["operation"] for m in members if m["role"] == "original"}
    for row in recovered:
        if (row["library"] != library or row["package"] != data["package"]
                or row["xml_operation"] not in originals or row != data["latest"][row["operation"]]):
            raise ValueError("Retained part does not belong to this XML")
        members.append(dict(path=row["path"], operation=row["operation"], commit=row["commit"],
                            size=row["size"], sha256=row["sha256"], association_ids=[], role="derivative"))
    return baseline, members


async def manifest_bytes(vault, data, baseline, members):
    if baseline is None:
        raw = data["package_metadata"]["manifest.json"]
    else:
        async with vault.read(baseline["path"], baseline["commit"]) as response:
            raw = await response.aread()
        if hashlib.sha256(raw).hexdigest() != baseline["sha256"]:
            raise ValueError("Unverified baseline manifest")
    doc = json.loads(raw)
    if (doc["container_id"], doc["package_id"]) != (data["cell"], data["package"]):
        raise ValueError("Manifest belongs to a different Package")
    originals = {aid: m for m in members for aid in m["association_ids"]}
    if len(doc["files"]) != len(originals) or {f["association_id"] for f in doc["files"]} != originals.keys():
        raise ValueError("Package manifest and vault associations differ")
    for entry in doc["files"]:
        item = originals[entry["association_id"]]
        if entry["package_id"] != data["package"] or "provenance" in entry:
            raise ValueError("Unexpected original manifest entry")
        entry["provenance"] = {k: entry.pop(k) for k in ("uri", "b2", "version_state", "unpinned_reason")
                               if k in entry}
        entry.update({k: item[k] for k in ("path", "operation", "commit", "sha256", "size")})
        if item.get("source_retained"):
            entry["provenance"].update(source_retained=True, provider_md5=item.get("provider_md5"),
                                       provider_version=item["provider_version"], provider_source=item["provider_source"])
        entry.update(library=vault.library, uri="seafile://" + vault.library + quote(item["path"]),
                     version_state="pinned", unpinned_reason=None)
    derived = [m for m in members if m["role"] != "original"]
    if doc.get("derivatives") and doc["derivatives"] != derived:
        raise ValueError("Existing derivative inventory needs reconciliation")
    doc["derivatives"] = derived
    if data.get("extract_archive"):
        failures = [row for row in data["latest"].values()
                    if row.get("archive_operation") and row["event"] == "failed"]
        doc["archive_extraction"] = {
            "status": "partial" if failures else "complete",
            **({"selected_members": data["archive_members"]} if data.get("archive_members") else {}),
            "verified_count": sum(bool(m.get("archive_operation")) for m in derived),
            "failed": [{k: row[k] for k in ("operation", "path", "archive_operation", "archive_member",
                                             "size", "sha256", "error", "observed")}
                       for row in sorted(failures, key=lambda row: row["path"])],
        }
    return (json.dumps(doc, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def metadata_fields(data, library, name, raw):
    folder, = {entry["path"].split("/", 1)[0] for entry in data["files"]}
    path = str(PurePosixPath("/", data["home"]["folder"], folder, PACKAGE_METADATA, name))
    sha = hashlib.sha256(raw).hexdigest()
    op = digest_id("metadata", library, path, data["operation_id"], sha)
    return dict(operation=op, source=None, path=path, size=len(raw), sha256=sha)


def metadata_member(receipt):
    return dict({k: receipt[k] for k in ("path", "operation", "commit", "size", "sha256")},
                association_ids=[], role="metadata")


async def publish_new(vault, data, record, name, raw, **extra):
    fields = metadata_fields(data, vault.library, name, raw) | extra
    prior = data["latest"].get(fields["operation"])
    if prior and any(prior[k] != v for k, v in fields.items()):
        raise ValueError("Pending metadata changed")
    if prior and prior["event"] == "verified copy":
        return prior
    if not prior or prior["event"] == "failed":
        await record("transfer intent", **fields)
    elif prior["event"] != "transfer intent":
        raise ValueError("Unexpected metadata journal state")
    path = vault._path(fields["path"])
    exists = await vault.prepare(path)
    if not exists:
        async def chunks():
            yield raw
        await vault.upload(path, chunks(), len(raw))
    head = (await vault.api())["head_commit_id"]
    if await vault.checksum(path, head) != (fields["sha256"], fields["size"]):
        raise ValueError("Package metadata differs at vault destination")
    fields["commit"] = head
    await record("verified copy", **fields)
    return fields


async def publish_manifest(vault, data, record):
    baseline, members = members_for(data, vault.library)
    if baseline is None:
        definition = data["package_metadata"]["package.yaml"].encode()
        saved = await publish_new(vault, data, record, "package.yaml", definition)
        members.append(metadata_member(saved))
        raw = await manifest_bytes(vault, data, baseline, members)
        result = await publish_new(vault, data, record, "manifest.json", raw,
                                   inventory_operations=[m["operation"] for m in members])
        return result, members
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
            prior, = [row for row in data["verified"].values()
                      if row["source"] is None and row.get("replaces") == baseline
                      and row["inventory_operations"] == fields["inventory_operations"]
                      and row["library"] == vault.library and row["path"] == path
                      and (row["sha256"], row["size"]) == (checksum, size)]
            fields["supersedes"] = prior["operation"]
        await record("transfer intent", **fields)
    elif previous["event"] == "transfer intent" and previous.get("supersedes"):
        fields["supersedes"] = previous["supersedes"]
    elif previous["event"] != "transfer intent":
        raise ValueError("Unexpected manifest state")
    if (checksum, size) != (sha, len(raw)):
        prior = data["verified"][fields.get("supersedes", baseline["operation"])]
        if (checksum, size) != (prior["sha256"], prior["size"]):
            raise ValueError("Unexpected manifest revision")

        async def chunks():
            yield raw

        published = await vault.publish(path, chunks(), len(raw), expected_commit=head)
        head = published["commit"]
    fields["commit"] = head
    await record("verified copy", **fields)
    return fields, members
