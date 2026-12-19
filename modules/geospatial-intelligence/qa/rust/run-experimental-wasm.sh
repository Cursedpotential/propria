#!/usr/bin/env bash
set -euo pipefail
export RUSTUP_HOME="$PWD/rustwork/rustup" CARGO_HOME="$PWD/rustwork/cargo" CARGO_BUILD_JOBS=2
export PATH="$CARGO_HOME/bin:$PATH"
sha256sum -c qa/rust/source.sha256
rustup target add wasm32-wasip2
mkdir -p rustwork/experimental
cp -a src/geospatial-intelligence/extensions/surrealism-geo-forensics/. rustwork/experimental/
cp qa/rust/extension.Cargo.lock rustwork/experimental/Cargo.lock
python3 - <<'PY'
from pathlib import Path
path = Path("rustwork/experimental/src/lib.rs")
source = path.read_text()
source = source.replace("Coord, Distance, Haversine,", "Coord, HaversineDistance,")
source = source.replace(
    "Haversine::distance(Point::new(lon1, lat1), Point::new(lon2, lat2))",
    "Point::new(lon1, lat1).haversine_distance(&Point::new(lon2, lat2))",
)
source = source.replace("Haversine::distance(target, proj)", "target.haversine_distance(&proj)")
path.write_text(source)
PY
(cd rustwork/experimental && cargo build --locked --target wasm32-wasip2)
wasm=rustwork/experimental/target/wasm32-wasip2/debug/surrealism_geo_forensics.wasm
file "$wasm"
sha256sum "$wasm"
