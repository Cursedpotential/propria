# Offline native SurrealKV conversion helper

Prepared for the existing Coolify Surreal application; this is an offline file conversion tool, not another service. No production directory, credential or database is opened by its default invocation. Lifecycle and production cutover belong to the parent operator.

The exact official native crates are pinned to 3.3.5, with Cargo.lock retained. Their matching official source tag is `5c3383fe1841e10f7fc67fdf41b6d0671cbc1b13`. Native dependencies match the official lock's RocksDB `0.24.0-surreal.5` / librocksdb `0.18.3+11.0.0-4` and SurrealKV `0.21.4`. Target server image: `surrealdb/surrealdb:v3.3.5@sha256:3db515b88e79737aa828c05fbf1515748004ba57495ff89a013851cc3f1ad4b9`.

The official released CLI exports raw keyspace but does not import it. This helper uses the official native engine transaction APIs and follows `surrealdb/core/src/kvs/copy.rs`: keys below 0xff, bootstrap sentinel !bv skipped, storage-version !v written last. Schema, records, indexes, root/namespace/database credentials and signing keys remain opaque bytes. No SurrealQL decoding/re-encoding or namespace selection occurs. Source version history is refused; target versioning begins with this copy and cannot recreate earlier history.

**Source opening can write native RocksDB metadata.** Source transactions are read-only, but the official datastore constructor is write-capable. The conversion therefore requires the exact explicit `--allow-source-clone-metadata-writes` flag and a matching acknowledged cold-clone file-hash manifest. Never give it the original store. The known production source paths are rejected even through canonicalized aliases. Use a working clone separate from both the original and the untouched preservation backup. Cold-clone provenance and the source's stated 3.3.4 release are operator attestations; the helper does not claim to prove that the clone was taken while stopped.

Build in the existing Kasm toolchain with `CARGO_BUILD_JOBS=2 cargo build --locked`. Native RocksDB needs libclang; the preparation uses package extraction into its isolated build-deps directory, with LIBCLANG_PATH and LD_LIBRARY_PATH, not a host package installation. The actual compiler/ABI and small synthetic check must pass before using any real clone.

```bash
# Read-only engine default: returns usage, opens no datastore.
./target/debug/propria-surreal-kv-migrate

# Metadata hashing only; manifest output must not already exist.
./target/debug/propria-surreal-kv-migrate manifest /explicit/cold-working-clone /explicit/clone-manifest.json --acknowledge-cold-clone

# Offline conversion; target directory and receipt must not already exist.
./target/debug/propria-surreal-kv-migrate convert /explicit/cold-working-clone /explicit/new-surreal-kv /explicit/clone-manifest.json --allow-source-clone-metadata-writes

# One synthetic engine-transfer check; new directory only.
./target/debug/propria-surreal-kv-migrate self-check /explicit/new-synthetic-check
```

Conversion hashes source files before native opening, copies bounded transactions of 512 keys, compares length-delimited key/value SHA256 and counts before writing !v, closes the engines, reopens the target, and compares again. It writes a new receipt next to the target only after the reopened comparison passes. Failure leaves artifacts intact; it never removes a partial destination. Do not manually start a partial target. Preserve it for inspection and choose a fresh destination on retry.

The synthetic check uses synthetic raw key/value fixtures representing authentication, schema, indexes and data, with a synthetic version marker. It verifies byte transfer and reopen, **not** actual SurrealDB server compatibility, real authentication or a 3.3.4-to-3.3.5 runtime acceptance journey. Production cutover still requires native version/migration checks, full namespace inventory parity, authentication and real client readback. Neither a marker nor a successful byte copy substitutes for those checks.

After accepted conversion, the parent should point the same existing Coolify resource at the new directory, use the pinned stable image, retain endpoints and credentials, and select SurrealKV with versioning and synchronous durability. Keep the original RocksDB source and untouched cold backup for rollback; reconcile target writes before switching back. This helper performs no lifecycle or deployment action.


Verified preparation receipt: `cargo build --locked` completed in the existing Kasm with two jobs (22m29s first native build). One synthetic native transfer passed: six source keys including the skipped bootstrap sentinel, five target keys, SHA256 `221bbedbdb358e9c3a4230d776af982162114d9b623f1a643d41f3c59040ddb7`, equal before the version marker and after native target reopen. Default invocation was checked and opened no engine. See BUILD-RECEIPT.json and SYNTHETIC-RECEIPT.json. Host ldd resolved all binary dependencies. No production store or credentials were opened.

Host executable (already built; no container creation required): `/data/probata/volumes/devbox/home/propria-surreal-kv-migrate-20261030/target/debug/propria-surreal-kv-migrate`, SHA256 `ed2d191e41789209a397aeb88195e561234b21306af1d3c952ef84fe8980e8a0`. Its portability check is dynamic-library resolution, not execution against a production clone.
