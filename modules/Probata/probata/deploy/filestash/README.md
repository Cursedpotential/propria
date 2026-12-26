# Native Filestash storage gateway

The cleanup route runs from salemnet to the Seafile Cell library backed by Wasabi. The historical Google Drive block folder remains intact. The Linode S3 bucket remains a separate destination. Seafile addresses that bucket directly. The Linode compute host handles metadata only. See [the storage contract](../../../../../docs/specifications/PRP-003_Data_Knowledge_and_Storage.md).

Build with Dockerfile.fts. The native gateway registers a single set of provider instances for signed S3 requests and WebDAV at `/dav/<Bucket>/`. Use the existing gateway access key and secret for SigV4 and WebDAV Basic over private TLS. This credential grants access to all configured destinations. Keep it on the storage service network. Do not expose the raw block bucket in Workbench. The gateway does not require a Drive filesystem mount.

Set `FILESTASH_STORAGE_CONNECTIONS` to a mounted JSON file containing an array of objects. Each profile names a unique S3 bucket alias in `Bucket`, a native `Backend`, a `Root` and a `Credentials` path to a read-only mounted provider grant. Use shared configuration to supply all values.

| Connection | Backend | Root | Credentials |
|---|---|---|---|
| salemnet source | gdrive | Source account Drive root ID | salemnet write grant |
| Seafile vault | s3 | Wasabi bucket from the active profile, retaining the existing Seafile gateway alias | Wasabi endpoint, region and credentials in the mounted grant |
| Linode | s3 | Object Storage bucket name | Native S3 endpoint, region and key file |

Both Drive profiles require the expected Google email in `Account`. The connector checks it through Drive About and checks the folder ID before serving. The gateway resolves children by parent ID. Duplicate names require reconciliation. The former vault folder is a migration source. Keep its grant separate from the active S3 profile. The Holdings broker exposes only the configured Studio prefix in the Wasabi bucket. Seafile block directories remain private to the gateway.

Run the compiled check-native command with the profile JSON on stdin on a host with the same mounted grants. It checks live root metadata only. Before activating transfers, verify signed S3 and authenticated WebDAV, then confirm an existing Seafile revision and its digest through the selected file host. Match outstanding transfer intents against existing objects before issuing another write. Source retirement and the completed move receipt belong to Studio.


## Direct Drive discovery (search before intake)

On the existing authorized server-side provider runtime, use the **same** configured
Holdings location and credentials as the strict inventory command:

```sh
python holdings_drive_inventory.py "$LOCATION_LABEL" --discover "$QUERY" --mode both --page-size 20
# Repeat the same location, query, mode and page size with --cursor "$NEXT_CURSOR".
```

This asks Drive's native name/fullText index (which includes more than document body text)
and returns a bounded NDJSON page of `discovery_candidate` records plus one
`discovery_summary`. Pass the summary's `next_cursor` unchanged even after an empty
page; `query_exhausted` describes this provider query, not all holdings or archives.
Incomplete provider searches and inaccessible/changed members are reported rather than
inventing a successful full-corpus result. Root membership is checked using the existing
native resolver before a candidate is exposed. A Google-native document, shortcut, folder,
or file lacking a provider SHA-256 may be discoverable, but is not an exact adopted file.
Shortcut target metadata is a reference only; the target is never opened by discovery.
The provider's returned URL opens a current view, not a versioned evidence download.

This path does not acquire content, create embeddings, write the catalog, or call the
publication command. Its `kind` is intentionally distinct from the strict `file` inventory
contract; the existing publisher rejects discovery candidates. Keep the strict default
inventory and exact occurrence/observation reopening unchanged. Run account scopes only
through the existing authorized provider registry; never substitute a local sync folder.
Missing grants and unsupported external archives remain visible search coverage gaps.

## Legacy Holdings deployment reference

The remainder describes the earlier broker and its operator tools. Its provider choices and tool split do not govern native Cell placement.
## What runs

The `holdings-provider-broker` service in
[../duckdb-elt/compose.yaml](../duckdb-elt/compose.yaml) is built from
[Dockerfile.broker](Dockerfile.broker). [run_broker.py](run_broker.py) starts:

- `holdings_broker.py` — the native JSON/media API on port 8314, used by the
  ELT catalog for Holdings browse and exact-version reads.
- one writable `rclone serve webdav` on `127.0.0.1:8330`. Its auth proxy,
  [provider_dav_auth.py](provider_dav_auth.py), accepts the single Filestash
  login and returns an rclone Combine tree of the configured cloud mounts plus
  the two local folders.
- `holdings-local-dav` ([localdav/](localdav/)) on `HOLDINGS_DAV_ADDR` (port
  `HOLDINGS_DAV_PORT`, default 8316). It serves the two local folders itself
  and forwards every other path to the rclone tree.

Filestash's one `Holdings` WebDAV connection points at that port.

## Server-side files

- Config: `/data/probata/config/holdings-provider-broker/holdings.json`,
  mounted at `/app/provider-broker.json` in both the broker and the ELT.
  `roots` lists every provider root with its read credential for the native
  API. `unified.mounts` lists each Filestash folder `label`, its
  `provider`/`account`/`root` and the `credential_file` the WebDAV tree uses.
  `unified.dav_login` names the entry in `filestash-dav-users.json`.
  `unified.include_local_mounts` and `unified.local_mount_fingerprints`
  enable the two local folders.
- Credentials: the directory `/data/probata/secrets/holdings/provider`,
  mounted at `/run/secrets/provider`. It holds the provider credential files
  named in the config, `filestash-dav-users.json` and `desktop-smb.json`.

## Names and entry points

- `svc:holdings` (`https://holdings.tilapia-skilift.ts.net`, tag `tag:docker`) is the
  one WebDAV tree, advertised from ovh-files. Filestash's `Holdings` preset uses it.
- `svc:filestash` (`https://filestash.tilapia-skilift.ts.net`) serves `/sse` and
  `/messages` straight to Filestash's native MCP on `127.0.0.1:8334`; every other
  path redirects to the canonical site.
- Internal: `https://filestash.int.mitechconsult.com`, tailnet only (Filestash keeps its
  own Logto login); outside access is only through MCP.

## Tool servers

Both are private ContextForge virtual servers. The read-write tools come from the
`holdings-filestash` gateway, which is Filestash's native MCP reached at
`svc:filestash` with a static bearer
(`/data/probata/secrets/filestash-auth/mcp-gateway-bearer` on ovh-app).

- **`holdings-read` (default):** catalog search, metadata, copies, history,
  duplicates, migration preview, browse, ranged read and job status, plus
  Filestash `ls`, `cat`, `pwd` and `cd`. It has no write tools.
- **`holdings-write` (deliberate switch):** everything in `holdings-read`, plus
  Filestash `save`, `mkdir`, `touch`, `mv` and `rm`.

When the owner explicitly asks for a deletion, confirm what will be deleted,
then delete it.

[rclone WebDAV](https://rclone.org/commands/rclone_serve_webdav/) · [rclone Combine](https://rclone.org/combine/)
