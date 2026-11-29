# Holdings Filestash access — 2026-11-28

## Live write and plugin follow-up — 2026-11-29

- **DEAD** — OpenList is the legacy source inventory, not the current Holdings browse transport. SuperIndex is retired.
- **PIVOTED** — The owner directed read/write and delete through both Filestash and native MCP on the three named production roots, and all linked plugins in one Filestash image. Older read-only receipts below are historical.
- **RULINGS** — TASK-68 is open. Lane C owns provider and broker source. Lane D owns the existing Filestash service and image. TASK-69 coordinates the shared search and catalog writer.
- **UNCOMMITTED** — The owner-review plugin manifest in `docs/handoffs/HANDOFF-2026-11-28-filestash-native-release-plan.md` has a local uncommitted correction. The current-path lookup source is on canonical main at `9124af032` and was subsequently deployed in the coordinated release noted below.
- **BLOCKED ON OWNER** — No further consent is needed for the three named provider write grants. Native VFS still needs the compatible vendor utility package and a usable license for the intended use.

The owner approved write access to the `salem-data` bucket and both
Google Drive accounts. The scoped B2 writer and both Drive writer grants
were verified on their providers. The existing read-only grants still
refreshed with their original scopes. Managed ELT/broker job
`xpas8fskxcnrqlcca7ykszlz` deployed source `f99d15f42` with the
separate owner write listener. Its root listing returned 207, anonymous and
reader credentials returned 401, and the old reader rejected the writer.
Full-file reads on that listener matched the three retained real provider
receipts. The live `/resolve-current` endpoint returned the matching
provider ID, version and locator for all three observations.

Lane D activated the existing Filestash preset against the writer and reports
create, edit, read, rename and delete passed on all three roots through both
the browser API and native MCP. Each change received a byte readback and the
created files were cleaned up. Admin credential recovery passed session and
settings HTTP 200, a wrong credential returned 403 and anonymous canonical
admin redirected to Logto. The prior image was restored after an incompatible
Office plugin stopped the first expanded image. The corrected existing-service
image `sha256:3e9a7d6cb66e7f474b6e52c3c1aab8e73a57d52ac4d869cf24e5d3d4c28533b4`
then started and repeated those checks. Lane D's receipt is `253a202f2`.

Independent live registry readback confirmed the corrected image includes
Backblaze, Google Drive, Git, IPFS, local, NFS, NFSv4, PostgreSQL, S3,
Samba, Syncthing and WebDAV, plus SQLite FTS, OIDC, Proxy, Favourite and
native MCP. DOCX and Office runtime viewers are registered. Lane D later
deployed the expanded native SQLite release, image `06fefccf09b1`, and
subsequently reported 152 eligible file bodies ready in its scheduled folders
(18 B2, 127 salemnet, seven salemnma), with 1,277 metadata rows and none
outside those scopes. Each of the three roots returned a real content-only
hit at the unified root with exact REST and native MCP bytes. The active
shared Tantivy separately reached 14 production bodies across the three
roots; all eight hits in the latest batch opened exact provider versions.
These scheduled folders are partial coverage; unscheduled
Drive subtrees and broader Holdings inventory remain open. Native `virtualfs`
is absent because the vendor source package imports a missing enterprise
utility. Actual owner-browser visual acceptance remains outstanding.

The writer's stock rclone DAV transport has no durable pre-operation intent,
post-effect identity receipt or catalog publication. TASK-69 owns the
durable reconciliation path. The new `/lookup-current` source resolves a
trusted current path to provider ID and version, including Drive
parent-chain and unique-name checks. It matched real source receipts on the
VPS. The TASK-69 coordinator reports its managed ELT/broker release
`d867461e1c6e3e3f084522a48b1988d6469073df`, job
`tsf70xrtezip2efywalkddsf`, deployed this endpoint and verified
authenticated B2 and Drive lookups against retained observations. Three-root
independent replay on that release is still outstanding. A current lookup is
not a replacement for an operation journal. Use the exact recorded source
references for catalog reconciliation.

