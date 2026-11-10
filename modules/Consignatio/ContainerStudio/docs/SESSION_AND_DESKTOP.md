# Connection ownership and the Tauri desktop shell

> _Byline: Claude Code · Opus 5.5 · 2026-11-10. Desktop sections rewritten: the desktop app calls the Platform API
> (owner, 2026-11-10). The bundled Python sidecar, its private embedded workspace and the standalone app on :8766
> are archived under `archive/2026-11-10-standalone-app-and-desktop-sidecar/`; Git history has the old text._

There is one Container Studio: the kit mounted in the Probata Platform API at `/api/studio`
(`modules/Probata/probata/server/studio/`), using the hosted SurrealDB `container_studio/workspace`.
The Workbench Sources card and this desktop app are both clients of it.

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
Tauri window: React + TanStack Query/Router/Table
    -> allowlisted Tauri commands (backend_request, backend_save_export, desktop_status)
        -> Rust bridge: route allowlist, 1 MiB request / 34 MiB response limits, 600 s timeout
            -> HTTPS over the tailnet: https://workbench.tilapia-skilift.ts.net/api/studio/<Unit API path>
                -> Platform API mount -> SurrealWorkspace (hosted SurrealDB)
```

- The renderer names only a Unit API path. It never sees a URL, credential, namespace or database.
- Override the target with `CONTAINER_STUDIO_API_BASE` (no trailing slash). The tailnet has no login by design.
- Writes are never retried. A transport error on a POST is reported as "outcome unknown".
- No local backend, no local database and no shell plugin run on the desktop.

## Native downloads

Unit JSON, package YAML and sidecar ZIP exports are fetched from the Platform API and saved through a native Save
dialog in Rust. Existing files are never overwritten. The renderer cannot supply bytes or a write path.

## Local filesystem (planned, not built)

The desktop app exists to integrate the owner's local storage: browse, search and select local files and send them
into containers. This is the follow-up after the API cutover (owner, 2026-11-10: "secondary"); see
`docs/URGENT-TODO.md`. It is not implemented.

## Build and test on Windows

```powershell
cd web
npm ci
npm run typecheck
npm run build
cd src-tauri
cargo test                     # unit tests
cargo test -- --include-ignored  # also the live call to /api/studio/api/health (needs the tailnet)
cd ..
npm run desktop:dev
npm run desktop:build
```

`bundle.targets` selects NSIS. Code signing and automatic updating are not configured.

## Primary references

- https://surrealdb.com/docs/reference/python/concepts/multiple-sessions
- https://v2.tauri.app/plugin/single-instance/
- https://v2.tauri.app/start/frontend/vite/
- https://v2.tauri.app/start/prerequisites/
