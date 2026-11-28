# F0 source ownership and concurrent changes

Research: `/root/historical_inspiration`. Persisted by Codex · GPT-6.1 Sol · 2026-11-16.

Checked source: isolated `_worktrees/codex-frontend-20261116`, commit `534855f852068b2f69e3024d6475975669621d4e`. Parent index receipt: `platform_bldr_query.py review --limit 20` on ovh-files, index `c88add8a8`, plugins `368560f18`, indexed 16:13:38Z,86,666 entries and442,973 edges. Index predates source; direct source inspection governs.

Codex owns frontend wiring in F0–F4 order; Claude owns backend gaps and all deployments. Engram `conv_ijQJ3txhfp5dMcu3t5Sov`,14–17 was read for this increment. Historical Git authors do not establish current chat ownership.

## Rendering ownership

Paths below are under `modules/Probata/probata/modules/workbench/web/src/`. There are12 overview cards. Context and Document are additional expanded destinations, not additional overview cards. `app/unit-workspace/page.tsx:58` defines cards, line77 inserts Context into the rail, line230 renders overview, line261 begins expanded routing. `workspace-state.ts:19` resolves views; invalid native pins suppress legacy fallback and preserve source/generation identity.

| Surface / URL view | Compact renderer | Expanded renderer and boundary |
|---|---|---|
| Sources / units | `ContainerSummary`, or legacy `SourcesSummary`; `workspace-summary.tsx:403`, `container-summary.tsx:116` | `page.tsx:48` composes `SourcesModule`, `CatalogMode`, `IntakeMode`; preserve membership/placement and Sources lane |
| Metadata / metadata | `MetadataSummary`, native summary or retained-container summary | `page.tsx:265` sends containers to `RetainedContainerContext`; later `ContextSourceMetadataCard` edits annotations, not P1 |
| Provenance / provenance | `ProvenanceSummary`, native or retained summary | Retained-container first; otherwise `page.tsx:284` source/membership fields and exact-original link |
| Messages / messages | `ReaderSummary(domain=messages)` | `ContextMessageReader`, `SourceMessagePreview` or `UnitIntakeWorkspace`, selected by source type/pins |
| Agent Chat / chat | Live `AgentChat` | One controller and movable surface; `page.tsx:254`, `agent-chat.tsx:221`, `agent-chat-controller.tsx:171` |
| Knowledge Processing / knowledge | `KnowledgeSummary` | `page.tsx:307` Proposed/Completed; Proposed unavailable at this revision; Completed `WorkspaceChunkReader` or Intake datasets. `chunk-reader.tsx:13` uses actual RAGFlow `ChunkResults` |
| Timeline / timeline | `TimelineSummary` or retained candidate counts | Retained-container first, otherwise not-connected fallback at `page.tsx:314`; no Timesketch workspace mounted |
| GPS Location Data / geo | `GeoSummary` | `GeoModule`, `geo/geo-module.tsx:175`; its component/state contract governs |
| Graph Relationships / graph | `GraphSummary`, `relationship-graph.tsx` | `GraphModule`, `graph-module.tsx:28`, AntV G6; renderer presence does not prove complete backend wiring |
| Claims & Knowledge / claims | `ClaimsSummary` or retained source-account/assertion counts | Retained-container first, otherwise fallback; no new P3 review mounted |
| Activity & Workflow / process | `WorkflowSummary` or retained stages | Retained stages first, otherwise `UnitProcessProgress`, `components/units/unit-process-progress.tsx:14` |
| Audio & Video / media | `MediaSummary` | Common not-connected fallback; no dedicated media workspace |
| Expanded Context / context | No overview card | Retained context, `NativeChatGPTViewer` or `ContextMessageReader`; exact work/source links in `lib/intermediate-client.ts:39` |
| Expanded Document / reader | No overview card | Non-messaging/non-AI selection resolves document, `ContextMessageReader`, `ContextOriginalPreview`; not a complete Retab/Extend implementation |

## Last three path commits

