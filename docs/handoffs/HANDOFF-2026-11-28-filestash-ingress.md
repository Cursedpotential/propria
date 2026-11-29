# Filestash Logto cutover and storage API verification

**Current release, November 29.** The existing managed app uses one plugin image with owner writes and staged
native SQLite content coverage across the three approved roots. See the last sections for the measured coverage.

## DEAD

The old shared Keycloak route could not sign in to Filestash. The OpenList-backed Filestash connections have been replaced in the active configuration.

## PIVOTED

The existing Filestash service uses a dedicated Logto OAuth proxy and two scoped read-only storage connections. Its WebDAV transport terminates at the existing Holdings broker, which connects directly to B2 and the Google Drive API.

## RULINGS

Reuse the existing service, owner account, and private ContextForge gateway. Allow exactly the existing owner in the dedicated Logto application and proxy allowlist. Scope the two storage identities separately. Keep the raw Filestash origin private and leave the shared portal proxy outside this release.

## UNCOMMITTED

The ingress and Compose definitions are published. The OAuth configuration, root-scoped credentials, and preset configuration live on the managed hosts. Git holds no credential values.

## BLOCKED ON OWNER

None for the live Filestash browser, REST, or Holdings gateway acceptance. Spacedrive's native HTTP and MCP interfaces are VPS-local. Filestash's stock UI still displays write controls although its read-only provider transport rejects writes.

## Live release and verification

- Ingress and Compose source commit `19c063dcab7b424b9e03dfa98be443d4808be3d4`. The existing managed Filestash service is `rde5k1xdda3q5fb73o8r9if5` on ovh-app. Active containers are the stock pinned Filestash `8a85e85bf2afa4007b62a53cbe2b57e4c3bb1551` and oauth2-proxy `v7.15.6`. Only the proxy is bound on the host. The dedicated Logto client enforces one existing owner allowlist entry, and the proxy enforces the owner's verified email.
- Final broker source commit `2173121888b815cb8f56ea2cce7c65ad7fbee569`. Existing managed ELT release `isx3xppndhm6scjhs8h8wfzg`. The active broker uses the scoped B2, Drive, and WebDAV credential files. It has no OpenList credential mounts. From the Filestash VPS, each scoped WebDAV session listed its own root, read the full public README and an exact partial range, and denied anonymous access, incorrect credentials, and writes.
- Owner browser acceptance on the canonical hostname used one existing Logto session. Backblaze B2 and Google Drive each opened from its labeled preset without a second credential prompt, listed the package and docs folder, and rendered the source README. The tailnet hostname redirects to the canonical hostname and preserves the path. Anonymous requests to the homepage, session, list, and file-read routes all redirect to Logto without serving storage.
- Filestash REST on the private origin returned HTTP 200 on session creation, nested list, and full file read for each provider. The list contained README.md, and each read returned 14,854 bytes with SHA-256 `9efa76721c026a98b545fdf486f9136236b89257aae29f187c1fa0c2c8bf7a79`. Listing requires `X-Requested-With: XmlHttpRequest`. The binding is internal to the managed service. Owner browser REST requests use the Logto-protected canonical hostname.
- On the VPS, the existing private ContextForge virtual server discovered nine Holdings tools. Anonymous initialize returned 401. An authenticated body search located both exact observations, browse returned README.md under each provider root, and read returned range bytes 64–319 of 14,854 for each pinned source version with SHA-256 `46ca6dc488560a533868f00a4da363d1bd10950f521e3a6832b5fe21c4260f55`. This gateway mediates storage reads. Filestash's native MCP handler was not exposed.
- Spacedrive native MCP on the existing VPS daemon denied anonymous initialization, then listed and read both provider roots with distinct temporary read-only grants. Both returned the same 256-byte README range and denied parent traversal. Test grants were revoked. The native HTTP file-stream endpoint returned 206 for bytes 4096–4351 of 19,439,662 from the retained archive on each provider, matching SHA-256 `7ea0c02d57f37e62e014b6ef33781112d81d402dd667db24fa7c2c4728a777f6`. The daemon's interfaces remain on VPS loopback. The existing private gateway supplies off-host scoped access to the same Holdings roots.

## Rollback and resumption

The pre-cutover managed Compose and Tailscale Serve configuration were saved under the Filestash auth secret directory on ovh-app. The former configuration remains on the original Filestash state volume. The active route override is independent of shared portal ingress. A production rollback rehearsal was not performed. If rollback is necessary, first remove the scoped override and isolate the old raw origin before restoring the previous managed Compose and Serve configuration.

[Filestash delivery and live acceptance](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-68) · [Spacedrive native API evidence](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-67)


## Native Filestash MCP follow-up

The owner clarified that Filestash itself must serve MCP for its configured storage backends. The active managed configuration now sets `features.mcp.enable=true` on the existing Filestash service, with the original configuration saved before the Coolify restart. The native server is `Universal Storage Server`; it uses SSE at `/sse` and posts requests to the session-specific `/messages` URL advertised by that stream.

A Filestash session is bound to one configured backend. On ovh-app, two independent sessions were established through the live Filestash session API using the pre-existing scoped storage identities. Native MCP initialized and discovered nine tools for each. Native `ls` returned README.md under `/docs/`, and native `cat` returned all 14,854 bytes with SHA-256 `9efa76721c026a98b545fdf486f9136236b89257aae29f187c1fa0c2c8bf7a79` on both. A request without a Filestash bearer to the private native SSE route returned 401. These were native Filestash calls to its configured B2 and Google Drive roots. The existing ContextForge proof above covers the separate Holdings catalog path.

The raw origin remains unpublished. The canonical HTTPS SSE and message routes remain behind the owner-only Logto proxy, in addition to the native Filestash session requirement. The pinned build's native OAuth client registration, token exchange, discovery, and callback remain private. Native programmatic acceptance was performed on the VPS with scoped Filestash session tokens; remote client authorization was not exercised. The read-only backend policy remains in force even though the stock gateway advertises write tool names.

The existing browser and REST routes share the same Logto protection. Reverting only native MCP consists of restoring the saved Filestash configuration and scoped ingress backups and restarting the same managed service.

## Production B2 checkpoint

The owner requested read-only access to the actual B2 Holdings and both cataloged Google Drive accounts. The existing owner Workbench and personal ContextForge grants already contain the three exact production root registrations. Fixture grants exclude them.

The existing broker release at `6de40f963` registered the real `salem-data` B2 root using an application key scoped to that bucket with only `listFiles` and `readFiles`. Provider listing, an immutable version full read and a pinned range passed from the VPS. Upload authorization returned 401. The metadata writer added and projected one bounded real production file, advancing DuckLake snapshot 2 to 3 while preserving all 1,006 existing observations and six public fixtures. Replaying the import and projection added zero. The real owner filename hit matched the provider file ID and exact version. The owner metadata and exact-byte requests returned 200. Fixture exact read returned 404, ungranted Workbench 403, and anonymous 401.

On ovh-app, I added the `B2 Holdings` preset to the same managed Filestash service and restarted it through Coolify. The selected preset issued a Filestash session. Its REST file read returned all 2,823 bytes and matched the SHA-256 from the search hit's exact native version. The same session authorized Filestash's native SSE MCP. Its `ls` listed the file and `cat` matched all 2,823 provider-verified bytes. The first attempt exceeded its 20-second client timeout on the cold path. The retry passed. Both original presets remain configured. The original B2 fixture still listed through its own session, and anonymous public UI, REST and SSE continued redirecting to Logto. The VPS checkout kept private filenames, record IDs, and credentials out of the receipt in Git.

The pre-change Filestash config and scoped provider environment each have a root-only rollback copy in the existing Filestash secret directory. Exact viewer and MCP byte matches were proved for the tested search hit through the deployed VPS endpoints. The user's browser check is pending while Google sign-in is in progress. Both production Drive roots and their exact search-hit opens remain pending on TASK-68.

## Production Drive and combined acceptance

