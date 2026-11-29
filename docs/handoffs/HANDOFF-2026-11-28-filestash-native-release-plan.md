# Holdings Filestash release plan

**2026-11-28 · Owner review · [TASK-68](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-68)**

- **DEAD** — SuperIndex is retired. OpenList provides the inventory for the parity check.
- **PIVOTED** — The target is one Filestash tree with the requested native plugins, Logto access, working file operations and an authenticated native MCP gateway. Tantivy continues to serve shared Holdings search and the exact-version reader.
- **RULINGS** — Pause implementation for this review. The owner explicitly directed a Filestash build that includes all connectors and plugins supplied in the links. The current stock image is the observed baseline. Use the existing managed service and VPS. The latest owner direction relayed by Lane D authorizes read/write including delete on B2 Holdings, Google Drive salemnet and Google Drive salemnma for the logged-in owner in Filestash and its native MCP. Reconcile the actual local and cloud mounts and their intended permissions.
- **UNCOMMITTED** — Lane C drafted support for two local mounts in `provider_dav_auth.py`. The draft was held before commit and deployment. Lane D's SQLite FTS candidate at upstream pin `8a85e85b` reached compilation, then failed because its Go 1.26 toolchain rejected the existing `plg_image_c` linker flag `-l:libgif.a`. BuildKit history `8xkx875idftcylyh1v5wr6mxp` records the failure. The uncommitted `Dockerfile.fts` was not retried after the pause. No candidate image was deployed. The live service still reports stateless search.
- **BLOCKED ON OWNER** — Resume after plan review. The exact host mount binds are awaiting authorization. Additional Drive accounts need their own usable grants. The administrator credential decision is with Lane D.

## What is live

| Surface | Verified result |
| --- | --- |
| HTTPS and Logto | The canonical homepage and `/admin` both redirected anonymous requests to Logto. With the owner's existing session, the homepage went directly to `/files/` through the active Direct passthrough, with the three production folders in the sidebar and listing. |
| Admin | The admin console has its own Filestash password check. Lane D tested a supplied candidate at the live admin session endpoint and received HTTP 403. The installed configuration stores a bcrypt hash. |
| Storage | One private WebDAV session mounts B2 and both My Drives. The B2 browse connection uses the rclone S3 provider for Backblaze. The dedicated Filestash Backblaze and Drive plugins are registered. The stock image has no `virtualfs` backend. |
| Search and previews | Filestash registers `plg_search_stateless`. A real `salemnma` filename search returned a result, and opening it rendered the selected Markdown file. The shared Tantivy index separately returned one exact versioned production hit per source. Whole-file digests and range bytes matched. |
| Native MCP | One live Filestash session on the VPS listed all three roots and read three real files with full digests matching the shared search results. An off-host client using the canonical HTTPS authentication flow remains to be proved. |
| Plugins | The deployed registry exposes Backblaze, Drive, S3, WebDAV, Git, local, NFS, Samba and PostgreSQL among other backends. The only listed widget plugin is Console. SQLite FTS, the requested user widgets and the full viewer set are release work. |

[Live browser, broker and catalog receipts](../../modules/Probata/probata/docs/handoffs/HANDOFF-2026-11-28-holdings-filestash-lane-c.md) · [Lane D ingress and MCP receipts](HANDOFF-2026-11-28-filestash-ingress.md) · [Filed Holdings design and acceptance](HANDOFF-2026-11-28-holdings-development-plan.md)

## 1. Recover admin and verify Logto

- Recover the dedicated administrator login with the owner through a secure credential flow. If a reset is approved, retain the previous hash in the existing protected configuration backup. Verify that the owner can sign in at `/admin` and reach the settings, and verify denial for a failed password and an unapproved Logto identity.
- Review the vendor's OIDC and Proxy middleware for the pinned target build. The documented storage callback is `/api/session/auth/`. Direct passthrough is the current storage sign-in. Native OIDC or Proxy middleware for the user-facing connection needs its own package and live owner identity mapping. Any admin SSO claim requires proof that the same mechanism actually gets the owner into admin settings.
- Keep the canonical HTTPS hostname and Tailscale alias together in the acceptance run. From a fresh login, one Logto sign-in should land the owner in the real folder tree without a storage provider or password prompt. The admin test exercises its actual supported login separately.

