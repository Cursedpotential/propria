# Drive Triage MCP

Drive Triage runs as a Node child of Propria's existing Go MCP runtime. Its Streamable HTTP endpoint is registered as a private ContextForge virtual server. The adapter uses the Drive API v3 and Drive Activity API v2 directly. The implementation ports the ranking, saved-page bundle detection, and media date rules from the owner-supplied Apps Script export.

## Configuration

The child requires three paths in its environment.

| Variable | Purpose |
| --- | --- |
| `DRIVE_TRIAGE_ACCOUNTS` | JSON map from approved account aliases to existing OAuth credential documents |
| `DATA_DIR` | Persistent directory for account indexes and NDJSON exports |
| `DRIVE_TRIAGE_LEDGER_DIR` | Existing owner-readable directory for the append-only move ledger |

The account documents accept the acquisition client's flat OAuth JSON or the split client/token file layout. The live Compose deployment sets `DRIVE_TRIAGE_GDRIVE_OAUTH_FILE` to its existing Drive credential document in the deployment environment and mounts it read-only. Credential documents and account maps belong in the runtime's private configuration. Drive Activity results require a grant that includes Drive Activity permission.

Build dependencies with `npm ci --omit=dev --ignore-scripts` in the VPS devbox. Preserve the exact dependency lock alongside the staged runtime files. Configure the child in the live runtime's `servers.json` as an HTTP child with `node server.js` and an unused loopback port. Pass the paths above and expose the child through the existing private gateway.

## Operation

Index calls checkpoint after each page. A different query requires an explicit reset. Ranking preserves locked bundles, requires both a Drive checksum and size for exact-duplicate groups, and treats binary zero-byte and small block-aligned zero-filled files as review candidates. Google-native files without byte counts retain an unknown size. Quarantine defaults to preview. A move writes and flushes its pending ledger entry before sending the Drive request and records provider readback or a failure afterward. NDJSON exports are written to a per-export directory on the runtime volume.
