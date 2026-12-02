"""Merge Propria's catalog entries into the upstream ContextForge catalog at image build.

Usage: merge_catalog.py <upstream /app/mcp-catalog.yml> <propria mcp-catalog.yml>
Writes the merged list back over the upstream file. Upstream entries stay exactly as
shipped; when one of ours clashes on id or name, ours gets "-propria" on its id and
" (Propria)" on its name, so both appear (owner 2026-12-02 13:40).
"""
import sys

import yaml

upstream_path, ours_path = sys.argv[1], sys.argv[2]
with open(upstream_path, encoding="utf-8") as f:
    upstream = yaml.safe_load(f)
with open(ours_path, encoding="utf-8") as f:
    ours = yaml.safe_load(f)

servers = upstream["catalog_servers"]
ids = {s["id"] for s in servers}
names = {str(s.get("name", "")).lower() for s in servers}
for entry in ours["catalog_servers"]:
    if entry["id"] in ids or str(entry.get("name", "")).lower() in names:
        print(f"clash: {entry['id']} -> {entry['id']}-propria")
        entry["id"] = f"{entry['id']}-propria"
        entry["name"] = f"{entry['name']} (Propria)"
    servers.append(entry)

for key in ("categories", "auth_types"):
    merged = list(upstream.get(key) or [])
    merged += [v for v in ours.get(key) or [] if v not in merged]
    upstream[key] = merged

with open(upstream_path, "w", encoding="utf-8") as f:
    yaml.safe_dump(upstream, f, sort_keys=False, allow_unicode=True)
print(f"catalog entries: {len(servers)}")