The owner authorized separate Google Desktop OAuth consent for `salemnet` and `salemnma`. On ovh-files, both scoped credentials refreshed with exactly `drive.readonly`. Their real accounts and native My Drive roots matched the expected bindings. The proof read a selected exact native revision on each account, matched its full SHA-256 and length, and matched the provider's 206 range bytes. Google credential values remain on ovh-files. Only the root-specific private WebDAV credentials were passed to Filestash on ovh-app. No public or fixture grants changed.

The existing managed ELT and provider broker released `644df0fe4226b7c9cb9c29a62cbbe19d07cf00d6` through Coolify job `z3y0lskljbc8wdrd1jys77te`. Both managed Drive roots returned WebDAV 207 and the selected files returned matching full and ranged content. Missing credentials returned 401 and writes returned 405. The existing writer appended three bounded production observations in total and projected their filenames. DuckLake reached snapshot 5. Readback confirmed the previous 1,006 rows and all six public fixtures remained.

Two managed presets, `Google Drive salemnet` and `Google Drive salemnma`, were added to the same owner-Logto Filestash service `rde5k1xdda3q5fb73o8r9if5`. The `B2 Holdings` preset and the two original fixture presets remain configured. Coolify restarted the existing service. The public homepage, session, file API and SSE still redirect anonymous callers to Logto. The underlying stock Filestash container has no published port. The native server remains `Universal Storage Server`.

| Production preset | Actual owner filename hit | Stock Filestash file read | Native Filestash MCP |
|---|---|---|---|
| B2 Holdings | Exact native ID/version and full SHA-256 | 2,823 bytes, matching SHA-256 | `ls` and `cat` returned the same file and bytes |
| Google Drive salemnet | Exact native ID/revision and full SHA-256 | 293 bytes, matching SHA-256 | `ls` and `cat` returned the same file and bytes |
| Google Drive salemnma | Exact native ID/revision and full SHA-256 | 19,335 bytes, matching SHA-256 | `ls` and `cat` returned the same file and bytes |

For each production observation the owner-pinned managed read returned 200, the existing fixture scope received 404, a distinct ungranted Workbench caller received 403, and anonymous catalog read returned 401. Each stock Filestash read used the real configured preset, and its own session authorized the native MCP tools. The search verification pins provider identity and version. Stock Filestash and its MCP address files by path, so acceptance compared their returned bytes against the pinned version's full SHA-256. This proves the three tested source opens. Filestash path links continue to resolve the file at its current path. The existing filename index includes the three new observations.

The Google preset change is reversible using the pre-Drive configuration and environment backups in the existing Filestash secret directory. The previous B2 broker release and registry remain available for scoped rollback. A live production rollback rehearsal was outside this follow-up. The private exact provider and catalog receipts are retained on ovh-files.

## Unified Holdings landing

The owner clarified that Filestash should land directly in a single folder tree after Logto. The earlier provider-by-provider presets were an intermediate release. The live stock Filestash backend registry has no `virtualfs` connector. The existing Holdings broker now uses the pinned rclone `combine` backend to mount the separately scoped production remotes at exactly `B2 Holdings`, `Google Drive salemnet`, and `Google Drive salemnma`. It published through Coolify job `o8qvlmor75qkpstnzl53kb7u` at source `35769ca94d453f7fc7f3f257b1ddea0e848a6489`. The provider identities, read-only scope, and catalog grants were preserved.

The same managed Filestash service now has one authenticated preset named `Holdings`, using the stock direct passthrough middleware. The pinned frontend auto-submits the only authenticated preset. No extra app or client code was added. The former per-provider Filestash credentials were removed from the active preset environment. They remain in the root-only rollback copy. The new backend signing key invalidates the old single-provider Filestash sessions. I confirmed the service had no saved share rows before rotating the key. The dedicated Logto configuration and session remained separate. An initial callback returned HTTP 405 with `Not Valid`; the pinned 32-character key format restored HTTP 303 and a valid Filestash session.

On the deployed VPS, one authentic `Holdings` session listed exactly the three production folders, and its own native `Universal Storage Server` MCP session listed the same tree. Each stock REST read and native `cat` in that same session matched the full provider SHA-256 for the corresponding real search hit at 2,823, 293, and 19,335 bytes. The exact managed search-hit replay independently passed for all three, with fixture reads denied 404 and anonymous exact reads denied 401. Anonymous private native SSE returned 401. The public home, files, automatic callback, file API, and SSE returned Logto redirects for an anonymous request. No host port is published for the stock Filestash container. The managed broker's combined DAV root rejects anonymous and write requests.

Lane C replayed the canonical homepage in the real owner browser after the session key correction. The existing Logto session automatically landed at `/files/` without choosing storage or clicking Connect. All three production folders were visible after 2.2 seconds from navigation to the visible snapshot. The real salemnet folder listed entries, then the browser returned to the combined root.

The pre-unification Filestash configuration and provider environment remain in the existing secret directory. Restore the pair and restart the existing service for a Filestash-only rollback. The broker release retains the individual authenticated read-only roots and exact version API.

## Administrator recovery and one-image build

The owner supplied the administrator credential and confirmed the existing Filestash app should use it. The stock
application checks `auth.admin` against bcrypt. I replaced that field, preserved the file owner and mode, and verified
the remaining JSON settings against the previous file. The original configuration is in the root-only
`config.before-admin-20261129T044324483259Z.json` snapshot under the existing Filestash auth secret directory.

Coolify returned an internal error without restarting the service. I restarted only the existing Filestash app container
on ovh-app at 04:44:20 UTC. The actual admin session endpoint accepted the owner's password with HTTP 200. The resulting
admin session loaded the settings with HTTP 200. A wrong password and unauthenticated settings each returned HTTP 403.
Anonymous requests to the canonical `/admin` returned HTTP 302 to Logto. If rollback becomes necessary, restore only
the previous `auth.admin` field from the protected snapshot and restart the same service.

The existing VPS built `propria-filestash:8a85e85b-plugin-bundle-candidate` with image manifest
`sha256:218e885f39e8c189bee081c799cd2e0b00391cb468c6d002e298f0bed466a266`. It adds native SQLite FTS5,
OIDC and Proxy auth modules, S3 and SFTP gateways, IPFS, NFSv4, Syncthing, image and video handlers, and the Chat,
Description, Favourite, PGP and Recent widgets. The same image contains the upstream DOCX and Office viewer archives.
Its startup script installs those two archives into the application's existing plugin volume. It starts a single
Filestash process. The established Logto proxy and the existing provider broker remain the authentication and storage
paths for the live stock image.

VPS image inspection verified 23 native plugin markers, the SQLite FTS5 marker, four vendor licenses, and no missing
runtime libraries. Both viewer archives passed CRC and manifest checks. The DOCX archive exposes one registration and
the Office archive exposes eleven. This is an image inspection result. The browser has yet to exercise those plugins.

The image uses the pinned upstream Filestash source, checksum-pinned vendor packages, and recorded compatibility
changes for the SDK, hooks and native linker. The alternate image processor and UI overrides can be enabled
explicitly. The release should retain the standard preview and delete behavior. The gateway modules default off.
Native SQLite FTS can be enabled through the vendor's search setting. Its automatic crawl and result behavior still
need live acceptance. Shared Holdings search and version-pinned reads are owned by the TASK-69 coordinator.

