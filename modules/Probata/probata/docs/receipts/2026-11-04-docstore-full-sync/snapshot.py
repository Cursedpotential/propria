"""Snapshot every Docstore document, chunk and chunk_of edge as hashes, and diff two snapshots.

Usage:
  python snapshot.py take <scripts/docstore dir> <out.jsonl>
  python snapshot.py diff <before.jsonl> <after.jsonl>

Hashes are computed in SurrealDB (crypto::sha256), so bodies, texts and vectors never leave the
server. One JSON line per record: {"t": table, "id": ..., fields...}. Read-only.

Byline: Claude Code · Opus 5.5 · 2026-11-04 (baseline for the first CocoIndex 1.1.0 full sync).
"""
import asyncio
import json
import sys
from collections import Counter

QUERIES = {
    "document": "SELECT <string>id AS id, source_path, status, content_hash, crypto::sha256(body ?? '') AS body_h, "
                "<string>updated AS updated FROM document ORDER BY id START $s LIMIT $n;",
    "chunk": "SELECT <string>id AS id, source_path, ordinal, status, crypto::sha256(text ?? '') AS text_h, "
             "crypto::sha256(<string>(embedding ?? [])) AS vec_h FROM chunk ORDER BY id START $s LIMIT $n;",
    "chunk_of": "SELECT <string>id AS id, <string>in AS in, <string>out AS out FROM chunk_of ORDER BY id START $s LIMIT $n;",
}
PAGE = 1000


def _rows(r):
    while isinstance(r, list) and len(r) == 1 and isinstance(r[0], list):
        r = r[0]
    return r or []


async def take(docstore_dir, out):
    sys.path.insert(0, docstore_dir)
    import sq
    db = await sq.connect("docs", "probata", "docs")
    counts = Counter()
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        for table, q in QUERIES.items():
            start = 0
            while True:
                rows = _rows(await db.query(q, {"s": start, "n": PAGE}))
                for row in rows:
                    f.write(json.dumps({"t": table, **row}, sort_keys=True, default=str) + "\n")
                counts[table] += len(rows)
                if len(rows) < PAGE:
                    break
                start += PAGE
    await db.close()
    print(dict(counts))


def load(path):
    out = {}
    for line in open(path, encoding="utf-8"):
        r = json.loads(line)
        out[(r["t"], r["id"])] = r
    return out


def diff(a_path, b_path):
    a, b = load(a_path), load(b_path)
    report = Counter()
    examples = {}
    for key in a.keys() | b.keys():
        t = key[0]
        if key not in b:
            kind = "removed"
        elif key not in a:
            kind = "added"
        elif a[key] == b[key]:
            kind = "same"
        else:
            changed = sorted(k for k in a[key].keys() | b[key].keys() if a[key].get(k) != b[key].get(k))
            kind = "changed:" + ",".join(changed)
        report[(t, kind)] += 1
        examples.setdefault((t, kind), key[1])
    for (t, kind), n in sorted(report.items()):
        print(f"{t:9} {kind:40} {n:6}  e.g. {examples[(t, kind)] if kind != 'same' else ''}")


if __name__ == "__main__":
    if sys.argv[1] == "take":
        asyncio.run(take(sys.argv[2], sys.argv[3]))
    else:
        diff(sys.argv[2], sys.argv[3])
