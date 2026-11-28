# Probata docs retired 2026-11-12

_Byline: Claude Code · Sonnet · 2026-11-12_

Scope: rows of `docs/receipts/2026-11-12-owner-statements-coverage.tsv` with `all_in_owner_statements_md = yes` under `modules/Probata/probata/docs/` (258 rows).

## Counts

- Candidates checked: 258
- Excluded by class without retiring (129): README/INDEX/AGENTS, ADRs and decisions, DECISION_LOG, TODO and LOG files, receipts, handoffs, transcripts, COMPACT-SUMMARY records, skills.
- Reviewed individually (129): 15 retired, 114 kept.
- Bytes removed from `docs/`: 315372 (moved, not deleted; Matt deletes from the destination).

## Retired (moved to `modules/Probata/probata/to_be_deleted/docs-retired-20261112/<path under docs/>`)

All are plans, proposals or inventories superseded by current truth (SurrealDB layout under `propria`, Agno/Portkey/Neo4j retired, docs slimmed):

- AGENT_CONTEXT_MERGE_PLAN.md
- UNRESOLVED-QUESTIONS-2026-08-16-surreal-investigation-phase0.md
- awaiting-verification/plans/CONTRACTS-2026-08-16-surreal-investigation-phase0.md
- awaiting-verification/plans/PENDING-OWNER-DECISIONS-MATTER-MVP-2026-08-15.md
- awaiting-verification/plans/PENDING-OWNER-DECISIONS-SURREAL-INVESTIGATION-2026-08-16.md
- awaiting-verification/plans/PHASE0-PLANTED-FUTURE-FACT-THREAT-TESTS-2026-08-16.md
- awaiting-verification/plans/PHASE1-DISPOSABLE-SURREAL-D2-PHYSICAL-PROPOSAL-2026-08-16.md
- awaiting-verification/plans/PHASE1-DISPOSABLE-SURREAL-SLICE-DESIGN-2026-08-16.md
- awaiting-verification/plans/PLAN-2026-08-09-completion-master.md
- awaiting-verification/2026-09-06-crewai-builder-crew-proposal.md
- design/DUAL-GRAPH-IDENTITY-AND-WRITEBACK-2026-08-29.md
- planning/2026-09-06-docs-reconciliation-plan.md
- planning/2026-09-06-sftpgo-file-surface.md
- planning/2026-09-08-cloud-services-phase-2-plan.md
- registers/RENAME-BLAST-RADIUS-2026-09-05.md

## Kept, with reason

- Dated records, audits, incident write-ups, discovery reports and evaluations (`reviews/`, `research/`, `awaiting-verification` handoffs/evaluations/summaries/inventories, INGESTION-READINESS, cloud-case-store discovery): records of what was done.
- Referenced by kept current docs or by code, config, deploy files or tests: `awaiting-verification/plans/GOALS-2026-08-15-...` and `SURREAL-INVESTIGATION-BLUEPRINT-2026-08-15` (cited by `handoffs/HANDOFFS.md` and `BUILD_PLAN.md`); `pending-review/2026-09-20-review-screen-layout-diagnosis.md` and `2026-09-21-intake-review-module-rethink.md` (workbench smoke test and source); `plans/TEMPORAL-INTEGRATION-PLAN-2026-08-23.md` (deploy/temporal files); `plans/N8N-BUILDER-AGENT-GUIDE.md` (n8n deploy AGENTS.md); `planning/operator-console-requirements.md` (server and workbench api code); `planning/2026-09-06-infra-rename-cutover-plan.md` (host rename script); `planning/2026-09-03-ingest-*` (`scripts/check_naming.py`); `planning/gui-integration-spec.md` (`scripts/annotate-plans.sh`); `probata-surface-buildkit/STACK.md` and the intake-owner-portal buildkit.
- Unique technical content: `consolidated/RETIRED-SYSTEMS-KNOWLEDGE.md`, `reference/*` (hash canon, message flow as built, SMS XML fields, service port standard), `runbooks/*`, `EVIDENCE_MERGE_MAP.md` (cited by PROJECT_CANON, BUILD_PLAN), `registers/SETTLED.md`.
- Edited today by another session (left alone): `BUILD_PLAN.md`, `PROJECT_CANON.md`.
- `scripts/docstore/mapping/docs-ingest-mapping.csv` lists most of these paths as historical metadata; it was not treated as a dependency and was left unchanged.

## Statements added to `docs/OWNER-STATEMENTS.md`

9, under `## Added 2026-11-12 during doc retirement` (cloud-services phase 2 owner orders, CrewAI builder crew, dual-graph alias table, rename blast-radius claim, quarantine of installed software, reconcile-first).

## Links

No kept current index linked to a retired doc (`docs/INDEX.md` checked).
