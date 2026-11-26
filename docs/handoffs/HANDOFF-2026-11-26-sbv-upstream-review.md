# SBV upstream review, 2026-11-26

- **DEAD:** Treating one backup file as one phone number. A file can contain messages from several numbers or periods.
- **PIVOTED:** Keep original preview bounded and use the retained generation for the selected conversation. Remove the viewer's need to load every record before rendering.
- **RULINGS:** Keep source files whole, use the existing workflow, and preserve exact source links. Preview should return the first page while preparation continues. Only owner-selected conversations go to Analysis. No Brain, new checks, file deletion or Messenger schema apply.
- **UNCOMMITTED:** No application changes were made during the source review.
- **BLOCKED ON OWNER:** If the review needs a source-holder label, Katrina was given as an example and is also the conversation sought. The example does not establish the source holder.

## Comparison

The shared ancestor is `ddf6a37a7d77717793f6150cebf9341964968f5e`. [Upstream main at `69c37a255c`](https://github.com/lowcarbdev/sbv/commit/69c37a255c70e96bc5b49f6b677c69b3e8238f97) is 47 commits ahead of that point and changes 41 files. The Propria subtree at `68be109c3d229bb09767c314c429b85fc4d81372` changes 107 files from the same ancestor. Thirty paths were changed on both sides. The counts include tests, build files and documentation. The fork's `UPSTREAM.md` describes the original custody change and predates this integration.

| Area | Finding and source |
|---|---|
| Multiple numbers | Upstream uses each message's addresses, direction and sender role and groups conversations by normalized address. The fork still calls the same MMS conversion. The Propria viewer uses a service-wide own-number list, then the selection API and worker demand exactly one value and bind it to `device.line`. The restriction lives in the integration. [Upstream MMS converter](https://github.com/lowcarbdev/sbv/blob/69c37a255c70e96bc5b49f6b677c69b3e8238f97/internal/parser.go#L191-L280). Fork: `internal/sms_xml_importer.go:745`, `internal/intakeview/client.go:94`, `server/review/sbv_selection_routes.py:41`, `server/review/sbv_selection_routes.py:413`, `server/temporal/package_selected_messages.py:187`. |
| Adjusted identities | The projection substitutes `device.line` where a source-side number is missing and excludes that one line from counterpart calculation. Lifting the route limit alone leaves that behavior. An actual source-provided number remains on the original record. `server/temporal/selected_sms_projection.surql:5`, `:34`, `:72`. |
| Preview and opening a thread | The original-file preview already has a Go first-page reader that stops on a row or byte limit. The pinned SBV route calls the retained records API in 500-record pages and continues to exhaustion before grouping, caching and returning any conversation. In contrast, upstream queries an indexed store for conversation summaries and message pages. [Upstream conversation query](https://github.com/lowcarbdev/sbv/blob/69c37a255c70e96bc5b49f6b677c69b3e8238f97/internal/database.go#L511-L567). Propria: `modules/engine/sbvsummary/firstpage.go:91`, `modules/engine/sourcepreview/workflow.go:83`, fork `internal/intakeview/generation.go:126`. |
| Group labels | The pinned route builds tilde-delimited keys, while the existing list and thread labels format comma-separated groups. An unnamed pinned group can display multiple numbers as one. Fork `internal/intakeview/threadkey.go`, `frontend/src/components/ConversationList.jsx:19`, `frontend/src/components/MessageThread.jsx:410`. |
| Missing controls | The pinned viewer hides Calls, Search, Activity and Summary and refuses pinned requests for those routes. Date filtering and message and attachment views are present. The separate Workbench call preview does not restore the pinned SBV Calls tab. Fork `frontend/src/App.jsx:396`, `internal/intakeview/handlers.go:40`, `main.go:126`. |
| Preserve | Keep the source-native attributes and MMS parts, original object version and source positions, and the distinction between an attachment payload and a payload absent from the export. These are used for exact source readback. |

Paths beginning with `server/` or `modules/` are relative to `modules/Probata/probata/`. Fork paths are relative to its `modules/forks/sbv/` subtree.

## Preview behavior to restore

Return the first bounded page as soon as it is ready. In the raw XML path, keep SBV's single sequential decoder and stream a bounded response. If a second page is needed, use the saved cursor and keep at most one page ahead. For the retained generation, fetch the requested conversation or exact source record directly, return the first page to the viewer, then prepare one next page in the background. Opening a preview must never page through all messages or wait for complete processing. Attachments load on demand. Keep user-visible labels to person, device type and an optional indication that additional numbers were found. Per-message source addresses remain separate from the display label.

The last live verification of this file shows P1 revision 2 and 9,841 verified records. The exact reader refused the still-unpublished draft and Messages had no rows. The upstream audit is source-verified. The preview changes and Katrina's selection are still pending. [Metadata retry receipt](HANDOFF-2026-11-24-sms-fresh-run-attachment-blocker.md#live-metadata-retry-on-2026-11-25).

## Cache

Coolify lists the existing Dragonfly application as healthy. The repo configuration is `deploy/dragonfly/docker-compose.yml`. The SBV adapter currently caches up to four full generations in process memory for five minutes. A cold miss calls `load(context.WithoutCancel(...))`, so closing the preview also fails to stop the full-generation read. Use Dragonfly for conversation summaries, bounded pages and prepared next pages if SBV can reach the existing deployment. Bind those entries to the authorized viewer scope and exact source version, generation, thread and cursor. The retained records remain the source of those pages. No SBV connection to Dragonfly was tested or configured during the review.

The current original preview already stops after at most 50 rows or its byte budget and accepts only page one. A second raw page needs continuation support; the first-page endpoint cannot do that today. For a processed backup, the retained data is the place to serve later pages without reopening the XML.

## Owner clarification on the file view

The initial view is a directory of threads and other parties, with counts. It needs no message bodies. The existing processing pass is where the metadata directory can be built. Opening the directory reads metadata alone and does not scan the original. Selecting a thread loads its first content page. **Read file** opens the original XML version as a readable, source-order view, starting with a bounded page. Fetch attachments only on request. Preparing at most one next page starts after the reader opens. Cache directory rows and cursors first; any cached content pages stay scoped to that exact source and reader. The live run is still at P1 revision 2 (9,841 messages, 108 conversation groups).

Matt confirmed Workbench should show the directory and **Read file** should open the actual SBV viewer. Unit and occurrence IDs are link coordinates. User-facing labels should be filenames, people and counts. Matt also corrected the SMS design to avoid a cryptographic hash for every message and handle row-level deduplication in the database at ingest if needed. The existing S5 SMS schema uses a required `record_sha256` and puts it into raw and adjusted IDs. That is a stored identity change, separate from filenames, preview and exact links. Do not apply schema changes silently.

## Implementation and verification

- `ba9b76ad1` defers Workbench message preview until requested, replaces the SBV technical banner with the filename and counts, and formats both upstream and retained group-address labels.
- `a9c2ac317` and `9d51c9981` separate the directory from content. SBV reads a metadata-only projection for thread lists. Opening a conversation reads a bounded page by exact stored positions. Workbench's **Read file** action opens SBV. The metadata page contains no message bodies. The message page excludes embedded raw XML, and the original still opens by source version and record position.
- The Go reader and both changed Intake Python files compiled. The SBV and Workbench web production builds passed on the VPS devbox. In live Intake, the exact directory projection returned three metadata-only records from this backup. Direct lookup reopened stored positions 1 and 3. An outer projection checked that inline original XML was omitted without returning message text to the probe.
- Coolify automatic approval review rejected the attempted Platform API and tool-runtime rollouts because they can restart shared services. Check-only found no configured guards for either app and made no deployment. Explicit approval for these named rollouts is pending. Apply the Platform API release before SBV so the directory response exists when the viewer activates. Verify the live Workbench click and SBV page afterward.
- This code reuses the existing in-process directory cache. Shared Dragonfly integration, the single-line selection/writer contract and the current hash-based Analysis row IDs remain pending. No selected Katrina conversation or Messages source link was verified live.

## Multiple device-side numbers

The raw XML and retained MMS records already preserve their respective address roles. P1 and the SBV directory now share one role reader and retain all distinct device-side numbers observed in the backup. SBV groups threads with those numbers and sends the same array to the selection API. Analysis uses the array when excluding the device's numbers from counterpart lists. Explicit original addresses remain on each message. The registered primary remains the existing fallback for an address the export leaves blank and is never chosen by array position. No schema migration or raw-record rewrite is part of this change.

Read-only checks on the real backup found the earlier device-side line ending in 5467 at ordinal 1800 and the later line ending in 2840 at ordinal 9841. The engine and SBV reader Go packages and the changed Python files compiled, and the Workbench build passed on the VPS. Deployment approval is still pending, and the real backup's new P1 display and selected Katrina thread remain unverified in the live interface.
