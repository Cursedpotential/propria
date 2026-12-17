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
