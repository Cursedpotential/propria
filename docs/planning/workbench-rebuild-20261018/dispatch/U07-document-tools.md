# U07 - Probata — document extraction and source comparison

Read [COMMON-BRIEF.md](COMMON-BRIEF.md) in full before work. Implement a bounded working increment, not another speculative plan.

## Ownership

Non-conversation document parser/extractor adapters and document/table result viewer. Existing Docling/Unstructured/MarkItDown tools preserved; excludes entity extractors and AI exports.

## Existing implementation to reconcile

- `modules/Probata/probata/server/tools`
- `_worktrees/extracted-package-web-20261012`
- `docs/planning/workbench-rebuild-20261018/REBUILD-PLAN.md`

## Functional deliverable

Find current document tools and native viewers first. Make choosing a supported parser, bounded preview, original-versus-extracted comparison, tables/pages, full output artifacts and gap correction usable. Evaluate xberg only against a demonstrated unsupported format. Resolve goin18 repository/license before code reuse; preserve its useful non-persisting offset preview idea through existing APIs.

## Required proof

Synthetic PDF/HTML/table document with page/offset links, failed/partial OCR visible, full work not summary, explicit parser choice and per-tool receipt, repeated preview no writes. No new orchestration inside parsers.

Acceptance: A05, A16, A24, A26, A27, A30. Dependencies: U01, U04, U10.
Dependencies permit independent repairs and fixture work; do not invent another task's contract or report fixtures as integrated.

## Donors and preserved tools

- Existing document preview and bounded parser registry
- D006: xberg-io/xberg - Evaluate adapter for demonstrated format gaps. https://github.com/xberg-io/xberg
- D115: Docling - Reuse existing bounded tool before writing another parser. 
- D116: Unstructured - Reuse existing bounded tool before writing another parser. 
- D118: MarkItDown - Reuse existing bounded conversion tool. 
- D122: goin18 - Specific pattern recovered; exact repository/commit/license still unresolved. 

Record provenance and adoption/rejection for each assigned donor. Reference rows need no installation.

Worktree slug: `wb-document-tools-20261020`. Shared packet: `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/`.
