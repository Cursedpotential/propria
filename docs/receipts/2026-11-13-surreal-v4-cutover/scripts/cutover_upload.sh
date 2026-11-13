#!/bin/sh
# Upload the freeze-time surreal-case exports to B2, verify by download compare, log. Claude Code · Opus 5.5 · 2026-11-13.
RC="rclone --config /home/ubuntu/.config/rclone/rclone.conf"
S=/data/probata/exchange/surreal-docs/final-20261113
D=b2:salem-data/cleanup-archive/ovh-files-20261113/surreal-case-final-export
cd $S || exit 1
ls *__*.surql counts.json counts-after.json sha256.txt export.log > /tmp/final-upload.list
$RC copy --files-from /tmp/final-upload.list . $D > upload.log 2>&1; echo "copy rc=$?" >> upload.log
$RC check --download --one-way --files-from /tmp/final-upload.list . $D >> upload.log 2>&1; echo "check rc=$?" >> upload.log
echo UPLOADDONE >> upload.log
