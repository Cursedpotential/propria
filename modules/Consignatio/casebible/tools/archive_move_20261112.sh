#!/usr/bin/env bash
# archive_move_20261112.sh - rename b2:salem-data/consignatio/ to b2:salem-data/archive/ server-side (owner 2026-11-12 10:54
# EST: "archive = consignatio"), one top folder at a time, smallest first.
#
# Inputs: none. Runs on ovh-files as `ubuntu` (rclone remote `b2:`), launched detached with nohup.
# Outputs: per-folder manifests (path, size, SHA-1) before and after, and a log, under
#   b2:salem-data/server-staging/ovh-files/archive-move-20261112/ and /home/ubuntu/archive-move-20261112/ (removed after upload).
# Side effects: B2 server-side copy then delete of each object (rclone move --checksum). The delete leaves a hidden
#   version (no lifecycle rule on salem-data); Matt removes hidden versions himself. Nothing is deleted by versionId.
# A folder passes only when its source prefix lists empty and every (path, size, sha1) from its before-manifest is present
#   at the destination. A failed folder stops the run.
# OpenList had already moved 3,668 objects and copied 176 (10:40-10:46 EST); `move --checksum` deletes the source copy
#   of an identical object already at the destination, so those reconcile here.
# Byline: Claude Code · Opus 5.5 · 2026-11-12
set -uo pipefail
SRC=b2:salem-data/consignatio
DST=b2:salem-data/archive
W=/home/ubuntu/archive-move-20261112
R=b2:salem-data/server-staging/ovh-files/archive-move-20261112
mkdir -p "$W"
LOG="$W/move.log"
log(){ echo "$(date -u +%FT%TZ) $*" | tee -a "$LOG"; }

manifest(){ # $1 remote path, $2 out file: "path<TAB>size<TAB>sha1" sorted
  rclone lsjson -R --files-only --hash --hash-type sha1 --fast-list "$1" 2>>"$LOG" \
    | python3 -c 'import sys,json
for o in json.load(sys.stdin): print(o["Path"]+"\t"+str(o["Size"])+"\t"+(o.get("Hashes") or {}).get("sha1",""))' \
    | sort > "$2"
}

FOLDERS=(.propria timeline_mvp_20260918 reconciliation _quarantine intake _system casevault vault)
log "start; folders: ${FOLDERS[*]}"
for f in "${FOLDERS[@]}"; do
  log "[$f] before-manifest"
  manifest "$SRC/$f" "$W/$f.before.tsv"; nb=$(wc -l < "$W/$f.before.tsv")
  manifest "$DST/$f" "$W/$f.dst-before.tsv"; nd=$(wc -l < "$W/$f.dst-before.tsv")
  log "[$f] source objects=$nb, already at destination=$nd"
  log "[$f] move"
  rclone move "$SRC/$f" "$DST/$f" --checksum --transfers 32 --checkers 64 --fast-list \
    --delete-empty-src-dirs --stats 5m --stats-one-line --log-level NOTICE >>"$LOG" 2>&1
  rc=$?
  log "[$f] rclone exit $rc"
  left=$(rclone lsf -R --files-only "$SRC/$f" 2>/dev/null | wc -l)
  manifest "$DST/$f" "$W/$f.after.tsv"
  # every before-object (path,size,sha1) must be at the destination; sha1 may be empty for some large files: compare size then
  missing=$(python3 - "$W/$f.before.tsv" "$W/$f.after.tsv" <<'EOF'
import sys
def load(p):
    d={}
    for l in open(p):
        a=l.rstrip("\n").split("\t")
        if len(a)==3: d[a[0]]=(a[1],a[2])
    return d
b,a=load(sys.argv[1]),load(sys.argv[2]); bad=0
for k,(s,h) in b.items():
    x=a.get(k)
    if x is None or x[0]!=s or (h and x[1] and h!=x[1]): bad+=1
print(bad)
EOF
)
  na=$(wc -l < "$W/$f.after.tsv")
  log "[$f] destination objects=$na, source left=$left, before-objects missing or different at destination=$missing"
  rclone copy "$W" "$R" --include "$f.*" --include "move.log" >>"$LOG" 2>&1
  if [ "$rc" != 0 ] || [ "$left" != 0 ] || [ "$missing" != 0 ]; then log "[$f] FAILED - stopping"; exit 1; fi
  log "[$f] PASS"
done
rclone copy "$W" "$R" >>"$LOG" 2>&1 && log "all folders PASS; manifests at $R" && rm -rf "$W"
