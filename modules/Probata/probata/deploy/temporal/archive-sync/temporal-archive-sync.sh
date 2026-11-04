#!/usr/bin/env bash
# temporal-archive-sync.sh - move Temporal's history archive off ovh-files into B2.
# Byline: Claude Code · Opus 5.5 · 2026-10-02; move-after-verify 2026-11-04
#
# Owner 2026-10-02 02:55 EDT: keep every run's history; B2 for now, then a sync location that pushes
# to B2 and his machine or Google Drive. Temporal's filestore archiver writes
# /data/probata/volumes/temporal-archive (bind-mounted in deploy/temporal/compose.temporal.yaml).
#
# Owner 2026-11-03 23:42 EST: archives do not stay on the server. Each run now MOVES files to B2:
# rclone uploads, verifies the B2 copy by hash, and only then removes the server file. Files younger
# than one hour are left for the next run, so a file Temporal is still writing is never touched.
# --immutable keeps the add-only rule at the destination: an existing B2 object is never overwritten.
# The history/ and visibility/ folders themselves stay (Temporal writes into them).
# Archived runs are then read from B2, not from the Temporal UI's archival view.
# Runs hourly from temporal-archive-sync.timer; B2 credentials come only from the unit's EnvironmentFile.
set -euo pipefail
SRC=/data/probata/volumes/temporal-archive
CONF=/opt/casebible/rclone.conf
rclone move --config "$CONF" "$SRC" b2:salem-data/propria/temporal-archive \
  --min-age 1h --immutable --checksum --transfers 4 --stats-one-line -v
