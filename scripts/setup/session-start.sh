#!/usr/bin/env bash
# Propria session-start script: brings project dependencies up to date.
# > _Byline: Claude Code · Opus 5.5 · 2026-11-04_
#
# Runs from a SessionStart hook in .claude/settings.json, in cloud sessions
# (Linux VM) and local sessions (Windows, Git Bash) alike. Run it by hand with:
#   bash scripts/setup/session-start.sh
#
# Inputs:  none. Optional PROPRIA_ENV_FORCE=1 re-runs every step.
# Outputs: one summary line on stdout; full log in
#          <git-dir>/propria-env/session-start.log (never committed).
# Side effects:
# - uv sync --frozen --extra dev --inexact in each uv project whose uv.lock
#   changed since the last successful sync in this working tree. --extra dev
#   keeps the dev extras (pytest, ruff); --inexact leaves packages installed by
#   hand alone (plain uv sync removes anything not in the lock). Probata also
#   gets its non-model extras; never --all-extras (that installs torch);
# - in cloud sessions only, joins the tailnet (scripts/setup/tailscale-up.sh);
# - npm ci in each npm project that has no node_modules yet. When node_modules
#   exists but package-lock.json changed, it only reports it: npm ci would wipe
#   node_modules under any dev server or session using it in a shared checkout;
# - go mod download for the engine when go.sum changed.
# A failed step is logged and retried next session; the script always exits 0.
#
# State lives in the per-worktree git dir, so each worktree tracks its own
# installs and a lock stops two sessions syncing the same tree at once.

set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT" || exit 0
GIT_DIR="$(git rev-parse --absolute-git-dir 2>/dev/null)" || exit 0
STATE="$GIT_DIR/propria-env"
LOG="$STATE/session-start.log"
mkdir -p "$STATE"

where="local"
[ "${CLAUDE_CODE_REMOTE:-}" = "true" ] && where="cloud"

# Cloud sessions join the tailnet first, so tailnet services are reachable
# even while dependencies are still syncing.
[ "$where" = "cloud" ] && bash "$ROOT/scripts/setup/tailscale-up.sh" | tee -a "$LOG"

# One sync per working tree at a time; a lock older than 30 min is stale.
LOCK="$STATE/lock"
if ! mkdir "$LOCK" 2>/dev/null; then
  if [ -n "$(find "$LOCK" -maxdepth 0 -mmin +30 2>/dev/null)" ]; then
    rm -rf "$LOCK" && mkdir "$LOCK" 2>/dev/null || exit 0
  else
    echo "propria env: another session is syncing this tree; skipped"
    exit 0
  fi
fi
trap 'rm -rf "$LOCK"' EXIT

{ echo; echo "=== $(date '+%Y-%m-%d %H:%M:%S') $where $ROOT"; } >>"$LOG"

ran=() ; failed=() ; stale=()

# changed <name> <file>: true when <file>'s hash differs from the last success.
changed() {
  [ "${PROPRIA_ENV_FORCE:-}" = "1" ] && return 0
  local h; h="$(git hash-object "$2" 2>/dev/null)" || return 1
  [ "$(cat "$STATE/$1.stamp" 2>/dev/null)" != "$h" ]
}
stamp() { git hash-object "$2" >"$STATE/$1.stamp" 2>/dev/null; }

# step <name> <dir> <lockfile> <command...>
step() {
  local name="$1" dir="$2" lockfile="$3"; shift 3
  [ -f "$dir/$lockfile" ] || { echo "skip $name: no $dir/$lockfile" >>"$LOG"; return; }
  changed "$name" "$dir/$lockfile" || return
  echo "--- $name: $*" >>"$LOG"
  if (cd "$dir" && "$@") >>"$LOG" 2>&1; then
    stamp "$name" "$dir/$lockfile"; ran+=("$name")
  else
    failed+=("$name")
  fi
}

# npm_step <name> <dir>: npm ci only when node_modules is missing.
npm_step() {
  local name="$1" dir="$2"
  [ -f "$dir/package-lock.json" ] || return
  if [ -d "$dir/node_modules" ]; then
    if [ -f "$STATE/$name.stamp" ] && changed "$name" "$dir/package-lock.json"; then
      stale+=("$name")
      echo "stale $name: package-lock.json changed; run npm ci in $dir" >>"$LOG"
    elif [ ! -f "$STATE/$name.stamp" ]; then
      stamp "$name" "$dir/package-lock.json"   # first run: take the tree as installed
    fi
    return
  fi
  step "$name" "$dir" package-lock.json npm ci --no-audit --no-fund
}

if command -v uv >/dev/null 2>&1; then
  # Probata: every extra except document-ai and classification, which pull
  # torch/onnxruntime/transformers. Models are not run on the desktop (owner
  # 2026-11-04: "we just don't run models on my system"; use hosted services).
  # docling-slim is docling without its model packages.
  step probata    modules/Probata/probata              uv.lock sh -c 'uv sync --frozen --inexact \
    --extra dev --extra retrieval --extra ocr --extra chunking --extra observability \
    --extra claude-code --extra temporal --extra temporal-bake \
    && uv pip install --python .venv docling-slim==2.119.0 docling-parse==7.12.1'
  step intake-api modules/Consignatio/Intake/backend   uv.lock uv sync --frozen --extra dev --inexact
  step advocatio  modules/Legal-desktop                uv.lock uv sync --frozen --extra dev --inexact
else
  failed+=("uv-missing")
fi

if command -v npm >/dev/null 2>&1; then
  npm_step workbench-web modules/Probata/probata/modules/workbench/web
  npm_step intake-ui     modules/Consignatio/Intake
  npm_step fl-mcp        modules/family-court/workbench
else
  failed+=("npm-missing")
fi

if command -v go >/dev/null 2>&1; then
  step engine modules/Probata/probata/modules/engine go.sum go mod download
else
  failed+=("go-missing")
fi

msg="propria env ($where):"
[ ${#ran[@]}    -gt 0 ] && msg="$msg synced ${ran[*]};"
[ ${#stale[@]}  -gt 0 ] && msg="$msg npm lock changed, run npm ci in: ${stale[*]};"
[ ${#failed[@]} -gt 0 ] && msg="$msg FAILED ${failed[*]} (see $LOG);"
[ "$msg" = "propria env ($where):" ] && msg="$msg up to date"
echo "$msg" | tee -a "$LOG"
exit 0
