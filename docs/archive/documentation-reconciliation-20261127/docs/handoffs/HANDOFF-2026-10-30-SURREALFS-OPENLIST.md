# SurrealFS through existing OpenList and Filestash â€” 2026-10-30

Byline: Codex, chat `01a18cbf-267f-7e62-a6e1-b4266afbe6a4`.

Owner scope: expose SurrealFS through an existing service and portal, use OpenList,
and verify actual browsing/opening. No additional application containers. Owner
explicitly rejected invented read-only modes and extra approval gates: the
connection supports normal file creation/editing/folders/copy/move. Existing
no-permanent-deletion instruction remains; delete relocates files to visible
`/home/openlist/to_be_deleted`, using the library's move operation. No `rm` is used.
R2 is unavailable per owner; this connection has no R2 dependency.

## Source and service convergence

Installed upstream SurrealFS 0.2.0 pin `0b031af1d26248117a9776d37e0702f33fb61684`
and SDK3 remain unmodified. The small `surrealfs_webdav.py` adapter is mounted in
the existing Superindex API, `/surrealfs-dav`, and reads/writes hosted
`ws://100.91.190.107:8473/rpc`, namespace `intake`, database `workspaces`.
This is an authenticated owner-wide filesystem view over `/home`, using the
library's administrative actor and the existing database system login. It is
not a per-case entitlement API. Existing workspace/context interfaces remain.

OpenList storage ID 19, `/SurrealFS`, uses its built-in WebDav driver at
`http://100.91.190.107:8765/surrealfs-dav`, proxying downloads server-side.
Its connector password is domain-separated from the existing service token;
neither database credentials nor the service token are exposed in browser URLs.
Existing OpenList guest account was already disabled; existing owner/admin users
are retained. No account/password reset occurred.

Source is retained in `_worktrees/pivot-surrealfs-runtime-20261028`.
Both remote branches `codex/pivot-surrealfs-runtime-20261028` and
`codex/synapse-backend-20261030` converge at
`f3e2c2251b3e1445dc13c7995a6a5c93f9c1d2de` for this increment. The merges retain
concurrent Synapse, native-decoder packaging, and dedicated DuckDB work.
The shared deployment branch remains `codex/synapse-backend-20261030`.
Do not deploy an earlier branch that removes the filesystem router.

Portal `4a521d8c6` was deployed successfully; both source configurations add
SurrealFS links to existing OpenList. Tailnet portal API readback returned the
actual link `https://files.tilapia-skilift.ts.net/SurrealFS`.

## Actual validation

- Existing hosted library checks: folder creation, text/binary writes, fresh
  connection reopen, direct DB payload match, library actor denial.
- Adapter checks against real hosted data: authentication, path traversal refusal,
  list, text read, range read, HEAD, mkdir, create, overwrite, copy, rename and
  reversible delete. No fake filesystem or new test database was substituted.
- Live OpenList API: storage advertises `write: true`; folder create, upload,
  overwrite, rename and proxied exact UTF-8 download passed.
- Retained file:
  `/SurrealFS/openlist/Browser-check-e07ea56f/OpenList connection verified.txt`.
  154 UTF-8 bytes, SHA256
  `0a91ccdfd478c1805ea13ff4658ab29dc67544edb6cad8556288b033dd1249db`.
- Actual Chrome navigation through OpenList folders opened that file and rendered
  its full content. Screenshot:
  `C:/Users/matts/.codex/visualizations/2026/10/30/01a18cbf-267f-7e62-a6e1-b4266afbe6a4/surrealfs-openlist-verified.png`.
- Filestash login works using the existing OpenList account and address
  `http://100.91.190.107:5244/dav`; folders and a plain-text control file rendered.
  Final Unicode preview and editor-save acceptance are still in progress below.
- One concurrent deployment removed the route after the first successful test;
  the source branches were merged to preserve both owners' work. Successful
  earlier checks alone do not establish the final served revision.

## Final revision verification in progress

Deployment `lvrvgkpvcmh0j22cdouqpsyc` targets the combined `f3e2c2251` source.
It includes a real compatibility correction: donor text size counts characters,
but WebDAV `getcontentlength` must count UTF-8 bytes. Actual hosted checks of the
correction confirmed PROPFIND length, GET bytes and HEAD length all equal 154,
with Last-Modified included. Await final deployment/browser readback before
claiming complete Filestash acceptance. No read-only gate or arbitrary file-size
limit is introduced by the adapter.

No new standalone browser process, application container, database, payload
replica, worker queue or R2 path was created. Existing Coolify deployments replace
the existing API/worker containers. Build images/cache use disk; this is not a
disk-cleanup receipt, and no images or user data were purged.


## Owner deletion correction — deployed and verified 2026-10-30

The owner clarified that agent quarantine rules do not restrict the owner's
Filestash file-management capabilities. The authenticated DAV DELETE handler now
calls the installed SurrealFS permanent removal operation, recursively for folders.
It no longer moves owner deletions to `to_be_deleted`.

- Source: `6eaea34e224f627db81e3adcb18092258f355da7` on the existing runtime and
  Synapse deployment branches; other integrated work preserved.
- Coolify deployment: `viaggijxsmav0xuliwf9iqfw`, status `finished`.
- Existing API container `4ee7cd7a820b` is healthy and runs the exact source image.
- Filestash has one configured OpenList/WebDAV connection. Both existing owner
  accounts (`admin`, `msalem85`) have permission 65535, base `/`, enabled.
  No global read-only setting was found or introduced.
- Live verification used Filestash's own `/api/files/mkdir`, `touch`, `rm`, `ls`
  handlers and normal existing authenticated session. Both `/exchange` (local
  storage) and `/SurrealFS/openlist` passed: create file, delete file, refreshed
  listing absent, create another file, delete containing nonempty folder,
  refreshed parent listing absent. Run: `filestash-delete-check-3037eba420`.
- Direct host readback confirms `/data/probata/exchange/filestash-delete-check-3037eba420`
  no longer exists. Only synthetic verification items were removed.
- Filestash browser folder listing loaded after the test. Verification used the
  exact API operation invoked by its Delete UI; no browser Delete click is claimed.
- Other remote adapters were checked for configured enabled state, not destructive
  live validation. R2 remains outside this verification. Backend outages or external
  provider permissions are not certified by the two successful mounts.
- No new application containers or databases. Agent quarantine rules still govern
  agent file-management actions; this receipt's disposable tests implement the
  owner's explicit request to verify deletion.
