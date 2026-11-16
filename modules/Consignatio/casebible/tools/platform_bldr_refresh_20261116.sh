#!/usr/bin/env bash
# Refresh the Unity code index platform_bldr.code.* from the current main of propria and propria-plugins.
#
# Owner 2026-11-16 09:41-09:44 (Matt): catalog "platform_bldr" for functions, modules and plugins; pull the index
# before working on any function, schema, code or feature.
#
# Inputs: none (optional --dry-run is passed to the writer). Env PLATFORM_BLDR_TOOLS overrides the folder the writer
#   runs from (default: the fetched propria checkout's copy of this folder, so the code that indexes is the code
#   indexed).
# Outputs: the Delta tables platform_bldr.code.entries / calls / runs (see platform_bldr_index_20261116.py).
# Side effects (ovh-files only, run as root): shallow git fetch of main into /home/ubuntu/platform-bldr/repos/{propria,
#   propria-plugins} with the read-only deploy keys in /data/probata/secrets/platform-bldr-git/ (root-only, so the
#   fetch runs as root); a sanitized Coolify dump in /home/ubuntu/platform-bldr/work/coolify.json; then the writer
#   runs as ubuntu (the host rclone remote b2:, like unity_files_refresh_b2.py). One writer per table: never run two
#   copies at once; flock enforces it.
# Run: ssh -i ~/.ssh/ovh root@100.91.190.107 'bash /home/ubuntu/platform-bldr/repos/propria/modules/Consignatio/casebible/tools/platform_bldr_refresh_20261116.sh'
# Byline: Claude Code · Opus 5.5 · 2026-11-16
#
# The body is one function called on the last line: the fetch rewrites this file inside the checkout, and bash reads
# a script as it runs, so the whole script is parsed before the checkout changes it.
set -euo pipefail
BASE=/home/ubuntu/platform-bldr
KEYS=/data/probata/secrets/platform-bldr-git

fetch() {  # fetch() <repo> <key file>: shallow fetch of main and a detached checkout of it
  local repo=$1 key=$2 dir=$BASE/repos/$1
  [ -d "$dir/.git" ] || { git init -q "$dir"; git -C "$dir" remote add origin "git@github.com:Cursedpotential/$repo.git"; }
  GIT_SSH_COMMAND="ssh -i $KEYS/$key -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new" \
    git -c safe.directory="$dir" -C "$dir" fetch -q --depth 1 origin main
  git -c safe.directory="$dir" -C "$dir" checkout -q -f --detach FETCH_HEAD
  echo "$repo $(git -c safe.directory="$dir" -C "$dir" rev-parse HEAD)"
}
main() {  # main [--dry-run] [--dump FILE]: fetch both repos, dump Coolify, run the writer as ubuntu
  exec 9>"$BASE.lock"
  flock -n 9 || { echo "another platform_bldr refresh is running"; exit 1; }
  mkdir -p "$BASE/repos" "$BASE/work"
  fetch propria propria_ed25519
  fetch propria-plugins propria_plugins_ed25519
  chown -R ubuntu:ubuntu "$BASE"

  local tools=${PLATFORM_BLDR_TOOLS:-$BASE/repos/propria/modules/Consignatio/casebible/tools}
  python3 "$tools/platform_bldr_index_20261116.py" --coolify-dump "$BASE/work/coolify.json"

  sudo -u ubuntu -H env ARROW_DEFAULT_MEMORY_POOL=system /home/ubuntu/.local/bin/uvx \
    --with deltalake==0.22.3 --with pyarrow==18.1.0 --with duckdb==1.5.5 \
    --with tree-sitter-language-pack==1.9.1 --with pyyaml==6.0.2 \
    python "$tools/platform_bldr_index_20261116.py" --repo "$BASE/repos/propria" \
    --plugins "$BASE/repos/propria-plugins" --coolify "$BASE/work/coolify.json" "$@"
}

main "$@"; exit
