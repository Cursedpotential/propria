# Live Docstore code verification

**Both deployed runtimes match the release manifest.** This read-only check was performed at 2026-11-29 03:47 UTC for release `41c03382be13d5387c8c9109a3fbb5fefe4ffc5b`.

| Runtime | Container | Started UTC | Docker health | Resident release files |
|---|---|---|---|---|
| Docstore | `dd67985fcee4` | 03:43:50 | healthy | 15/15 exact SHA-256 matches |
| Shared MCP runtime | `42d22b0f7357` | 03:45:43 | healthy | 15/15 exact SHA-256 matches |

The verified files include the publisher, ordinary flow, source-sync validator, API, recall/search-status modules, all changed control modules, both test areas, and the approved 39-source lifecycle CSV. The CSV SHA-256 is `a645461e027506df7be92089e937593dfaa8eb826900475ff84129b31ac00b37`. No resident release file was missing or mismatched.

Both containers report the same installed versions:

| Component | Version |
|---|---|
| Python | 3.13.18 |
| CocoIndex | **1.1.0** |
| SurrealDB SDK | 3.0.0-beta.11 |
| FastMCP | 4.1.6 |
| FastAPI | 0.162.0 |

The two most recent observed Docker healthchecks returned exit code 0 for each container. Docstore's local `GET /ready` and `GET /health` both returned HTTP 200. Readiness reported an available store and readable index.

The health response still referenced the earlier preserving run `e38ca5a9b45041f7a2d1ee1c68b6fb45`. Its green startup state therefore does **not** prove the new documents or lifecycle metadata have reached the index. The root release owner separately owns staged-registry reconciliation, exact source plan/apply, the ordinary complete worker, historical retention readback and scheduler activation.

Registry/source Markdown and the host scheduler are outside this image-file comparison. The shared MCP public schema/routing check has a separate verification owner. No source apply, indexing, registry mutation, cron installation, lifecycle mutation or service restart was performed by this verification.

Exact image identities, installed versions, all 15 observed file hashes and bounded health details are recorded in [live-code-verification.json](live-code-verification.json), bound to [release-manifest.json](release-manifest.json).

