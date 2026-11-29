# Corrected live images: passage input type

**Both corrected runtimes match release `3564acf5b5ec81f216ecc2754ca844ed1da79a82`.** Read-only verification was performed at 2026-11-29 04:05:14 UTC.

| Runtime | Container | Started UTC | Health | Resident release files |
|---|---|---|---|---|
| Docstore | `c78d0f0c8eb4` | 04:02:25 | healthy | 15/15 exact hashes |
| Shared MCP runtime | `ce6d72697a52` | 04:04:00 | healthy | 15/15 exact hashes |

Both images contain the corrected `flow_docs.py`, SHA-256 `0c7de7e664f6d6831548b86d80968c800b2b718b039bd5f5effd34d188ef9ff8`. All other resident hashes match the original release manifest, including lifecycle CSV `a645461e027506df7be92089e937593dfaa8eb826900475ff84129b31ac00b37`.

Both report CocoIndex **1.1.0**, Python 3.13.18, SurrealDB SDK 3.0.0-beta.11, FastMCP 4.1.6 and FastAPI 0.162.0. The two latest observed Docker healthchecks returned exit code0 for each runtime.

Exact file hashes, image identities and healthcheck timestamps are preserved in [live-code-verification-after-embedding-fix.json](live-code-verification-after-embedding-fix.json). [The original release verification](live-code-verification.md) remains intact.

This receipt verifies deployed code and startup health. It does not assert successful ordinary publication or metadata propagation. No source mutation, index run, tracking reset, cron installation or service restart was performed by this verification.

