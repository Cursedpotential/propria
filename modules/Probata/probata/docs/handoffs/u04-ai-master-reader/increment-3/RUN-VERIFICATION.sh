#!/bin/sh
set -eu
cd /home/kasm-user/wb-u04-reader-20261021
mkdir -p increment-3/attempt-1
cp increment-3/lint.txt increment-3/smoke.txt increment-3/storybook.txt increment-3/browser.txt increment-3/attempt-1/
cp -r increment-3/browser increment-3/attempt-1/
tar -xf ragflow-viewer-final.tar --strip-components=6
npm run lint > increment-3/lint.txt 2>&1
npm run smoke > increment-3/smoke.txt 2>&1
npm run build-storybook > increment-3/storybook.txt 2>&1
U04_RECEIPTS_DIR=increment-3/browser SMOKE_BROWSER=/opt/google/chrome/chrome node smoke/ai-master-reader.browser.mjs > increment-3/browser.txt 2>&1
printf '%s\n' U04_RAGFLOW_VIEWER_PASSED
