# Propria — specification consolidation checkpoint

**Checkpoint date:** 2026-11-27 (America/Detroit) · original baseline 2026-11-25  
**Status:** REVIEW BASELINE — not yet the published authoritative repository specifications  
**Purpose:** preserve the current architecture discussion, recovered prior decisions and remaining work before conversational context is lost.

This is a single coordinated five-document candidate set, not five new independent architecture initiatives. It must be reconciled into the existing specification locations before publication. No repository, database, catalog, storage, deployment or live workflow change is authorized by this checkpoint alone.

## Read in this order

| ID | Document | Scope |
|---|---|---|
| PRP-001 | [Constitution & governance](PRP-001_Constitution_and_Governance.md) | Project purpose, authority, invariants, change control |
| PRP-002 | [System architecture & component boundaries](PRP-002_System_Architecture.md) | Functional ownership, discovery-to-intelligence workflow, component responsibilities |
| PRP-003 | [Data, knowledge & storage](PRP-003_Data_Knowledge_and_Storage.md) | Atomicity, package/container model, persistence, catalog, Google ecosystem and storage tiers |
| PRP-004 | [Engineering & agent operations](PRP-004_Engineering_and_Agent_Operations.md) | Continuation, shared context, monorepo and cross-harness progressive disclosure |
| PRP-005 | [Reconciliation, compliance & refactor](PRP-005_Reconciliation_and_Compliance.md) | Consolidation, implementation strategy, acceptance criteria, outstanding decisions |

The numbering is a proposed publication convention; reconcile it with existing IDs and paths rather than adding another numbering system. All five documents are normative **candidates**, with status markers distinguishing owner direction from recommendations and unknown implementation facts.

## Decision status vocabulary

- **OWNER:** direction established in the current discussion or recovered owner statements. Preserve; resolve any actual conflict with the owner.
- **RECOVERED:** existing project requirement or reported historical decision, supported by referenced records. Do not assume implementation or continued applicability where superseded.
- **TARGET:** recommended architectural interpretation consistent with the discussion, pending review and reconciliation.
- **TBD:** required decision or implementation detail explicitly unresolved. No agent is authorized to silently choose a solution.
- **OBSERVED:** directly retrieved source/receipt or tool result; distinguish code/document existence from deployment and behavior.

## November 27 decisions (read before resuming)

The latest November 27 decision record (R10) establishes one Holdings runtime containing the shared discovery API/MCP, DuckDB/DuckLake, Tantivy, embedded SurrealKV relationship projections and bounded workers. Reuse existing ContextForge and PostgreSQL (DuckLake metadata and Holdings operational state); Temporal owns workflow execution history. DuckLake/Parquet on B2 is authoritative for the external inventory, not embedded SurrealKV. Ingested platform records, identities, membership, suitable relational records, graph and native full-text/vector search target one SurrealDB 4 instance, subject to verified consolidation. Google Drive is the permanent deduplicated bulk library; B2 is the platform operational store and protected Vault, including managed DuckLake Parquet and critical backups. SurrealFS remains the logical workspace. Unity/Delta retirement follows verified migration. The earlier full SurrealKV inventory candidate is superseded, but the embedded relationship-projection role remains in the latest target. Preserve existing pilot evidence.

See the updated [architecture diagram](diagrams/architecture.svg), PRP-002, PRP-003 and PRP-005 §7. This continuation now aligns PRP-001 and PRP-004 with later decisions and the existing root instruction system; PRP-005 §8 records bounded dispositions and acceptance extensions. [Index recovery receipt](Propria_Index_Recovery_2026-11-27.md) is a historical checkpoint, not current normative technology direction.

## Resume point

We have settled the high-level direction and recovered substantial prior material. We have **not** completed the required rolling 28-day historical audit, finalized the authoritative repository documents, or started the refactor. The documentation continuation has now recovered the combined November 27 baseline, inspected the current root and blueprint routing and selected governing originals, compared local main and GitHub, and started the disposition register in PRP-005 §8. Continue the remaining October 30–November 27 primary-source audit (rolling 28 days; expand farther back for governing decisions), scoped module and manifest/identity contracts, exact graph/work-product coverage and existing canon mapping; extend the same five files rather than regenerate the baseline. Then present the reconciled direction and material unresolved conflicts to the owner for explicit human confirmation before writing the final specifications. Only after that confirmation finalize and publish one coherent set, adapt the existing instruction system, and refactor against it. The current files remain review candidates; confirmation is not a new runtime approval gate. See PRP-005 §9 for the historical-review receipt and owner-review boundary. Hold new Intake/Holdings/catalog redesign work until their target contracts are established; do not terminate or discard existing work without coordination.

