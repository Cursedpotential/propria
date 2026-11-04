#!/usr/bin/env python3
"""Rewrite tracked code from the old catalog schemas to the single si catalog.

Inputs: a Git checkout (argv 1) and the old,new name map (argv 2, si_merge_map exported as CSV:
old_schema,old_name,new_name,objtype). Output: edited files in place and a count per file on stdout.
Side effects: writes only tracked text files in that checkout; line endings are kept. Receipts, logs,
transcripts and dated planning records are left as written, because they record what was true then.
Pick this over a hand sed: raw_duck is rewritten by prefix, the other schemas by exact table name, so
words like media.photos in front-end code or a Python module named catalog_reconcile stay untouched.

Byline: Claude Code · Opus 5.5 · 2026-11-02
"""
import csv
import re
import subprocess
import sys

root, map_path = sys.argv[1], sys.argv[2]
rows = list(csv.reader(open(map_path, encoding="utf-8")))
raw_names = {r[1]: r[2] for r in rows if r[0] == "raw_duck"}
others = {(r[0], r[1]): r[2] for r in rows if r[0] != "raw_duck"}

CODE = (".py", ".go", ".sql", ".sh", ".yaml", ".yml", ".toml", ".surql")
FRONT = (".ts", ".tsx", ".mjs", ".js")
SKIP = re.compile(
    r"(^|/)(docs/receipts|receipts|docs/transcripts|transcripts|docs/planning|planning|to_be_deleted|\.reconciliation|node_modules|dist)(/|$)"
    r"|(^|/)LOG\.md$|si_merge_rewrite_20261102\.py$|si_merge_up_20261102\.sql$"
)
CURRENT_MD = re.compile(r"(^|/)(AGENTS|AGENT_MEMORY|SYSTEM-BOUNDARIES)\.md$|^docs/agents/")

other_re = re.compile(
    r"\b(" + "|".join(sorted({s for s, _ in others}, key=len, reverse=True)) + r")\.(\"?)([A-Za-z0-9_]+)\2(?![A-Za-z0-9_])"
)


def other_sub(m):
    new = others.get((m.group(1), m.group(3)))
    if not new:
        return m.group(0)
    return f"si.{m.group(2)}{new}{m.group(2)}"


def literal_sub(line):
    """Prefix a table named as a string next to a raw_duck schema literal on the same line."""
    if not re.search(r"(table_schema|nspname|schemaname)\s*=\s*'raw_duck'", line):
        return line
    return re.sub(
        r"((?:table_name|relname|tablename)\s*=\s*')([A-Za-z0-9_]+)(')",
        lambda m: m.group(1) + raw_names.get(m.group(2), m.group(2)) + m.group(3),
        line,
    )


def rewrite(text, front):
    text = "".join(literal_sub(line) for line in text.splitlines(keepends=True))
    if not front:
        text = other_re.sub(other_sub, text)
    text = re.sub(r'\braw_duck\."([A-Za-z0-9_]+)"', r'si."si_\1"', text)
    text = re.sub(r"\braw_duck\.", "si.si_", text)
    return re.sub(r"\braw_duck\b", "si", text)


files = subprocess.run(["git", "-C", root, "ls-files"], capture_output=True, text=True, encoding="utf-8", check=True).stdout.splitlines()
changed = 0
for rel in files:
    if SKIP.search(rel):
        continue
    is_code = rel.endswith(CODE)
    is_front = rel.endswith(FRONT)
    if not (is_code or is_front or CURRENT_MD.search(rel)):
        continue
    path = f"{root}/{rel}"
    try:
        raw = open(path, "rb").read().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        continue
    new = rewrite(raw, is_front)
    if new != raw:
        open(path, "wb").write(new.encode("utf-8"))
        changed += 1
        print(rel)
print("changed", changed, file=sys.stderr)
