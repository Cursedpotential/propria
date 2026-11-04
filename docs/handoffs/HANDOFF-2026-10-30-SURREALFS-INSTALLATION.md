# SurrealFS installation and hosted readback — 2026-10-30

Byline: Codex · chat `01a18cbf-267f-7e62-a6e1-b4266afbe6a4`. Owner correction: install/use SurrealFS as supplied; do not transplant its internals as donor code. This receipt supersedes that framing in the earlier CHOSEN-SURREALFS-AUDIT report.

## Verified installed state

No reinstall was needed. Direct execution inside both existing running Superindex containers verified `surrealfs==0.2.0` and `surrealdb==3.0.0b8` on 2026-10-30. The API container's installed `direct_url.json` identifies the exact requested and installed Git commit `0b031af1d26248117a9776d37e0702f33fb61684` from `https://github.com/surrealdb/surrealfs.git`.

- Coolify application: `f12skzwshwp85b1k4lbgm0pp` (Superindex).
- Running API: `d0d0560778f6`, image `f12skzwshwp85b1k4lbgm0pp_superindex:76ae74eaa09c1785ad0f472ef6c23c01d58c3f3c`.
- Running worker: `5f6cd047d94b`, image `f12skzwshwp85b1k4lbgm0pp_superindex-worker:76ae74eaa09c1785ad0f472ef6c23c01d58c3f3c`.
- Installed API path: `/app/.venv/lib/python3.12/site-packages/surrealfs/`.
- Hosted endpoint: `ws://100.91.190.107:8473/rpc`; server readback `surrealdb-3.3.4`.
- Namespace/database: `intake` / `workspaces`; database login name `propria_workspace`. Credentials were read by the existing runtime secret reader and were never printed.
- Existing file schema readback includes content/bytes, owner/mode/gate, parent/path, embedding fields, hash event, `child_unique`, full-text and HNSW indexes. No DDL or grants were changed.

## Actual write/readback receipt

Used the installed unmodified `SurrealFs`, existing `subject_binding` and existing `workspace_write_lock` from the running API container. No parser or model was invoked. Only small explicitly synthetic verification files were added; originals and existing records were not edited or deleted.

- Run: `20261030-eacf4e574294`.
- Root: `/home/subject_47c36edc841839943bf4d5ff7ad0baae3490aeb38b6eeef7f259da1ac1dbe790/installation-checks/20261030-eacf4e574294`.
- `derived.txt`: record `file:zwezfhysn6rut0m1l2uw`; 112 UTF-8 bytes; SHA256 `2d56365e8cdfa391ec14188f15c9e15e1b32435480e9f4452a47ad5f4bab3239`.
- `derived.bin`: record `file:e3udv149xe8wmgevqt5h`; 256 bytes; SHA256 `40aff2e9d2d8922e47afd4648e6967497158785fbd1da870e7110266bf944880`.
- Closed the writer connection, opened/authenticated a fresh connection, and asserted exact text, UTF-8 byte and binary equality through SurrealFS.
- Direct `SELECT content, file FROM $ids` matched the same physical hosted record payloads. No secondary canonical copy was used for the check.
- `SurrealFs(..., user='installation_other_actor').read_text(...)` raised `PermissionDenied` as expected. This checks library actor isolation, not independent database tenant security.
- Overall result: **PASS**. Verification files remain retained. No cleanup/hard deletion occurred.

## Wider platform and Docstore use

SurrealFS core is a Python library over a caller-owned connected `AsyncSurreal` client. Each existing Python service that calls it needs the pinned package in its own runtime; it can connect to the existing hosted SurrealDB server. That does not require another SurrealDB server, container or standalone SurrealFS application per caller. Services in other languages can use the existing authenticated application HTTP/tool boundary instead of embedding the Python package. Such a general file HTTP interface is not claimed delivered here.

Existing application interface: Superindex `surrealfs_api.py` mounts `/workspaces/units/{unit_id}/revisions/{revision}` with exact receipt selection, dedicated service token and trusted BFF subject. GET reopens verified package pointers; POST dispatches existing preparation workflow. It is a package-pointer interface, not a general file browser or all-derived-content API. Existing Workbench code performs source authorization before relaying. Do not expose the service token or allow browser callers to choose an actor/login.

Actor homes are derived from authenticated subject hashes. Database system credentials bypass table permissions; library checks enforce the actor view, and Propria authorization remains necessary. Sharing the same actor does not provide service/domain isolation. Use explicit approved namespace/database and grants per domain; preserve existing Docstore governance and identities. A second server is not inherently needed, and this receipt authorizes no new database. Whether Docstore should expose selected existing governed records as a file view requires its owning adapter; do not copy those records into `intake/workspaces` or make another canonical store. Docstore's `https://mcp.mitechconsult.com/docstore/mcp` remains its existing governed interface, not a new SurrealFS file endpoint.

Publication currently uses Linux `fcntl.flock` through `/var/lib/superindex/state/workspace-locks`, keyed by endpoint/namespace/database. It coordinates only writers sharing the same lock volume and binding spelling. Additional services/hosts must route publication through that existing owner or establish database-level transactional coordination; separate local lock files are not cross-host locks. Reads do not require the publication lock. No multi-host writer acceptance was performed.

## Browser and remaining application wiring

Core library installation and hosted storage are verified. No separate browser was launched: installed browser static `index.html` is absent, and optional `pydantic-ai-slim` and `mcp` distributions are absent in the API runtime. Starlette and Uvicorn are installed. Do not describe this receipt as a delivered folder/file browser or standalone MCP deployment. The existing package-pointer routes also do not prove parser-generated derivatives are wired into the normal workspace.

No package installation, application rebuild/redeploy, service restart, schema/grant mutation, new container/database/worktree, source-code transplant or Auth/Docstore repair was required for this verification. Normal parser/UI integration, a requested browsing surface and per-domain adapters remain distinguishable from the installed working library. The earlier report's missing-distribution-notice observation remains preserved as history; no packaging change occurred here.