## OpenList parity and native Filestash add-ons

### Native Backblaze connector — source proposal, not deployed

The pinned [Filestash Backblaze connector](https://github.com/mickael-kerjean/filestash/blob/8a85e85bf2afa4007b62a53cbe2b57e4c3bb1551/server/plugin/plg_backend_backblaze/index.go) initializes with v2 authorization and then performs account-wide bucket discovery; its request helper also needs explicit non-success status handling. The real scoped key returned HTTP 400 on that v2 attempt, but that status alone does not prove the cause. Backblaze now documents [v4 authorization](https://www.backblaze.com/apidocs/b2-authorize-account), including the nested storage API information and authorized buckets. A candidate adaptation should validate the authorization response, use the verified authorized bucket ID and name for a scoped grant, avoid account-wide discovery for that grant, and use documented v4 file APIs. Preserve unrestricted-key behavior and verify actual provider calls with the existing bucket-scoped key before claiming success.

The pinned connector explicitly rejects `Mv` and disables move/rename; it exposes only its own bucket tree. A native B2 session therefore needs separate composition with the two Drive roots, and connector move support is not provided merely by enabling VFS. Backblaze [copy](https://www.backblaze.com/apidocs/b2-copy-file) produces a destination version and [hide](https://www.backblaze.com/apidocs/b2-hide-file) preserves prior source versions. Copy plus hide is not an atomic rename: interruption, concurrent changes, destination conflicts, metadata and verified operation receipts need a coordinated contract. Copies whose result is 5 GB or larger need [multipart copy](https://www.backblaze.com/apidocs/b2-copy-part). These are design constraints, not implemented or live-tested behavior. TASK-69 owns durable operation publication; Lane D owns the Filestash image and active preset. Keep the currently working tree in service while the implementation is coordinated.

The source-only candidate `deploy/filestash/patches/backblaze-b2-v4-scoped-auth.patch` has SHA-256 `3039f162497360821b0b42b059a56e50b9fbee33874e01189110551e666578cf` and was published in `58d2465a9`. It passed forward/reverse application checks against the exact upstream pin and compiled in the existing VPS devbox with Go 1.26.0. A fresh isolated process used the existing authorized read-only B2 identity: v4 scope readback showed only `listFiles` and `readFiles` on the intended bucket, connector root contained that one bucket, and its listing returned three entries. The connector read an existing 46-byte file; an independent exact native file-ID download matched all bytes and SHA-256. No provider writes or production service changes occurred. This bounded live read does not establish production readiness. The inherited native backend ignores some input stream and seek errors during save; its deletion selects by prefix and pages incompletely; its listing omits pagination; and its session cache must be verified across expiry/restart. Do not activate a writable native Backblaze preset until those issues and move semantics are resolved and real operations pass.

The source-only follow-on `deploy/filestash/patches/backblaze-b2-pagination-save.patch` (SHA-256 `59ef079f6ebd597c84c4651f8b37c18c13d66193f03a9d3cd5828d6f22b76485`) applies after the auth patch. It follows Backblaze listing cursors and handles upload input, encoding and rewind errors. The patch applied forward and reverse and compiled with Go 1.26 on the VPS; independent source review found no pagination or revised upload-handling blocker. In a fresh read-only provider check, Backblaze returned three entries on the first page and 11 on the continuation. The connector returned all 14 in provider order with matching names, types, sizes and timestamps. A separate forced-smaller-page attempt timed out; the default pagination proof succeeded. Upload fixes have not been exercised with a real write, and neither patch is deployed. Session expiry/restart, exact delete and move semantics remain open.

Independent session source review found the pinned backend deletes its password from the same parameter map before Filestash serializes it into the encrypted session, while its provider cache expires after five minutes. A warm native read does not prove the existing browser session can reauthorize after cache expiry or process restart. Retaining the provider key in the browser-held encrypted session would change the current server-held-key boundary. No new credential-resolution design has been approved or implemented; coordinate with the image and shared-integration owners, then prove cold-session renewal and invalid/revoked reference denial before deployment.

The existing `holdings_access.py` now includes a full-stream SHA-256 and byte-count primitive for a fresh occurrence-bound exact-version `Media`. It validates HTTP 200 and expected size, reads in bounded chunks, closes the body and returns only digest and byte count; identity and scope remain the caller's obligations. Independent source review passed with the documented unread-body and HTTP framing preconditions. The exact VPS source passed syntax and real provider read-only checks: native B2 versions of 2,687,534 and zero bytes, and one 43-byte exact Drive revision, each matched an independent exact-provider digest and length. It refused a partial-range response, incorrect length and an advanced real stream, closing each. This source primitive is not a deployed endpoint or proof that a copy operation occurred; the provider adapter and durable checkpoint remain unimplemented.

The source-only `deploy/filestash/holdings_operation_client.py` targets the Go producer contract at `450232d1`. It implements authenticated single-attempt calls and explicitly separates ambiguous replies, pending checkpoint evidence and historical completion results. Remote transport requires verified HTTPS; literal loopback HTTP requires explicit opt-in. The client has passed independent source review and VPS syntax/static contract checks but no live endpoint exists for an end-to-end test. If a checkpoint reply is lost and later operation progress has changed current coverage, matching historical events alone do not confirm that coverage: reconcile the current operation and event history rather than repeating the physical effect. No broker integration, journal deployment or provider-write publication is claimed.

The source-only `deploy/filestash/holdings_b2_put.py` is a first single-object B2 PUT candidate for a destination checked as currently invisible. It requires an explicitly selected `checked_before_effect` policy, trusted bucket-wide writer binding, private quota-managed spool, and a durable phase-keyed evidence store. The flow reserves and claims once, persists a returned unverified provider candidate before strict validation, verifies the exact immutable uploaded bytes, and confirms committed checkpoint evidence before completion. A lost provider reply remains uncertain without re-dispatch. Independent source review found no new blocker after the candidate-receipt revisions; VPS syntax and contract inspection passed. No provider upload or journal operation was executed. A concrete evidence store and production spool wiring, Go API composition, end-to-end review, real write/uncertainty tests and production policy remain open. B2 provides no atomic condition protecting a concurrent current-head change between the last check and upload; retained versions are not purged.

Follow-up source uses one quota-reserved private spool to measure an incoming stream with no assumed length, and reuses that spool for the claimed upload. A completed same-ID replay requires matching frozen intent, immutable journal event and linked durable grant/candidate/read evidence; it issues no new claim or provider call. Replay cleanup errors retain the already verified outcome. The coordinator clarified that B2 `absent` means no current-visible file, not no retained historical versions. The source checks passed independent review and VPS syntax/static inspection; there is still no real journal endpoint, phase evidence store, integrated aggregate spool allocator, EOF-preserving ingress or live write test. This candidate remains disconnected from the managed app.

The source-only `deploy/filestash/holdings_spool.py` supplies an explicit Linux aggregate byte quota and open-spool limit, an exclusive directory-inode lease, thread-owned handles and private unlinked files. Its exact source passed VPS syntax/static checks and independent review. A live read-only proof used an actual B2 object and a real zero-byte version, verified the exact-byte hash, separate-process lease denial, quota/thread guards, cleanup and re-admission. The operating-system close-error branch was source-reviewed only. Actual production filesystem support, inode/configuration, capacity, single-process operation without later fork or descriptor passing, and integration into the writer remain unverified; no production service changed.

The source-only `deploy/filestash/holdings_asgi_body.py` bridges decoded ASGI body events to one synchronous spool-owning worker. Explicit deadline and byte bounds apply; only a drained terminal request event returns EOF. Disconnect, timeout, cancellation, malformed events and quota overflow stop preparation. Source review and VPS syntax/import/static checks passed. It does not start a server, choose a parser, join the worker or establish loop-side cancellation settlement. Live fixed-length/chunked truncation, reconnect, cancellation and complete-empty-body tests remain mandatory after the actual ingress is composed. No managed service was changed.

The companion source-only `deploy/filestash/holdings_asgi_gate.py` seals the request-scoped receive path and tracks the raw receive task through cancellation and settlement on its owner loop. Independent source review and VPS syntax/import/static checks passed. The future runner must separately join the actual spool-owning worker and observe gate settlement before releasing the request or admission; cancellation does not establish a provider outcome. The gate has not been exercised against a live ASGI server.

TASK-68 is active again. The owner requested the local disk and shared drives
available through OpenList and explicitly asked to install Filestash's SQLite
full-text search add-on. The shared Holdings index already uses Tantivy.

The real owner browser displayed the three-source sidebar and the Search
control. A browser search for an actual `salemnma` Markdown file returned a
single match. Clicking it opened the same viewer path shown by the directory
listing and rendered the preview text. The live Filestash `/about` registry
reported `plg_search_stateless` and `plg_widget_console`. Lane D owns the
managed SQLite FTS build and requested widget changes.

The active `Holdings` connection is `webdav`. rclone's S3 backend connects
the B2 folder to Backblaze. The live Filestash registry also contains the
dedicated `backblaze` and `gdrive` connectors. Replaying the pinned
Backblaze connector's v2 authorization with the exact scoped key returned
400. The same key passed native v4 authorization with 200. The pinned
connector also requests an account-wide bucket list. An implementation
compatible with bucket-only keys is needed for native connector use.
The official Filestash VFS download contains Go source with a CC BY-NC
license and references the vendor's `filestash-enterprise/plugins/utils`
package. The deployed image has no `virtualfs` backend.
[Backblaze list-buckets contract](https://www.backblaze.com/apidocs/b2-list-buckets) · [Vendor VFS guide](https://www.filestash.app/docs/guide/virtual-filesystem.html)

The live OpenList registry identifies the enabled desktop workspace backed by
`/mnt/desktop-share` and Exchange backed by `/data/probata/exchange`.
The existing VPS mounted the desktop workspace with CIFS. Its existing
rclone resolved these two real folders and returned 56 and seven entries
respectively. The scoped broker mount review requires the owner's approval
for the exact host-to-container bindings. Existing `salemnet` and
`salemnma` credentials refreshed with exact `drive.readonly` and each
listed zero Google Workspace Shared Drives. OpenList also has working
mounts for Google Drive `matt.salem85`, Google Drive `caminstaller85`
and OneDrive `mattsalem85`. The approval system rejected reuse of the old
OpenList OAuth credentials. Fresh read-only consents can supply those
bindings. No new mount or credential change has gone live in this follow-up.

## Unified production Filestash

- **DEAD** — SuperIndex remains retired. Holdings browse and exact reads use native providers through the read-only broker. OpenList is absent from these paths.
- **PIVOTED** — One `Holdings` connection replaces the separate connection presets. The sections below retain evidence for the earlier releases.
- **RULINGS** — The owner requested a single folder tree after Logto for the actual B2 `salem-data` bucket and the approved Google Drives `salemnet` and `salemnma`. Each source is read-only. Lane C owns the provider abstraction and Lane D owns the existing Filestash ingress.
- **UNCOMMITTED** — The Lane C deployment source is on canonical main at `35769ca94d453f7fc7f3f257b1ddea0e848a6489`.
- **BLOCKED ON OWNER** — No remaining sign-in or storage authorization step for these roots.

The existing provider broker uses rclone Combine to present one private
WebDAV root with three folders. Its configured remotes retain the scoped B2
capabilities and separate `drive.readonly` grants. Existing Filestash service
`rde5k1xdda3q5fb73o8r9if5` uses its stock Direct authentication flow to open
that root after Logto. Lane D replaced the separate user-facing presets and
rotated the Filestash session key to clear the stale fixture session. The first
callback returned 405 because the key was the wrong length. It passed on the
same service after the key was corrected to the pinned build's 32-character
format. [Filestash authentication](https://www.filestash.app/docs/guide/authentication.html) · [rclone Combine](https://rclone.org/combine/)

| Live check | Observed result |
| --- | --- |
| Managed broker | Coolify job `o8qvlmor75qkpstnzl53kb7u` finished and the running broker reported `35769ca94`. The combined DAV root listed exactly three folders. Full reads returned 200 and ranges returned 206 with the same bytes as the exact provider versions. Anonymous and incorrect credentials returned 401. The broker refused writes. |
| Owner browser | Opening the canonical homepage with the existing Logto session went directly to `/files/` and displayed `B2 Holdings`, `Google Drive salemnet` and `Google Drive salemnma` together. It required no connection selection or storage credential entry. The first three-folder snapshot took 2.2 seconds in the browser. Clicking the actual `salemnet` folder displayed its entries. The browser was returned to the verified root view. |
| Filestash native MCP and REST | One authenticated Filestash session listed all three mounts. Native MCP `ls` and `cat` and Filestash REST read the three exact test files in that session. The complete SHA-256 values matched the native source bytes for 2,823, 293 and 19,335 bytes respectively. Anonymous access to the raw native MCP origin returned 401. |
| Shared search and exact opens | Lane D repeated the live owner search-to-read procedure on `35769ca94`. All three exact native ID/version opens returned 200 and the pinned digest. The fixture subject received 404 and anonymous exact reads received 401 on each root. |

Use the [Filestash HTTPS entry](https://filestash.int.mitechconsult.com/) with the
existing Logto account. The Tailscale alias routes to the same hostname. The
shared Holdings search supplies the exact provider ID and version for catalog
reads. The unified file tree and native Filestash MCP browse current paths
within the three read-only grants. The exact search acceptance exercised one
real indexed observation per source. The deployed native MCP was verified with a
Filestash session on the VPS. The [Lane D ingress handoff](../../../../../docs/handoffs/HANDOFF-2026-11-28-filestash-ingress.md)
records the programmatic access scope and what to restore for rollback.

## Owner-approved production scope

The owner requested actual holdings and selected both cataloged Google Drive
accounts, `salemnet` and `salemnma`. TASK-68 was reopened. The production scope
uses the existing B2 `salem-data` source and the two selected Drives. Keep
production grants on the owner's existing Filestash and Holdings MCP identity.
The previous managed release below applies to the two retained test packages.

Live read-only DuckLake inventory returned one historical B2 observation whose
copy quality is `scrambled`, 101 historical `salemnet` rows, six historical
`salemnma` rows, and six test observations. All 107 historical Drive rows lack
a native file ID. Lane A confirmed that the existing importer and index can
register new exact production observations without changing historical rows.
Lane D verified native Filestash MCP with the existing test presets at
`680e870ab` and owns its managed ingress and production preset changes.

The stored Backblaze master authorized creation of the production key. The
new key is restricted at Backblaze to private bucket `salem-data` and the
capabilities `listFiles` and `readFiles`. The managed broker received the scoped
key. Native upload authorization returned 401. The owner authorized the
new Desktop Google OAuth client for both Drive accounts. Separate offline
grants passed provider refresh, account identity, native My Drive root, and
exact `drive.readonly` scope verification. Both local callbacks closed after
the successful authorizations.

Broker source `fb04a8ba3` supports separate credentials and DAV identities for
each registered root, physical B2 bucket mapping, bucket-wide read-only
credentials, and read-only Drive OAuth with exact version checks. The source
passed existing live fixture listings, exact ranges, and DAV identities.
Managed revision `6de40f963`, Coolify deployment
`ue20e1djcxmhqpcuqdnwshbj`, activated the B2 production root. A real owner
search hit opened the native 2,823-byte version through the exact catalog
and broker path. Whole and range SHA-256 matched the provider. Fixture
metadata lookup returned 404, anonymous DAV returned 401, and DAV writes
returned 405. Managed Filestash and its native MCP independently returned
the same full bytes for the production search-hit file. Filestash listed
14 root entries. The native Backblaze cold root enumeration took 16.9 seconds,
and the managed Filestash root listing took 0.01 seconds after the authenticated
session warmed the directory.

Managed broker revision `644df0fe4`, Coolify job `z3y0lskljbc8wdrd1jys77te`,
activated the two production Drive bindings together. The mounted credential
inventory matched the three owner roots and the two fixture roots. Per-account
native media and managed DAV matched the full-file SHA-256 for the selected
`salemnet` file (293 bytes) and `salemnma` file (19,335 bytes). Both roots
listed with DAV 207, read with HTTP 200, and returned HTTP 206 for bytes 64–127.
Anonymous DAV returned 401 and writes returned 405 for both accounts.

Lane A registered and projected one exact production observation for each
of the three roots. The live catalog reached snapshot 5 with 1,009 rows,
including the original 1,006 rows and their six fixture observations. Lane C
replayed the actual owner search hit for each production root through the
catalog and broker. All three whole-file hashes and exact ranges matched
their provider versions. The fixture scope returned 404 for the current
production observations. Unknown observation and invalid range checks failed
closed. The distinct ungranted Workbench caller returned 403, and anonymous
Holdings access returned 401.

Lane D restarted existing Filestash service `rde5k1xdda3q5fb73o8r9if5` through
Coolify with the owner presets `Google Drive salemnet` and
`Google Drive salemnma`. Both real Filestash REST sessions and their native
MCP `ls` and `cat` returned the selected production file with the exact
provider digest. The full files were 293 and 19,335 bytes respectively.
The hosted UI, REST and native SSE redirected anonymous callers to Logto.
The origin has no host-published port.

## Owner correction and permanent replacement

The owner rejected OpenList-backed browsing and temporary arrangements as
completion. TASK-68 was reopened. The previous managed acceptance below
records the deployed OpenList-backed flow only. Completion requires the
actual Filestash hostname, one working user sign-in, and live direct B2
and Drive browse and exact search-to-open readback through the permanent
deployment.

The dedicated Google service account is a reader on the approved native
Drive package folder. An actual Google API call opened the expected
file ID and revision, and a lookup above the granted folder returned 404.
The direct provider broker then passed both live catalog search-hit opens,
the full README SHA-256 and byte range, nested listing, and stale-version
denial using the scoped native providers. Its rclone WebDAV adapter,
version 1.70.3, passed the same file and range for both provider roots
on the VPS. Wrong credentials and attempted writes were denied.

The replacement runs within the existing provider broker service, with
native API port 8314 and private WebDAV port 8315. Filestash receives
distinct transport credentials for its two root-scoped read-only
connections. The broker owns the Backblaze key and Google service
account. Lane D owns the coordinated Filestash sign-in and ingress
cutover.

Coolify job `la3u4q64heh2k6w8cpjwmh3f` finished with direct broker source
`946dfe680`. The live Workbench search `indexing` returned one B2 hit and
one Drive hit. Each opened its scoped `docs` directory, the exact 14,854-byte
README and bytes 512–767 with HTTP 206. Whole-file SHA-256 was
`9efa76721c026a98b545fdf486f9136236b89257aae29f187c1fa0c2c8bf7a79`.
An unknown observation returned 404 and an invalid range returned 416 on
both paths. Each managed DAV identity returned 207 for listing, 200 for the
same README, and 206 for the same range. Anonymous and incorrect Basic
authentication returned 401 and the read-only operation check returned 405.
The Filestash VPS reached the private DAV listener. The running source and
provider registry contain no OpenList dependency.

Follow-up release `217312188`, Coolify job `isx3xppndhm6scjhs8h8wfzg`,
restricted the live broker to three individual read-only credential file
mounts. Container readback confirmed the exact mount names and every live
B2 and Drive DAV and Workbench check above passed again on that revision.

The existing managed Filestash service `rde5k1xdda3q5fb73o8r9if5` runs the
owner-only Logto ingress from `19c063dca`. The Filestash origin has no
host-published port. Only oauth2-proxy publishes the existing Tailnet port.
The Tailscale service hostname redirects to the canonical
[Filestash HTTPS entry](https://filestash.int.mitechconsult.com/), which
redirects unauthenticated users to Logto. The user's browser reused its
existing Logto session, connected each named preset without storage
credentials, listed `docs`, and rendered `README.md` through both Backblaze
B2 and Google Drive. Filestash displays upload and create controls; the
read-only provider transport rejects writes.

Lane D independently exercised the existing private ContextForge Holdings
server against broker `217312188`. The authenticated client discovered all
nine tools, used `holdings-search` and `holdings-browse` for the two roots,
then passed each returned observation to `holdings-read`. Both exact opens
returned bytes 64–319 of 14,854, with SHA-256
`46ca6dc488560a533868f00a4da363d1bd10950f521e3a6832b5fe21c4260f55`.
Anonymous MCP initialization returned 401. Filestash’s authenticated REST
session, listing, and full reads also passed for both providers. Anonymous
requests to the canonical UI and REST session, browse, and read endpoints
redirected to Logto. [Private Holdings MCP](https://mcp.mitechconsult.com/servers/fe850a62acf4458eb6d6b966ae888bbf/mcp)

- **DEAD** — SuperIndex is retired. Body search uses the shared Holdings backend.
- **PIVOTED** — Holdings uses Filestash for storage access, native provider reads for exact media and the existing shared search API/MCP for full-text. The private broker owns the scoped B2 and Drive credentials and supplies root-specific read-only WebDAV to Filestash.
- **RULINGS** — Canonical plan at `ab0137ebd`. Lead allocated `deploy/filestash/` to TASK-68. TASK-69 owns managed deployment, route changes, ContextForge and integrated release. Provider checks used only the retained owner-approved public scratch.
- **UNCOMMITTED** — Lane commits use explicit paths. Use `git log -- modules/Probata/probata/deploy/filestash/` for the implementation revision.
- **BLOCKED ON OWNER** — The owner approved the Filestash-only Logto cutover, and their existing browser session passed both Filestash previews.

## Objective and verified state

Ship a digest-pinned free Filestash component and a narrowly scoped storage adapter. The package contains the image pin, example configuration and integration contract. The adapter obtains a gateway session rooted at a trusted provider path, checks principal and registered root before browsing and opens source media by a resolved provider-native identity. It returns the provider status, content range, content length and catalog observation with the stream.

The existing VPS devbox ran the retained Filestash binary from Linux amd64 image manifest `sha256:7399a133945f6f9bc3ff797d23ff81d0a4da96b66355dfbd67293e376ce9f8e9`. The live API reported upstream `f8b026614643161be867838fe4dee4e1a797c8e4` and AGPL. The fixture ID was `holdings-evaluation-task24-20261128-51cebd16bb`.

| Check | Observed in the VPS devbox |
| --- | --- |
| B2 Filestash REST | Authenticated package and nested README listing, exact 177-byte manifest and HTTP 206 with the expected 256 bytes at offsets 4096–4351. |
| Drive Filestash REST through OpenList DAV | Authenticated package and nested README listing, exact manifest and identical HTTP 206 range. |
| Exact native media | B2 file ID and expected object key returned the expected range. Drive file ID and head revision returned the same bytes. Adapter refused the B2 version mismatch and a mismatched object key. |
| Authenticated MCP | OAuth exchange and SSE initialization succeeded on both providers. Each session discovered nine tools. `ls` returned the public archive and `cat` returned the exact manifest. |
| Access denial | Unauthenticated REST and enabled MCP returned HTTP 401. Both browse scopes rejected mismatched principal, absent grant and parent traversal. |
| Shared body search | The read-only VPS catalog `holdings_task66_parquet_20261128` and its actual Tantivy index returned two README hits for the body term `indexing`. Each authorized root returned its own hit and no grants returned zero. The exact catalog observations led to HTTP 200 with all 14,854 expected bytes and HTTP 206 with the correct 256 bytes on both providers. Wrong-root and stale-version requests were denied. The catalog's Drive provider key is `gdrive` and the fixture's native version is its head revision. |
| Mount and limits | Keep native rclone FUSE for parser seek. Filestash's range handler can spool a full non-seekable object on cold cache, so Holdings resolves bounded reads via provider-native APIs. Free-stock kernel mounting and production entitlements still require proof. |

The initial VPS probe used existing server-side credentials in memory for
scoped fixture reads. The temporary process and cache were removed after the
probe.

## Scoped-access follow-up · 2026-11-28

The owner explicitly authorized provider grants, managed deployment with
Lane D, and live search-to-file readback before TASK-68 closure. Two OpenList
service users each received only DAV-read permission (bit 256), one package
root, and disabled LDAP. Both grants passed WebDAV PROPFIND 207, exact media
200, range 206, and write denial 403. The existing managed Filestash on
ovh-app, source revision `8a85e85b`, passed both authenticated root/nested
browses and exact body and range reads with these service users.

The native Backblaze key is restricted to `salem-data`, the retained package
prefix and `listFiles`/`readFiles`. Backblaze returned three package objects,
honored the immutable file ID on HTTP 206 and denied the outside prefix with
401. The broker source at `f8b166c40` consumed an exact B2 observation from the
actual live Holdings search. It returned the full 14,854-byte README and the
correct 256-byte slice. SHA-256 of the whole body matched
`9efa76721c026a98b545fdf486f9136236b89257aae29f187c1fa0c2c8bf7a79`.

The Drive DAV grant is limited to the retained package. OpenList omits
Google's native ID and revision. A one-time provider-native audit read the
exact Google revision of each of the three approved files, matched the live
Holdings catalog occurrence and verified the full SHA-256. The resulting
managed attestation pins the authorized root, locator, file ID, revision,
length and content digest. The broker has only the scoped DAV credentials
and the attestation. Each exact Drive read validates the complete DAV body
against the attested version before returning the requested slice. It keeps
only the requested slice in memory and rejects changed or unknown files.
Both provider browse paths use the existing Filestash runtime. Lane D owns
the private broker container in the existing ELT project and the
authenticated Holdings browse/read routes.

### Managed acceptance · 2026-11-28

Lane D deployed the existing ELT and private provider broker through Coolify
job `sfqminc6d1jvn6grnkldwyqv`. The running broker image directly reported
source `a5c381759e2f8fb40f6a575c17782bc3dce5a550`. Independent verification
from the existing VPS used the deployed Workbench tailnet API and actual
search term `indexing`. Both hits opened their scoped `docs` listings and
returned HTTP 206 for the complete 14,854-byte README and for bytes
512–767. Complete SHA-256 matched the independently observed provider
bytes, and each 256-byte slice matched its whole response. An unknown
observation returned 404 and an out-of-bounds range returned 416 for both
providers. A separate real test of the updated broker against the 19,439,662
byte Drive archive returned the requested 256-byte slice in 0.87 seconds
within the VPS. The Drive grant covers the three pinned canary revisions.
TASK-69 continues to own broader Holdings deployment and controls.

## Native access and release scope

When a Drive file or version is added to the authorized scope, verify the
catalog observation, provider file ID and revision, expected content digest
and reader grant. Exact opens use the Google Drive revisions API. The unified
production release covers `salem-data`, `salemnet` and `salemnma` under the
existing owner grants. Authorization of further roots uses the existing
Holdings grant and provider registry.

[Lane C TASK-68](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-68) · [Integration TASK-69](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-69) · [Implementation plan](../../../../../docs/handoffs/HANDOFF-2026-11-28-holdings-development-plan.md) · [Runtime and adapter](../../deploy/filestash/README.md)
