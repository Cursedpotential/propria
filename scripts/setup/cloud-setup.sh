#!/bin/bash
# Propria cloud environment setup script.
# > _Byline: Claude Code · Opus 5.5 · 2026-11-04_
#
# Where it goes: claude.ai/code -> environment settings -> "Setup script".
# Paste this whole file there (or "Choose file") for each cloud environment
# that runs Propria sessions ("Default" and "Default Cloud Environment").
#
# What it does: provisions the VM only (toolchains the image lacks).
# Project dependencies (uv sync, npm ci, go mod download) are NOT done here;
# scripts/setup/session-start.sh does those through a SessionStart hook,
# because that runs in both cloud and local sessions.
#
# Rules this script follows (from the cloud-environment docs):
# - runs as root on Ubuntu 24.04, before Claude Code launches;
# - must exit 0 or the session fails to start, so every step ends in `|| true`;
# - must finish in about 5 minutes or the environment is not cached,
#   so the steps run in parallel;
# - the environment's own variables are not set yet when it runs.
#
# Pre-installed on the image already: Python 3 + uv/ruff/mypy/pytest,
# Node 22 (20/21 in /opt), Go, Rust, gh, jq, ripgrep, PostgreSQL 16, Docker.
#
# Tailnet: this script installs tailscale; scripts/setup/tailscale-up.sh joins
# each session to the tailnet. Its header lists the environment variable and
# network access the environment needs.

set -u
log() { echo "[propria-setup] $*"; }

# Go: the engine's go.mod pins go 1.26.6. Fetch that toolchain now so it is
# in the cached snapshot; go's GOTOOLCHAIN=auto then switches to it.
go_toolchain() {
  (cd /tmp && GOTOOLCHAIN=go1.26.6 go version) && log "go 1.26.6 ready" \
    || log "WARN: go 1.26.6 toolchain fetch failed (go will retry on first build)"
}

# Python: Probata and Advocatio need >=3.12; the docstore/runner CI uses 3.13.
python_versions() {
  uv python install 3.12 3.13 && log "python 3.12 + 3.13 ready" \
    || log "WARN: uv python install failed (uv will fetch on first sync)"
}

# Small CLIs used by repo scripts that the image lacks.
apt_tools() {
  DEBIAN_FRONTEND=noninteractive apt-get update -qq \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq shellcheck sqlite3 >/dev/null \
    && log "apt tools ready" \
    || log "WARN: apt install failed"
}

# Tailscale: the binary only. Each session joins the tailnet at start
# (scripts/setup/tailscale-up.sh), because the cached snapshot keeps files but
# not running daemons, and so no node identity is baked into the snapshot.
tailscale_install() {
  command -v tailscale >/dev/null 2>&1 && { log "tailscale present"; return; }
  curl -fsSL https://tailscale.com/install.sh | sh >/dev/null 2>&1 \
    && log "tailscale installed" \
    || log "WARN: tailscale install failed (network access must reach tailscale.com)"
}

go_toolchain &
python_versions &
apt_tools &
tailscale_install &
wait

log "done"
exit 0
