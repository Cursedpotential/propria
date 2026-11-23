# Typed Analysis draft — 23 November 2026

Source baseline `543796da2fbf107db0f9807de183984bd7748e5f`. The original handoff, corrected graph plan 05/07 and the later owner decisions govern this additive set. The coverage audit holds the source-to-storage evidence for each type, link and artifact. The first three files applied from the owner-approved revision faeb57e29. The current file 04 is the corrected seed awaiting its own exact-byte approval. See [live apply receipt](../../../../receipts/2026-11-23-typed-analysis-apply.md). [Coverage](../ANALYSIS-TYPED-COVERAGE-20261123.md) · [Held candidate contract](HELD-CANDIDATE-CONTRACT.md)

## Exact files for review

| File | Target | SHA-256 |
| --- | --- | --- |
| [2026-11-23-01-reference-works-and-definitions.surql](2026-11-23-01-reference-works-and-definitions.surql) | `reference/case` | `144b319320c40a97838129406b84f15f22c53eee89b75d37a88b8ca98081fead` |
| [2026-11-23-02-analysis-typed-records.surql](2026-11-23-02-analysis-typed-records.surql) | `analysis/main` | `625e1f8bb85d6bd2dd5c3c8af46bb5d4c4e6c94555ed220cfbe01ee9e8368b58` |
| [2026-11-23-03-analysis-relationships.surql](2026-11-23-03-analysis-relationships.surql) | `analysis/main` | `48f0c733bc57188e82d3d4f87d9ee16d30830338bc143c46a6ec11bf39f51fb2` |
| [2026-11-23-04-reference-existing-episode-definitions.surql](2026-11-23-04-reference-existing-episode-definitions.surql) | `reference/case` | `b77f01a02c9106b6fdcb7760a3a9129b295ab935a5aaa99382f3602530767e88` |

The installed SurrealDB **4.0.1** executable validated these four streams using `validate --stdin --json`. The VPS computed the same SHA-256 on each stream. This ran the parser without sending a query to the database. DDL evaluation, field constraints, reference behavior and live record writes still need readback.

## Tables and expected scope

| Target | New definitions |
| --- | --- |
| Reference | `behavior_definition`, `issue_definition`, `draft_work`, `draft_revision`, `draft_revision_disposition`, `case_law_reference` |
| Analysis reference projections | `behavior_definition`, `issue_definition`, `draft_work`, `draft_revision` |
| Analysis knowledge | `recollection`, `issue`, `interest`, `lead`, `question`, `interpretation`, `theory`, `condition`, `assessment`, `strategy`, `decision`, `task`, `report`, `behavior_observation`, `behavior_annotation`, `association_candidate`, `pattern_hypothesis`, `evidence_assessment`, `issue_analysis`, `investigation_gap`, `change_impact`, `proposition` |
| Analysis relations | `evidence_relation`, `supports`, `repeats`, `elaborates`, `narrows`, `broadens`, `competes_with`, `replaces`, `forks_from`, `depends_on`, `reopens`, `expresses`, `assesses`, `records_decision_about`, `corrects` |

The existing Phase 4 claim, event, reconciliation, packet, review, run, snapshot and relation tables receive additive fields. The existing `contradicts_candidate` relation is extended alongside the other fourteen foundation predicates and the separate reified `evidence_relation`. Keep exact source, record and revision references on links. Keep statement, occurrence, applicability and system time distinct, with the knowledge snapshot pinned. The separately scoped decision and the workflow review decision each retain their own meaning.

The three persisted case domain names are **Personal history**, **Legal** and **Development**. The source chunk provenance also stores the existing raw segment value, secondary label, taxonomy version, and actual pack/indexer identity. Analysis knowledge and relations refuse a primary domain of Development. The publisher must check every source chunk and derive its domain from the pinned route. Historic rows can have an absent domain until verified. For a conversation containing both case domains, the proposed publisher uses separate domain-scoped packets for a single review run, preserving each record's source chunk and the shared owner decision.

Reference owns full created-work content and existing exact revisions. The Analysis copies hold identity, version and source pins. A separate disposition history permits latest, reviewed, approved-for-purpose, sent and filed to be queried independently while the revision is immutable. Reference also owns exact quoted citations with an unverified status. Neither the legal verification flow nor the historically reported 61-work transfer is included.

File 04 stages definitions copied from the existing `ai_chat` pack v0.3.0, including `ep_parental_blocking`. These twelve reference rows are marked draft and retain exact pack provenance. An episode label can only become an Analysis annotation linked to a separately grounded observation and the exact definition version. A cross-episode pattern needs separate membership and basis. No detector, case finding, or evidence admission is part of file 04.

## Proposed production apply

- Recheck live SurrealDB 4.0.1 and the existing `propria_admin` applying account's `ROOT OWNER` role. Record the before-state metadata and relevant table/row counts. The reader and writer remain separate scoped service accounts.
- Before any schema change, make fresh logical exports of **both** `reference/case` and `analysis/main` to the existing approved backup store. Record and verify both SHA-256 sidecars and inventory. The earlier empty Phase 4 recovery point does not represent the current pre-change state.
- Apply the exact files in this order after owner approval. The first three files add schema. The fourth optionally seeds the twelve pack definitions in Reference with deterministic keys. No original files, existing rows, package movements, or deployments are part of this approval.
- Read back each new table and relation, all added domain/review/time fields, the unchanged existing table access, and counts by type. Confirm the seed IDs and versions if approved. Verify no copied work, keep, or analysis finding was created by the DDL.
- Workbench proof follows separately on the actual owner-reviewed conversation. Use typed publish readback and exact source links, then the eight graph queries and sixteen integration checks. Step 1 of the audit records their current proof status.
