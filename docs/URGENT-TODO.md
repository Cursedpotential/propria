# Urgent Propria follow-ups

- [ ] TASK-21. Verify one reader and pager, Eastern dates, text search, totals, owner annotations, media and backup coverage across the actual import and reading workflow.

- [ ] TASK-21. One queue by thread across backups. Flush verified zero-new selections with a receipt. Restore totals and normalized attachments. Locate the earlier backup and the 869 line.

- [ ] TASK-21. Group SMS review, Message tables and Proposals at the top. After export starts, advance automatically and show progress and receipt in a single bottom line.

- [ ] TASK-21, December 16. [Self-service SMS import](SMS-IMPORT.md) through placed backup, review, RAW, cache clearance and eligible normalization. Record a fresh end-to-end receipt on an owner-approved backup.

- [x] TASK-21, December 16. Show one chronological normalized timeline with platform and number beside the timestamp on each message. Keep original source records accessible.

- [x] Storage roles decided on December 16. [PRP-003 §7](specifications/PRP-003_Data_Knowledge_and_Storage.md#7-storage-tiers-and-migration-direction) assigns native originals, SurrealDB work documents and associated Seafile files.
  - [ ] TASK-68 / TASK-327. Bind approved Seafile libraries to Holdings, save document content and revision in SurrealDB with source links, verify processing and comparison, link associated files and verify search and exact revision reopen. Keep Drive and Linode available. Verify an original and its Package manifest through the shared reader.
  - [ ] Evaluate the existing Filestash Drive-to-S3 gateway and Seafile's per-library storage classes. The live Filestash S3 route rejected an unauthenticated request with an S3 XML 403. Prove authenticated access to a selected Drive root and exact source reopen. Seafile storage classes place its own commits, filesystem metadata and blocks. Compare library browsing, original reopen and sequential throughput with commits and filesystem metadata on fast storage, plus file-block reads on the proposed bulk backend. Verify a real upload, history reopen and object cleanup before assigning a library to the gateway. [Filestash gateways](https://www.filestash.app/docs/guide/storage-gateway.html) · [Seafile storage classes](https://manual.seafile.com/latest/setup/setup_with_multiple_storage_backends/#example-of-storage-classes-file)
  - [x] Put Seafile's commit and filesystem metadata on the existing Linode Object Storage filesystem mount `/srv/openlist/linode/main`. The December 15 deployment `ad307efd9` uses the `propria-seafile-metadata` volume. All five existing metadata objects matched direct object-storage reads, and the live library receipt reopened byte-for-byte after the cutover. [Deployment and verification](handoffs/HANDOFF-2026-12-15-seafile-mounted-metadata.md)
  - [ ] Provide filesystem entry points for authorized clients and MCP workers. Evaluate server-side `seaf-fuse` for a local read-only view and the SeaDrive CLI for client mounts on Linux. Both Linode and Hetzner have `/dev/fuse` and mount helpers. Expose the approved mounted library paths to filesystem consumers and verify a real read from inside the MCP runtime. Include the SeaDrive cache in host capacity planning. [Server FUSE](https://manual.seafile.com/13.0/extension/fuse/) · [SeaDrive CLI](https://help.seafile.com/drive_client/drive_client_for_linux/#download-and-run-with-cli)

- [ ] Container Studio consolidation (TASK-296, December 13 owner direction). After the SMS SDK cutover is verified and its blocker clears, finish the approved internal Go library and single published Platform API contract. Verify real callers and their live workflows on the replacement, then remove the superseded routes and code before closing the task. [TASK-296](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-296)

- [x] Coolify Write hosted CLI. Updated the legacy package, loaded its hosted skill through ContextForge, and verified a reversible application-description write with the runtime credential.
- [ ] Coolify in ChatGPT. Resolve the old Coolify RW connection's internal error and verify the new hosted CLI tools in that harness.
- [ ] MemSearch. Restore a working hosted connection and verify a real search.
- [ ] Search MCP. Incorporate `claude-context` into Search.
- [ ] SurrealDB, PostgreSQL, and Tailscale MCP access. Review a shared storage discovery entry point with separately scoped database providers.
- [ ] Cloudflare. Federate the existing vendor-hosted `https://mcp.cloudflare.com/mcp` through ContextForge with Cloudflare OAuth enabled.
- [x] ContextForge. Provide access to the gateway and documentation skills for using it. [Live verification](handoffs/HANDOFF-2026-12-17-contextforge-directory.md)
- [x] TASK-291. Pin ContextForge in place of Sites. Show registered servers and URLs separately from catalog entries, expose server settings and link to private administration.
- [ ] TASK-327. Investigate Seafile Pro private server and tool ownership. Named discovery returns zero tools for the gateway operator. Preserve private access while reconciling the intended owner.
- [x] TASK-294. [Logto sign-in to ContextForge administration](handoffs/HANDOFF-2026-12-17-contextforge-logto.md) verified with the existing account.
- [x] TASK-291. [Hosted Court Filing System library](handoffs/HANDOFF-2026-12-17-court-filing-system-library.md) verified through the named gateway, owner browser and connected plugin settings.
- [x] TASK-291. [Restore editable hosted form revisions](handoffs/HANDOFF-2026-12-17-contextforge-web-ui-and-drafts.md#editable-forms) with separate unsigned PDF packaging.
- [ ] TASK-291. Complete hosted multi-document packet commands and private case storage. [Remaining differences](handoffs/HANDOFF-2026-12-17-court-filing-system-library.md#remaining-differences)
- [x] TASK-294 / TASK-300. [Verify the dedicated IBM portal](handoffs/HANDOFF-2026-12-17-contextforge-web-ui-and-drafts.md#administration), Logto, existing plugins and LiteLLM on Hetzner.
- [ ] Connector metadata. Fill supported fields with accurate descriptions and verify what clients display.
- [ ] Holdings TASK-68. Install Filestash SQLite full-text search and the requested file widgets, verify the existing tree and exact file opens, and match authorized local-disk and shared-drive access from OpenList. Check the dedicated Backblaze connector and native virtual filesystem against the scoped production credentials.

- [ ] Workbench Sources (TASK-72). Owner ruling from live review on 2026-11-30. Vault is physical. A Cell has a table-backed identity and a physical home. A Package is a logical grouping recorded in a table. Apply reads the current Package membership from the catalog to resolve the exact associated files and their source versions. Move that set into the destination Cell’s physical home, carry over the Package’s metadata folder and update `.PACK/` with the destination location and membership. Verify the destination file versions and updated metadata before committing the Package’s membership and new location in the tables. Apply reports success only when the new location is committed. Report any retained source copies separately. Processing or reprocessing can start only after the move completes and must read the committed destination. Replace active Package-level `.propria/` with `.PACK/` rather than leaving both active. Preserve Cell-level metadata as a distinct migration to `.CELL/`. Use the SurrealFS React file browser donor for an actual navigable Cell and Package folder tree and manual picker, with Type and Location filters and folder-boundary controls. Restore exact-file preview and access to the native SBV viewer for supported backups. Label a Package member as a Package file and expose its Cell, Vault and physical path separately. Before Apply, show the catalog-resolved file list and each source and destination path. After Apply, keep a status link on the Package that works after refresh or reopening the Cell. Show separate progress for file placement, `.PACK/` update and verification, table commit, and subsequent processing. Show the current step, last progress time, files or bytes completed where measured, the file and error if blocked, and an ETA only where supported. Show when progress cannot be read. On completion, let the owner open the destination tree and inspect the verified files, metadata, and any source copies retained. Provide one-click refresh. Review unresolved types against detected formats without silently classifying uncertain files. Keep catalog-wide work outside Apply. Keep the same Package ID across the move and reuse the existing placement workflow for retries (owner approved 2026-11-30). Live acceptance requires a real Package to open from the destination Cell with its exact files and updated `.PACK/`. Also verify an interrupted move leaves the original Package openable and a retry completes the move without creating a duplicate Package.
  - [ ] Open Sources and select real files and folders from the SurrealFS-based picker. Verify Type and Location can be combined, moving the folder boundary updates the visible selection, and both Cell and Package contents are navigable. Open the exact selected file in preview and open a supported SMS backup in the native SBV viewer.
  - [x] Verify that Create Cell adds and selects the returned Cell in the list without a reload, preserves the draft Package, and leaves Package creation and placement for Apply. [December 9 live run](handoffs/HANDOFF-2026-12-09-workbench-candidate-placement.md).
  - [x] December 9 live review: keep the purple Waiting on you panel from expanding over the picker. Candidate Packages needs filters, sorting and grouping, and its rows must stay inside the picker. Verify Browse through Apply in a new Cell on the live Workbench. [December 9 live run](handoffs/HANDOFF-2026-12-09-workbench-candidate-placement.md).
  - [ ] December 10 Browse regression. The signed-in storage tree returns HTTP 500. Direct B2 archive listing and exact manifest GET both return HTTP 403 `B2 Storage API(s) not Enabled`. Restore provider access and prove Browse and pinned preview in Workbench. [Delivery audit and plan](planning/2026-12-10-workbench-delivery-plan.md#december-10-audit).
  - [ ] From a live Package, verify processing status names the actual step or review required, survives refresh, and exposes the details behind the status. Use the detected SMS backup reported as unresolved in the live review to check that detected format, assigned Package type and any outstanding decision are visible.
  - [ ] Verify a real Package's files are labeled Package files with Cell and Vault context and a physical path. Read back the active `.PACK/` in the destination and confirm the old Package metadata path is no longer active, with older Packages still opening. Check Cell `.CELL/` separately.
  - [x] Removed the empty `TASK72-Metadata-Verification-20261130` Cell at the owner's direction. Confirmed the Cell view returns HTTP 404 and its row is gone from live Sources. The three generated `.CELL/` objects were hidden with historical versions retained. The failed upload record and upload-area object were outside the Cell removal.
  - [ ] SMS run holder (owner, 2026-12-02). Ask one human-in-the-loop question with a simple hint. Workbench sends an explicit PUT for that run. The Platform API stores the answer on the run row, which the normalized tables join. Defer automatic detection. [TASK-21](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-21)
  - [ ] Keep source party review separate. Keep message coverage dates, backup creation, acquisition, and knowledge dates distinct. Correct the messaging compatibility path that writes the earliest message date as discovery during time-zone verification. See [the Workbench-wide decision rule](specifications/PRP-002_System_Architecture.md#decision-surfaces-and-supporting-detail).
- [ ] Workbench action queue. Check why the failed SMS adoption proposal and the older ChatGPT candidate review continue to appear under Waiting on you across Cells after the rebuild. Live reads on 2026-11-30 still returned a failed proposal and a P3 candidate review. Distinguish historical records from actions that still need a decision. December 2 live check. The exact SMS blocks proposal is still failed. The proposal renderer supplies its outdated “Files stay where they are” text, and the action queue includes all failed proposals. Render proposal text from the intended placement operation and its actual state. Let the owner start fresh or dismiss an obsolete failed attempt from the action queue without erasing history. A replacement or resolved attempt must stop presenting the old one as an action. Do not retry or remove a failed proposal simply because a deployment changed code.

- [ ] Shared message reader and Workbench History integration (TASK-21 and TASK-72). Reuse SBV's conversation list, message reader, and attachment display directly in Workbench History. Make the underlying message reads and actions reusable through the existing Platform API so Workbench, agents, and other Propria tools share the same conversation, message, attachment, and source references. In History, read and search messages, flag them, extract from them, or send them to Analysis in the same view. Verify that an exact selected message reaches Analysis with its source link and reopens in History in context. Start after the Drive adapter, Studio placement, Intake, and repeatable extraction are verified.

Defer the platform-wide atomic tool catalog until the Think and Family Court rewrites. It should let the owner or an agent discover and run individual workflow steps on demand.

- [ ] TASK-21 · Verify dense RAW, normalized and import screens with real conversations, source details, flags, media, dates, totals and paging. Confirm provider-specific upload indexing through Studio.

- [x] Verified Court selection and preview in ChatGPT. Published the SurrealDB workspace, skills, five saved roles and code mode. [Live verification](handoffs/HANDOFF-2026-12-16-court-surreal-plugins.md)

- [x] TASK-291 verified SurrealDB node and link creation, editing and independent readback in ChatGPT. [Graph receipts and browser limits](handoffs/HANDOFF-2026-12-16-surreal-graph-editor.md)

- [x] TASK-291 consolidated SurrealDB access on the hosted plugin. [Verified client settings](handoffs/HANDOFF-2026-12-16-surreal-graph-editor.md#single-hosted-plugin-correction)

- [x] TASK-291 removed outbound MCP dependencies from the single hosted SurrealDB workspace. [Live route and write verification](handoffs/HANDOFF-2026-12-16-surreal-graph-editor.md#direct-connector-correction--220)

- [x] TASK-291 [SurrealDB review and variants, Gemini readback, Think launcher and Coolify runtime](handoffs/HANDOFF-2026-12-17-contextforge-coolify-runtime.md). Verified gateway and portal runtime secrets, Dragonfly sessions, bind mounts and an image-only Ubuntu source update.
- [ ] TASK-291 Continue the remaining custom server review with client-specific access checks and the gateway 1.1.3 patch reconciliation.

## After the ten hosted MCP workflows and People import verification

Owner requested a separate follow-up on 2026-12-17. Check installed Filestash components first, fill gaps through the managed release, then verify each viewer or function on original files.

- [ ] Verify and install `plg_application_adobe` if missing.
- [ ] Verify and install `plg_application_creative` if missing.
- [ ] Verify and install `plg_application_dev` if missing.
- [ ] Verify and install `plg_application_engineering` if missing.
- [ ] Verify and install `plg_application_gis` if missing.
- [ ] Verify and install `plg_application_htmlframe` if missing.
- [ ] Verify and install `plg_application_musician` if missing.
- [ ] Verify and install `plg_application_office` if missing.
- [ ] Verify and install `plg_application_pgp` if missing.
- [ ] Verify and install `plg_application_photography` if missing.
- [ ] Verify and install `plg_application_science` if missing.
- [ ] Verify and install `plg_application_xslt` if missing.

### Filestash installation order continued

These are installation tasks. Repeated gateway names refer to the same installation. Verify installed binaries and live activation separately. Test version history and restoration on each applicable backend. Resolve upstream names including Samba, handler_mcp and middleware_versioning.

- [ ] Install and verify `plg_backend_git`.
- [ ] Install and verify `plg_backend_ipfs`.
- [ ] Install and verify `plg_backend_local`.
- [ ] Install and verify `plg_backend_mysql`.
- [ ] Install and verify `plg_backend_nfs`.
- [ ] Install and verify `plg_backend_nfs4`.
- [ ] Install and verify `plg_backend_psql`.
- [ ] Install and verify `plg_backend_smb`.
- [ ] Install and verify `plg_backend_sftp`.
- [ ] Install and verify `plg_backend_syncthing`.
- [ ] Install and verify `plg_backend_tmp`.
- [ ] Install and verify `plg_backend_url`.
- [ ] Install and verify `plg_backend_webdav`.
- [ ] Install and verify `plg_starter_web`.
- [ ] Install and verify `plg_starter_https`.
- [ ] Install and verify `plg_starter_httpsfs`.
- [ ] Install and verify `plg_starter_http2`.
- [ ] Install and verify `plg_gateway_mcp`.
- [ ] Install and verify `plg_gateway_sftp`.
- [ ] Install and verify `plg_gateway_s3`.
- [ ] Install and verify `plg_gateway_nfs`.
- [ ] Install and verify `plg_config_log`.
- [ ] Install and verify `plg_search_es`.
- [ ] Install and verify `plg_search_semantic`.
- [ ] Install and verify `plg_search_stateless`.
- [ ] Install and verify `plg_image_c`.
- [ ] Install and verify `plg_video_thumbnail`.
- [ ] Install and verify `plg_image_transcode`.
- [ ] Install and verify `plg_video_transcoder`.
- [ ] Install and verify `plg_image_ascii`.
- [ ] Install and verify `plg_workflow_base`.
- [ ] Install and verify `plg_application_shares`.
- [ ] Install and verify `plg_backend_versioning`.
- [ ] Install and verify `plg_middleware_bin`.
- [ ] Install and verify `plg_handler_site`.
- [ ] Install and verify `plg_application_signature`.
- [ ] Install and verify `plg_handler_console`.
- [ ] Install and verify `plg_middleware_transfer`.
- [ ] Install and verify `plg_widget_chat`.
- [ ] Install and verify `plg_widget_description`.
- [ ] Install and verify `plg_widget_favourite`.
- [ ] Install and verify `plg_widget_lock`.
- [ ] Install and verify `plg_widget_metadata`.
- [ ] Install and verify `plg_widget_outlook`.
- [ ] Install and verify `plg_widget_recent`.
- [ ] Install and verify `plg_theme_gdrive`.
- [ ] Find, install and verify a ZIP handler.

### Filestash follow-up after existing work

- [ ] Install and verify [fdrive](https://github.com/mickael-kerjean/fdrive) on the owner's local Windows workstation.
- [ ] Determine where [go-smb2](https://github.com/mickael-kerjean/go-smb2) fits the SMB serving requirement. Placement is undecided. Verify client and server capabilities first.
- [ ] Install and verify [webpty](https://github.com/mickael-kerjean/webpty) with the Filestash console. Keep all prior plugin installation tasks in scope.

### Current app acceptance corrections

- [ ] Drive and People must show real filenames and meaningful folder, cell and package names. Keep internal identities out of the display.
- [ ] Review a real example of every distinct People source and format, including false PDFs and variable-section CSVs, then verify the chosen readers.
- [ ] Use one People Discovery cell. Stage selections and one-off uploads for Studio, group by source, verify each package in its permanent location, watch that cell, then build a source-linked graph. No processing from raw uploads.

- [ ] People Discovery (TASK-332). Keep one People Discovery Cell. For later imports from an existing source, create a new, distinct Studio Package in that Cell with a readable source name and date or batch label. Place and verify that Package, then make its records available to the same People Discovery review. Keep the original Package and its placement receipt intact. Verify two batches from the same source can be opened by name with their own exact member receipts. Adding files to an existing Package is outside this workflow.
- [ ] Case People Network (KNOW-333, KNOW-334). Add a shared Person of Interest flag that can be set or cleared from Analysis, messages, AI chats, address or People Discovery results, and location review. Save the exact source of each flag and show it across the application. Reuse verified identities and aliases to find matching people across stores and highlight them in later reviews. Show ambiguous matches for review. Open a full contact card for every person with names, aliases, phones, current and past addresses, relationships, and available source links and review status. Verify a flag set in a source reaches Analysis, appears when the person is encountered in another source, and can be opened from both places.

### Standalone People Discovery access — last

- [ ] After every other requested task, provide standalone access to the same People Discovery plugin, using its existing identity, storage and workflows. Verify file and folder selection, independent upload, source readback, watched folders and Studio access outside ChatGPT. No implementation selected yet.

- [x] TASK-330. Publish the initial Marmot catalog from SurrealDB and PostgreSQL. The existing owner login searched and resolved eight technical assets, including the supplied Drive inventory aggregate. An identical replay preserved the eight IDs.

- [ ] TASK-330. Extend Elasticsearch across approved sources with full text, BM25 and semantic ranking. Use Filestash for file access. The supplied December 17 Drive inventory declares 372,055 observations. Preserve the export as historical observations and verify actual native revisions before publishing reopenable results. The existing Seafile Elasticsearch filename route is verified. Finish authorized Platform and Holdings search. The owner described Spacedrive as optional.

### Geospatial Intelligence • TASK-341 • 2026-12-18

- [x] Review the current Engram plugin discussions before private release. Use hosted Code Mode, the MCP workspace and one private client binding.
- [x] Replace the catalog adapter with write-capable Geo Code Mode. Verify committed template writes and transaction rollback on the fresh target.
- [x] Reparse the matching original. Check and remove both legacy databases after isolated recovery and verify the new account has no legacy binding.
- [ ] Replace the retired Propria API source and report bindings as part of application work. Both old routes return 500 after the approved retirement.
- [ ] Verify Dawarich with approved API authentication. Confirm execution in Claude after the connector's OAuth and tool discovery pass.
- [ ] TASK-315. Use one configurable LiteLLM decision route for contextual search and SMS discourse. Verify the upstream credential and both workloads on the same provider. Check NIM availability.

### MCP acceptance priorities • 2026-12-21

- [x] TASK-291. Restored the SurrealDB workspace launcher. Opened the exact Cloud verification node in ChatGPT, saved a field through the graph editor and read it back through the installed Code Mode tool. [Live acceptance](handoffs/HANDOFF-2026-12-21-geo-runtime-capabilities.md)
- [ ] TASK-341. Audit Geospatial Intelligence against the original skill and reference corpus and exercise its spatial, temporal and conversion operations for the Geo rebuild. Treat database connectivity as secondary to the skills and executable logic. Leave the retired Geo databases alone and exclude Dawarich from this acceptance check.
- Defer Court Filing, Docstore, File Toolkit and Agent Workers in this review. Leave shared search to its rebuild.
- [ ] Studio 01. Finish Workbench conversation opening and startup verification first. Then verify the eight export-only SMS attachments at their own message bubbles. Owner requested sequential completion of assignments.
- [ ] Studio 01 follow-up after Workbench and SMS. Verify embedding coverage of existing messages and embed missing messages. Verify new messages receive embeddings upon entry to SurrealDB. Preserve source identity and reuse matching embeddings.
- [ ] For the embedding work, consult the SurrealDB skills and inspect live graph nodes, relations, vector indexes and lookup paths together before choosing changes.
- [ ] Include Elasticsearch and Marmot in the same evaluation. Verify deployed roles and supported integration before proposing or implementing any change.

- [ ] TASK-317 follow-up after the core platform is running. Add a review mode that evaluates a narrative timeline or Timesketch story against its original sources. Reuse specialist and inference signals where appropriate. Show source-linked support, contradictions, missing context, and repeated conduct across events for owner review.

- [ ] TASK-330 / TASK-315 / TASK-316 owner clarification, Dec 21. AI chats supply extracted claims. Use message discourse, behavior and sentiment classifications to locate messages relevant to those claims, without automatically extracting claims from human messages. Tracking of possible inconsistencies still needs design review.
- [ ] Owner wants events, schedules and places extracted from messages. Distinguish a place mentioned from a visit and a scheduled event from one that occurred. Check existing event and place paths before implementation.
- [ ] Owner clarified message NER and events. Capture who is with whom, stays, destinations, trips, work presence, shifts and timing from the original words and surrounding turns. Preserve attribution. No automatic abstract claim extraction.
- [ ] Owner reopened timing of automatic staging. Expand beyond examples. Critical comparison of attributed accounts of activity, companions, times and places against original GPS observations, with device identity, accuracy and gaps retained. Check incompatible accounts before evaluating possible deception or gaslighting.
- [ ] Whole-chat performance after existing work. Owner correction. Test five active windows total across all files. Reuse verified source data within each window, preserve pass order, and verify the source before saving. Address measured shared worker queue waits and verify complete source coverage and safe replay.
- [ ] Analysis reader. Use persistent connections and the private RPC path. Eliminate repeated HTTP opens between analysis passes. No additional signing or encryption layer.
- [ ] Reader target 200 ms. Measure actual text delivery including all source lookups, separating first and repeat reads from model processing.
