#!/usr/bin/env python3
# Byline: Claude Code · Fable 5 · 2026-11-10
"""Find-9: content grep as a search mode — ugrep over ONE named B2 folder, never unscoped.

Runs on ovh-files next to the data. Lists the scope first and REFUSES to read anything when the
scope is empty, is the bucket root, or exceeds the file/byte caps (the corpus is 5.66 TB and grep
reads every byte it searches — Matt, 2026-11-10 09:48/09:51: grep is "another search mode", the
tool is ugrep, bounded scope only). Files are streamed with `rclone cat` straight into ugrep, so
nothing lands on disk. Compressed files are searched through ugrep's -z.

Inputs: --scope (a key prefix inside b2:salem-data, required), --pattern (required), optional
--glob (file-name filter), --max-files (500), --max-mib (512), --max-matches (200).
Output: `path:line:text` matches plus a summary line. Side effects: read-only B2 GETs.
Pick this over vector or name search when the words must appear literally inside file contents.
"""
import argparse
import subprocess
import sys
import time

RCLONE = ["rclone", "--config", "/home/ubuntu/.config/rclone/rclone.conf"]
BUCKET = "b2:salem-data"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--scope", required=True, help="key prefix inside b2:salem-data, e.g. db_backups/surrealdb/fct-archive-20261109/")
    ap.add_argument("--pattern", required=True)
    ap.add_argument("--glob", default=None, help="only file names matching this glob (rclone --include)")
    ap.add_argument("--max-files", type=int, default=500)
    ap.add_argument("--max-mib", type=int, default=512)
    ap.add_argument("--max-matches", type=int, default=200)
    args = ap.parse_args()

    scope = args.scope.strip().strip("/")
    if not scope:
        print("REFUSED: an empty scope would grep the whole bucket (5.66 TB). Name one folder.", file=sys.stderr)
        return 2

    listing = RCLONE + ["lsf", f"{BUCKET}/{scope}", "-R", "--files-only", "--format", "sp"]
    if args.glob:
        listing += ["--include", args.glob]
    out = subprocess.run(listing, capture_output=True, text=True, timeout=600)
    if out.returncode != 0:
        print(f"REFUSED: listing failed for {scope!r}: {out.stderr.strip()[:300]}", file=sys.stderr)
        return 2
    files = []
    total = 0
    for line in out.stdout.splitlines():
        size, _, path = line.partition(";")
        files.append((int(size), path))
        total += int(size)
    if not files:
        print(f"No files under {scope!r}.")
        return 0
    if len(files) > args.max_files or total > args.max_mib * 1024 * 1024:
        print(f"REFUSED: {len(files)} files, {total/1048576:.0f} MiB under {scope!r} exceed the bounds "
              f"({args.max_files} files / {args.max_mib} MiB). Narrow the scope or raise them knowingly.", file=sys.stderr)
        return 2

    print(f"scope {scope!r}: {len(files)} files, {total/1048576:.1f} MiB — grepping for {args.pattern!r}", flush=True)
    started = time.time()
    matches = 0
    scanned = 0
    for size, path in files:
        if matches >= args.max_matches:
            break
        scanned += 1
        cat = subprocess.Popen(RCLONE + ["cat", f"{BUCKET}/{scope}/{path}"], stdout=subprocess.PIPE)
        grep = subprocess.Popen(
            ["ugrep", "-n", "-z", "-I", "--label", f"{scope}/{path}", "-e", args.pattern],
            stdin=cat.stdout, stdout=subprocess.PIPE, text=True, errors="replace")
        cat.stdout.close()
        for line in grep.stdout:
            print(line.rstrip()[:400])
            matches += 1
            if matches >= args.max_matches:
                grep.terminate()
                cat.terminate()
                break
        grep.wait(timeout=60)
        cat.wait(timeout=60)
    capped = " (match cap reached)" if matches >= args.max_matches else ""
    print(f"-- {matches} matching lines in {scanned} of {len(files)} files, {time.time()-started:.1f}s{capped}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
