# Brain blob storage

## Current: B2 through the upstream S3 adapter (owner 2026-11-11)

> _Claude Code · Opus 5.5 · 2026-11-11_

The deployed Brain stores every file in B2, not on server disk: `EVIDENCE_STORAGE_SCHEME=s3`, `EVIDENCE_S3_BUCKET=salem-data`, `EVIDENCE_S3_PREFIX=propria-containers/.brain`, endpoint, region and keys from the mounted bucket key file (`BRAIN_B2_CREDENTIALS_FILE`, parsed in memory by the launcher). The upstream `S3EvidenceStorageAdapter` is used unchanged: object key `propria-containers/.brain/<companyId>/<sha256>`, storageRef `s3://<companyId>/<sha256>`, content-addressed and idempotent, listing and multipart sweeps confined to `<prefix>/<companyId>/`. The same AWS SDK version the image ships (`@aws-sdk/client-s3` 3.1157.0) put, read, verified and deleted a probe object under that prefix on 2026-11-11. Files are linked to containers through SurrealFS later (separate work). The SurrealFS bridge below stays available as a scheme but is not the deployed one.

## Retained: the hosted SurrealFS bridge

This adapter uses the existing `/surrealfs-dav` route in Superindex API. It does not create another filesystem, container, database or local payload cache. The bridge stores raw bytes in the existing hosted SurrealDB `intake/context` filesystem (renamed from `intake/workspaces` on 2026-11-04) under `/home`. Brain references are opaque content addresses:

```text
surrealfs://<validated-companyId>/<lowercase-sha256>
DAV: /surrealfs-dav/brain/<companyId>/<sha256>
SurrealFS: /home/brain/<companyId>/<sha256>
```

The actual bridge was inspected at `_worktrees/pivot-surrealfs-runtime-20261028/modules/Consignatio/Intake/backend/src/casebible_index/surrealfs_webdav.py`. Deployment handoff identifies revision `6eaea34e224f627db81e3adcb18092258f355da7`. Its authentication is HTTP Basic with fixed username `openlist`; the password is the existing service's domain-separated HMAC credential. Brain receives that already-derived password explicitly; it neither reads the database credentials nor derives/exposes the workspace service token. No secrets are stored in storageRef, URL or error messages.

Configure the existing embedded backend process:

```text
EVIDENCE_STORAGE_SCHEME=surrealfs
EVIDENCE_SURREALFS_DAV_URL=http://100.91.190.107:8765/surrealfs-dav
EVIDENCE_SURREALFS_DAV_PASSWORD=<existing derived DAV password supplied as secret>
```

The URL is a fixed configured http(s) endpoint ending exactly `/surrealfs-dav`; credentials, query strings and fragments are rejected. Redirects are rejected so credentials cannot be forwarded to another endpoint. HTTP is supported for the existing private tailnet transport. Requests time out after 30 seconds. No incoming query can select a tenant, destination or DAV server.

Extension points:

- `src/evidence/storage/surrealfs-storage.adapter.ts`: native `EvidenceStorageAdapter`, standard Node fetch and Readable, shared upstream content-ref grammar.
- `src/evidence/storage/surrealfs-config.ts`: configuration and validation without a new dependency.
- `src/evidence/storage/evidence-storage.module.ts`: configured adapter registered alongside retained fs/S3 implementations.
- `src/common/evidence-flags.ts`: selected scheme and boot validation recognize `surrealfs`; there is no silent fs fallback for that selection.

`put` verifies actual SHA-256 before any network request, uses HEAD to discover an existing address, then streams GET and verifies its actual SHA-256 and byte length before idempotent success, creates only `/brain` and the validated tenant directory through MKCOL, then PUTs application/octet-stream bytes directly. An existing object with a conflicting byte length or same-length changed content is refused. PUT is followed by streamed GET hash/length verification before success is reported. Non-stream response bodies are cancelled or consumed, including errors, to release transport resources. Existing-directory MKCOL responses are checked by Depth-0 PROPFIND, including collection type. Concurrent identical writes use the same deterministic destination. GET returns a Node Readable from the response stream; HEAD requires a valid integer Content-Length; only 404 means absent. DELETE reports true only for successful deletion and false only for 404; authorization/server errors throw. No hosted mutation or deletion was executed during implementation.

The native donor interface takes companyId on put/belongsToTenant, and storageRef alone on get/head/exists/delete. This adapter preserves that interface and strict embedded tenant addressing. Existing service authorization and row scoping remain required before invoking ref-only methods. `forTenant(companyId)` supplies a bound adapter facade that rejects a different tenant on every operation before HTTP; callers with direct adapter access should use that facade or explicitly check belongsToTenant. A storageRef alone is not an authorization grant. This change does not claim to redesign the donor's caller authorization contract.

`probe` performs a read-only authenticated Depth-0 PROPFIND on the existing DAV home, requiring HTTP 207 and collection metadata. This tests storage access rather than a superficial OPTIONS health response. It does not write a probe object or claim future write authorization from a successful read. `/brain` and tenant partitions are created lazily on first put.

No optional signed-URL, encryption-provider, blob-enumeration or incomplete-write APIs are advertised. Those optional native-interface methods are absent; no unsupported-method stub or invented readiness success is returned. Existing orphan sweeps therefore do not enumerate this scheme. Explicit normal lifecycle deletes remain supported. The bridge's actual DELETE implementation is permanent removal; implementing that application capability is distinct from the agent deleting hosted data.

Original module/flags files were copied before modification and hash-verified under `E:/backup/Propria-rebuild-current/brain-provider/surrealfs-storage-20261030`, with manifest hashes. Other provider/storage features are preserved. This adapter covers blobs routed through Brain's EvidenceStorageAdapter; it does not prove that every independent upstream cache, export or temporary path has been converted.

Transport-mocked tests (no hosted data, model calls or external mutation):

```sh
pnpm exec jest --config ./test/jest-unit.json --runInBand test/propria-surrealfs-storage.unit-spec.ts
```

Tests exercise exact bytes and Basic auth, deterministic address/verified no-op, same-length corruption and post-PUT readback failures, invalid byte hashes, traversal/query rejection, bound cross-tenant rejection, streamed retrieval, missing versus failed HEAD, honest delete results, collection checks, read-only probe failure and configuration validation. The local Windows checkout has no installed Jest/ts-node; the parent uses the existing Linux toolchain for actual execution. Live configured backend acceptance remains separate from unit tests and source preparation.
