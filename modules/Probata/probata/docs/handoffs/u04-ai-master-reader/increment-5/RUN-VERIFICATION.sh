#!/bin/sh
set -eu
cd /home/kasm-user/wb-u04-reader-20261021
mkdir -p increment-5/attempt-1
tar -xf native-source5.tar
sha256sum -c source-sha2565.txt > increment-5/attempt-1/source-match.txt
node --test smoke/ai-master-native-source.test.mjs smoke/ai-master-reader-loader.test.mjs smoke/ai-master-search.test.mjs > increment-5/attempt-1/focused.txt 2>&1
npm run lint > increment-5/attempt-1/lint.txt 2>&1
npm run build > increment-5/attempt-1/build.txt 2>&1
npm run build-storybook > increment-5/attempt-1/storybook.txt 2>&1
U04_RECEIPTS_DIR=increment-5/attempt-1/browser SMOKE_BROWSER=/opt/google/chrome/chrome node smoke/ai-master-reader.browser.mjs > increment-5/attempt-1/browser.txt 2>&1
printf 'U04_NATIVE_V2_PASSED\n'
