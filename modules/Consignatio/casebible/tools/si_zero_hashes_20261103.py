#!/usr/bin/env python3
"""Compute the MD5 and SHA-1 of an all-zero file for every size in a list.

Inputs: stdin, one byte size per line (any order, duplicates allowed). Output: stdout CSV
`size,md5,sha1`, one row per distinct size. No side effects; reads and writes nothing else.
A copy whose hash equals the zero hash for its size is all zeros, so the catalog can find
zero-filled files without downloading them. Pick this over reading files: it needs only the
sizes and hashes the catalog already holds. It feeds zeros once up to the largest size and
snapshots the hash at each size, so the cost is one pass over the largest size, not the sum.

Byline: Claude Code · Opus 5.5 · 2026-11-03 (same method as the 2026-09-13 corruption hunt)
"""
import hashlib
import sys

sizes = sorted({int(line) for line in sys.stdin if line.strip() and int(line) > 0})
md5, sha1 = hashlib.md5(), hashlib.sha1()
block = bytes(8 << 20)
done = 0
out = sys.stdout
for size in sizes:
    while done < size:
        n = min(len(block), size - done)
        chunk = block if n == len(block) else block[:n]
        md5.update(chunk)
        sha1.update(chunk)
        done += n
    out.write(f"{size},{md5.copy().hexdigest()},{sha1.copy().hexdigest()}\n")
