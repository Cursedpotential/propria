"""Move Google Takeout exports into vault/google-takeout/<export id>/, one export at a time (owner 2026-11-13 03:03-03:10 EST).

Per export (stamp plus job, as Container Studio's grouping.TAKEOUT names it):
  1. pick one copy of each part: skip copies under 1,024 bytes (Container Studio's SUSPECT_PART_BYTES), largest first;
  2. check it opens: zip central directory lists files and one small member decompresses (takeout_check.check_one,
     run in a child capped at 2 GiB);
  3. server-side `rclone moveto --checksum` to the export folder; confirm the destination size;
  4. leave every other copy where it is, for a later purge.
Usage: takeout_move.py <takeout_keys.tsv> <log.jsonl> [--only <export id>] [--dry-run]
Read-only on everything except the chosen copies, which are moved. Resumes: parts already logged as moved are skipped.
Byline: Claude Code · Opus 5.5 · 2026-11-13"""
import json, os, re, subprocess, sys
from collections import defaultdict

DEST = "vault/google-takeout"
SUSPECT = 1024
# Container Studio grouping.TAKEOUT, widened to the copy suffixes found in the vault: "(copy 2)", " (2)", " 1", "_DUPLICATE".
PART = re.compile(r"^takeout-(\d{8}T\d{6}Z)(?:-(\d+))?-(\d+)(?:\s*\(copy \d+\)|\s*\(\d+\)|\s+\d+|_DUPLICATE)?\.(zip|tgz)$", re.I)
HERE = os.path.dirname(os.path.abspath(__file__))


def check(key, size):
    p = subprocess.run([sys.executable, os.path.join(HERE, "takeout_check.py"), "--one", key, str(size), "quick"],
                       capture_output=True, text=True, timeout=600,
                       preexec_fn=lambda: __import__("resource").setrlimit(__import__("resource").RLIMIT_AS, (2 * 2**30,) * 2))
    if p.returncode == 0 and p.stdout.strip():
        return json.loads(p.stdout.strip().splitlines()[-1])
    return {"ok": False, "error": f"checker exited {p.returncode}: {p.stderr.strip()[-200:]}"}


def main():
    src, logp = sys.argv[1], sys.argv[2]
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    dry = "--dry-run" in sys.argv
    sets = defaultdict(lambda: defaultdict(list))
    unparsed = []
    for line in open(src, encoding="utf-8"):
        key, size = line.rstrip("\n").split("\t")
        m = PART.match(key.rsplit("/", 1)[-1])
        if not m:
            unparsed.append(key); continue
        export = f"takeout-{m.group(1)}" + (f"-{m.group(2)}" if m.group(2) else "")
        sets[export][(int(m.group(3)), m.group(3), m.group(4).lower())].append((key, int(size)))
    done = set()
    if os.path.exists(logp):
        done = {(r["export"], r["part"]) for r in map(json.loads, open(logp, encoding="utf-8")) if r.get("status") == "moved"}
    log = open(logp, "a", encoding="utf-8")
    print(f"{len(sets)} exports; {len(unparsed)} names not parsed (left in place)")
    for export in sorted(sets):
        if only and export != only:
            continue
        parts = sets[export]
        moved = bad = 0
        for (n, digits, ext) in sorted(parts):
            name = f"{export}-{digits}.{ext}"
            if (export, name) in done:
                moved += 1; continue
            copies = sorted(parts[(n, digits, ext)], key=lambda c: -c[1])
            rec = {"export": export, "part": name, "copies": len(copies)}
            for key, size in copies:
                if size < SUSPECT:
                    continue
                res = check(key, size)
                if not res.get("ok"):
                    rec.setdefault("rejected", []).append({"key": key, "size": size, "error": res.get("error")})
                    continue
                dest = f"{DEST}/{export}/{name}"
                rec.update(source=key, size=size, dest=dest, entries=res.get("entries"), services=res.get("services"))
                if dry:
                    rec["status"] = "would_move"; break
                mv = subprocess.run(["rclone", "moveto", "--checksum", f"b2:salem-data/{key}", f"b2:salem-data/{dest}"],
                                    capture_output=True, text=True)
                ls = subprocess.run(["rclone", "lsjson", f"b2:salem-data/{dest}"], capture_output=True, text=True)
                got = json.loads(ls.stdout or "[]")
                if mv.returncode == 0 and got and got[0]["Size"] == size:
                    rec["status"] = "moved"
                else:
                    rec["status"] = "move_failed"; rec["error"] = mv.stderr.strip()[-300:]
                break
            else:
                rec["status"] = "no_good_copy"
            moved += rec["status"] in ("moved", "would_move"); bad += rec["status"] not in ("moved", "would_move")
            log.write(json.dumps(rec) + "\n"); log.flush()
        highest = max(n for n, _, _ in parts)
        missing = [n for n in range(1, highest + 1) if not any(p[0] == n for p in parts)]
        summary = {"export": export, "summary": True, "parts_present": len(parts), "highest_part": highest,
                   "missing_parts": missing, "moved_or_would": moved, "no_good_copy_or_failed": bad}
        log.write(json.dumps(summary) + "\n"); log.flush()
        print(json.dumps(summary))


if __name__ == "__main__":
    main()