[Filestash authentication and Direct passthrough](https://www.filestash.app/docs/guide/authentication.html) · [OIDC configuration](https://www.filestash.app/setup-oidc.html) · [Administrator setup](https://www.filestash.app/docs/install-and-upgrade/)

## 2. Prove the native storage composition and carry over the mounts

- Obtain a complete, licensable vendor VFS build for the existing Filestash service. The vendor archive contains Go source under CC BY-NC and imports `filestash-enterprise/plugins/utils`. Record the exact package, dependencies, license and build digest. Deploy the native composition only after it lists the actual sources under one authenticated connection.
- Use the dedicated Backblaze backend when it passes with a key limited to `salem-data`. The current plugin starts with B2 API v2, which returned 400 with the scoped credential. Native API v4 accepted that credential with 200. The plugin also requests buckets without specifying an ID or name, which Backblaze denies for a bucket-scoped key. Verify a supported compatible vendor revision or bring a narrowly scoped upstream fix to review. Keep the bucket grant and exact object versions as release requirements.
- Verify direct Google Drive connectivity using the exact account and root identities. Provision the approved write grants separately from the catalog's exact-read credentials. The existing `drive.readonly` grants each listed zero Google Workspace Shared Drives, so a shared-drive mount needs an actual authorized account and drive ID.
- Use the following live OpenList inventory to reconcile the additional owner-visible roots. Apply the approved actions to each root individually.

| Owner-facing source | Verified backing and next dependency |
| --- | --- |
| Desktop Platform Workspace | OpenList `/desktop/platform-workspace` maps to CIFS at `/mnt/desktop-share` on the Files VPS. A real rclone listing returned 56 entries. Obtain approval for the exact host bind and open a real file through Filestash and MCP. |
| Exchange | OpenList `/exchange` maps to `/data/probata/exchange`. A real rclone listing returned seven entries. Obtain approval for the exact host bind and test it with the same owner identity. |
| Additional cloud mounts | OpenList has working Google Drive mounts for `matt.salem85` and `caminstaller85` and OneDrive for `mattsalem85`. The automated review denied using refresh tokens from the legacy OpenList database. Use fresh scoped authorization for the approved accounts. |
| Other legacy roots | The inventory also contains SurrealFS, designated Consignatio and Probata filesystem roots, and R2 buckets. Match the owner's actual OpenList access and intended actions before those roots enter the Filestash grant. |

The current managed topology uses an owner-only Logto proxy on `ovh-app` and the existing storage broker on `ovh-files`. Reuse those managed hosts when evaluating the native layout. Verify provider credentials and physical source bindings before replacing the active connection.

[Official VFS guide](https://www.filestash.app/docs/guide/virtual-filesystem.html) · [Backblaze backend source](https://github.com/mickael-kerjean/filestash/tree/master/server/plugin/plg_backend_backblaze) · [Backblaze bucket listing](https://www.backblaze.com/apidocs/b2-list-buckets) · [Drive Shared Drives API](https://developers.google.com/workspace/drive/api/reference/rest/v3/drives/list)

## 3. Build and configure the requested plugin set

Build a Filestash release that includes every connector and feature linked by the owner. The currently deployed stock image is the baseline to replace. Record the dependency, license, configuration and live acceptance check for each requested component. Filestash loads compiled plugins from `server/plugin/index.go`. Runtime ZIPs need the manifest and a plugin interface supported by the selected build. Resolve compatibility and obtain any required vendor packages before claiming the build meets this manifest.

### Owner-requested manifest

- **Storage connectors** — `plg_backend_backblaze`, `plg_backend_dav`, `plg_backend_gdrive`, `plg_backend_git`, `plg_backend_ipfs`, `plg_backend_local`, `plg_backend_nfs`, `plg_backend_nfs4`, `plg_backend_psql`, `plg_backend_s3`, `plg_backend_samba`, `plg_backend_syncthing`, `plg_backend_tmp`, `plg_backend_webdav` and the vendor virtual filesystem.
- **Authentication and gateways** — `plg_authenticate_admin`, `plg_authenticate_local`, `plg_authenticate_passthrough`, OIDC or proxy integration with Logto, `plg_handler_mcp`, `plg_handler_site` and `plg_handler_syncthing`. Verify the linked gateway capabilities with their supported vendor packages.
- **Search and metadata** — `plg_search_sqlitefts` and its workflow, `plg_search_stateless`, `plg_search_example` and `plg_metadata_sqlite`. Confirm the effective registered search implementation and that SQLite FTS is searchable through the UI.
- **Viewers and media** — `plg_application_docxjs`, `plg_application_office`, `plg_editor_codemirror`, `plg_editor_wopi`, `plg_image_ascii`, `plg_image_bimg`, `plg_image_c`, `plg_image_golang`, `plg_image_light`, `plg_image_transcode`, `plg_video_thumbnail` and `plg_video_transcoder`.
- **Widgets and overrides** — `plg_widget_chat`, `plg_widget_console`, `plg_widget_description`, `plg_widget_favourite`, `plg_widget_pgp`, `plg_widget_recent`, `plg_override_download` and `plg_override_actiondelete`.
- **Extension support** — Check the linked `plg_runtime_cookbook`, plugin development and Rust runtime documentation against the chosen release. Check the unavailable workflow-mail download separately and record the actual vendor result.

Resolve overlapping registrations and conflicting behavior using upstream-supported configuration. Install the requested plugins in the release, with real account configuration and active behavior for the sources and features the owner uses. Report a specific unavailable package or incompatible license as a blocker with the vendor evidence.

The public source and compiled imports at upstream `8a85e85b` give the following starting point. The deployed `/about` and `/api/backend` results confirmed the current search, widget and storage registrations.

| Group | Compiled in the deployed build | At the upstream pin and available to evaluate for the build | Separate vendor package or support check |
| --- | --- | --- | --- |
| Authentication | Local and Direct passthrough | Admin middleware for storage login | Native OIDC and Proxy middleware |
| Storage | Dedicated Backblaze, Google Drive, WebDAV, S3, Git, Samba, local, NFS, PostgreSQL, DAV and temporary storage | NFSv4, Syncthing and IPFS | Native VFS and its enterprise utility dependency |
| Search | Stateless filename search | SQLite FTS and the example integration | Semantic search integration |
| Viewers and widgets | CodeMirror, WOPI, standard C image thumbnails, video transcoding and Console | DOCXJS, Office, alternate image thumbnails, image transcoding, video thumbnails, Recent, Favourite, Description, Chat and PGP | Renderer and browser asset requirements for any selected handler |
| Gateways and handlers | Native MCP handler, site handler and SQLite metadata | Syncthing handler and download and delete overrides | Optional SFTP, S3 and NFS gateway packages and supported private bindings |

| Capability | Build and verify |
| --- | --- |
| SQLite full-text | Build `plg_search_sqlitefts` at the release pin with FTS5 support. Persist its index in existing managed storage. Browse and read activity can queue directories automatically, so set crawl scope, concurrency, file types, maximum size and reindex intervals before rollout. Verify that a body-only term on a real file returns the file in Filestash, then check it again after a service restart. |
| Shared exact search | Keep the existing Tantivy query and exact reader. From live results, open the B2 native version and Drive revisions and compare full bytes and range reads. Make the type of open clear in the UI because Filestash browse links resolve current paths. |
| Tree and widgets | Test the tree and Search control in the owner's desktop layout. Install and verify the linked Recent, Favourite, Description, Chat, Console and PGP widgets in the sidebar or viewer. |
| File viewers and handlers | Install the linked DOCX, Office, CodeMirror, WOPI, image and video plugins. Verify applicable handlers with real files and configure their upstream dependencies. Verify the requested provider delete, download override and site handler behavior. |
| Other backend plugins | Build and register all linked backend plugins, including NFSv4, Syncthing and IPFS. Verify available drivers in the live admin UI and exercise the sources the owner has configured. |
| Gateways and agents | Validate Filestash's native MCP from an off-host owner client through the real HTTPS and Logto flow. The owner scope covers read/write on the three named production roots. Track the linked SFTP, S3 and NFS gateway plugins, Syncthing, semantic search and OCR with their source, listener or model dependencies and their own user-visible tests. |

[Plugin build and discovery](https://www.filestash.app/docs/guide/plugin-development.html) · [Plugin and viewer catalog](https://www.filestash.app/docs/plugin/) · [Search and FTS indexing](https://www.filestash.app/docs/guide/search.html) · [MCP gateway](https://www.filestash.app/docs/guide/mcp-gateway.html) · [Agent filesystems](https://www.filestash.app/docs/guide/agents.html)

## 4. Release only after the owner workflow passes

1. Sign in through the canonical URL with a fresh browser session. Confirm the real folders appear in one tree and the owner can open the admin settings.
2. Browse and open a real file from each approved root. Run a native Filestash filename search and a body-only search, then click an exact visible result. Open the version-pinned result in shared Holdings and verify its bytes.
3. From the authenticated browser and native MCP, exercise create, read, edit, rename and delete on disposable files in each approved writable source. Check the provider readback and applicable version or trash behavior. A separate unauthorized identity must receive denial. Confirm the retained catalog versions still resolve.
4. Open an actual file in each enabled handler and observe each enabled widget in the live app. Test off-host MCP discovery, authorized calls and denied access through the canonical route.
5. On the existing managed VPS, record the exact image, configuration revision, restart, access checks and search index persistence. Retain the tested rollback image and protected configuration. Update the existing TASK-68 with the actual pass/fail results and keep it open until the approved checks pass.

[Filestash versioning behavior](https://www.filestash.app/docs/guide/versioning.html)
