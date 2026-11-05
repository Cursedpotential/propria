# Expanded Sources slice brief — 2026-11-05

Status: planned; no application edits in this reconciliation. Approved baseline 1.0.0-rc.1, digest c4fdec8d40f9ae5ce528da0752b0ce94f4a551ddafdde7847eea51b35c19609f. Read docs/design/workspace-system/APPROVAL.md first. Implementation permission does not establish deployment or final owner acceptance.

## User task and visual arrangement

Choose individual files and folders using checkboxes, inspect the selected row independently, then use the right pane to group included files, retain exclusions, and review intended relative destinations. A folder is an explicit selection scope, never automatically a container. Stage freezes a reviewable candidate; Accept commits durable membership metadata. Physical saving and movement remain a separate later operation.

Use the approved expanded Sources arrangement: Dremio-derived navigation at left, listing or exact-source preview in the center, organization and membership review at right. Keep action controls beside their affected selection; Stage/Accept belong at the end of the review pane. Compact cards remain read-only navigation owned by the shell lane. One shared module heading and return action; no extra nested workspace heading.

## Exact donor mapping

Dremio Apache-2.0 release 26.0.5, revision 799ccbda47e6f2e1bfacf1ccbded174e00d4150a, recorded in web/src/donors/dremio/UPSTREAM.json. Preserve LICENSE, NOTICE, upstream reference copies and existing adaptations.

- Navigation: resource-tree.tsx and tree-node.tsx from Tree/ResourceTree.jsx, TreeBrowser.jsx and TreeNode.jsx; retain expansion, sorting, search, keyboard behavior, paged loading and explicit checkbox selection.
- Listing: catalog-listing.tsx from CatalogListingView.tsx, MainInfo.jsx, MainInfoItemName.jsx and BrowseTable.jsx; retain sortable headers, filter, copy path, type icons, selection-independent row opening, loading/error/empty states.
- Breadcrumbs: bread-crumbs.tsx from BreadCrumbs.tsx; retain overflow, copy path and navigation landmark.
- Details: existing wiki.tsx and catalog-details-panel.tsx retain supported read-only metadata and source identity. Wiki/label writes stay absent until a real backend contract supports them.
- Organization and membership commands are Workbench-native adaptations, not functionality claimed to come from Dremio.

The donor CAPABILITIES.md contains historical semantics (folder-as-container, old marking routes and name-first restrictions). These are not current domain authority. The owner's explicit membership rule and approved kit supersede those portions. Do not revive the older selection tray merely because it is donor-adjacent.

## Current bindings and gaps

Existing typed membership client base is /api/studio/api. enumerate saves an explicit direct/recursive scope at /membership/enumerations; enumerationPage reads the saved pages; allEnumeration rejects incomplete or inconsistent page sets. create uses /containers to create an empty working container with no implied members. proposal reads /membership/proposals/{id}. membership/allMembership read /containers/{id}/membership with a pinned revision. accept, edit and reassign use the implemented client methods with expected revisions and retained request keys. Existing source code binds these methods; deployed availability is a separate check.

Stage currently retains the exact command locally; improve the review surface to show the frozen changes and target/base revision before Accept. An unknown acknowledgement retains the same request for retry. A confirmed conflict retains choices and requires explicit review; no silent rebase. Acceptance does not call the old move-first route.

Preview uses the existing source adapter. Head/Tail is available only where the backend returns matching window and byte-range metadata; unsupported responses produce an explicit error. Pages remains separately usable. Exact sources and versions stay attached to preview navigation.

The approved shared container sections are Originals, Extractions, Derived works and Processing history. Their unified output/catalog/index projection is not yet verified in this mapping. Do not synthesize zero counts or expose disconnected actions. Saved, cataloged and content-indexed states require actual receipts. Search-origin return context likewise needs the shared navigation interface, not an invented local protocol. Later Placement uses its own owner-controlled implementation and review.

## Owned paths and boundaries

Next application edits are limited to web/src/components/studio/assembly-browser.tsx, assembly-pane.tsx, use-studio-assembly.ts, intake-mode.tsx and scoped studio.css, with exact client changes only if required by verified contracts. Donor component changes require a recorded adaptation and preserved notices. Focused membership/navigation checks belong in owned smoke files.

Do not edit unit-workspace/page.tsx, workspace.css, compact-card registry, shared tokens, reader components, native ChatGPT processing, membership backend or placement backend. Sources shell header/return prop changes require the shell interface to be established before editing shared sources-shell.tsx.

## States and verification

Cover loading, empty, partial enumeration, stale membership, failed storage/read, unknown acknowledgement, rejected request and revision conflict separately. Preserve selected references and draft across supported module navigation and refresh; bind restored drafts to their target and revision. Keep preview focus separate from checked membership.

Use existing VPS only for build, lint, smoke, Storybook and browser checks. Verify a real complete selection -> Stage review -> Accept receipt -> reload journey and a real revision conflict after the membership service is available. Verify head/tail/page behavior, keyboard navigation, draft return and desktop widths. No new test infrastructure, no deployment, and no physical source movement are included in this brief.

## Verification already completed

The owner-authorized cf99e8891e505055 snapshot (636 files, 4,840,409 bytes) transferred to the existing ovh-files-ts devbox with all manifest entries matching. Build, lint and Storybook passed. Lint: 0 errors, 41 warnings. Smoke: 252 passed, 3 failed, 8 skipped; two CRLF donor hash mismatches and one prior composition assertion. Separate browser run: 4 passed, 0 failed, 4 blocked. Live membership enumeration returned 404; Stage/Accept/reload/conflict remain unverified. No real corpus membership or physical placement changed. See SOURCES-VPS-BUILD-2026-11-05.md.

## Open tasks

- [ ] Finish expanded donor composition and frozen Stage difference review under the approved shell.
- [ ] Establish shared navigation/return contract and preserve target/revision-bound drafts.
- [ ] Verify derived-workspace and catalog/index API bindings before exposing those sections.
- [ ] Complete real VPS membership journeys after coordinated backend availability.
- [ ] Resolve donor line-ending checks and shared composition assertion with their owners.
- [ ] Resolve Engram automatic redaction and Memsearch retrieval metadata-depth error; do not label incomplete readback as verbatim success.

