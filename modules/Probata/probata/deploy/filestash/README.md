# Holdings Filestash access

One Holdings storage deployment reads and writes Backblaze B2, the two Google
Drives (salemnet, salemnma) and the two local folders (Desktop share, Probata
exchange). Owner ruling 2026-11-29 (Engram `conv_0vJmrj0toHs9M5QK5e0ic`): the
only separation is between tool servers. Agents use the read tool server by
default and must deliberately switch to the read-write tool server to save,
rename, move or delete. There are no further guards, journals or receipts.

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
