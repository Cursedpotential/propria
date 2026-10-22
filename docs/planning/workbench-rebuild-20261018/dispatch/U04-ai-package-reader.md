# U04 - Probata — AI conversation and complete result reader

Read [COMMON-BRIEF.md](COMMON-BRIEF.md) in full before work. Implement a bounded working increment, not another speculative plan.

## Ownership

AI-specific reader and package-review host composition; context-package workspace/grid/item-editor host in retained web worktree and corresponding package read APIs. Other type readers are child adapters, U10 owns mutations.

## Existing implementation to reconcile

- `_worktrees/extracted-package-web-20261012`
- `_worktrees/backend-package-review-20261012`
- `_worktrees/ai-chat-human-search-20261007`
- `_worktrees/ai-native-review-20261006`

## Functional deliverable

Render raw ordered AI turns, branch choice, tool activity, full generated works, files and missing/unsupported segments. Provide Original/Results/Files/People/Properties with exact source opening and export-contribution comparison. Integrate U10 marks and U09 Find in messages through adapters. Readers must render a retained raw source while extraction is partial and must not require normalized AI generation records. Own the three-extractor selector, bounded Run action, per-tool result/coverage comparison and retry of only failed tools, using U01 contracts. Its raw reader works before search or extraction is complete; U09 supplies the source-opening/search interface.

## Required proof

Open synthetic multi-branch chat and complete generated document, follow tool/attachment/source links, return to previous position, show partial coverage, save a controlled annotation through existing writer and reopen, narrow phone and keyboard path. No processing on open.

Acceptance: A01, A04, A05, A07, A11, A23, A24, A47, A49. Dependencies: U03, U10, U18.
Dependencies permit independent repairs and fixture work; do not invent another task's contract or report fixtures as integrated.

## Donors and preserved tools

- Existing package review components
- Existing source preview
- RAGFlow source/result inspection patterns
- D105: react-resizable-panels - Retain compatible existing component. 
- D106: RAGFlow - Adapt inspection interaction after pin/license review. 

Record provenance and adoption/rejection for each assigned donor. Reference rows need no installation.

Worktree slug: `wb-ai-package-reader-20261020`. Shared packet: `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/`.

## Current owner correction — 21 October 08:07 EDT

Official provider JSON, Chrome/plugin HTML/Markdown/JSON and print/PDF representations can contribute to one complete AI conversation master. Same-format or ZIP integrity is not cross-format coverage. Preserve exact per-source contributions, unique native/visual content, repeated turns and uncertain matches; deduplicate verified overlap and attachment bytes without hiding permanent full-export copies inside the master. Read the cross-format correction in AI-EXPORT-CONSOLIDATION.md (package root) and dispatch/OWNER-CORRECTIONS-20261021.md. A45 and A51-A54 require the multi-format union, independent coverage, cold reopening and honest storage accounting. This is a requirement update, not a completed capability.
