# Connection ownership and optional Tauri desktop shell

**Candidate:** 0.3.2a1. This document supersedes earlier statements about the
application's connection lifecycle, not the owner-approved source-pattern model.
It is a source buildkit, not a compiled Windows installer.

## What “one connection” means here

The Python SDK's embedded transport does not expose isolated `new_session()`
contexts. This is different from saying only one UI screen can use the database.
Several screens/jobs send work to a single backend. `SurrealWorkspace` serializes
repository operations; `AsyncSurrealBridge` opens one `AsyncSurreal` context on
one owned event loop and awaits SDK builders on that loop. Namespace/database
are fixed at connection setup. The renderer cannot call `use` or `signin`.

No pool of independently opened embedded engines, no database opened inside
React, no Rust SurrealDB engine running alongside the Python embedded engine.
No new session-manager service, Docker stack, timer task or auto-start process.

The new advisory process lock is keyed by the normalized database directory,
NOT by namespace/database. It covers two apps, two CLI invocations, or CLI plus
Tauri using the same directory. A second owner fails closed with an actionable
message. The OS releases the lock after process death. The lockfile persists;
its mere existence is not a stale-lock error. Never delete an active lockfile.
This protects cooperating Container Studio processes; it is not a substitute for
SurrealKV's native locks or authorization against arbitrary external programs.

Closing the API now closes the database even when the application lifespan raises.
If native close fails, ownership is retained rather than admitting a second owner.
Repository serialization does NOT imply multi-record ACID transactions: report
writes and triage/outbox operations retain the earlier implementation's semantics.
A crash can leave an incomplete application operation. Do not equate an operation
lock with a transaction, and do not automatically retry an ambiguous write.

## Desktop process model

```text
Tauri window: existing React + TanStack Query/Router/Table
    -> allowlisted Tauri commands
        -> bounded native request queue (32 pending; one in flight)
            -> private stdin/stdout framed protocol
                -> bundled Python backend
                    -> existing FastAPI Unit API (in-process ASGI dispatch)
                        -> SurrealWorkspace + AsyncSurrealBridge
                            -> embedded SurrealKV OR configured hosted SurrealDB
```

The Rust code supervises one bundled executable. It never implements another
catalog, opens SurrealKV itself, exposes a general shell command, or sends a
credential to JavaScript. Desktop mode has NO TCP listener. Browser/API mode
continues to use the existing Unit API and its existing deployment requirements.
The Tauri shell is optional; it is not required for Intake/Probata integration.
Stable unit IDs, package membership, manifests and publication contracts remain
unchanged. Switching embedded/hosted mode does not migrate data.

Tauri's single-instance plugin focuses an existing window on second launch.
The independent process lock protects against non-Tauri owners too. At present,
the desktop and standalone API must not both own the same embedded directory;
close one first, or use a different workspace. Automatic desktop attachment to
an already-running HTTP owner is NOT implemented. For sharing the database
between multiple processes, hosted mode is the appropriate explicit deployment.

## Hosted mode and sessions

The same workspace implementation accepts configured `wss://` or HTTPS remote
connections and authenticates only on hosted connections. SDK isolated sessions
are available over WebSocket, not HTTP or embedded. This application currently
uses one fixed service identity in both modes; a multi-user session/tenant manager
is NOT implemented. Exposing the API to several users requires authentication,
authorization and an approved session-scoping design, not merely changing a URL.
No namespace/auth switching in a shared connection per browser request is allowed.

## Lifecycle and errors

Native states: starting, ready/database_unavailable, closing, closed, failed,
startup_failed or unclean_stop. `/api/health` and `/api/settings` expose separate
engine/SDK versions, connection ownership and whether isolated sessions are
supported by the configured transport. A small desktop status panel reads native
supervisor state without entering the database request queue.

The private protocol has fixed GET/POST endpoints, request IDs and size limits.
It cannot forward arbitrary URLs, raw SQL, shell commands or file-read requests.
Requests over 1 MiB and responses over 24 MiB are refused. Large exports should
use the CLI; they are not falsely advertised as streaming desktop downloads.

On normal exit, stop accepting work, reject queued-but-unsent requests, let the
Python owner process its in-flight request, send shutdown, and wait for the
`stopped` receipt and process exit. The shutdown budget is 30 seconds. If the
native engine hangs, the supervisor terminates its process group and records
unclean_stop rather than replaying operations or claiming a clean flush. Regular
requests have a 600-second supervisor deadline; long jobs should eventually move
to persisted job endpoints. There is no scan-progress/cancellation job manager in
this candidate. Hard OS termination and PyInstaller process-group handling still
need the target-platform smoke test.

## Native downloads

