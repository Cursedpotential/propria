#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
    echo "Usage: bash build.sh /path/to/pinned-spacedrive-checkout" >&2
    exit 2
fi

lane_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
revision=$(cat "$lane_dir/upstream-revision")
cd -- "$1"

if [[ $(git rev-parse HEAD) != "$revision" ]]; then
    echo "Expected Spacedrive checkout at $revision" >&2
    exit 1
fi

patches=(
    "$lane_dir/0001-drive-oauth-modes.patch"
    "$lane_dir/0002-keep-registered-cloud-volumes.patch"
    "$lane_dir/0003-require-existing-daemon.patch"
    "$lane_dir/0004-native-cloud-browse.patch"
    "$lane_dir/0005-native-cloud-navigation.patch"
    "$lane_dir/0006-native-holdings-search.patch"
    "$lane_dir/0007-native-current-file-navigation.patch"
    "$lane_dir/0008-native-cloud-credentials.patch"
    "$lane_dir/0009-native-cloud-cache-capacity.patch"
)
# Git reverses the whole ordered stream, including overlapping file changes.
applied_count=${#patches[@]}
while ((applied_count > 0)); do
    if cat -- "${patches[@]:0:applied_count}" | git apply --reverse --check - 2>/dev/null; then
        break
    fi
    applied_count=$((applied_count - 1))
done

remaining=("${patches[@]:applied_count}")
if ((${#remaining[@]})); then
    cat -- "${remaining[@]}" | git apply --check -
    cat -- "${remaining[@]}" | git apply -
fi

cat -- "${patches[@]}" | git apply --reverse --check -

expected_bun=$(bun -p 'require("./package.json").packageManager')
actual_bun="bun@$(bun --version)"
if [[ "$actual_bun" != "$expected_bun" ]]; then
    echo "Expected $expected_bun on PATH, found $actual_bun" >&2
    exit 1
fi
bun install --frozen-lockfile

export SD_GIT_SHA="$revision"
export OPENSSL_STATIC=1 OPENSSL_NO_VENDOR=0
# The upstream server build compiles the web application and embeds its output.
unset SD_SKIP_WEB_BUILD
cargo build --release --locked \
    -p sd-cli -p sd-core -p sd-server --bin sd-cli --bin sd-daemon --bin sd-server \
    --features sd-core/fuse --target x86_64-unknown-linux-gnu

if [[ ! -s apps/web/dist/index.html ]]; then
    echo "Spacedrive web build did not produce apps/web/dist/index.html" >&2
    exit 1
fi

cd target/x86_64-unknown-linux-gnu/release
./sd-cli --version
sha256sum sd-cli sd-daemon sd-server
