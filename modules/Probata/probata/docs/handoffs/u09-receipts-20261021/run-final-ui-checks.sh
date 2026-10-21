#!/usr/bin/env bash
# Verify U09 final UI source in the isolated VPS task; writes only retained test outputs.
# Inputs: existing task checkout/dependencies. Outputs: gate logs and screenshots.
# No live API endpoints, models, corpus writes or deployment are used.
set -u
TASK=/home/kasm-user/wb-u09-20261021
cd "$TASK/modules/Probata/probata/modules/workbench/web"
npm run lint > "$TASK/lint.log" 2>&1
printf 'LINT_EXIT=%s\n' "$?"
npm run smoke > "$TASK/smoke.log" 2>&1
printf 'SMOKE_EXIT=%s\n' "$?"
tail -10 "$TASK/smoke.log"
npm run build-storybook > "$TASK/storybook.log" 2>&1
printf 'STORYBOOK_EXIT=%s\n' "$?"
SMOKE_BROWSER=/opt/google/chrome/chrome node --test smoke/ai-topic-search.smoke.test.mjs > "$TASK/browser.log" 2>&1
printf 'BROWSER_EXIT=%s\n' "$?"
cat "$TASK/browser.log"
