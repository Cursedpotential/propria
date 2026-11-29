# Holdings Filestash access

Filestash uses the private Holdings provider broker for storage. The broker
registers a prefix-scoped Backblaze application key and a Google Drive
service account shared as a reader on one registered native folder. The
provider registry is managed separately from credentials and uses the same
`(provider, account, root)` scope as the Holdings catalog.

## Private runtime

Build from [Dockerfile.broker](Dockerfile.broker). The service runs its
native JSON/media API on port 8314 and its rclone WebDAV protocol adapter
on port 8315. Configure both listeners on private addresses reachable by
their managed callers. Set `HOLDINGS_PROVIDER_CONFIG` to the mounted root
registry and `HOLDINGS_PROVIDER_SECRET_DIR` to the read-only mount for
`b2-native.json`, `gdrive-native.json` and `filestash-dav-users.json`. Keep
the API service bearer in the separate file configured by
`HOLDINGS_PROVIDER_BROKER_TOKEN_FILE`. The repository example specifies
the required fields. Production must supply the native Google folder ID.

Each Filestash storage connection receives its own managed WebDAV login.
The adapter maps that login to exactly one provider root and starts the
provider with read-only permissions. Configure the storage connections
from Filestash's trusted user session. Keep the WebDAV passwords and
provider credentials in the managed services.

For additional roots, give each registry entry a unique `dav_login`
matching an entry in `filestash-dav-users.json`. Set `credential_file`
to the exact mounted JSON filename for that root. If a B2 catalog account
is an alias, set `bucket` to the physical bucket name. A bucket-root
binding uses an empty `locator_prefix` and a bucket-scoped key with only
`listFiles` and `readFiles`. Drive supports a scoped service account or a
separate `authorized_user` credential with Google’s `drive.readonly` scope.
Bind the OAuth credential to the verified native Drive root folder ID.

The owner-facing Filestash connection can use one unified WebDAV login.
In the private registry, set `unified.dav_login` to the dedicated login
and list `unified.mounts` with each folder `label` and its exact
`provider`, `account` and `root`. The broker's rclone Combine backend
joins those scoped roots into a read-only tree. Filestash uses one Direct
passthrough preset behind the owner-only Logto proxy. Native MCP uses that
same Filestash session and tree.

## Search, browse and exact opens

- `POST /browse` accepts `provider`, `account`, `root` and optional
  `directory` path segments. It lists the registered provider directory.
- `POST /read` accepts the catalog-resolved `occurrence`, `offset` and
  `length`. It returns HTTP 206 with `Content-Range`,
  `X-Holdings-Source-Version` and `X-Holdings-Source-Verification`.
- B2 requests use the native immutable file ID and validate the provider's
  response key and ID. Drive resolves the current path through the
  registered native folder, denies duplicate names, checks the exact file
  ID and head revision, and opens that revision directly in Google Drive.
  Unavailable or stale versions fail closed.
- WebDAV provides the Filestash folder browser with read-only current file
  access. Holdings search and exact revision opens use the catalog and
  native media API. Keep raw Filestash MCP private and expose the curated
  Holdings tools on the existing virtual server.

The supported Filestash base is the stock AGPL build. Use the approved
managed sign-in route and keep provider login out of the browser. Verify
actual sign-in, both direct provider roots, search-to-exact-file readback,
ranges and denied operations after the managed cutover.

[rclone WebDAV](https://rclone.org/commands/rclone_serve_webdav/) · [B2 download by file ID](https://www.backblaze.com/apidocs/b2-download-file-by-id) · [Drive revision access](https://developers.google.com/workspace/drive/api/guides/manage-revisions)
