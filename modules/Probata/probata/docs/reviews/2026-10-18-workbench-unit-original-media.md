# Workbench unit originals and attachment integration — implementation receipt

Byline: ChatGPT, 2026-10-18. Owner instruction: continue the approved Workbench rebuild. This receipt describes implemented source and tests, not a production deployment or verified access to the owner's actual export.

## Exact checkpoint

- Pull request: [PR #17](https://github.com/Cursedpotential/propria/pull/17), still draft and unmerged at this checkpoint.
- Branch: `codex/workbench-unit-workspace-20261017`.
- Code commit: [`777bfa17ef8cf4413ee8dee8b81afaf15a18e77b`](https://github.com/Cursedpotential/propria/commit/777bfa17ef8cf4413ee8dee8b81afaf15a18e77b).
- Previous code checkpoint: `7705a0b45262eb3501a7733de1c9c737bbe44e75`.
- Target integration base: `7eb2981bfb72b2f1341c56aad14a4d6052878769`; divergent `main` and unrelated PR #16 were not merged or overwritten.
- The complete rebuild remains tracked in [the existing execution tracker](../handoffs/WORKBENCH-REBUILD-EXECUTION-2026-10-17.md). This is a receipt for WB-03/WB-04 progress, not a replacement roadmap.

## What now exists in the product code

**Original-file navigation is independent of imported-message coverage.** The unit workspace now lists actual original objects and child directories using the existing configured source roots and object-store listing adapter. A sibling JSON part can appear even if it has no registered import. Each entry retains its exact locator, provider size/ETag/date, and its separate import-registration association. Nested folders and provider pagination are usable without changing the selected conversation unit. Saved ancestor atomic marks are displayed where available; ordinary opening does not create a preservation rule or mark.

**Inline media is connected to SBV.** The existing `MessageBubble` now accepts a source-original attachment slot while preserving its existing derived-media behavior and attribution. Images expand, audio/video use native playback controls, and other files open through the existing original-file reader. Media failure does not remove the message. Metadata expands within the media card, including native attachment fields, raw-record/source anchors and current provider readback.

**Media & files is a working representation.** A separate gallery reads retained references across the whole selected unit/member generation set, not just currently loaded chat messages. It is explicitly independent of the message text search. Choosing an attachment's source message opens its exact PG inspector. The original-folder browser also appears in this view. Source, member, selected record and original folder remain in route state. This does not yet establish full scroll restoration or seeking to an unloaded message.

## Integration, not a new parser or storage system

The Facebook ELT already retains attachment URIs, names and MIME types in raw native fields. The generic message normalizer does not reproduce all those fields in its normalized body. The new adapter therefore reads the existing `context.normalization_lineage` link to `context.raw_record_identity`, matching both normalized record and normalization generation and retaining the source version/matter boundary. It supports the native attachment array and the older metadata-array representation as alternatives, not duplicate files.

The reference resolver keeps full object paths and raw occurrence identities. It understands member-relative and Facebook-export-relative locations, including `your_facebook_activity/messages/`, without searching by basename, silently switching buckets, or collapsing distinct raw occurrences. External URLs and unresolvable references stay visible as unresolved; a provider failure is not reported as proof a file is missing.

Actual original bytes use the existing `/api/proffer/source-content` route. The adapter obtains the expected byte length, ETag and available provider version from a HEAD read and uses the existing source inspection descriptor. No hashing gate, new parser, media store, copy job, full-corpus scan, extraction or embedding is introduced by browsing.

**Version limitation:** this pins the current original for this read. It does not prove equality with the bytes used in an old ingestion, restore old storage aliases, or recover an absent original. That distinction is exposed in the descriptor and expanded metadata.

## Owning implementation paths

Paths below are relative to `modules/Probata/probata/modules/workbench/`:

- `api/app/types/unit_assets.py`: pure, exact reference/occurrence projection.
- `api/app/repo/imported_unit_assets_pg.py`: page-bound inline and whole-unit gallery raw-lineage reads.
- `api/app/service/imported_unit_files.py`: original-file listing, existing ancestor marks and source-reader descriptors.
- `api/app/service/imported_unit_assets.py`: message attachments, scoped gallery and attachment-to-original resolution.
- `api/app/runtime/imported_unit_assets.py`, `api/app/runtime/imported_units.py`: read-only unit routes and media-enriched message pages.
- `web/src/lib/unit-assets-client.ts`, `unit-workspace-types.ts`: typed same-origin reads and occurrence metadata.
- `web/src/components/read/unit-asset-preview.tsx`, `unit-assets-panel.tsx`, `unit-workspace.tsx`: lazy original playback, expansion, gallery and original navigation.
- `web/src/components/sbv/message-bubble.tsx`: existing SBV donor plus original-media slot; existing notices retained.

Routes added under `/api/imported/sources/{source_id}/unit`: `files`, `file-preview`, `attachments`, and `records/{record_id}/attachments/{attachment_id}`. Existing `messages` now returns attachment descriptors. All are read-only; merely viewing does not start processing or modify source/identity records.

## Verified CI result

[GitHub Actions run 39099262781](https://github.com/Cursedpotential/propria/actions/runs/39099262781) built code head `777bfa17ef8cf4413ee8dee8b81afaf15a18e77b` against the PR's integration base. The synthetic merge revision was `5ca1e3fa8eec0ee4095c45ccd30d5e3a618a3edd`.

| Check | Observed outcome |
|---|---|
| Web lint | Passed; 24 existing React-refresh warnings, zero errors. |
| TypeScript and Vite production build | Passed; existing large-bundle warning remains. |
| Browser-free frontend tests | **222 passed, 4 opt-in browser tests skipped, zero failures**; 226 total. |
| Storybook build | Passed. |
| Full API suite | **970 passed, 2 skipped, 2 failed**. All 34 newly added attachment/original-file tests passed. |

API job: `117591977668`. Web job: `117591977838`. Both job logs were read; results are not inferred from a green PR summary. CI used Python 3.12 and Node 22.

The two API failures remain the inherited `tests/test_structure.py` checks. The log identifies repo-to-service imports in `app/repo/analysis_walks.py` and `app/repo/analysis_artifacts.py`, plus oversized `app/repo/object_store_client.py` (317 lines), `app/service/source_inspection.py` (374), `app/runtime/proffer.py` (347), and `app/types/proffer.py` (352). These files were not altered by this attachment integration, and no tests were disabled to hide them.

Synthetic tests cover export-relative paths, same-name isolation, retained occurrences and metadata, missing/provider-error distinctions, unimported siblings, folder and gallery pagination, generation changes, original-reader version pins, media element controls, source scope and selection continuity. They do not execute the SQL against the production schema or verify browser playback against a real object store.

## Remaining verification and work

The original-file listing is live-source-backed **code**, not an inventory actually run against the owner's export in this development turn. It does not automatically parse the unimported JSON files into the conversation. A complete native/catalog unit manifest, archive-member and relocated-source reconciliation, arbitrary/nested unit editing and source-wide completeness accounting remain open.

Actual playback for the owner's files, the deployed reader's PostgreSQL grants/schema compatibility, real SQL results and the connected VPS browser journey remain unverified. Raw fields absent from old ingestions cannot be recreated by this viewer. Documents currently open through the original reader; Retab/Extend document/OCR review, richer Facebook replies/reactions/edits, and full raw-versus-normalized comparison remain separate unfinished work.

No source/case mutation, migration, graph projection, processing/embedding job, deployment or production browser action occurred. The desktop connection did not respond, so this continuation was committed via the GitHub connection and tested in GitHub CI. The earlier desktop worktree may be behind this branch; check its working state and concurrent edits before updating it. No unattended agent is running or promised.
