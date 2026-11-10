#!/usr/bin/env bash
# Start (or restart) the Workbench Vite dev server inside the ovh-files devbox, for testing UI edits without a deploy.
# Byline: Claude Code · Fable 5.2 · 2026-11-10. Owner 12:05: "a path to the dev box… a dev server there, for tests".
# Serves ~/geo-web/web on 0.0.0.0:5173; /api is proxied to the live Workbench (vite.config.ts), so data is live data.
# Reached on the tailnet at https://ovh-files.tilapia-skilift.ts.net:8445 (tailscale serve on the host -> devbox:5173).
cd ~/geo-web/web
[ -f ~/geo-web/vite-dev.pid ] && kill "$(cat ~/geo-web/vite-dev.pid)" 2>/dev/null
export __VITE_ADDITIONAL_SERVER_ALLOWED_HOSTS=ovh-files.tilapia-skilift.ts.net
nohup node node_modules/vite/bin/vite.js --host 0.0.0.0 --port 5173 > ~/geo-web/vite-dev.log 2>&1 < /dev/null &
echo $! > ~/geo-web/vite-dev.pid
