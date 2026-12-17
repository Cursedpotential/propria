#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
src=${1:?Supply the build directory for the IBM source}
revision=30b88cfeb058dc4013e14b0f7a4c0ff9dd33003e
if [ ! -d "$src/.git" ]; then
    git clone --depth 1 --branch v0.4.0 https://github.com/IBM/contextforge-web-ui.git "$src"
fi
test "$(git -C "$src" rev-parse HEAD)" = "$revision"
patch=$(sed 's/\r$//' "$here/oidc.patch" "$here/portal.patch")
if [ -z "$(git -C "$src" status --porcelain)" ]; then
    printf '%s\n' "$patch" | git -C "$src" apply --whitespace=error -
fi
# Confirm the complete tracked diff equals the patch, even on repeat builds.
index=$(mktemp -d)
(
    export GIT_INDEX_FILE="$index/source.index"
    git -C "$src" read-tree HEAD
    printf '%s\n' "$patch" | git -C "$src" apply --cached --whitespace=error -
    git -C "$src" diff --exit-code --quiet
    test -z "$(git -C "$src" ls-files --others --exclude-standard)"
)
docker build -t local/propria-contextforge-web-ui:0.4.0-providers-5 "$src"
