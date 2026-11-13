# SurrealKV connection correction — 0.3.1a1 validation candidate

> _Byline: engine series 3 or 4 (SurrealDB 4 cutover): Claude Code · Opus 5.5 · 2026-11-13_

**Status: source patch, not a production-validated release.** This corrects the
connection implementation and test gaps identified in the 0.3.0 source bundle.
The older release's readiness claims must not be used as evidence for this patch.
No source exports, platform database, Git repository, or deployment was changed.

## Selected architecture

- Database: SurrealDB, with required engine series configurable as `3` (3.x), `3.0`
  (specifically 3.0.x), `4` (4.x) or `4.0`. No downgrade or silent fallback. The hosted
  server is SurrealDB 4.0.1 since the 2026-11-13 cutover, so hosted apps set
  `CS_DB_ENGINE_SERIES=4`; the embedded desktop engine stays on series 3.
- Local persistence: **SURREALKV**, running in the Python process. Both `file://`
  and `surrealkv://` select the persistent engine. `mem://` is rejected for the
  working catalog.
- Hosted mode: the same workspace schema and Unit API use the configured
  HTTP/WebSocket endpoint. Hosted credentials are runtime configuration only.
- React never receives database credentials or opens the database directly.
- Changing backend configuration does NOT migrate any records. Export/import
  remains a distinct, explicitly approved operation.

## Exact SDK pair to resolve and validate

```
surrealdb[embedded]==3.0.0b10
surrealdb-embedded==3.0.0b10
```

These are **beta SDK/native-extension releases**. The native database engine
version is independent of the Python package version. An engine version check
runs before schema/data writes. This patch does not claim which engine the wheel
embeds: native installation and `version()` readback remain unverified here.
Transitive dependencies have not been resolved or fully locked in this environment.

## Documentation conflict: embedded authentication

The general Python embedded-database documentation includes `signin(root, secret)`
in its example. The published **3.0.0b10** SDK README explicitly states embedded
connections do not authenticate and `signin()` raises `NotAllowedError`.
This candidate follows the pinned release's behavior: no embedded `signin()`.
Filesystem permissions protect local database files. Hosted authentication and
an application's own HTTP access controls are separate requirements.

Sources checked November 1, 2026:
- https://surrealdb.com/docs/reference/python/concepts/embedded-databases
- https://pypi.org/project/surrealdb/3.0.0b10/
- https://pypi.org/project/surrealdb-embedded/3.0.0b10/
- https://surrealdb.com/docs/reference/query-language/statements/insert

## Code changes

1. `AsyncSurrealBridge` owns one `AsyncSurreal` async context on one persistent
   event-loop thread inside the application process. There is no subprocess,
   container, separately listening database, or SQLite substitute. Existing
   synchronous repository/CLI/FastAPI handlers stay compatible.
2. SDK operations and lazy CRUD builders are awaited on that connection's loop.
   Injected synchronous lazy write builders are explicitly executed as well.
   A returned builder is no longer mistaken for a committed write.
3. Query statement results are unwrapped separately from row lists.
4. Graph creation uses parameter-bound `INSERT RELATION`, not ordinary UPSERT
   into a relation table. Repeated edge IDs update metadata; endpoint reassignment
   is rejected. Real traversal remains a native release test, not a mock claim.
5. Both persistent URL aliases resolve to an absolute path once at startup.
   The source-tree guard also checks custom `CS_DB_URL` paths, not just CS_DATA_DIR.
6. Engine-version policy is evaluated before schema/metadata writes. Runtime
   health/probe output distinguishes SDK/native package versions from DB version.
7. Invalid/ephemeral URLs, source-root overlap, relative scan roots, credential
   URLs and unsupported engine series fail closed. Connection failure closes
   the async context and its loop. There is no failover to another database.
8. Runtime/package/README versions are aligned to `0.3.1a1` (npm uses
   `0.3.1-alpha.1`). Earlier code incorrectly exported `__version__ = 0.1.0`.

## Configuration

Embedded default, with a private persistent directory OUTSIDE original exports:

```ini
CS_DB_MODE=embedded
CS_DATA_DIR=/var/lib/container-studio
CS_DB_URL=surrealkv:///var/lib/container-studio/surrealkv
CS_DB_NAMESPACE=container_studio
CS_DB_DATABASE=workspace
CS_DB_ENGINE_SERIES=3
```

Use `CS_DB_ENGINE_SERIES=3.0` when only engine 3.0.x is acceptable. A different
bundled engine will be rejected; do not remove the guard to make installation pass.
On Windows, omit CS_DB_URL and set CS_DATA_DIR to a writable dedicated directory,
or provide a supported native absolute file path. No Windows runtime test ran here.

Hosted configuration instead (the hosted server is SurrealDB 4 since 2026-11-13):

```ini
CS_DB_MODE=hosted
CS_DB_URL=wss://your-configured-host/rpc
CS_DB_NAMESPACE=container_studio
CS_DB_DATABASE=workspace
CS_DB_ENGINE_SERIES=4
# CS_DB_USERNAME / CS_DB_PASSWORD: inject via runtime secrets, never frontend env.
```

Run a **single API worker** for an embedded database directory. Do not open the
same directory from multiple workers, CLI processes or app replicas. Close the
owning process before a CLI snapshot operation; use hosted mode for independently
running processes that need shared access. Database backups must be coordinated
with the database lifecycle; copying live database files is not a backup strategy.

## Required validation before deployment

From a clean environment with registry access, at the project root:

```sh
python -m venv .venv
# Activate .venv using the command appropriate to your operating system.
python -m pip install -e ".[embedded,ui,test]"
python -m pytest -q
python scripts/validate_native.py
```

`validate_native.py` fails rather than passing if either pinned native dependency
is missing. The native test uses synthetic data in temporary directories and tests
both URL schemes. It writes a container, package, Keep decision, graph edges and
publication queue item; verifies graph traversal; closes the database; then opens
it from a NEW Python process and checks the saved state. Missing SDK/native wheels
are two explicit skips in the ordinary suite, **not** successful native tests.

After those tests succeed, configure an authorized scratch workspace and run:

```sh
container-studio db status --probe
container-studio serve --host 127.0.0.1 --port 8765
```

The status probe opens the workspace and may initialize its schema metadata.
It is not a read-only permission test; never aim it at an unapproved production DB.

## What was actually verified for this candidate

- The original 0.3.0 Python suite was independently reproduced: 41 passed.
- The patched regression suite: **60 passed, 2 skipped**.
- The two skips are REAL SurrealKV file/surrealkv persistence and graph tests.
- Async loop ownership, awaited writes, cleanup, hosted-only authentication,
  engine guards, source-path isolation, typed relation call path and unchanged
  Unit API behavior are covered with test doubles.
- Python bytecode compilation and backend wheel creation were checked locally.
- PyPI install failed; direct PyPI access failed DNS resolution; direct wheel
  download also failed. No native SDK/engine test was executed.

**Still unverified:** actual native persistence/graph execution, hosted 3.x server
behavior, Windows native runtime, React production build, live platform importer,
live provider credentials, optional DuckDB/Parquet dependency paths, end-to-end
migration integrity, and full application deployment readiness. The source audit
in this patch is scoped to this connection change, not a blanket all-module signoff.
