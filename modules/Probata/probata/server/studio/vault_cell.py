"""Select the Cell metadata that matches the committed Studio membership."""
import hashlib
import json

import yaml
from propria_containerkit.metadata_paths import CELL_METADATA


async def read_pin(store, pin):
    raw = bytearray()
    async for part in store.stream(pin["key"], version_id=pin["version"]):
        raw.extend(part)
    if len(raw) != pin["size"] or pin.get("sha256") and hashlib.sha256(raw).hexdigest() != pin["sha256"]:
        raise ValueError("Cell metadata digest mismatch")
    return bytes(raw)


async def select(data, store_for):
    prefix = data["home"]["prefix"] + CELL_METADATA + "/"
    groups = {}
    for pin in data["items"]:
        key = pin["key"]
        if not key.startswith(prefix):
            raise ValueError("Unexpected object outside Cell metadata")
        group = groups.setdefault((pin["storage_scheme"], pin["bucket"]), {})
        if key in group:
            raise ValueError("Ambiguous Cell metadata version")
        group[key] = pin
    matches = []
    for (scheme, _), pins in groups.items():
        if set(pins) != {prefix + name for name in ("container.yaml", "inventory.parquet", "manifest.json")}:
            raise ValueError("Incomplete Cell metadata set")
        meta = pins[prefix + "manifest.json"]
        manifest = json.loads(await read_pin(store_for(meta), meta))
        head = pins[prefix + "container.yaml"]
        container = yaml.safe_load(await read_pin(store_for(head), head))
        same = all(doc["container_id"] == data["cell"] and all(doc[k] == data[k] for k in (
            "membership_revision", "membership_digest", "membership_revision_id"))
                   for doc in (manifest, container))
        same = same and sorted(p["package_id"] for p in manifest["packages"]) == data["package_ids"]
        print(scheme, "Cell membership", manifest["membership_revision"], "matches", same, flush=True)
        if same:
            matches.append(pins)
    if len(matches) != 1:
        raise ValueError("Expected exactly one current Cell metadata set")
    return matches[0]


async def publish_metadata(vault, store, source, target, data, revalidate):
    """Refresh only the current derived Cell projection, never a Package original.

    Existing different bytes may be replaced only when the exact current contents
    are the previous, independently verified Cell metadata receipt. Source bytes
    are staged in memory and validated before publication; the library's existing
    expected-commit publisher retains the previous file revision.
    """
    names = {"container.yaml", "inventory.parquet", "manifest.json"}
    root = "/" + data["home"]["folder"] + "/" + CELL_METADATA + "/"
    source_prefix = data["home"]["prefix"] + CELL_METADATA + "/"
    path = str(target)
    name = path.removeprefix(root)
    if name not in names or path != root + name or source.get("key") != source_prefix + name:
        raise ValueError("Not a Cell metadata publication")
    raw = await read_pin(store, source)
    digest = hashlib.sha256(raw).hexdigest()
    existing = await vault.prepare(target)
    if not existing:
        # A new Cell retains the existing no-overwrite copy path. In particular,
        # a competing writer may create a directory or target during preparation.
        from server.studio.seafile_client import copy_verified

        await revalidate()
        saved = await copy_verified(vault, store, source, target)
        if (saved["sha256"], saved["size"]) != (digest, len(raw)):
            raise ValueError("Cell metadata copy differs from the pinned source")
        await revalidate()
        return saved

    head = (await vault.api())["head_commit_id"]
    before = await vault.checksum(target, head)
    if before == (digest, len(raw)):
        await revalidate()
        if (await vault.api())["head_commit_id"] != head:
            raise ValueError("Vault changed during Cell metadata verification")
        return dict(commit=head, sha256=digest, size=len(raw))

    if not source.get("sha256") or digest != source["sha256"]:
        raise ValueError("Cell metadata replacement requires an exact source checksum")
    previous = [row for row in data["verified"].values()
                if row.get("cell") == data["cell"] and row.get("package") is None
                and row.get("path") == path and row.get("library") == vault.library
                and type(row.get("membership_revision")) is int
                and row["membership_revision"] < data["membership_revision"]
                and (row.get("sha256"), row.get("size")) == before and row.get("commit")]
    if not previous:
        raise ValueError("Existing Cell metadata does not match an older verified receipt")
    prior = max(previous, key=lambda row: row["membership_revision"])
    if await vault.checksum(target, prior["commit"]) != before:
        raise ValueError("Older Cell metadata receipt no longer verifies")

    await revalidate()
    if (await vault.api())["head_commit_id"] != head:
        raise ValueError("Vault changed before Cell metadata publication")

    async def chunks():
        yield raw

    saved = await vault.publish(target, chunks(), len(raw), expected_commit=head)
    if (saved.get("path"), saved.get("library"), saved.get("sha256"), saved.get("size")) != (
            path, vault.library, digest, len(raw)):
        raise ValueError("Cell metadata publication receipt does not match pinned source")
    if await vault.checksum(target, saved["commit"]) != (digest, len(raw)):
        raise ValueError("Cell metadata publication readback differs")
    await revalidate()
    return dict(commit=saved["commit"], sha256=digest, size=len(raw))


async def verify_metadata_receipt(vault, source, target, row, revision, *, head=None):
    """Recheck a current metadata receipt before skipping or moving Pack originals."""
    if not row or row.get("package") is not None or row.get("path") != str(target) \
            or row.get("library") != vault.library or row.get("membership_revision") != revision \
            or row.get("source") != source or not row.get("commit") or not row.get("sha256") \
            or row.get("size") != source["size"] \
            or (source.get("sha256") and row["sha256"] != source["sha256"]):
        raise ValueError("Current Cell metadata receipt differs from the selected source")
    head = head or (await vault.api())["head_commit_id"]
    expected = (row["sha256"], row["size"])
    if await vault.checksum(target, row["commit"]) != expected or await vault.checksum(target, head) != expected:
        raise ValueError("Current Cell metadata receipt no longer verifies")
    if (await vault.api())["head_commit_id"] != head:
        raise ValueError("Vault changed during Cell metadata receipt verification")
