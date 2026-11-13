"""Cutover step: per-table counts on surreal-analysis compared with the freeze-time counts from surreal-case.

Byline: Claude Code · Opus 5.5 · 2026-11-13. Runs on ovh-files as root. Prints every mismatch and a summary.
"""
import json, sys
sys.argv = [sys.argv[0], "analysis", "http://100.91.190.107:8479"]
import importlib.util
spec = importlib.util.spec_from_file_location("ce", "/root/cutover_export.py")
ce = importlib.util.module_from_spec(spec); spec.loader.exec_module(ce)

before = json.load(open(ce.OUT + "/counts.json"))
after = ce.counts()
json.dump(after, open(ce.OUT + "/counts-after.json", "w"), indent=1)
bad = 0
for db, tables in before.items():
    for t, n in tables.items():
        m = after.get(db, {}).get(t)
        if m != n:
            bad += 1; print(f"MISMATCH {db}.{t}: before {n} after {m}")
    for t in set(after.get(db, {})) - set(tables):
        print(f"EXTRA {db}.{t}: {after[db][t]}")
print(f"tables compared: {sum(len(v) for v in before.values())}, mismatches: {bad}")
