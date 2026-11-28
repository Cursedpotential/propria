# U16 - Probata — Neo4j graph and entity explorer

Read [COMMON-BRIEF.md](COMMON-BRIEF.md) in full before work. Implement a bounded working increment, not another speculative plan.

## Ownership

Broad Neo4j/DozerDB lane read/projection adapters and graph/entity/relationship exploration components. Surreal transfer/view U17; extractor internals separate.

## Existing implementation to reconcile

- `modules/Probata/probata/server/vendored/semantica/semantica/graph_store/neo4j_store.py`
- `modules/Probata/probata/modules/workbench/web/src/components/entities/entities-panel.tsx`
- `modules/Probata/probata/modules/workbench/web/src/components/entities/entity-card.tsx`
- `_worktrees/extracted-package-web-20261012`

## Functional deliverable

Reconcile independent Semantica and SAT-RAG graph lanes and build bounded source-linked entity/edge exploration with an accessible relationship list and plain-English explanations. Show extractor/version, assertion status, exact support, conflicting claims and graph coverage. Reuse existing renderer first; evaluate D3 or a compatible donor only for a missing capability. No Kuzu/new graph store and no Graphiti resurrection. U13 is only the first integration fixture; preserve actual extractor-to-lane mappings and support applicable outputs from the other extractors without inventing a one-to-one mapping.

## Required proof

Controlled entities/edges from two extractor lanes; source click, node/edge filter, bounded paging/neighborhood expansion, missing lane clear, contradictory assertions preserved, mixed AI/human assertion provenance, selecting exact subset for U17 without writes on read.

Acceptance: A06, A18, A20, A27, A32, A33, A39. Dependencies: U01, U10, U13.
Dependencies permit independent repairs and fixture work; do not invent another task's contract or report fixtures as integrated.

## Donors and preserved tools

- Neo4j/DozerDB
- Independent Semantica and SAT-RAG lanes
- Existing entity and relationship components
- D002: KaifAhmad1/RAGHub - Reference only in this stage. https://github.com/KaifAhmad1/RAGHub
- D003: vitali87/code-graph-rag - Reference only in this stage. https://github.com/vitali87/code-graph-rag
- D005: kuzudb/kuzu - Reference only in this stage. https://github.com/kuzudb/kuzu
- D026: FusionCharts Suite - Bounded visualization candidate. https://www.fusioncharts.com/
- D027: D3.js - Bounded visualization candidate. 
- D028: Chart.js - Bounded visualization candidate. 
- D029: Taucharts - Bounded visualization candidate. 
- D034: Recharts - Bounded visualization candidate. 
- D036: Highcharts - Bounded visualization candidate. 
- D037: Chartkick - Bounded visualization candidate. 
- D041: ApexCharts - Bounded visualization candidate. https://apexcharts.com/
- D042: CanvasJS - Retained reference; fit pending. https://canvasjs.com/
- D043: Container-Aware Plotly Chart - Bounded visualization candidate. 
- D049: apexcharts.js - Retained reference; use only for a demonstrated viewer/interaction gap. https://freefrontend.com/apexcharts-js/
- D050: chart.js - Retained reference; use only for a demonstrated viewer/interaction gap. https://freefrontend.com/chart-js/
- D051: d3.js - Retained reference; use only for a demonstrated viewer/interaction gap. https://freefrontend.com/d3-js/

Record provenance and adoption/rejection for each assigned donor. Reference rows need no installation.

Worktree slug: `wb-neo4j-explorer-20261020`. Shared packet: `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/`.

## Explicit midpoint-review approval - 24 October, 12:33 EDT

Owner approval independently read back from https://github.com/Cursedpotential/propria/issues/12#issuecomment-6386620093 (comment6386620093, Cursedpotential). A39/A40 conflict reconciliation belongs inside midpoint collection review/processing. The first usable slice starts from an explicitly selected registered logical collection/unit, compares separate source-grounded accounts with divergent dates/places/people, preserves all original versions/native passages/relative phrases and AI-retelling independence, and supports unresolved alternatives plus link/split/correction/reversible working interpretation with durable source-anchored readback. Do not assume similar statements describe the same event or count repeated AI accounts as independent corroboration. Preserve plans versus outcomes, unknown precision, stale dependent projections and as-lived/hindsight separation. Broad uncertainty-preserving Neo4j retention precedes review; later Surreal inclusion remains explicitly selected. No blanket manual extraction approval or real-case writes. Parent remains sole coordinated release owner; each independently usable increment needs exact deployed SHA and actual targeted browser/source-return proof.
