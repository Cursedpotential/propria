#!/usr/bin/env bash
set -euo pipefail
export RUSTUP_HOME="$PWD/rustwork/rustup" CARGO_HOME="$PWD/rustwork/cargo" CARGO_BUILD_JOBS=2
export PATH="$CARGO_HOME/bin:$PATH"
sha256sum -c qa/rust/source.sha256
mkdir -p rustwork/extension
cp -a src/geospatial-intelligence/extensions/surrealism-geo-forensics/. rustwork/extension/
cp qa/rust/extension.Cargo.lock rustwork/extension/Cargo.lock
(cd rustwork/extension && cargo check --locked --target wasm32-unknown-unknown)
