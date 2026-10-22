# U09 - Probata — context search and Weaviate inspection

Read [COMMON-BRIEF.md](COMMON-BRIEF.md) in full before work. Implement a bounded working increment, not another speculative plan.

## Ownership

Context chunking/retrieval adapters, Weaviate inspection and search result/source-opening UI. Does not own raw master generation or broad graph queries.

## Existing implementation to reconcile

- `_worktrees/ai-chat-topic-chunks-20261002`
- `_worktrees/ai-scoped-retrieval-20261007`
- `_worktrees/ai-chat-human-search-20261007`
- `_worktrees/ai-segment-20261016`

## Functional deliverable

Reconcile existing Chonkie topic chunks and direct Weaviate AI search; adapt Weavit/turbopuffer inspection patterns without adding stores. Render readable snippets with source/version/branch/span links, corpus filters, paging and exact result opening. Find in messages must expose a reviewable query and link independent human sources. Use existing index; no reindex of real corpus. Export a source-locator/open callback contract usable by U04; do not depend on U04 implementation to finish search.

## Required proof

Controlled direct AI indexing adapter without PG body, partial extraction still searchable, correct corpus/type filters, phrase opens exact master turn, changed master invalidates only affected chunks, duplicate representations not duplicate search hits. Preserve distinct repeated turns.

Acceptance: A02, A03, A07, A25, A27, A48, A49. Dependencies: U03.
Dependencies permit independent repairs and fixture work; do not invent another task's contract or report fixtures as integrated.

## Donors and preserved tools

- Chonkie
- Weaviate
- Existing retained-source search
- AI segment worktree
- D001: speedyk-005/chunklet-py - Comparison/reference; preserve selected Chonkie path. https://github.com/speedyk-005/chunklet-py
- D007: Weavit UI - Adapt record-inspection patterns. https://xenoraai.github.io/weavit-ui/
- D008: MrPeker/turbopuffer-gui - Adapt record-inspection patterns. https://github.com/MrPeker/turbopuffer-gui

Record provenance and adoption/rejection for each assigned donor. Reference rows need no installation.

Worktree slug: `wb-context-search-20261020`. Shared packet: `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/`.
