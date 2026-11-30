#!/usr/bin/env bash
# Byline: Claude Code · Opus 5.5 · 2026-11-12 (machine identity: Keycloak client-credentials)
# Byline: Claude Code · Opus 5.5 · 2026-09-27
# Byline: Claude Code · Opus 5.5 · 2026-09-28 (DF-30: direct by default with the devbox's Authentik identity)
# Byline: Claude Code · Opus 5.5 · 2026-10-01 (AUDIT_SCRIPT runs another committed script, e.g. case-page.mjs; CASE_* passed through)
# The Workbench six-step live audit (PR-24 / PR-27), run by headless Chrome inside the Probata
# devbox on ovh-files. Nothing browser-related runs on the calling machine (owner rule 2026-09-24).
#
#   deploy/workbench-audit/audit.sh <local-out-dir> [label]
#
# Identity (DF-30). The devbox uses its own Logto application, whose credentials are mounted read-only at
# /run/secrets/devbox-logto.env (host file /data/probata/secrets/devbox/logto-machine.env on
# ovh-files; see deploy/devbox.yaml).
# When that file is readable in the devbox, audit.mjs fetches an access token by the
# client-credentials grant and sends it as `Authorization: Bearer` to the Workbench origin, and
# the audit runs DIRECT: no tunnel, no calling-machine identity. Requests are then the
# principal `keycloak-sa:propria-workbench-api`.
#
# Fallback (AUDIT_TUNNEL=1, or no credentials file in the devbox). Without a token, a direct
# request from the devbox answers 403 "Untrusted proxy": ovh-files is a tagged device with no
# user login. The script then carries the audit over the calling machine's own tailnet login for
# the length of one run:
#   calling machine  ssh -R 127.0.0.1:18443 -> workbench.tilapia-skilift.ts.net:443 (its login)
#   ovh-files        forward.py <devbox gateway>:18443 -> 127.0.0.1:18443 (only the devbox's
#                    network can reach that address)
#   devbox Chrome    --host-resolver-rules maps the Workbench name to <devbox gateway>:18443, so
#                    TLS and the Host header stay the real ones
# All three stop when the audit ends. Either way the audit only reads, hashes and starts one TEST
# run; it never records a decision.
#
# audit.mjs and forward.py are taken from the committed HEAD (git archive), so only committed code
# runs. Output: step PNGs and audit.json in <local-out-dir>.
set -euo pipefail

out="${1:?usage: audit.sh <local-out-dir> [label]}"
label="${2:-audit}"
script="${AUDIT_SCRIPT:-audit.mjs}"
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(git -C "$here" rev-parse --show-toplevel)"
rel="$(git -C "$here" rev-parse --show-prefix)"; rel="${rel%/}"
host="${AUDIT_HOST:-root@100.91.190.107}"   # ovh-files on the tailnet
key="${AUDIT_SSH_KEY:-$HOME/.ssh/ovh}"
workbench_host="workbench.tilapia-skilift.ts.net"
relay_port="${AUDIT_RELAY_PORT:-18443}"
vps() { MSYS_NO_PATHCONV=1 ssh -i "$key" -o BatchMode=yes "$host" "$@"; }

box="$(vps "docker ps --filter label=com.docker.compose.service=devbox --format '{{.Names}}' | head -n 1")"
[ -n "$box" ] || { echo "no running devbox container on $host" >&2; exit 1; }
gateway="$(vps "docker inspect -f '{{range .NetworkSettings.Networks}}{{.Gateway}} {{end}}' $box" | awk '{print $1}')"
work="/home/kasm-user/workbench-audit/$label-$(date +%Y%m%dT%H%M%S)"
echo "workbench audit as $label in $box:$work"

stage="$(mktemp -d)"
git -c core.autocrlf=false -C "$repo" archive --format=tar "HEAD:$rel" "$script" forward.py sources-membership.mjs | tar -x -C "$stage"
tar -c -C "$stage" "$script" sources-membership.mjs | vps "docker exec -i -u 1000 $box sh -c 'mkdir -p $work && tar -x -C $work'"

tunnel_pid=""
cleanup() {
  if [ -n "$tunnel_pid" ]; then kill "$tunnel_pid" 2>/dev/null || true; fi
  vps "pkill -f 'forward.py $gateway $relay_port' || true" >/dev/null 2>&1 || true
}
trap cleanup EXIT

creds=/run/secrets/devbox-logto.env
direct=0
if [ "${AUDIT_TUNNEL:-0}" != 1 ] && vps "docker exec -u 1000 $box test -r $creds"; then
  direct=1
  echo "direct: the devbox's own Logto identity ($creds)"
fi

rule=""
if [ "$direct" != 1 ]; then
  echo "tunnel: the calling machine's tailnet login (no readable $creds in the devbox)"
  MSYS_NO_PATHCONV=1 ssh -i "$key" -o BatchMode=yes -o ExitOnForwardFailure=yes -N \
    -R "127.0.0.1:$relay_port:$workbench_host:443" "$host" &
  tunnel_pid=$!
  vps "mkdir -p /tmp/workbench-audit && cat > /tmp/workbench-audit/forward.py" < "$stage/forward.py"
  vps "nohup python3 /tmp/workbench-audit/forward.py $gateway $relay_port 127.0.0.1 $relay_port >/tmp/workbench-audit/forward.log 2>&1 &"
  sleep 3
  rule="MAP $workbench_host $gateway:$relay_port"
fi

status=0
vps "docker exec -u 1000 -e AUDIT_RESOLVER_RULE='$rule' -e MACHINE_CREDENTIALS_FILE='$([ "$direct" = 1 ] && echo "$creds" || echo /nonexistent)' -e AUDIT_TARGET_NAME='${AUDIT_TARGET_NAME:-calls-20250703043408.xml}' -e CASE_MODE='${CASE_MODE:-REAL}' -e CASE_EDIT_RAW='${CASE_EDIT_RAW:-}' -e CASE_EDIT_PERSON='${CASE_EDIT_PERSON:-}' -e CASE_EDIT_KIND='${CASE_EDIT_KIND:-}' -e CASE_EDIT_STATUS='${CASE_EDIT_STATUS:-}' -e CASE_EDIT_BASIS='${CASE_EDIT_BASIS:-}' -e CASE_EDIT_REASON='${CASE_EDIT_REASON:-}' -e P3_PACKAGE='${P3_PACKAGE:-}' -e P3_WORKFLOW='${P3_WORKFLOW:-}' -e P3_FILE='${P3_FILE:-}' -e P3_BATCH='${P3_BATCH:-}' -e P3_CONTAINER='${P3_CONTAINER:-}' $box node $work/$script $work/out" || status=$?
mkdir -p "$out"
vps "docker exec -u 1000 $box tar -c -C $work/out ." | tar -x --force-local -C "$out"
ls -1 "$out"
exit "$status"
