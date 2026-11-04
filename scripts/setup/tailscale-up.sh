#!/usr/bin/env bash
# Join a Claude cloud session's VM to the tailnet so it reaches the same
# services as local sessions (ovh-files, ovh-app, Coolify, probata-db, *.ts.net)
# directly, whether or not the MCP connectors are working.
# > _Byline: Claude Code · Opus 5.5 · 2026-11-04_
#
# Called by scripts/setup/session-start.sh in cloud sessions only
# (CLAUDE_CODE_REMOTE=true). Safe to re-run: exits early when already joined.
#
# Needs, in the cloud environment's settings (claude.ai/code):
# - Environment variable TAILSCALE_AUTH_KEY: a reusable, ephemeral,
#   pre-authorized key tagged tag:docker. Ephemeral means the tailnet drops the
#   node by itself once the VM is gone, so cloud VMs don't pile up as devices.
# - Network access that reaches Tailscale: "Full", or "Custom" with the default
#   list plus *.tailscale.com and *.tailscale.io.
# - The tailscale binary, installed by scripts/setup/cloud-setup.sh.
#
# Networking mode: kernel TUN when /dev/net/tun works, so tailnet IPs and
# MagicDNS names work for every program. Otherwise userspace networking, where
# programs reach the tailnet through the proxy on localhost:1055, e.g.
#   curl --proxy socks5h://localhost:1055 https://<name>.tilapia-skilift.ts.net
#
# State is kept in memory only, so no node identity lands in the cached
# environment snapshot. Prints one status line; log in /tmp/tailscaled.log.

set -u
[ "${CLAUDE_CODE_REMOTE:-}" = "true" ] || exit 0

if ! command -v tailscale >/dev/null 2>&1; then
  echo "tailscale: not installed (add scripts/setup/cloud-setup.sh to the environment's Setup script)"
  exit 0
fi
if [ -z "${TAILSCALE_AUTH_KEY:-}" ]; then
  echo "tailscale: TAILSCALE_AUTH_KEY is not set in this cloud environment; not joined"
  exit 0
fi
if tailscale status --json 2>/dev/null | grep -q '"BackendState": *"Running"'; then
  echo "tailscale: already joined ($(tailscale ip -4 2>/dev/null | head -1))"
  exit 0
fi

mode="tun"
args=(--state=mem: --socket=/var/run/tailscale/tailscaled.sock)
mkdir -p /var/run/tailscale
if [ ! -c /dev/net/tun ]; then
  mkdir -p /dev/net && mknod /dev/net/tun c 10 200 2>/dev/null && chmod 600 /dev/net/tun
fi
if [ ! -c /dev/net/tun ]; then
  mode="userspace"
  args+=(--tun=userspace-networking --socks5-server=localhost:1055 --outbound-http-proxy-listen=localhost:1055)
fi

# tailscaled inherits HTTPS_PROXY, so its control and DERP traffic uses the
# VM's egress proxy like everything else.
nohup tailscaled "${args[@]}" >/tmp/tailscaled.log 2>&1 &
for _ in $(seq 1 20); do
  tailscale status >/dev/null 2>&1 && break
  [ -S /var/run/tailscale/tailscaled.sock ] && break
  sleep 0.5
done

host="claude-cloud-$(echo "${CLAUDE_CODE_REMOTE_SESSION_ID:-$(hostname)}" | tr -cd 'a-zA-Z0-9' | tail -c 12)"
up_args=(--auth-key="$TAILSCALE_AUTH_KEY" --hostname="$host" --timeout=60s)
[ "$mode" = "userspace" ] && up_args+=(--accept-dns=false)

if tailscale up "${up_args[@]}" >>/tmp/tailscaled.log 2>&1; then
  if [ "$mode" = "tun" ]; then
    echo "tailscale: joined as $host ($(tailscale ip -4 | head -1)), kernel networking; tailnet hosts reachable directly"
  else
    echo "tailscale: joined as $host ($(tailscale ip -4 | head -1)), userspace networking; reach tailnet hosts via --proxy socks5h://localhost:1055"
  fi
else
  echo "tailscale: join FAILED ($mode mode); see /tmp/tailscaled.log"
fi
exit 0
