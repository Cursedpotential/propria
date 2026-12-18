# DBSCAN and Surrealism validation

Run from the validation root with the reviewed archive extracted at
`src/geospatial-intelligence`. The source hash manifest records the inputs.
The scripts write generated build files under `rustwork/`. Configure
`RUSTUP_HOME` and `CARGO_HOME` there, install Rust 1.95.0 and its
`wasm32-unknown-unknown` target, and run `bash qa/rust/run-native.sh` and
`bash qa/rust/run-wasm-check.sh`. The two Cargo lockfiles pin the resolved
dependency sets from this run.

The native harness extracts the unchanged upstream DBSCAN function body and
the input/output type declarations, retains their standard derives, and omits
the Surrealism macros. It preserves the archive’s resolved geo 0.28.0 version and uses its
`HaversineDistance::haversine_distance` method in the extracted distance helper. The
fixture exercises real Rust machine code for the kernel independently of
Surrealism bindings.

The original function produced one six-sample cluster spanning 86,520 seconds
(1,442 minutes) and accepted it at a 300-second threshold. The two supplied
observation episode spans sum to 240 seconds. Neither metric establishes
continuous presence. The test also covers input reversal, disconnected
clusters, coincident duplicate observations and the inclusive distance
boundary.

SurrealDB 4's documented CLI packaging target is `wasm32-wasip2`. The
archive's Cargo target is `wasm32-unknown-unknown`. A Cargo check against the
archive target cannot establish CLI packaging or server ABI compatibility.
[Surreal CLI reference](https://surrealdb.com/docs/reference/cli/ext)

## Compatibility receipt

2026-12-18 devbox validation used rustc 1.95.0 and Cargo 1.95.0. The original
crate resolved surrealism 0.2.0, surrealdb-types 3.3.5, h3o 0.7.1 and direct
geo 0.28.0. The locked WASM target check reached the original crate and
failed with E0432 at `src/lib.rs:21`. Its geo 0.28.0 dependency does not export
`Distance` or `Haversine` at the crate root. The native harness documents the
local API adaptation required for kernel verification. The full extension
remains experimental. Compilation of the unchanged crate, CLI packaging and
extension execution against a server remain unverified.

## Experimental API correction

`bash qa/rust/run-experimental-wasm.sh` copies the reviewed source into
scratch, retains the original extension Cargo lock, changes the two geometry
call sites to the geo 0.28 API, and compiles with
`cargo build --locked --target wasm32-wasip2`. This succeeded on Rust 1.95.0.
The emitted debug component's SHA-256 is recorded in
`experimental-wasm.log` and the raw WebAssembly component header in
`experimental-wasm-header.log`. The build does not validate Surrealism ABI
compatibility or produce a SurrealDB `.surli` package. The devbox PATH did not
provide a `surreal` or `surreal-ext` executable for CLI packaging and runtime
checks. The experimental component keeps the baseline DBSCAN semantics.
