# U17 handoff publication receipt — 25 October 2026

Byline: Codex. Companion to HANDOFF-2026-10-25-U17-surreal-recovery.md.

Later increment: HANDOFF-2026-10-25-U17-surreal-real-server.md and HANDOFF-2026-10-25-U17-surreal-real-server-proof.json contain the completed isolated actual-server proof at e0006b0b2e2d61921cc8260bc0e6ebb66c3b4313. The final governed related-update read still returned HTTP 403. The unknown earlier write remains unreconciled, so no duplicate publication was attempted; hosted persistence/readback and indexing are still unverified.

- Source repair commit: ce4ebab24cb4c56cd00d8adb29cd25c950a1c700.
- Related-update preflight: docstore_query, read mode, docstore_related_updates, term U17, limit 5. Failed with HTTP 403 Forbidden from the hosted control endpoint.
- Publication: discovered docstore_handoff_write schema, then invoked docstore_query in write mode with the exact companion handoff body, domains probata/workbench, and supersedes []. Result: `Native Docstore unavailable: HTTPStatusError`, isError true.
- No document ID returned; persistence outcome and independent document readback are unverified. No indexing request or index readback occurred. Do not claim hosted publication or retry blindly as a new logical handoff; first query by this exact title when service access returns.
- MEMSearch and Engram outcome writes/readbacks were not performed in this increment; they remain outstanding delivery work.
- Local source, focused logs, archive SHA256 and exact VPS file readback are retained as described in the companion. No raw SurrealDB fallback, credentials change or production mutation was used.

Next action: parent reviews the exact source commit and local receipt; restore supported Docstore access, reconcile this exact titled handoff, then complete governed write/readback and separately verify indexing. This publication failure does not negate the passing source tests, and the passing tests do not imply integration, deployment or owner acceptance.
