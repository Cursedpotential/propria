# U14 - Probata — LangExtract entity and event extractor

Read [COMMON-BRIEF.md](COMMON-BRIEF.md) in full before work. Implement a bounded working increment, not another speculative plan.

## Ownership

LangExtract entity/event adapter and focused tests. Shared registration U01; Go default extractor U12; no model-routing infrastructure rewrite.

## Existing implementation to reconcile

- `modules/Probata/probata/server/tools/extractors/entity_events/langextract_extractor.py`
- `modules/Probata/probata/server/tools/extractors/entity_events/pages.py`
- `modules/Probata/probata/server/tools/extractors/entity_events/__init__.py`

## Functional deliverable

Preserve the registered Google LangExtract tool and adapt retained AI sources with native locators and grounded spans. Confirm current model/Portkey route rather than propagate the dated direct-NIM comment. Keep separate per-tool results and disagreement; align approved entity/event/edge types and relative-time assertions.

## Required proof

Recorded/fake model output, source grounding and Unicode offsets, hallucinated unsupported span rejection, partial extraction coverage, model timeout and retry, AI-context classification. No paid model run.

Acceptance: A05, A06, A20, A27, A31, A32, A38, A40. Dependencies: U01, U03.
Dependencies permit independent repairs and fixture work; do not invent another task's contract or report fixtures as integrated.

## Donors and preserved tools

- Existing Google LangExtract wrapper
- Portkey
- Approved graph template
- D126: Google LangExtract - Existing tool to preserve; not a newly selected replacement. 

Record provenance and adoption/rejection for each assigned donor. Reference rows need no installation.

Worktree slug: `wb-langextract-extractor-20261020`. Shared packet: `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/`.
