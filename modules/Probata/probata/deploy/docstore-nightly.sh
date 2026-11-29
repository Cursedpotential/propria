#!/usr/bin/env bash
# Publish committed documentation into the existing staged Docstore, without
# rebuilding or restarting it. Keep the existing scheduler entry point.
# Source code changes still use the normal manually authorized Coolify release.
#
# Required scheduler environment: DOCSTORE_GIT_REPOSITORY, the host's bare source
# cache with origin pointing at Propria. Git runs here only for source transfer;
# project processing remains in the existing VPS Docstore container.
# Optional: DOCSTORE_GIT_SSH_KEY (existing Docstore read-only deploy key),
# DOCSTORE_CONTAINER (otherwise resolve the single running compose service),
# DOCSTORE_SYNC_TIMEOUT_S (default 7200).
#
# Install with mode 0755. Replace the existing root crontab entry with:
# */5 * * * * DOCSTORE_GIT_REPOSITORY=<verified-host-cache> /data/probata/bin/docstore-nightly.sh
# Do not add a second entry. The existing read-only deploy key stays on the host;
# API and provider credentials remain in the existing Docstore container.
set -euo pipefail
umask 077

resolve_container() {
    local service="$1" selected="$2" matches
    if [[ -n "$selected" ]]; then
        docker inspect --format '{{.State.Running}}' "$selected" | grep -qx true
        printf '%s\n' "$selected"
        return
    fi
    matches=$(docker ps --filter "label=com.docker.compose.service=$service" --format '{{.ID}}')
    [[ -n "$matches" && "$matches" != *$'\n'* ]] || {
        printf 'Expected one running %s compose service\n' "$service" >&2
        return 1
    }
    printf '%s\n' "$matches"
}

DOCSTORE=$(resolve_container docstore "${DOCSTORE_CONTAINER:-}")
REPOSITORY=${DOCSTORE_GIT_REPOSITORY:?Set the verified host bare Git source cache}
GIT_KEY=${DOCSTORE_GIT_SSH_KEY:-/data/probata/secrets/docstore-git/id_ed25519}
[[ -f "$GIT_KEY" ]] || { printf 'Existing Docstore Git credential missing\n' >&2; exit 1; }
[[ $(git -C "$REPOSITORY" rev-parse --is-bare-repository) == true ]] || {
    printf 'Source cache must be bare; never read or modify a worktree\n' >&2; exit 1;
}
export GIT_SSH_COMMAND="ssh -i $GIT_KEY -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=15"
STATE=$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/data/state"}}{{.Source}}{{end}}{{end}}' "$DOCSTORE")
[[ -n "$STATE" && -d "$STATE" ]] || { printf 'Docstore durable state mount missing\n' >&2; exit 1; }
LOG="$STATE/nightly.log"
log() { printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*" >> "$LOG"; }

# The scheduler serializes its own publications. The source API and worker keep
# their existing independent lock, so another caller is never interrupted.
exec 9>"$STATE/source-publisher-schedule.lock"
flock -n 9 || exit 0
trap 'code=$?; if [[ $code != 0 ]]; then log "FAILED exit=$code"; fi' EXIT

# Never use the worktree. Fetch only the remote main commit into FETCH_HEAD.
# Its already-authorized read-only SSH key is never copied into a container.
[[ $(git -C "$REPOSITORY" remote get-url origin) == git@github.com:Cursedpotential/propria.git ]] || {
    log 'ABORT source origin must be Cursedpotential/propria'; exit 1;
}
git -C "$REPOSITORY" fetch --quiet --no-tags --depth=1 --filter=blob:none --refmap= origin refs/heads/main
COMMIT=$(git -C "$REPOSITORY" rev-parse --verify 'FETCH_HEAD^{commit}')
[[ "$COMMIT" =~ ^[0-9a-f]{40}$ ]] || { log 'ABORT invalid source commit'; exit 1; }

CHECK=0
docker exec "$DOCSTORE" python scripts/docstore/publish_sources.py --commit "$COMMIT" --check >> "$LOG" 2>&1 || CHECK=$?
case "$CHECK" in
    10) exit 0;; # Same commit, unchanged mirror and fresh attribution verified.
    75) log "SKIP existing worker active source=$COMMIT"; exit 0;;
    0) ;;
    *) log "ABORT source preflight failed source=$COMMIT"; exit "$CHECK";;
esac
log "START source=$COMMIT"

# Archive exact committed objects for all seven physical roots. Images and other
# files can be present in the archive; the publisher admits registered Markdown
# only and verifies git-archive's embedded commit before any source write.
python3 -c '
import json, os, subprocess, sys
repository, commit = sys.argv[1:]
registry_path = "docs/docstore-source-registry.json"
registry = json.loads(subprocess.check_output(["git", "-C", repository, "show", commit + ":" + registry_path]))
roots = [row["source_root"] for row in registry["projects"] if row.get("registration_status") == "active"]
if len(roots) != 7 or any(not isinstance(root, str) or root.startswith(("/", "-")) or ".." in root.split("/") for root in roots):
    raise SystemExit("Committed registry must declare seven relative source roots")
os.execvp("git", ["git", "-C", repository, "archive", "--format=tar", commit, "--", registry_path, *roots])
' "$REPOSITORY" "$COMMIT" \
  | docker exec -i "$DOCSTORE" python scripts/docstore/publish_sources.py \
      --commit "$COMMIT" --timeout "${DOCSTORE_SYNC_TIMEOUT_S:-7200}" >> "$LOG" 2>&1
log "VERIFIED source=$COMMIT"
