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

for patch in "$lane_dir/0001-drive-oauth-modes.patch" "$lane_dir/0002-keep-registered-cloud-volumes.patch"; do
    if git apply --check "$patch"; then
        git apply "$patch"
    else
        # Allow rerunning an interrupted build in the same isolated checkout.
        git apply --reverse --check "$patch"
    fi
done

export SD_GIT_SHA="$revision"
export OPENSSL_STATIC=1 OPENSSL_NO_VENDOR=0
cargo build --release --locked \
    -p sd-cli -p sd-core --bin sd-cli --bin sd-daemon \
    --features sd-core/fuse --target x86_64-unknown-linux-gnu

cd target/x86_64-unknown-linux-gnu/release
./sd-cli --version
sha256sum sd-cli sd-daemon
