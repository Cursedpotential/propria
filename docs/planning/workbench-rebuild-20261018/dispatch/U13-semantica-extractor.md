# U13 - Probata — Semantica entity and event extractor

Read [COMMON-BRIEF.md](COMMON-BRIEF.md) in full before work. Implement a bounded working increment, not another speculative plan.

## Ownership

Semantica entity/event adapter and focused tests; vendored library only for proven defect. Shared registration U01; broad graph sink/view U16. The vendored semantica/graph_store/neo4j_store.py and graph store modules belong exclusively to U16; propose a patch if needed.

## Existing implementation to reconcile

- `modules/Probata/probata/server/tools/extractors/entity_events/semantica_extractor.py`
- `modules/Probata/probata/server/vendored/semantica`
- `modules/Probata/probata/server/tools/extractors/entity_events/pages.py`

## Functional deliverable

Make the existing independent Semantica tool consume retained AI spans without PG message normalization and preserve normalized human support. Keep pattern coverage/failures separate from Kimi/LangExtract, output exact native support, entity/event/edge attribution and explicit unsupported families. Preserve its independent graph lane.

## Required proof

Controlled raw AI and human fixtures, offset grounding, pattern limitation visibility, per-tool coverage, conflicting assertions unmerged, independent retry/failure, no change to other extractor output.

Acceptance: A05, A06, A20, A27, A31, A32, A38. Dependencies: U01, U03.
Dependencies permit independent repairs and fixture work; do not invent another task's contract or report fixtures as integrated.

## Donors and preserved tools

- Existing Semantica lane and approved graph template
- D125: Semantica - Existing tool to preserve; not a newly selected replacement. 

Record provenance and adoption/rejection for each assigned donor. Reference rows need no installation.

Worktree slug: `wb-semantica-extractor-20261020`. Shared packet: `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/`.
