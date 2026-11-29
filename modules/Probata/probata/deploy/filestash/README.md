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

## Tool servers

- **Read (default):** the private ContextForge `Holdings` virtual server —
  catalog search, metadata, copies, history, duplicates, migration preview,
  browse, ranged read and job status. It has no write tools.
- **Read-write (deliberate switch):** Filestash's native MCP at
  `filestash.int.mitechconsult.com`, using the owner's Filestash session over
  the same tree. It adds save, rename/move and delete.

When the owner explicitly asks for a deletion, confirm what will be deleted,
then delete it.

[rclone WebDAV](https://rclone.org/commands/rclone_serve_webdav/) · [rclone Combine](https://rclone.org/combine/)