The full plugin set remains blocked by the vendor's native VFS archive, which imports the unpublished
`filestash-enterprise/plugins/utils` package. The vendor workflow mail download returned 404. No supported NFS
gateway package was available in the reviewed sources. The combined storage tree already running through the broker
does not require those packages. [Vendor plugin inventory](https://www.filestash.app/docs/plugin/) ·
[Vendor VFS guide](https://www.filestash.app/docs/guide/virtual-filesystem.html)

Lane C verified the credentials for the bucket-scoped B2 writer and both existing Google Drive write grants. Live
browser and native MCP writes depend on its managed broker rollout. After rollout, use the actual owner session
to verify a disposable create, edit, rename and delete on each named root, provider-side readback, and ungranted
denial. Verify native filename and body search, open the exact shared Holdings result, and exercise the viewer and
widgets after deployment of the candidate. Keep TASK-68 and TASK-69 open until the outstanding checks pass.

The A2A CLI returned `TASK_STATE_COMPLETED` for reply task `01a22585-63d3-7f19-a928-d451a778b830` in
coordination context `01a22542-26d9-7bea-a9e9-11d74fc73838`. The coordinator acknowledged the reply in TASK-69.

## November 29 live writer and plugin release

The first combined plugin image reached the existing Coolify service and failed Filestash startup because the pinned
extension loader rejected the vendor ZIP's `middleware` module. Coolify restored the exact saved prior Compose with
HTTP 200. I moved only the two release-created viewer archives from the named Filestash state volume to the protected
`archived-viewers-218e885f39e8` directory and restored the stock process. The owner password, authenticated settings,
and private home again returned HTTP 200. Anonymous canonical administration still redirected to Logto.

The existing writer broker deployed from `f99d15f42` in Coolify job `xpas8fskxcnrqlcca7ykszlz`. Lane C verified
writer versus reader denial and exact real provider reads. From ovh-app I independently authenticated to the private
writer port, obtained WebDAV 207, and verified all three expected folders. I updated the one existing Holdings
preset and its two server-side environment references. The label, Filestash signing key, native MCP, and dedicated
Logto proxy were preserved. A new app session connects to the writer. An earlier app session needs to reconnect to
receive the new connection settings. The protected `before-writer-preset-20261129T050216002342Z` directory has the
previous encrypted config and environment file. Coolify restart HTTP 200 activated the new preset.

A fresh VPS Filestash browser API session and its native MCP each created, read, edited, renamed and deleted
disposable files on B2 Holdings, Google Drive salemnet, and Google Drive salemnma. Broker readback matched the expected
bytes and returned 404 on deleted paths. Native MCP initialize and tool discovery returned nine tools. The configured
owner access covers those three roots. The provider and catalog records for historical observations remain separately
version-pinned. These writes do not establish durable catalog reconciliation.

The corrected image `sha256:3e9a7d6cb66e7f474b6e52c3c1aab8e73a57d52ac4d869cf24e5d3d4c28533b4` packages both viewer
archives with `xdg-open` modules supported at the pinned runtime. The Office headers use the vendor's compiled Go
middleware limited to Office viewer routes. Both corrected archives passed CRC and manifest checks. The same
existing Coolify service `rde5k1xdda3q5fb73o8r9if5` accepted the Compose PATCH with HTTP 200 and returned the exact
new Compose on readback. The API returned no service deployment UUID. The container on ovh-app ran that exact image
and began listening at 05:09:14 UTC. The owner admin session, settings and private home returned HTTP 200 on it.
Live `/about` shows compiled SQLite FTS, Favourite, OpenID, Proxy, native Office, and the SFTP gateway.

On that exact running image, I replayed browser API and native MCP create, edit, read, rename and delete on all three
roots. Each created or renamed path returned matching bytes through the broker, and each deleted path returned 404.
Filename search returned a real hit for one existing provider-verified observation on each root. Opening each
matching path via Filestash REST and native MCP reproduced its recorded size and SHA-256.
Live `/about` also reported both dynamic DOCX and Office viewer registrations. Visual rendering of real Office
files remains to be checked.

For image rollback, restore the exact source Compose in the protected `compose.before-plugin-3e9a7d6cb66e.b64`
snapshot and restart the existing managed service. If needed, archive only the two named bundled viewer ZIPs after
the previous image has replaced the active process. Use the separate writer preset backup only to roll back the
storage connection. The live image deployment and the writable preset are independently reversible.

Native VFS remains unavailable because the vendor ZIP imports
`github.com/mickael-kerjean/filestash/filestash-enterprise/plugins/utils`, which was absent from the public sources.
The reviewed workflow mail download returns 404. The linked NFS gateway package remains unavailable. The live OIDC and
Proxy module inventory is distinct from the existing working owner-only Logto proxy flow. The initial corrected
image kept native SQLite discovery inactive. Owner browser visual review and rendering real Office files remain
unverified. The unified B2 connection is brokered through its S3-compatible connector. The dedicated Filestash
Backblaze connector is registered and still needs direct runtime acceptance. TASK-68 and TASK-69 remain open.

## Scoped full-text search release

The managed Filestash service runs image
`sha256:1212384a4c8fb8c0f9c9c6a743912f889907408098b9a5912cf6ec3a9f3cff13`. Coolify returned HTTP 200 and
the exact changed source Compose. The existing app was running that image after the persistence test restart
at 05:26:32 UTC. The owner sign-in and settings passed during scoped activation. The dedicated Logto route
and writable preset were used by this same managed service.

Filestash's one search registration keeps the upstream filename engine. It also queries native SQLite for
body matches inside the configured folder and deduplicates by file path. Only paths inside that folder are
passed to the SQLite crawler or native indexing workflow. JSON uses the existing text converter. The managed
configuration selects one measured B2 folder with exactly one existing file and zero child directories.
The shared Holdings Tantivy search and provider-version resolver continue through the existing scoped APIs.

The original file's body-only term returned the real matching file. The term was absent from its filename.
The REST open matched the original provider SHA-256. The exact filename search passed both inside and outside
the configured folder. Read-only SQLite inspection found one content-ready row and zero outside-scope rows.
After a Coolify restart, the body-only request matched on its first attempt before any in-scope browse. The
persisted row count and exact open matched again. On that final image, browser API and native MCP separately
passed create, edit, read, rename, delete and cleanup for all three actual provider roots.

For an existing DOCX in the salemnet Drive, the authenticated viewer page and file source both returned HTTP 200.
The viewer page carried `Cross-Origin-Opener-Policy: same-origin` and
`Cross-Origin-Embedder-Policy: require-corp`. The source size matched the live listing. Both runtime viewer
packages appeared in `/about`. Owner-browser visual rendering remains pending.

To disable scoped body discovery while preserving the current writer preset, restore only the previous search
settings from `config.before-scoped-fts-20261129T052436905022Z.json` in the protected Filestash config backup
directory and restart the existing app. To roll back the image, restore the saved source from
`compose.before-scoped-fts-1212384a4c8f.b64`. Revert the settings first if changing to an image with different
crawler behavior. The native VFS vendor dependency, other unavailable plugins, owner visual acceptance, and
durable write-to-catalog reconciliation remain open.

## Three-root content coverage and scheduled direct folders

The current single Filestash image is
`sha256:06fefccf09b1e5ac19827f9d45d8b33f9d0c4804c5272d6438455dd40deec43b`.
The existing Coolify service returned HTTP 200 and exact Compose readback. Through the unified root, Filestash
combines its existing filename search with the persisted SQLite body results from authorized configured folders.
Queries leave discovery scheduling to directory and file hints. Directory discovery, existing-file reindexing and
maintenance enforce the selected scope before reading backing storage.

The first batch indexed five text documents of five eligible files across four measured leaf folders. Each root
returned a genuine body-only hit from the unified root. REST and native MCP opened the matching provider bytes.
A long-lived MCP test session timed out on salemnma and the repeat with a fresh session passed. Direct SQLite
readback found zero content-ready rows outside the batch.

The second batch selected the direct files of salemnet and salemnma with one native crawler, three-second cycles,
and the selected text formats below 256 KiB. The approved leaves remain in the same search configuration.
Salemnet listed 638 direct files and 61 child folders. Salemnma listed five direct files and three child folders.
The live batch eligible counts were 94 and two respectively, totaling 2,941,662 source bytes. The crawler's
direct-folder boundary excludes those child trees unless a folder is explicitly selected for a separate batch.
CSV uses the existing native plain-text converter. The configuration includes the actual extension casing
seen in the selected batch.

The single crawler eventually completed every eligible file. At the end of the first six-minute verification
window, Salemnet had 86 of 94 direct files ready and was advancing. The read-only monitor continued while the
same crawler finished. The persisted counts were verified again after the managed restart at 06:05:42 UTC.

| Root | Content-ready from the scheduled folders | Measured scope |
| --- | ---: | --- |
| B2 Holdings | 2 of 2 eligible | Two sampled leaves containing six direct files. Two nearby sampled parents contained child folders and zero direct files. |
| Google Drive salemnet | 96 of 96 eligible | 94 direct files at the root plus two files in a measured leaf. |
| Google Drive salemnma | 3 of 3 eligible | Two direct files at the root plus one file in a measured leaf. |

Eligible formats were `txt`, `md`, `org`, `json`, and `csv` below 256 KiB. These counts cover the scheduled
folders. Overall provider coverage and the remaining descendants have no measured denominator in this release.
After restart SQLite contained 101 content-ready documents, 657 metadata rows, and zero outside-scope paths.
Before the verifier queued any folder, authenticated search at the unified root found one genuine body-only
hit per provider. Filename search passed for each sample and REST and native MCP reproduced the provider bytes.
Observed host headroom during the verifier was approximately 3.6–3.9 GiB available memory and about 22 GiB
free disk. A live spot check observed the Filestash container using about 92 MiB. No second crawler or
application was used for this rollout.

For a search-scope rollback, restore the previous search settings from
`config.before-direct-folder-fts-20261129T055621500416Z.json` and restart through Coolify. For image rollback,
disable discovery first and restore `compose.before-direct-fts-06fefccf09b1.b64`. Existing indexed rows are
retained for recovery. The shared Holdings catalog and authoritative Tantivy lookup are served through the existing
scoped Holdings APIs. Full recursive coverage still needs a measured provider inventory and a coordinated
body-indexing plan under TASK-69.

## Requested plugin inventory readback

This reconciles the [requested release inventory](HANDOFF-2026-11-28-filestash-native-release-plan.md#3-build-and-configure-the-requested-plugin-set)
against the live Filestash image. The authenticated `/about` and `/api/backend` both returned HTTP 200. A
registration proves that a component is present in the image. The last column records active configurations
and checks separately.

| Requested component | Live registration or asset | Active use and acceptance |
| --- | --- | --- |
| Direct passthrough, local and admin authentication | `plg_authenticate_passthrough`, `plg_authenticate_local`, `plg_authenticate_admin` | The existing Holdings preset uses Direct passthrough under its dedicated Logto proxy. Owner admin sign-in and settings passed. Local and admin storage-auth presets have no acceptance receipt. |
| Native OIDC and Proxy authentication | `plg_authenticate_openid`, `plg_authenticate_proxy` | Both compile and register. The active owner route uses the existing dedicated Logto proxy. Native middleware identity flow and admin SSO remain unverified. |
| Backblaze, Drive, S3 and WebDAV | `backblaze`, `gdrive`, `s3`, `webdav` in the driver registry | The owner WebDAV preset points to the existing scoped broker. Actual B2 and both Drive reads and writes passed. The native B2 v4 patch has separate source-only provider evidence. Direct use of these Filestash B2, Drive and S3 drivers remains separate acceptance. |
| Git, Samba, local, NFS, PostgreSQL, DAV and temporary storage | `git`, `samba`, `local`, `nfs`, `psql`, `caldav`, `carddav`, `tmp` | Driver registrations verified. The managed Holdings preset selects WebDAV. The other drivers and legacy mount parity need scoped end-to-end checks. |
| NFSv4, Syncthing and IPFS | `nfs4`, `syncthing`, `ipfs`; `plg_handler_syncthing` | Registration verified. No accepted native source/session exercise is recorded. |
| Native VFS | Absent from both live lists | Published VFS ZIP imports the unavailable `github.com/mickael-kerjean/filestash/filestash-enterprise/plugins/utils` package. An entitled compatible source or build is outstanding. |
| Filename and SQLite FTS | `plg_search_stateless`, `plg_search_sqlitefts` | Single search registration provides both. Unified-root filename and body-only hits passed on all three sources. SQLite coverage is measured by scheduled folder. The sample search implementation is reference code. |
| Semantic search and OCR | No live registration in this release | Vendor catalog lists `plg_search_semantic` without a pinned public package link. The reviewed inventory supplied no exact OCR package or runtime for this build. |
| CodeMirror and WOPI | `plg_editor_codemirror`, `plg_editor_wopi` | Registrations verified. Dedicated CodeMirror editing acceptance and a configured WOPI renderer and round-trip remain open. |
| DOCXJS and native Office | Dynamic `propria_application_docx` and `propria_application_office`; native `plg_application_office` | Both archives are loaded. An existing DOCX returned the viewer page and exact source size with required headers. Visible rendering and Office format coverage remain open. |
| Image thumbnailing, image transcoding and video | `plg_image_c`, `plg_image_golang`, `plg_image_bimg`, `plg_image_light`, `plg_image_transcode`, `plg_video_thumbnail`, `plg_video_transcoder` | All are present. Format-specific live renders remain pending. The alternate light processor has a separate opt-in configuration. |
| Console, Recent, Favourite, Description, Chat and PGP | `plg_widget_console`, `plg_widget_recent`, `plg_widget_favourite`, `plg_widget_description`, `plg_widget_chat`, `plg_widget_pgp` | Native registrations verified. Widget visibility and behavior in the owner's browser remain pending. |
| Native MCP, site and SQLite metadata | `plg_handler_mcp`, `plg_handler_site`, `plg_metadata_sqlite` | Native MCP is enabled. Its owner session passed browse, exact reads and all requested writes on the VPS. Off-host Logto client acceptance and independent site/metadata operation checks remain open. |
| SFTP and S3 gateways | `plg_gateway_sftp`, `plg_gateway_s3` | Native modules register. Gateway bindings and their functional checks are outside the active Holdings preset. |
| NFS gateway | No deployed `plg_gateway_nfs` | Vendor catalog names the gateway and provides no downloadable artifact for this pin. The NFS/NFSv4 client drivers above are separately present. |
| Download and delete overrides | `plg_override_download`, `plg_override_actiondelete` | Registered modules, with explicit opt-in. Current service uses standard preview and provider delete behavior. |
| Workflow Mail | Absent | Previously reviewed vendor archive returned HTTP 404. |

[Vendor plugin catalog](https://www.filestash.app/docs/plugin/) · [Vendor VFS guide](https://www.filestash.app/docs/guide/virtual-filesystem.html)


## Next measured production content coverage

The existing Filestash app on ovh-app used the same single image and a single SQLite worker. A metadata-only
DAV pass selected seven exact directories for 35 additional eligible text files, totaling 629,050 source
bytes. The follow-up B2 pass covered branches adjoining the two previously verified B2 files. The broader
sample passes overlap some folders, so their counts are not additive. Three initial B2 listings failed.
Drive samplers encountered small Office/PDF files outside this plain-text batch. Eligibility remains
`txt`, `md`, `org`, `json`, or `csv` below 256 KiB.

| Source | Newly scheduled exact directories | Direct file observations in those directories | New eligible bodies | Cumulative eligible bodies |
| --- | ---: | ---: | ---: | ---: |
| B2 Holdings | 1 | 19 | 15 | 17 |
| Google Drive salemnet | 5 | 90 | 16 | 112 |
| Google Drive salemnma | 1 | 465 | 4 | 7 |
| Total | 7 | 574 | 35 | 136 |

Both before and after the persistence restart, all 136 eligible files contained a nonempty SQLite body.
The index contained 1,231 metadata rows and zero paths outside the scheduled folders. The one worker
used the vendor ten-second cycle. To verify the new coverage, the VPS test queried the unified Filestash
root with a word from inside a newly indexed file on each source. Each search returned the intended
path even though the word did not match its filename. Filename search also returned the same files.
Authenticated REST and Filestash's native MCP reproduced the exact source bytes for all three samples.
Native MCP initialize and tools/list returned nine tools. The canonical anonymous request redirected
to Logto with HTTP 302. The post-restart test completed without scheduling any folders.

Both managed Coolify restarts returned HTTP 200. The final running container started at
`2026-11-29T06:24:49.494560118Z` on image
`sha256:06fefccf09b1e5ac19827f9d45d8b33f9d0c4804c5272d6438455dd40deec43b`.
Available host memory was 3,879 to 3,854 MiB across the indexing and initial checks, with
22,796 MiB free disk at the end. The reload and read tests saw 3,857 to 3,869 MiB available.
The restart and test did not change the software image, providers, or grants.

The counts describe only scheduled folders. A fresh Lane A census found 1,009 DuckLake snapshot 5
observations and 1,009 matching shared Tantivy records. Its only two body-bearing documents were
fixture READMEs. The production catalog and index counts were 2 for B2, 102 for salemnet, and
7 for salemnma, with zero production bodies. This bounded historical migration and production sample
cannot supply the live provider estate denominator. A larger body rollout needs measured current
metadata and additional parser coverage for formats such as Office and PDF.

For the search-scope rollback, restore the previous search settings from the server's protected
`config.before-next-coverage-20261129T062024125738Z.json` and restart the same app through Coolify.
The staged plan receipt is `fts-next-coverage-active-20261129T062024125738Z.json`. The scoped
search expansion leaves TASK-68 and TASK-69 acceptance open.

## Neighboring-folder search expansion and operation-ID review

A second metadata pass expanded the verified single-image SQLite index through five exact
directories. The sample walked neighbors of already measured folders and bounded the number of
locations without recursively crawling a provider account. It observed 24 direct files in 15 B2
folders, with one failed listing; 782 in 15 salemnet folders; and 1,086 in five salemnma folders.
The sample encountered 72 small Office/PDF files in salemnet outside the current plain-text
selection. These sample counts can include locations previously measured. The five folders
selected for indexing held 16 new eligible plain-text files totaling 206,870 bytes.

| Source | New folders | New direct file observations | New eligible bodies | Cumulative eligible bodies |
| --- | ---: | ---: | ---: | ---: |
| B2 Holdings | 1 | 1 | 1 | 18 |
| Google Drive salemnet | 4 | 41 | 15 | 127 |
| Google Drive salemnma | 0 | 0 | 0 | 7 |
| Total | 5 | 42 | 16 | 152 |

Coolify applied the folder configuration to the same single-image app on ovh-app. Restart returned
HTTP 200. The serving container reported start `2026-11-29T06:34:14.812573468Z` on image
`sha256:06fefccf09b1e5ac19827f9d45d8b33f9d0c4804c5272d6438455dd40deec43b`.
One native worker indexed all 16 additional bodies. The live SQLite state contained 152 of 152
eligible bodies, 1,277 metadata rows and zero paths outside the scheduled scopes. The verifier
observed 3,848 to 3,821 MiB available RAM and 22,795 MiB free disk at the end.

A root body-only query and filename query found a new file on B2 and salemnet and retained the
successful salemnma regression. Authenticated REST and native MCP returned the exact source bytes
for all three. MCP initialization and tools/list exposed nine tools. The canonical anonymous
request redirected to Logto with HTTP 302. The test measured scheduled folders only. No full
provider count, expansion to Office/PDF content, or shared Tantivy body promotion was performed.

Restore the earlier search settings from the managed app's protected
`config.before-neighbor-coverage-20261129T063350835551Z.json` and restart the same app through
Coolify to roll back the scope. The measured activation receipt is
`fts-neighbor-coverage-active-20261129T063350835551Z.json`.

The operation-ID review established the wire mapping with Lane C. `Idempotency-Key` will carry
the UUID mapped to `client_operation_id` in §6.1. Browser simple mutations share an AJAX helper.
Native MCP reconstructs a backend per tool message from the authenticated session and therefore
needs a caller-supplied tool argument for retries across reconnects. The WebDAV backend's common
request method serves MKCOL, DELETE, MOVE, and PUT. TUS upload creation detaches request context
and starts a pipe-backed Save, so the prepared ID must survive upload finalization. The rdiff
path produces a temporary Save, MOVE, and possible DELETE fallback. Its distinct effects need
a coordinated plan or the existing full-file save path before activation on the future writer.
Current writes use their existing behavior. The Go producer and provider interception are outside
this live search release. Stele TASK-69 reviews: `08fc81b1` and `83838048`.

[Pinned WebDAV request source](https://raw.githubusercontent.com/mickael-kerjean/filestash/8a85e85bf2afa4007b62a53cbe2b57e4c3bb1551/server/plugin/plg_backend_webdav/index.go) · [Pinned upload handlers](https://raw.githubusercontent.com/mickael-kerjean/filestash/8a85e85bf2afa4007b62a53cbe2b57e4c3bb1551/server/pkg/files/handler_save.go)

## Operation-ID source candidate and native VFS dependency

[The transport patch](../../modules/Probata/probata/deploy/filestash/patches/holdings-operation-id-transport.patch)
applies against upstream `8a85e85bf2afa4007b62a53cbe2b57e4c3bb1551`. It carries one optional
canonical UUID through ordinary authenticated file writes. The browser owns the ID for
touch, mkdir, per-file removal, move, full-file save and upload. The upload queue retains that
ID across retries and uses it for TUS creation, offset requests, and the detached backend
context that performs the final PUT. Native MCP exposes the optional `client_operation_id`
argument on its five writing tools, giving clients a way to reuse the same ID after reconnecting.
The common WebDAV request attaches `Idempotency-Key` to MKCOL, DELETE, MOVE, and PUT.
An absent ID preserves source-level compatibility with existing callers. An invalid explicit
ID returns an error at the app boundary. A keyed rdiff request is rejected before a temporary
write because its sequence needs dedicated effect planning. Archive extraction is another
multi-effect route that needs a coordinated mapping.

The patch is a separately reviewable source artifact. Its SHA-256 is
`e43d84ed6abed6510d753029e44daebb9c151903e478d8d1e5b1ab0428986870`.
The pinned clone passed forward and reverse Git patch checks and syntax checks on the four
changed browser files. On the existing VPS devbox the upstream server and selected Go
packages compiled with Go 1.26.0, CGO, and `fts5`. The build used task-owned module/build
caches and extracted native headers. The production recipe still serves the existing app.
The native operation replay check requires the coordinated C writer and Go producer.
Acceptance must exercise same-ID replay after a lost response, distinct UUIDs for a new
operation, replay after MCP reconnect, the TUS final PUT, and the receipt-to-catalog path.

Lane C inspected the owner-supplied VFS ZIP. It contains a helper in the VFS plugin directory.
Its `index.go` still imports the separate
`github.com/mickael-kerjean/filestash/filestash-enterprise/plugins/utils` module for the
audit and path controls. That package is absent from the ZIP. The owner has no vendor
license or matching source/image bundle. Lane C also inspected the official public
enterprise binary as a reference. It contains VFS symbols, with no exact Filestash revision
in its build metadata and no acceptance as the compatible one-image build. The vendor's
Go templates describe how native VFS would compose storage after plugin registration,
including authenticated identity and server environment parameters. Native API, MCP, SFTP,
NFS and S3 gateway behavior requires an exercise on the target image and configured mounts.

An authenticated production VPS readback returned HTTP 200 for the current three-root tree,
`/about` and `/api/backend`. Both registry surfaces lacked the native VFS marker. A
matching vendor source bundle or supported one-image artifact is the current dependency.
In the shared lane, the first three exact production bodies reached Tantivy and passed owner
Workbench and gateway readback as recorded in `95bec71e3`. The Filestash scoped SQLite count
is still 152 and the whole-provider count remains unmeasured.

[Vendor VFS guide](https://www.filestash.app/docs/guide/virtual-filesystem.html) · [Go template semantics](https://pkg.go.dev/text/template) · [Vendor enterprise archive](https://downloads.filestash.app/upload/enterprise.tar.gz)

## Owner VFS archive build attempt

The owner-supplied `plg_backend_virtualfs (1).zip` was independently matched to SHA-256
`4d2237bc7e2a8405776dfd82171a269b146df43a24054e53ea88f0eb327a0bfe`. Its 12 files were
extracted unchanged into an isolated VPS build context. The exact canonical `Dockerfile.fts`
from `ad1550218` pinned Filestash at `8a85e85bf2afa4007b62a53cbe2b57e4c3bb1551`.
The trial added the VFS Go plugin to that recipe's source imports and ran its package
compile before the full app build. `Wrap`, `WithAuditUser`, `WithDenylist` and
`WithAllowlist` were preserved and verified before compilation.

Both builds exited 1 at `server/plugin/plg_backend_virtualfs/index.go:16:2`.
With read-only Go module resolution the compiler could not find the enterprise utilities
package. With public module resolution enabled, the same import failed and the Go proxy
returned HTTP 404. Independent public proxy checks returned 404 for both the enterprise
module and the utilities subpackage. GitHub returned HTTP 200 for a baseline source path at
the exact pin and HTTP 404 for the imported enterprise utilities path at the same pin.
The package-local VFS helper file is included in the ZIP. The compiled import is
`github.com/mickael-kerjean/filestash/filestash-enterprise/plugins/utils`.

The official public enterprise archive was audited separately. Archive SHA-256
`9a8024d98302c37ffc76d6f34465ab60bee688550ac83192ae258b4dca696c6b` contains a
92,137,584-byte x86-64 Filestash executable with member timestamp
`2026-01-05T10:30:30Z`. Static inspection found VFS, its four utility wrappers and
native MCP. The Go metadata reports Go 1.24.1 and provides no Filestash VCS revision.
Static checks did not find markers for the requested SQLite FTS, Favourite, DOCXJS,
CodeMirror, S3 or NFS gateway components in this executable. The archive contains
the built executable and service/install materials. It provides no source package to
link into the pinned Go build. A compatible vendor source bundle or a supported
one-image artifact with the requested plugin manifest remains the native VFS dependency.

Both builds used the build target with cache-only output. The vendor binary was inspected
as data. Live VPS readback confirmed the same serving image and startup timestamp,
the authenticated three-root tree HTTP 200, and `/about` and `/api/backend` HTTP 200
with native VFS absent. TASK-68 remains open on this gate.

[Vendor VFS guide](https://www.filestash.app/docs/guide/virtual-filesystem.html) · [Official enterprise reference archive](https://downloads.filestash.app/upload/enterprise.tar.gz)

## B2 PUT integration review

The source review compared the Filestash operation-ID patch `ad1550218`, the Go journal
contract `450232d1`, and the B2 single-object PUT candidate `e5afa5ff5`. Filestash forwards
the logical UUID to the broker. Its TUS final write is a pipe-backed WebDAV PUT and does not
provide a verified length or SHA-256. The authenticated broker ingress must prepare the
actual bytes and hash under its resource budget before reservation. Coordinate one private
spool or prepared input with the existing B2 candidate, which currently takes trusted
expected length/hash and opens a spool of its own. The provider request uses a fixed length.

The WebDAV adapter must match the prepared intent on same-ID replay before returning a
stored applied result. The existing `by_client` route supports that comparison. Applied and
uncertain records grant no additional physical dispatch. A lost provider reply can leave
the attempt without a native file ID. Matching the key, size and digest alone can describe
a concurrent write, so this case remains uncertain until correlated with the attempt.
The compiled Go intent represents an absent target without a prior object. The README
still describes an unused target, while the B2 candidate checks current-visible absence
and preserves hidden history. The coordinator confirmed current-visible absence and the
non-atomic check before the effect.
Lane C is coordinating the single-spool ingress interface.

The broker and provider journal were not deployed for this review. TASK-69 source review
receipt `7d9603b6-9f0d-4048-ad85-a7210031840f`.
[Backblaze native upload specification](https://www.backblaze.com/apidocs/b2-upload-file)

### Single-spool source follow-up

Lane C's published source `8546dab92` now computes the byte count and digests while
copying to one quota-reserved private spool and uploads that same file. An exact
already-applied replay verifies the frozen request, persisted event, and linked B2
evidence. It returns the stored outcome without a claim or provider call. The verified
outcome survives a cleanup error. This source check resolves the duplicate spool in the
earlier candidate.

The live broker recipe still starts the rclone writer directly. The future adapter
must provide a complete-body reader. For a fixed length, an early close is an error.
For chunked TUS-to-DAV writes, the reader must receive the final zero chunk and end of
the trailers before returning EOF. Before live acceptance, exercise a valid empty body,
incomplete ordinary and TUS bodies, exact same-ID replay, and a changed body under the
same ID. Both truncated requests must fail before journal reservation or B2.
The replay should return the prior verified result. The changed body should conflict
without creating another provider version. See TASK-69 comment `c3e84a99`.
[HTTP/1.1 message-body framing](https://www.rfc-editor.org/rfc/rfc9112.html#section-6.3)

### Spool filesystem and process preflight

The running managed broker was inspected on ovh-files. It runs as UID/GID
`10001:10001`, uses a read-only root, has a 128 MiB memory limit, and has no writable
bind, tmpfs, or spool quota configuration. Opening an anonymous file under its current
`/tmp` returned `EROFS`. The Python supervisor has an API process and two rclone
children. The new writer process is absent.

A disposable 0700 directory on the existing host ext4 volume passed the actual Linux
primitives as the same UID/GID. A private, anonymous 0600 file read back its test bytes,
had link count zero, and left no directory entry. A separately opened process was denied
the directory lease while it was held. The scratch directory was cleaned. The check
measured 113.2 GiB available on that volume. Deployment still needs a dedicated writable
directory with its exact device and inode, byte quota, and open-spool limit. The allocator
must be constructed in the final writer process after the supervisor launches it. Repeat
the check on the exact mounted directory and runtime identity before accepting the writer.

Lane C's ASGI option can expose decoded body completion and disconnect events. The
synchronous upload helper, spool handle, and cleanup must stay on their owning thread.
The option remains in source review. No framework or quota was selected, no deployment
was changed, and no provider or journal write ran. TASK-69 receipts `131c0108` and
`923029bc`. [ASGI HTTP events](https://asgi.readthedocs.io/en/stable/specs/www.html)

### Upload worker cancellation boundary

Lane C owns the source-only worker-local ASGI reader. One worker invocation owns the
spool, synchronous journal/provider operation, and cleanup. The reader schedules at
most one receive on the server loop and waits from the worker thread. It treats
disconnect, timeout, or framing failure before terminal completion as an error. The
request's admission slot remains held until the real worker exits.

The existing B2 writer prepares the whole body before reservation and authorizes the
provider effect at claim. After claim, a disconnect can leave a recorded attempt with an
uncertain result. Acceptance must verify that the journal retains that attempt and that
a replay does not create another provider effect. This is separate from the test that an
incomplete body never reaches reservation. No parser selection or deployment was made.
TASK-69 source review `12196cf9`.
[Python cross-thread scheduling](https://docs.python.org/3.12/library/asyncio-task.html#asyncio.run_coroutine_threadsafe)

### Published body reader review

The C reader source at `5faf46a4` owns at most one pending receive on the worker side,
bounds the body and individual events, and returns EOF only after the terminal event
has drained. Its cancelled proxy future can be cleared before the underlying event-loop
receive exits. The runtime will need a request-local gate to refuse queued receive
entries during cleanup and separately await already-entered receives.

If the broker selects Uvicorn h11, the pinned implementation applies its read
high-water mark after accumulating bytes and hands the accumulated body to the ASGI
app. The high-water mark supplies flow control. The app's event limit needs independent
validation with real large ordinary and TUS writes. No parser or live writer was selected
for this review. TASK-69 comment `cf651b3a`.
[Pinned Uvicorn h11 source](https://github.com/encode/uvicorn/blob/0.54.0/uvicorn/protocols/http/h11_impl.py)

## Existing Logto passthrough and stock admin boundary

A fresh VPS request exercised the current `Holdings` WebDAV preset with identity-provider
type `passthrough`. Filestash issued the session and returned the three-root tree with
HTTP 200. Through the canonical ingress, anonymous requests to `/admin` and the file
listing both redirected to Logto. The ordinary authenticated storage session received
HTTP 403 from protected admin configuration. These checks exercised the existing route
and session boundary. The earlier owner-browser sign-in and admin password receipt still
describe the respective user journeys on this image.

Both vendor middleware archive SHA-256 values matched the recipe. The Proxy module makes
the matched request headers available as storage authentication attributes. Any move to
that module requires the existing owner-only proxy to supply and sanitize the chosen
identity header; its prefix filter alone does not authenticate a request. The OIDC
callback is a storage login path. It decodes ID-token payload attributes and logs the
attribute map in its debug path, so its logged claims and token handling require review
before using it as the identity authority for native mount rules. Stock `/admin/api`
instead issues and checks a separate admin session encrypted under the admin key, after
comparing the configured bcrypt admin password. Neither storage middleware implements
native admin SSO on the exact pin. The verified existing Logto/passthrough flow remains
deployed. Identity-driven native VFS mounts still require the vendor VFS dependency.
[Filestash authentication guide](https://www.filestash.app/docs/guide/authentication.html)

## Live owner Logto to native Proxy storage login

The existing Filestash service on ovh-app was restarted through Coolify once to activate
its native Proxy storage middleware on the same image
`sha256:06fefccf09b1e5ac19827f9d45d8b33f9d0c4804c5272d6438455dd40deec43b`.
Filestash started at `2026-11-29T08:21:30.249292236Z` and its existing OAuth2 Proxy
started at `2026-11-29T08:21:30.521231011Z`. The managed service restart returned
HTTP 200. No storage broker, provider, admin credential, image, or extra service changed.

The dedicated OAuth2 Proxy still checks the same single owner account. It replaces the
upstream email header with the authenticated identity and explicitly suppresses its
default synthetic Basic authorization and OAuth token forwarding. Filestash's native
Proxy matches that header and issues the existing three-root WebDAV preset only for the
owner email sourced from the approved allowlist. The claim name is protected from
unsigned callback state. Existing server-supplied storage credentials, encryption key,
and encrypted config format were preserved.

The owner browser used its existing Logto session to complete the native callback and
render the canonical `/files/` tree with B2 Holdings, Google Drive salemnet and Google
Drive salemnma, without another storage login. On the VPS a new trusted owner callback
returned HTTP 303 and a three-root listing returned HTTP 200. Missing and mismatched
claims and an unsigned state claim each denied storage listing with HTTP 401. Anonymous
canonical requests carrying an email header were redirected to Logto with HTTP 302.
The new storage session initialized native MCP, discovered nine tools and returned all
three roots.

The browser's earlier legacy error view cleared on refresh and displayed the stock
admin password prompt behind Logto. The normal storage session received HTTP 403 for
admin config. The existing bcrypt hash and admin session key matched the protected
rollback source. Stock admin uses its separate password flow. The browser completed a fresh sign-in with the existing password and displayed the
admin navigation with no error. Logto protects the route and the stock password
creates the administrator session. Identity-driven native VFS remains a separate
vendor delivery gate.

To roll back the scoped auth config, restore the two protected snapshots
`config.before-native-proxy-20261129T082046924224Z.json` and
`oauth2-proxy.before-native-proxy-20261129T082046924224Z.cfg` and restart the same
Coolify service. The recipe, service identity, ports, mount paths, and image remained
the same. [Filestash authentication guide](https://www.filestash.app/docs/guide/authentication.html)

## Native Backblaze owner profile source review

Lane C requested the existing verified owner identity hook for its proposed native
Backblaze profile. The pinned Proxy archive authenticates and decrypts its callback
payload and checks its age before returning the header map. Read the exact lowercased
key `x-forwarded-email` from that result in
[SessionAuthMiddleware](https://github.com/mickael-kerjean/filestash/blob/8a85e85bf2afa4007b62a53cbe2b57e4c3bb1551/server/pkg/session/handler.go#L288-L311)
before template values are merged. The existing Logto OAuth2 Proxy checks its single
owner allowlist and sets `X-Forwarded-Email` from the authenticated session. The private
origin and upstream header replacement are prerequisites for that claim. The vendor
plugin's `filter` setting selects the header prefix. Filestash uses
`middleware.identity_provider.type`, `middleware.identity_provider.params` and
`middleware.attribute_mapping.params`.

The browser supplies the callback label and can supply values for missing template
variables. Treat the verified callback identity and the server-configured owner,
preset, backend and root assignment as the authority for issuance. After resolving
that assignment, put the server-issued, integrity-protected profile reference into
the backend session before
[backend initialization and encryption](https://github.com/mickael-kerjean/filestash/blob/8a85e85bf2afa4007b62a53cbe2b57e4c3bb1551/server/pkg/session/handler.go#L378-L437).
Reject profile references supplied by forms, state, direct sessions or generic
templates. Resolve the scoped provider key from the server's credential store.

[Native MCP backend initialization](https://github.com/mickael-kerjean/filestash/blob/8a85e85bf2afa4007b62a53cbe2b57e4c3bb1551/server/plugin/plg_handler_mcp/handler.go#L229-L241)
decrypts the serialized backend session and creates a fresh backend with a background
context. That session is the place to carry the sealed reference across native MCP
requests. Acceptance for the candidate still requires owner browser and native MCP
reads after backend cache expiry and managed restart, plus ungranted denial. The
source review issued no profile and made no live changes. The live unified tree
continues through the existing WebDAV preset.

### Candidate and image integration status

Lane C supplied the managed Backblaze profile patch. The canonical workspace copy
matches SHA-256 `3db4a6a8955e7482994c1aab9ce1d0733d4bf076b43c32b08bb5e10ec2ef7dd7`.
Lane C reported successful VPS package compilation under Go 1.27.4. The pinned
upstream `go.mod` and the canonical image build stage both specify Go 1.26.
Lane C is checking the image toolchain. The canonical recipe does not yet apply
the three Backblaze patches. The image build can apply the scoped v4 authorization,
pagination and save, and managed profile patches in that order immediately after
checking out pinned Filestash.

The existing service config runs as the `filestash` user. Any native-profile
test in that image needs its profile file mounted read-only and owned by that
runtime user at mode `0400`. The current writable unified preset continues
to use the broker. A native read-only B2 profile by itself cannot replace that
preset. Native VFS assembly and native Backblaze write and journal behavior
remain separate release gates. No candidate image was built or deployed in this
review.

### Managed Backblaze candidate built in the existing image

Lane C published the managed profile patch at `14e31dec7`. Its package compile
used Go 1.26.11 and the FTS5 tag. The existing `Dockerfile.fts` now applies
the three Backblaze patches in dependency order before its ordinary one-image
build. The existing service Compose still selects the prior managed image.

On ovh-app the exact four build inputs passed their SHA-256 manifest check. The
normal Linux amd64 image build exited 0 with tag
`propria-filestash:8a85e85b-native-b2-profile-3db4a6a8-candidate` and image ID
`sha256:f68540921d03fd2225c82f197ea01b0d58bfd265454a23ba733591e75475855e`.
The artifact reported Go 1.26.11 in its binary, contained the managed Backblaze,
native Proxy, native MCP and SQLite FTS markers, and contained both bundled DOCX
and Office assets. The artifact was inspected without starting Filestash.

The existing managed app was still running image
`sha256:06fefccf09b1e5ac19827f9d45d8b33f9d0c4804c5272d6438455dd40deec43b`
with its existing writable unified preset. No profile was mounted or activated,
and no Coolify deployment or restart was triggered. Owner browser and native MCP
profile reads after cache expiry and restart, ungranted denial, writable native
B2 behavior, and native VFS composition remain unverified.

### Managed Filestash release and regression

Coolify changed only the `filestash` image field on the existing service
`rde5k1xdda3q5fb73o8r9if5` and verified the Compose readback. The existing
service restarted once. The exact Linux amd64 image
`sha256:f68540921d03fd2225c82f197ea01b0d58bfd265454a23ba733591e75475855e`
started at `2026-11-29T09:04:33.916509356Z` from recipe commit
`3844fbf0424633e791c8d08ebd9e04bec55eb754`. The canonical Compose now points
to its versioned tag.

The old image's preflight showed 152 saved bodies and working filename search
but no body-only hits. The persisted configuration had SQLite search disabled.
I restored the previously verified `features.search.enable` flag before the
one restart. The existing four recursive roots, fourteen direct folder scopes,
WebDAV writer, Logto proxy and administrator credentials were preserved. The
private backup `config.before-native-b2-image-20261129T090416249098Z.json`
holds the previous configuration.

The existing Logto browser session reopened the owner root tree and its admin
Storage settings. The VPS native Proxy flow issued a session with HTTP 303,
listed all three roots with HTTP 200, denied an ordinary storage session admin
access with HTTP 403, and denied missing and ungranted claims with HTTP 401.
Anonymous canonical calls redirected to Logto with HTTP 302.

The release retained 152 existing content-ready records (B2 18, salemnet 127,
salemnma 7). Each root produced a real body-only and filename hit. Exact REST
opens matched provider bytes at 180, 43 and 463 bytes respectively. Native MCP
listed nine tools and all three roots, and its opens matched the same three
digests. Separately, REST and native MCP each created, edited, opened, renamed
and deleted a disposable file in every root. The provider broker confirmed
bytes and path absence after cleanup on each run.

The managed native read-only Backblaze profile remains inactive. Native
Backblaze writes through the native driver and native VFS composition remain
open. The existing unified owner tree continues through the writable broker.
No rollback was needed. Image rollback uses the retained
`propria-filestash:8a85e85b-plugins-06fefccf09b1` tag on the same Coolify
service. The protected backup provides independent search-flag rollback.

### Existing owner tree preflight for the two local folders

The owner approved read/write access to Desktop and Exchange. Lane C reported a
disposable write, read and cleanup on the Desktop share under the broker's
specific service identity. The currently running broker on ovh-files, at
`877d7476c`, has its existing cloud read and write DAV listeners and zero
local root mounts. The Desktop check establishes access to that share before
application integration.

An authenticated VPS check against the live Filestash image `f68540921d03`
returned the three named cloud roots, HTTP 303 for the owner Proxy callback,
HTTP 401 for missing or ungranted claims, HTTP 302 for anonymous requests at
the canonical hostname, and HTTP 403 for the storage session on the admin API.
Content search remains enabled. The authenticated backend inventory registers
local, WebDAV, Backblaze and Drive. Native `virtualfs` is absent.

Lane C owns the local adapter and mounts. Lane D owns the existing Filestash
image, owner preset and end-to-end release. The present writer registry ties
its configured mount tuples to a subset of the read registry. The final
contract must keep both approved local roots specific to the intended owner
paths. When the reviewed broker contract is supplied, verify that both local
folders appear in the current single owner tree and that owner file management
works through the browser and native MCP. Repeat the cloud and denial checks
on the resulting managed release. This preflight changed no running service.

### Personal-use native VFS build with the pinned application files

The owner confirmed personal, noncommercial use. The checksum-matched VFS source
declares `CC-BY-NC-4.0`. The new isolated VPS trial verified both
`server/common/index.go` and `server/common/constants.go` against the exact
Filestash image source pin `8a85e85b`, and matched the vendor VFS archive to the
supplied source. Go 1.26.11 with FTS5 reported the unresolved utility import at
`plg_backend_virtualfs/index.go:16`. A second package compile with normal public
module resolution and `-mod=mod` reported no matching version for
`github.com/mickael-kerjean/filestash/filestash-enterprise/plugins/utils`.

`server/common/index.go` exports the backend registry, connection initializer,
authorization hooks, logging and related interfaces. `constants.go` exposes the
environment constants. The supplied VFS source still calls `Wrap`,
`WithAuditUser`, `WithDenylist`, `WithAllowlist` and `WithAuthorisation` in the utility
package. The pinned file handlers run authorization hooks at the HTTP handler
boundary, and native MCP invokes backend methods directly. The build therefore
needs equivalents that retain these checks at the backend boundary.

Lane C is preparing the application-local compatibility source for review. The
existing one-image recipe can reuse checksum-pinned archive extraction, license
notice retention, and compiled registration. Lane D retains that integration
and release. The isolated build left the current managed cloud service in place.

#### VFS source composition to carry into the image

The current supplied archive registers the outer VFS with `WithAuditUser`,
`WithDenylist` and `WithAllowlist`, in that order. Each configured child
receives `withChroot` followed by `WithAuthorisation` and retains the VFS type
marker in its parameters. Lane C's older vendor binary trace informs the
individual wrapper behavior. The current ZIP controls how the wrappers compose.

The archive checksum matched `4d2237bc7e2a`. It contains eleven Go sources
and a standalone `LICENSE` file. The stock recipe's checksum-pinned ZIP step,
license-notice copy and single-binary backend import can carry the source into
the existing image once the reviewed adapter is available. Acceptance must
exercise listing filters and per-child operations through browser and native
MCP on the rebuilt artifact. Lane C also owns a per-mount parameter-copy fix
for repeated child initialization. This source check made no image or preset
change.

### Verified VFS image build and five-root owner access

Lane C published the reviewed application-local VFS wrappers and per-mount
parameter-copy fix at `aff18961a`. Its exact patched VFS package compiled
with Go 1.26.11 and FTS5. The vendor endpoint supplied ZIP SHA-256
`4d2237bc7e2a8405776dfd82171a269b146df43a24054e53ea88f0eb327a0bfe`,
which matched the owner's archive on ovh-app.

The existing one-image recipe at `ebf34c96b` now validates and extracts that
archive, copies its license notice, applies both reviewed patches and links
the native VFS backend. The first transfer used the Windows line endings
and failed the two patch hash checks before Docker ran. Exporting the exact
canonical LF bytes made both SHA-256 checks pass. The Linux amd64 build
then exited 0 on ovh-app. The resulting candidate
`propria-filestash:8a85e85b-vfs-ebf34c96b-candidate` has image ID
`sha256:4bb6a569c922eeef093bd45e18b6ff634d0867719fefabdae8952f4bedc2df9f`.
Artifact inspection found native VFS, the Backblaze, Proxy, SQLite FTS and
MCP markers, both bundled viewer archives and the VFS license notice.
Filestash was not started in the inspection shell.

In the owner browser, the current Logto session opened the live root with
B2 Holdings, Google Drive salemnet, Google Drive salemnma, Desktop share
and Probata exchange together. Each of the five storage folders opened and
displayed entries. B2's contents rendered after the first wait expired.
The existing browser image was `f68540921d03`, which continues to use the
current writable Holdings preset. The VFS candidate was not deployed.

Independently on ovh-app, a fresh owner storage session issued by the
native Proxy callback returned HTTP 303. Native MCP SSE returned HTTP 200,
negotiated protocol 2024-11-05 and discovered nine tools. Native `ls`
returned the five labels and listed both Desktop share and Probata exchange.
The ungranted and missing-claim Proxy callbacks returned HTTP 307 without
a storage session. Native anonymous SSE returned HTTP 401. Canonical SSE
without a Logto session redirected with HTTP 302 even with a supplied email
header. The direct private REST probe returned 403, including with the owner
session. The actual owner browser listing and the native MCP reads passed.

Lane C owns the managed broker release and reported HTTP 502 for the first
Desktop PUT. Lane D made no storage writes after that result. Treat the
local read/list receipts separately from local mutation acceptance. VFS
live activation still requires the agreed preset, real browser and native
MCP filter checks, and verification of audit and cross-root move behavior.