Unit JSON, package YAML and sidecar ZIP buttons use the same API in browser and
desktop modes. Desktop mode opens an explicit native Save dialog in Rust. It
refuses overwrites, source-root destinations and workspace-state destinations.
The renderer cannot supply arbitrary bytes or an arbitrary filesystem-write RPC.
The protected-path list travels only in the private backend startup handshake.
Original export directories remain untouched; no dotfiles are inserted there.

## Build on Windows (the primary target)

Prerequisites: Python 3.11+ matching a published native SurrealDB wheel; Rust
1.90+; Microsoft's C++ build tools and Windows SDK; WebView2; a supported Node.js
release. Follow the official Tauri prerequisites page for exact OS setup.
An installed native database wheel and real persistence tests are mandatory.

From the extracted project root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[embedded,ui,desktop,desktop-build,test]"
python scripts/validate_native.py
python scripts/build_desktop_sidecar.py
cd web
npm install
npm run typecheck
npm run build
cd src-tauri
cargo generate-lockfile
cargo test --locked
cd ..
npm run desktop:dev
# After desktop smoke tests pass:
npm run desktop:build -- --locked
```

The sidecar build script determines the native target triple, discovers the
native extension's import modules from installed wheel metadata, collects them,
and runs a **frozen executable** startup/health/shutdown test using temporary
embedded data, not the operator's hosted configuration. Only then does it stage
`binaries/container-studio-core-<target>.exe`. The packaged application does not
fall back to Python on PATH. PyInstaller retains stdio; the native app subsystem
is Windows GUI and the shell plugin owns process launch. Verify that no console
flashes during the Windows acceptance test before release.

`bundle.targets` currently selects NSIS for Windows. For Linux/macOS, build the
sidecar on that OS and explicitly choose the corresponding Tauri bundle target;
no cross-platform installer has been generated or tested here. Code signing,
notarization and automatic updating are not configured.

Direct Tauri dependency versions are pinned to the official crate documentation
retrieved for this candidate. Transitive Cargo and npm lockfiles have NOT been
generated because package access is unavailable in the authoring environment.
Generate, review and retain both lockfiles during integration validation. Use
`npm ci` and `--locked` for repeatable release builds after that first resolution.
A syntax-only TypeScript check does not substitute for those builds.

## Operator configuration

Tauri's default state directory is its per-user application-data directory,
outside installation files. This may differ from a prior standalone CLI workspace.
Set **CS_DATA_DIR** explicitly to reuse the same previously created workspace;
otherwise a fresh empty workspace is expected, not a data migration or loss.

```powershell
$env:CS_DATA_DIR = "C:\Users\YOUR-USER\AppData\Local\ContainerStudioWorkspace"
$env:CS_DB_MODE = "embedded"
$env:CS_DB_ENGINE_SERIES = "3"
$env:CS_SCAN_ROOTS_JSON = '{"exports":"D:\\Exports"}'
```

Hosted mode uses existing CS_DB_URL/CS_DB_NAMESPACE/CS_DB_DATABASE and backend-only
credentials. Do not put credentials in VITE_ variables. Config/environment changes
require a restart. An interactive source-root picker/configuration editor is not
part of this increment; the existing Discovery screen uses approved configured
roots. No boot auto-start, tray persistence or repeating scheduled jobs are added.

## Release gates still open

- Real pinned SDK/embedded engine persistence and graph tests (previously skipped).
- Full npm install, semantic TypeScript check and Vite production build.
- Cargo resolution/compile/tests; the Rust source has not been compiled here.
- PyInstaller native-library collection and frozen-sidecar smoke on Windows.
- NSIS installation, second launch focus, close/reopen, process cleanup and no
  console flashes; native Save behavior and protected-path checks.
- Hosted SurrealDB mode, network loss behavior and distinct app namespaces.
- Platform PostgreSQL publisher and multi-user authorization remain separate.

Do NOT describe this source candidate as a tested desktop executable or production
release. Python mocks cover the application transport; they do not validate Rust,
WebView2, the SDK's native extension or the hosted server.

## Primary references

- https://surrealdb.com/docs/reference/python/concepts/multiple-sessions
- https://surrealdb.com/docs/reference/python/concepts/embedded-databases
- https://pypi.org/project/surrealdb/3.0.0b10/
- https://v2.tauri.app/develop/sidecar/
- https://v2.tauri.app/plugin/single-instance/
- https://v2.tauri.app/start/frontend/vite/
- https://v2.tauri.app/start/prerequisites/
- https://docs.rs/tauri-plugin-shell/latest/tauri_plugin_shell/process/struct.Command.html
- https://docs.rs/tauri-build/latest/tauri_build/
