"""Stream current, revision-pinned Drive metadata from a configured Holdings root."""

import argparse
import json
import os
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from direct_providers import DRIVE_FOLDER, DriveRoot
from provider_credentials import credential
from provider_dav_auth import configured_mounts


def inventory(binding, secrets, observed_at, *, limit=None):
    root = DriveRoot(credential(secrets, binding), binding["folder_id"], binding.get("managed_directories", ()))
    counts = Counter()
    pending = [((), root.folder_id)]
    while pending:
        directory, folder_id = pending.pop()
        # Finish this listing before opening another folder to release its metadata pages.
        for item in root._children(folder_id):
            name = item["name"]
            if not name or name in (".", "..") or any(c in name for c in "/\\\0") or len(directory) >= 32:
                counts["unaddressable"] += 1
                continue
            path = (*directory, name)
            if item["mimeType"] == DRIVE_FOLDER:
                pending.append((path, item["id"]))
                counts["folders"] += 1
                continue
            counts["files_seen"] += 1
            revision = item.get("headRevisionId")
            if not revision or not item.get("capabilities", {}).get("canDownload") or item.get("size") is None:
                counts["without_exact_download"] += 1
                continue
            checksum = item.get("sha256Checksum", "")
            if not re.fullmatch(r"[a-f0-9]{64}", checksum):
                counts["without_provider_digest"] += 1
                continue
            counts["pinned"] += 1
            yield {"kind": "file", "provider": binding["provider"], "account": binding["account"],
                   "root": binding["root"], "native_id": item["id"], "native_version": revision,
                   "locator": "/".join(filter(None, (binding["locator_prefix"].rstrip("/"), *path))),
                   "size": int(item["size"]), "media_type": item["mimeType"], "observed_at": observed_at,
                   "digests": [{"algorithm": "sha256", "scope": "full", "source": "drive_file_metadata",
                                "value": checksum, "verified": True}]}
            if limit is not None and counts["pinned"] >= limit:
                yield {"kind": "summary", "complete": False, "counts": dict(counts)}
                return
    yield {"kind": "summary", "complete": True, "counts": dict(counts)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("location", help="Configured Holdings location label")
    parser.add_argument("--limit", type=int, help="Stop after this many pinned files for a bounded inventory")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("limit must be positive")
    config = json.loads(Path(os.environ["HOLDINGS_PROVIDER_CONFIG"]).read_bytes())
    bindings = [root for label, root in configured_mounts(config) if label == args.location and root["provider"] == "gdrive"]
    if len(bindings) != 1:
        parser.error("select one configured Google Drive location")
    secrets = Path(os.environ["HOLDINGS_PROVIDER_SECRET_DIR"])
    for event in inventory(bindings[0], secrets, datetime.now(timezone.utc).isoformat(), limit=args.limit):
        print(json.dumps(event, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
