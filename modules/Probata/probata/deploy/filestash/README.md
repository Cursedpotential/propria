# Holdings Filestash access

The Linux amd64 package uses the stock free Filestash image at the digest in
[Dockerfile](Dockerfile). Its running API reported AGPL and upstream revision
`f8b026614643161be867838fe4dee4e1a797c8e4`. The pin includes native Backblaze,
the WebDAV client, Google Drive OAuth, filename search and an optional MCP
handler. The bundled SQLite metadata plugin and standalone SQLite FTS plugin
have different functions. Stock filename search uses the stateless plugin.
Holdings API/MCP serves document-body search through the shared index.

## Runtime and session binding

The managed Holdings canary uses the existing Filestash app on ovh-app and a
private provider broker alongside the existing ELT service. Build the broker
from `Dockerfile.broker` and set `HOLDINGS_PROVIDER_BIND=0.0.0.0` and
`HOLDINGS_PROVIDER_PORT=8314` on that private network. Mount the deployment's
root registry from `broker.config.example.json` and point
`HOLDINGS_PROVIDER_CONFIG` at the mounted file. Set
`HOLDINGS_PROVIDER_SECRET_DIR` to the mounted directory containing the
read-only provider credentials and `HOLDINGS_PROVIDER_BROKER_TOKEN_FILE`
to its dedicated shared service token. Raw Filestash MCP stays private.

- `POST /browse` accepts `provider`, `account`, `root` and optional
  `directory` path segments. It lists the root of that provider's dedicated
  read-only OpenList DAV account through Filestash.
- `POST /read` accepts the catalog-resolved `occurrence`, `offset` and
  `length`. B2 requests use the scoped native read key and return HTTP 206,
  `Content-Range`, and `X-Holdings-Source-Version` after identity checks.
  The scoped Drive DAV account also serves exact bytes for the three public
  canary revisions. `gdrive-revisions.json` binds each approved locator and
  catalog identity to a file ID, revision, length and SHA-256 observed by
  reading the exact native Google Drive revision. The broker streams and
  verifies the full current DAV body before returning the requested slice.
  This uses bounded memory and retains only the requested slice. A different
  body returns `stale_version`, and an unattested occurrence is denied. Only
  the scoped DAV credential and attestation are mounted in the broker.
  `X-Holdings-Source-Verification` distinguishes Drive digest verification
  from a native B2 version response.

- Mount persistent Filestash state at `/app/data` and place the rendered
  configuration at `/app/data/state/config/config.json`. Use the existing
  secret manager for `general.secret_key` and provider credentials. The pinned
  binary accepts a 32-character signing key, for example 16 random bytes
  encoded as hex. A persistent signing key keeps existing sessions usable.
- Use the configured B2 bucket and the existing Drive mount from OpenList DAV.
  OpenList's underlying Drive account must match the catalog root. Use the
  approved native OAuth authorization-code flow if enabling the Filestash
  Drive backend later. The existing refresh-token flow is for OpenList and
  the native media client.
- Bind each brokered session to the authenticated principal and registered
  `(provider, account, root)` tuple with the catalog's `b2` or `gdrive`
  provider key. Use storage-side read-only permissions and
  a scoped login root. Recompute the allowed root set for each Holdings
  request. The broker can call `connect` with the registered gateway origin,
  absolute backend root and managed provider credentials.
  Keep credentials and cookies in server-side scope. Never serialize the
  session or propagate Filestash's token to the calling client.
- For a chrooted REST session, use `provider_prefix="/"`. The browse adapter
  uses absolute paths within that REST session. The stock MCP transport uses
  SSE at `/sse` and posts to the endpoint from its first event. Native B2 MCP
  requires fully qualified paths such as `/bucket/prefix/`. The example
  disables the raw MCP handler. It advertises storage mutation tools when
  enabled, so use the curated Holdings read tools on the shared virtual server.

## Resolving search results to bytes

The integration caller obtains the complete allowed roots from authenticated
Holdings policy and maps a catalog observation into `Occurrence`.
`expected_version` matches the catalog version of the selected observation.
Drive's file ID, version counter and head revision ID are separate fields.
Resolve the row using the version-aware catalog lookup and preserve native
versions in the server-side provider binding. The caller passes a provider
opener selected by that row's registered root.

| Provider | Browse locator | Exact media binding |
| --- | --- | --- |
| Backblaze B2 | Bucket and prefix in the Filestash connection | B2 file ID and expected native object key. The opener checks both response headers before returning the stream. |
| Google Drive | Drive root in the OpenList DAV mount | Drive file ID plus the selected binary revision ID. Inaccessible or unavailable revisions fail closed. |

The access adapter exposes `connect`, `browse` and `open_occurrence`. A
mismatched scope returns an error before upstream I/O. A stale observation
returns `stale_version`. A row without a native ID returns `ambiguous_identity`.
Same-name files remain distinct through their catalog and native IDs, and
gateway browse labels carry display semantics only. Directory browsing through
DAV has the gateway's path semantics. Drive native document exports and
revisions that Drive refuses to serve require explicit representation or
availability handling at the Holdings caller.

Use the exact native provider functions for streamed and ranged media. Close
`Media.body` on completion or client cancellation. Filestash's `cat` implements
HTTP ranges but can spool an entire non-seekable upstream file to cache on a
miss. Direct version reads keep the range bounded at the provider. Keep the
existing rclone native FUSE path for parser seeking where a kernel mount is
required. Stock Filestash kernel mounting was outside the verified provider
path.

[Pinned plugin list](https://github.com/mickael-kerjean/filestash/blob/f8b026614643161be867838fe4dee4e1a797c8e4/server/plugin/index.go) · [Pinned range handler](https://github.com/mickael-kerjean/filestash/blob/f8b026614643161be867838fe4dee4e1a797c8e4/server/pkg/files/handler_cat.go) · [B2 download by file ID](https://www.backblaze.com/apidocs/b2-download-file-by-id) · [Drive revision access](https://developers.google.com/workspace/drive/api/guides/manage-revisions)
