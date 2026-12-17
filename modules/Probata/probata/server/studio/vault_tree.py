"""Check that every verified Seafile file object is still at its recorded path."""
import json
import os
import re
import zlib
from functools import cache
from pathlib import Path
from uuid import UUID


def check_tree(library, head, members):
    root = Path(os.environ["SEAFILE_METADATA_ROOT"]) / "storage"
    repo = str(UUID(library))

    @cache
    def read(kind, oid):
        if not re.fullmatch("[0-9a-f]{40}", oid):
            raise ValueError("Invalid Seafile object identity")
        raw = (root / kind / repo / oid[:2] / oid[2:]).read_bytes()
        return json.loads(raw if raw.startswith(b"{") else zlib.decompress(raw))

    def resolve(commit, path):
        current = read("commits", commit)
        if current["commit_id"] != commit or current["repo_id"] != repo:
            raise ValueError("Wrong library or revision")
        oid = current["root_id"]
        for name in path.split("/")[1:]:
            entry, = [e for e in read("fs", oid)["dirents"] if e["name"] == name]
            oid = entry["id"]
        return oid, entry["size"]

    for row in members:
        pinned = resolve(row["commit"], row["path"])
        if pinned[1] != row["size"] or pinned != resolve(head, row["path"]):
            raise ValueError("Verified Seafile object is no longer current")
