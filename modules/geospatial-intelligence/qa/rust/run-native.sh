#!/usr/bin/env bash
set -euo pipefail
export RUSTUP_HOME="$PWD/rustwork/rustup" CARGO_HOME="$PWD/rustwork/cargo" CARGO_BUILD_JOBS=2
export PATH="$CARGO_HOME/bin:$PATH"
mkdir -p rustwork/native/src
cat >rustwork/native/Cargo.toml <<'TOML'
[package]
name = "dbscan-baseline"
version = "0.0.0"
edition = "2021"

[dependencies]
geo = {version = "=0.28.0", default-features = false}
TOML
python3 - <<'PY'
from pathlib import Path
import re
source = Path("src/geospatial-intelligence/extensions/surrealism-geo-forensics/src/lib.rs").read_text()
parts = ["use std::collections::{BTreeMap, VecDeque};\nuse geo::{HaversineDistance, Point};"]
for declaration in ["pub struct TimedPoint", "pub struct StayCluster", "fn dist_m", "pub fn dbscan_stay_points"]:
    match = re.search(r"^" + declaration + r"\b.*?^}", source, re.M | re.S)
    part = match.group()
    if declaration.startswith("pub struct"):
        part = "#[derive(Debug, Clone)]\n" + part
    if declaration == "fn dist_m":
        part = part.replace("Haversine::distance(Point::new(lon1, lat1), Point::new(lon2, lat2))", "Point::new(lon1, lat1).haversine_distance(&Point::new(lon2, lat2))")
    parts.append(part)
Path("rustwork/native/src/main.rs").write_text("\n\n".join(parts) + "\n")
PY
cat qa/rust/fixture.rs >>rustwork/native/src/main.rs
cp qa/rust/native.Cargo.lock rustwork/native/Cargo.lock
(cd rustwork/native && cargo run --locked)