Command: `git log -3 --date=short --format="%h|%an|%ad|%s" -- <path>`. CP=Cursedpotential, MS=Matt Salem, CL=Claude. Dates November2026. Fewer entries mean fewer returned path commits. Workspace filenames are relative to `src/app/unit-workspace/`; component/lib paths are identified in the rendering table or below.

| File | Most recent commits, newest first |
|---|---|
| page.tsx | 9c4c9597f CP11-14;25fada800 CP11-14;fef38f8c2 CP11-14 |
| workspace-summary.tsx | fef38f8c2 CP11-14;c05d557c8 CP11-10;97f2c0379 CP11-09 |
| workspace-state.ts | 4c0bada14 CP11-13;20b407520 CP11-05 |
| container-summary.tsx | f8490399e CP11-09;fff806fb0 CP11-09;97f2c0379 CP11-09 |
| retained-context.tsx | 9c4c9597f CP11-14;25fada800 CP11-14;fef38f8c2 CP11-14 |
| sources-shell.tsx | ba3d5d9d5 CP11-12;97f2c0379 CP11-09;11fd9e0a7 CP11-05 |
| catalog-mode.tsx | 300f5c699 CP11-13;51af561a3 CP11-04;fa8f497ba CP11-04 |
| intake-mode.tsx | ba3d5d9d5 CP11-12;fff806fb0 CP11-09;97f2c0379 CP11-09 |
| context-source-metadata.tsx | 5db9f08c6 CP11-10;b052ec0b6 CP11-05;9878bdd69 CP11-05 |
| context-message-reader.tsx | 25fada800 CP11-14;fef38f8c2 CP11-14;5db9f08c6 CP11-10 |
| context-original-preview.tsx | 5db9f08c6 CP11-10;b052ec0b6 CP11-05 |
| source-message-preview.tsx | 5db9f08c6 CP11-10;f291dce68 CP11-05;e237240ef CP10-28 |
| native-chatgpt-panel.tsx | 5db9f08c6 CP11-10;e0863f95a CP11-05;b97368807 CP11-05 |
| agent-chat.tsx | 667629437 CP11-14;5362382ec CP11-14;4c0bada14 CP11-13 |
| agent-chat-controller.tsx | 5362382ec CP11-14 |
| chunk-reader.tsx | 492ffe2d7 MS11-04;5b104242f CP10-30;05e66e2a1 CP10-30 |
| chunk-data.ts | 05e66e2a1 CP10-30 |
| unit-intake-workspace.tsx | 5db9f08c6 CP11-10;492ffe2d7 MS11-04;80f5644ea CL10-31 |
| unit-process-progress.tsx | c9788eb19 CP11-05;51af561a3 CP11-04;492ffe2d7 MS11-04 |
| relationship-graph.tsx | 7ab80cc27 CP11-05 |
| graph-module.tsx | de33f9fda CP11-05 |
| geo-module.tsx | 2cc740770 MS11-13;b91e5e59c MS11-13;d4c0120fb MS11-13 |
| intermediate-client.ts | 25fada800 CP11-14;fef38f8c2 CP11-14 |
| context-reader-client.ts | 6dac4983e CP11-05;9878bdd69 CP11-04;492ffe2d7 MS11-04 |
| review/context-review.tsx | 5db9f08c6 CP11-10;51b422233 CP09-26 |
| review/ai-candidate-review.tsx | 5db9f08c6 CP11-10;b5b654df6 MS10-16 |
| context-package-client.ts;context-package-review.ts | Each37990e7fa CP10-22 |
| review-overlays-client.ts | 51b422233 CP09-26 |

Agent Chat's local contract permits its compact composer/replies/model/history controls and preserves one controller across expansion. This does not extend mutation scope to other compact cards. Geo's local contract distinguishes persisted report runs, session analysis results and local form/camera state. Preserve that lane.

Metadata's source annotation editor must not be relabeled P1. Knowledge Proposed already exists as view state; it needs Claude's plan/readback contract. Existing review/overlay components do not establish E1 wiring.

At18:15:08Z, shared-checkout scoped `git status` returned zero entries for `unit-workspace/`, `components/review/`, and `lib/`. No changes were taken over, edited, staged or committed by this child. Source/history inspection only; parent owns runtime proof.
