#!/bin/sh
set -eu
cd /home/kasm-user/wb-u04-reader-20261021
mkdir -p increment-4/attempt-3
tar -xf package-host4.tar
sha256sum -c source-sha2564.txt > increment-4/attempt-3/source-match.txt
npm run lint > increment-4/attempt-3/lint.txt 2>&1
npm run smoke > increment-4/attempt-3/smoke.txt 2>&1
npm run build-storybook > increment-4/attempt-3/storybook.txt 2>&1
U04_RECEIPTS_DIR=increment-4/attempt-3/browser SMOKE_BROWSER=/opt/google/chrome/chrome node smoke/ai-master-reader.browser.mjs > increment-4/attempt-3/browser.txt 2>&1
printf 'U04_PACKAGE_HOST_PASSED\n'
