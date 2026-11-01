#!/usr/bin/env bash
# Build only. Requires the already extracted local LLVM packages; installs nothing.
set -euo pipefail
cd -- "$(dirname -- "$0")"
task_build_root="$(pwd -P)"
export CARGO_BUILD_JOBS=2
export LIBCLANG_PATH="$task_build_root/build-deps/extracted/usr/lib/llvm-18/lib"
export LD_LIBRARY_PATH="$task_build_root/build-deps/extracted/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export BINDGEN_EXTRA_CLANG_ARGS="-I$task_build_root/build-deps/extracted/usr/lib/llvm-18/lib/clang/18/include"
test -d "$LIBCLANG_PATH"
cargo build --locked
