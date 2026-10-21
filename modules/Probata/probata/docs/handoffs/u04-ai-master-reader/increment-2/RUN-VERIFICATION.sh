#!/bin/sh
set -eu
cd /home/kasm-user/wb-u04-reader-20261021
mkdir -p increment-2/attempt-4 increment-2/u03-context-runtime increment-2/partial-closure
cp increment-2/lint.log increment-2/smoke.log increment-2/storybook.log increment-2/browser.log increment-2/attempt-4/
cp -r increment-2/browser increment-2/attempt-4/
tar -xf reader-context-final.tar --strip-components=6
tar -xf u03-context-runtime.tar -C increment-2/u03-context-runtime
cp increment-2/closure/manifest.json increment-2/partial-closure/
cp -r increment-2/closure/records increment-2/partial-closure/
UV_CACHE_DIR=/home/kasm-user/wb-u04-reader-20261021/increment-2/uv-cache uv run --no-project --with jsonschema==4.26.0 python smoke/verify-u03-reader-projection.py increment-2/u03-context-runtime increment-2/closure src/lib/fixtures/u04-reopened-master.json increment-2/partial-closure > increment-2/cold-reopen.json
npm run lint > increment-2/lint.log 2>&1
npm run smoke > increment-2/smoke.log 2>&1
npm run build-storybook > increment-2/storybook.log 2>&1
U04_RECEIPTS_DIR=increment-2/browser SMOKE_BROWSER=/opt/google/chrome/chrome node smoke/ai-master-reader.browser.mjs > increment-2/browser.log 2>&1
printf '%s\n' U04_CONTEXT_INTEGRATION_PASSED
