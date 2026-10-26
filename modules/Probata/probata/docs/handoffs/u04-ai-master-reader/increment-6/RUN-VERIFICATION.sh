#!/bin/sh
set -eu
cd /home/kasm-user/wb-u04-continuation-20261023
mkdir -p increment-6/attempt-2
tar -xf source.tar
sha256sum -c source-sha256.txt > increment-6/attempt-2/source-match.txt
npm run lint > increment-6/attempt-2/lint.txt 2>&1
npm run smoke > increment-6/attempt-2/smoke.txt 2>&1
npm run build-storybook > increment-6/attempt-2/storybook.txt 2>&1
U04_RECEIPTS_DIR=increment-6/attempt-2/browser SMOKE_BROWSER=/opt/google/chrome/chrome node smoke/ai-master-reader.browser.mjs > increment-6/attempt-2/browser.txt 2>&1
printf U04_INCREMENT6_PASSED