## Sources and evidence map

The current conversation is the source for new directions on Drive, Notebooks, B2, PostgreSQL scope, structural consolidation, progressive disclosure and deferred storage integration. Earlier requirements below were recovered during the discussion. Links point to the actual repository paths or shared Engram conversation identifiers; an agent must re-read the relevant sources and later corrections before editing. Some sources were located or summarized rather than fully reviewed.

| Ref | Source | Coverage in this checkpoint |
|---|---|---|
| R1 | [Root AGENTS.md](https://github.com/Cursedpotential/propria/blob/main/AGENTS.md) | Retrieved; actual monorepo `modules/`, governing work products, Engram, VPS instructions |
| R2 | [Hard rules](https://github.com/Cursedpotential/propria/blob/main/docs/agents-md-restructure/propria-hard-rules.md) | Retrieved; one tree/main, no hardcoding, no extra gates, source integrity, uncommitted work |
| R3 | [Dead/pivoted systems](https://github.com/Cursedpotential/propria/blob/main/docs/DEAD-PIVOTED.md) | Retrieved; dated decisions and reported cleanup, some deployment cleanup remains |
| R4 | [Intermediate intelligence handoff](https://github.com/Cursedpotential/propria/tree/main/docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff) | Root instructions identify as governing; full underlying handoff still to read |
| R5 | [SurrealQL graph design](https://github.com/Cursedpotential/propria/tree/main/docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116) | Root instructions identify as governing; full review pending |
| R6 | [Vocabulary alignment: container connector order](https://github.com/Cursedpotential/propria/blob/main/docs/reviews/2026-11-15-vocabulary-alignment/H-container-connector-order.md) | Located from Engram receipt; read original before treating details as final |
| R7 | [Existing blueprint](https://github.com/Cursedpotential/propria/tree/main/docs/blueprint) | Directory referenced by root; README fetch returned 404; enumerate actual files |
| R8 | [Agent instruction restructuring](https://github.com/Cursedpotential/propria/tree/main/docs/agents-md-restructure) | Existing work; read full workflow/dispatch/environment files before changing |
| R9 | [Container Studio receipts](https://github.com/Cursedpotential/propria/tree/main/docs/receipts) | Located, including Nov 10/13 findings; complete code and receipt mapping pending |
| R10 | `docs/decisions/2026-11-27-holdings-storage-boundaries.md` at local commit `8b482487c` | Read all 242 lines via RDC; dated decision record D01–D20, three Mermaid diagrams, implementation limits; not yet established on remote main at this check |
| E1 | Engram `conv_X-QQmtKiywxvEYoU5v0vB` | 179 messages retrieved; Nov 16–21 detection, typing, adoption, processing, owner corrections |
| E2 | Engram `conv_JX2d2s7XpUIQAOQEycUjS` | 3 messages retrieved; one shared search, four scopes, reported partial integration |
| E3 | Engram `conv_xDeRsFVKtAJY1ebJvcjcB` | 14 messages retrieved; Nov 24 placement, Temporal, no extra gates, workflow failures |
| E4 | Engram `conv__fbNB-b7o-_3OaMpRN2_R` | 6 messages retrieved; Nov 25 copy quality and internal access |
| E5 | Engram `conv_GRzCzTMBMHEj0ReRLRUF4` | 24 messages retrieved; DuckDB, source references, native messaging schemas |
| E6 | Engram `conv_2csHiK9shyHPqAW9Ly0Rm` | 4 messages retrieved; whole Takeout assemblies across sources |
| E7 | Engram `conv_3QqVVzxma3UisNKV0VrT0` | 9 messages retrieved; readable file incorrectly classified, preview/bridge |
| E8 | Engram `conv_bhltK4MQD4UVQZ4d5TMb7` | 16 messages retrieved; earlier Unity consolidation and corrections |
| E9 | Engram `conv_Czy6F-K_CgHS17nYcszTb` | Search result; Nov 17 existing progressive-disclosure restructure, commits 54cb35241 and 2a22c71ba |
| E10 | Engram `conv_k7rbaysajmSKs_TDLLfRc` | Search result; Nov 13 VPS/Engram rules, commits e2e2fd068 and dcd6e2c75 |
| E11 | Engram `conv_3GuE0cMfI1gO9mzazDBOd` | Search result; container identity, Go consumer, terminology correction |
| E12 | Engram `conv_d2augVLQOqTLsUQ6JlIyR` | Search result; historical SurrealFS runtime proof, not end-to-end deployment |
| E13 | Engram `conv_wOYlMArcAEAHbJtwkZw1b` | Search result; Nov 24 one-tree reset and paused UI work |
| E14 | Engram `conv_ijQJ3txhfp5dMcu3t5Sov` | Search excerpts; backup deduplication, messaging and intermediate-work distinctions |
| E15 | Engram `conv_WF-N9RtotWOGX9SOlcd6N` | Six messages read; Nov 27 one Holdings container, embedded structural graph, PostgreSQL reuse clarification, Drive dedup migration/B2 final role |

### Local transcript evidence

Read the existing skill at `C:/Users/matts/.agents/skills/read-memories/SKILL.md`. The skill's historical Codex path did not exist; queries were adapted to the actual local logs. DuckDB in-memory read-only queries were executed for Nov 11–25. Claude: `C:/Users/matts/.claude/projects/E--AI-Workspace-Projects-Propria*/*.jsonl`, 18 matching files and 11,728 user-type records in initial count (includes injected/duplicate records; upper cutoff not applied in count). Codex: `C:/Users/matts/.codex/sessions/2026/11/{11..25}/*.jsonl`, 107 session metadata rows and 1,878 user-role response messages (not unique human messages; days absent from local directory do not prove absence of work). Separate keyword scans returned relevant excerpts but were not exhaustive.

Claude session anchors: `294667b2-3905-4667-9ff0-990545e9b0a6` (Nov 17 detector and workflow), `874cc2e7-7754-4393-a2a3-90f328e1f9f3` (Nov 15–25 engine, search, placement and preview), `dfe9b53d-7276-4a30-a1d8-d2d7c8f24db2` / `85ed5c1e-205c-4eba-95a5-1cbd90c3dfd6` (duplicated review records, Nov 23–24), `b88dbb19-7150-4425-ad48-f336d3abe5b7` (format registry coordination, Nov 23). Codex `01a20551-e4ae-7803-8b60-afeeb2074a2e` (Nov 25 selected-thread workflow). Expand relevant turns and check subsequent corrections. Search markers include WTF, what/why the fuck, are you fucking serious/kidding, fucking no/stop, already told, supposed to, not what I asked, and speech-to-text variants. Restrict to project, role and time; exclude injected summaries/tool output, distinguish pasted text from owner-authored language, deduplicate without losing source anchors.

## Do not confuse this checkpoint with completion

GitHub and Engram access were verified. Local workstation connectivity was verified, and read-only local transcript queries ran successfully. Local working tree versus main, active assignment ownership, complete source inventory, current schemas, deployment state, provider integration, and full acceptance behavior remain unverified. No live changes or archival migrations were executed. Do not treat a report, receipt, historical memory or this checkpoint as proof that a feature currently works.

## Continuation receipt — 2026-11-27

**Status:** bounded continuation review candidate, not published repository canon. The recovered Library `Propria_Docs_Updated_2026-11-27_Combined.md` is the baseline (104,505 bytes; source SHA-256 below). Recovered all seven embedded Markdown documents, handoff text and original editable Graphviz source. Regenerated diagram renders, not the original ZIP's binary assets. The updated ZIP and extra recovery backup ZIP are still not readable as archives; the combined file resolves the substantive content blocker. Older loose files and November 25 ZIP remain separate. See PRP-005 §8 for sources, decision corrections, acceptance and next work. No live changes or repository publication.

- [Handoff source](Propria_Document_Consolidation_Handoff_2026-11-27.md) (recovered text)
- [Architecture](diagrams/architecture.svg) / [editable DOT](diagrams/architecture.dot)
- [Discovery-to-evidence lifecycle](diagrams/lifecycle.svg) / [editable DOT](diagrams/lifecycle.dot)
- [Component/data authority](diagrams/authority.svg) / [editable DOT](diagrams/authority.dot)
- [Development vs runtime](diagrams/development-runtime.svg) / [editable DOT](diagrams/development-runtime.dot)
- [Exact review changes](review-delta.diff) (against combined baseline; not a Git patch for application)
- [Source and output manifest](manifest.sha256)

Source SHA-256: `611ecd2c57554c625fe9d5057f19424ae076c1bf1bdb1d2befd265686db72b13`.


### Priority — graph/table/schema consolidation

Owner specifically directs full requirement-level reconciliation of graph, table and schema designs before obsolete material is archived. PRP-003 §12 consolidates surviving semantics; PRP-005 §10 records the 13-file DDL inventory, November 16 to later-stream name comparison, field-level conflicts, and archive eligibility criteria. No claim of completed field-constraint reconciliation or runtime verification. Continue source recovery, implementation crosswalk and HITL review before finalizing; do not introduce another spec tree.

### Monorepo-wide reconciliation — revision 4

The scope now explicitly includes **all module-level docs, planning, plans, specs, design/architecture, decisions/ADRs, schema/migrations, handoffs, receipts and relevant source contracts**, including historical, rescued and to-be-deleted material and donor adaptations. PRP-005 §11 records the pinned Git inventory of 5,143 tracked candidate paths across 81 matching documentation/design/schema directory paths, 866 schema/contract candidates, the cross-module drift findings, connector coverage and source families. Counts are scope inventory, not completed content review. Never classify a document as obsolete based on folder name, age or keyword alone. The 40 untracked intermediate-intelligence files were inventoried by parent only; do not ingest or publish the underlying case material.

The other conversation's local decision commit `8b482487c` was read and incorporated into PRP-001–005 and the existing architecture/authority diagrams. No duplicate design effort, no operational catalog work, and no new commit by this lane. Owner HITL confirmation remains required before final specifications and archival publication. Current work: clause/constraint-level reconciliation and implementation crosswalk, using fresh Engram recall plus original logs and exact source as each scope is entered. Use Docstore/Storage Read where available; MemSearch failed this pass, so do not claim complete memory coverage.

### Constraint and consumer reconciliation — revision 5

PRP-005 §12 records a scope-aware comparison of 402 historical graph declarations against the later migration streams, including two Reference-only type questions, actual changed constraints, subsequent identity ALTERs, and the current producer/reader mismatches. PRP-003 §11–12 carries the retained requirements. The shared registry is a platform-wide Surreal authority with stable UUIDs, not a Brain-private table or name-keyed person identity. The current source still requires message SHA keys and persisted AI turn records; these are implementation gaps, not governing requirements. Do not remove applied fields or rewrite migration history. The repository-wide Git-blob comparison also records exact duplicates and divergent Docstore schema roots; identical bytes do not authorize removal of a path or change its authority.

**OWNER — downstream publication:** complete consolidation and owner HITL, coordinate with Codex's server repair work, redesign Docstore, then publish the approved consolidated corpus to Docstore. Until that sequence is satisfied, Docstore is a read-only discovery source for this assignment; do not publish drafts, reindex stale rules, change authority flags, migrate Docstore schemas or trigger a redesign implementation. See PRP-004 §8 and PRP-005 §1, §12. The ongoing spec review is independent of the server-repair and catalog assignments. The full historical/content/consumer audit remains incomplete.

## November 27 clarification — revision 6

The record-level fingerprint clarification is carried into PRP-002 §8, PRP-003 §11–14, and PRP-005 §13: retain file-level integrity and exact native occurrence identity; use a lightweight fingerprint only where useful, once at the most effective existing ingestion/database reconciliation boundary, with collision/multiplicity checks and preserved attachments/occurrences. Mandatory per-message cryptographic hashing remains superseded. The existing hash-based writer and legacy IDs still require controlled migration, not only documentation changes.

Use `/hyperfocus` for focused material decision presentations and keep independent work moving; the actual installed skill was unavailable on this session, so use the verified global rules and recover the exact skill later. One historical location decision is presented in PRP-005 §13.3 for explicit owner review; no new canon authority is selected by this review candidate. Common logical Analysis home for Geo, normalized messaging and reviewed Brain derivatives is reaffirmed by the original Nov 16 owner statements; physical migration remains a separate verified/approved action. RDC currently offline; GitHub and Engram bounded recovery continued. This revision is still review-only; final HITL and all previously recorded remaining work are open.

The November 15 canon topic family has now been reconciled at the initial clause level against later owner rulings and the actual format registry: PRP-005 §13.5. The draft identity/enforcement prohibitions on `analysis` are superseded; the older duplicate format-registry draft is not an executable authority. Location confirmation does not approve the dated canon or block independent review.

