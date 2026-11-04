> **0.3.2a1 addendum:** See [Session and desktop handoff](SESSION_AND_DESKTOP.md) for the current connection owner, process lock, optional Tauri wrapper, and unverified native release gates. Earlier test counts below are historical.

> Current candidate: **0.3.1a1**, not production-validated. See [SurrealKV validation](SURREALKV_VALIDATION.md) for the latest corrections and gates. Earlier version sections below are retained history.

# Database configuration — embedded and hosted SurrealDB

**Decision:** One SurrealDB schema and one API regardless of runtime location. **Default = persistent embedded SurrealKV.** Hosted mode connects to an existing SurrealDB service; no SQLite, no hidden fallback, and no migration on mode change. **Never** place the embedded database under a scanned export source folder. DuckDB remains for analytic read models, not for workspace authority; JSON/YAML/Parquet are projections/receipts. Accepted containers and packages enter the platform only through Accept: the platform catalog lives in SurrealDB `intake/context` (owner, 2026-11-04, plan D1); PostgreSQL keeps run and receipt journals only.

## Install

```shell
python -m pip install -e '.[embedded,ui,test]'
# for remote-only installs: python -m pip install -e '.[surreal,ui]'
```

The official Python SDK requires its optional `surrealdb-embedded` extension for `surrealkv://`/`file://` storage. Embedded uses **the same API and model tables** as the remote client. If the SDK or native engine is absent, connection fails with a diagnostic; it **never** switches to memory or an unrelated catalog.

## Embedded default

```shell
export CS_DB_MODE=embedded
export CS_DATA_DIR="$HOME/.local/share/container-studio"
container-studio db status
container-studio db status --probe
```

Persistent data lives at `surrealkv://<CS_DATA_DIR>/surrealkv`. The directory is not a user's source archive, should be backed up, and should only be opened by one process at a time. You may override it via `CS_DB_URL=surrealkv:///absolute/local/path` or supply a TOML config from `CS_CONFIG`. The browser UI sees only `embedded / SurrealKV / namespace / database`, **not** the storage location.

## Hosted in your Propria environment

```shell
export CS_DB_MODE=hosted
export CS_DB_URL='wss://YOUR-SURREALDB-HOST/rpc'
export CS_DB_NAMESPACE='container_studio'
export CS_DB_DATABASE='workspace'
export CS_DB_USERNAME='YOUR_RUNTIME_USER'
export CS_DB_PASSWORD='YOUR_RUNTIME_SECRET'
export CS_DB_AUTH_LEVEL='database'   # where the login is defined: database (default), namespace or root
container-studio db status --probe
```

Set runtime credentials via your approved secret manager; never commit them. A host on a trusted network with intentionally unauthenticated SurrealDB may omit username/password. Non-TLS remote HTTP/WebSocket endpoints are rejected unless `CS_DB_INSECURE_REMOTE_OK=true` is deliberately set; TLS is recommended even over Tailscale unless the owner has explicitly configured the network exception. **Choose a dedicated namespace/database**, rather than pointing generic migrations at Propria's active `analysis` or `intake` tables. Changing `CS_DB_URL` does not transfer records from the previously used embedded instance.

## Explicit transfer from embedded to hosted

1. Stop the local UI/API process to release the SurrealKV directory lock.
2. Configure embedded mode and run:

```shell
container-studio db snapshot-export --output ./container-studio-private-snapshot.json
```

3. Reconfigure to hosted mode. Inspect the target with `container-studio db status --probe`.
4. **Preview only** the import:

```shell
container-studio db snapshot-import --input ./container-studio-private-snapshot.json
```

5. With operator approval:

```shell
container-studio db snapshot-import --input ./container-studio-private-snapshot.json --apply
```

Reusing existing record IDs in the target is rejected unless `--allow-replace` was independently reviewed and explicitly supplied. The snapshot format is `container-studio.workspace-snapshot/v1` and carries units, graph edges, decisions, findings, and outbox state, with no database credentials. It **does** contain private document paths, names, and metadata: secure and delete exports according to your retention policy. Per-record upserts are idempotent, but the importer cannot claim a cross-engine atomic transaction. A network interruption may leave a partial import; inspect counts and retry with the precise conflict policy. Do not run a source scan simply to migrate metadata.

## Graph model

Persisted node tables: `cs_container`, `cs_package`, `cs_occurrence`, `cs_finding`, `cs_audit`, `cs_outbox`; `cs_meta` holds schema identity. `cs_edge` is defined as a **native SurrealDB TYPE RELATION table** with typed `in`/`out` pointers. Existing stable container/package IDs are reused as record keys, and edges use deterministic IDs to prevent duplicate triples during repeat scans. All rows contain source locators; only selected packages enter the platform publication bundle by default.

Embedded mode does **not** support the Python SDK's session/transaction/live-query helpers. This application uses CRUD and bound queries, and polls the API through TanStack Query; it does not rely on live subscriptions.

## Verification scope

The Python adapter/CLI/Unit API have executable tests using an injected fake Surreal client. Actual native-engine and remote hosted integration tests must run in a dependency-enabled test environment before production use. The application must never claim a host connection or migration succeeded based on configuration alone.
