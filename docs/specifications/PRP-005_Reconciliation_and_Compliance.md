# PRP-005 — Reconciliation, compliance & refactor

**Status:** working specification baseline · 2026-11-27 owner-directed restructuring · [navigation](00_START_HERE.md). Approved owner decisions govern; proposed details remain TARGET/TBD. Final owner review remains open.

## 1. Objective and sequence

**OWNER:** establish one stable working specification hierarchy now, preserve historical documents in module-owned archives, and continue the detailed audit from those sources. The approved organization is not final approval of every requirement. Use established terminology and progressive discovery.

1. Preserve old documentation and a source/commit/hash manifest; create the working five-specification baseline and root/module routing.
2. Continue requirement-level audit, starting with graph/table/schema contracts, across the monorepo and rolling 28-day agent histories (expand earlier for governing decisions).
3. Record each surviving clause and explicit conflict in the scoped specification or traceable audit disposition. Add all discovered work to Stele even if another agent owns it; do not duplicate or take over active assignments.
4. Obtain owner HITL confirmation of remaining genuine material conflicts and final overall direction; finalize specifications. Archive snapshots are historical source evidence; still-needed executable and governing references remain accessible.
5. Adapt existing AGENTS.md and enforcement, refactor existing implementations against approved contracts, and verify actual workflows before retiring obsolete active code or references.
6. Resolve explicitly deferred integrations when their dependencies are ready. Publish approved specifications to Docstore only after consolidation, verified server repairs and Docstore redesign.

Use [TASK-11](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-11) as the active consolidation assignment. Do not begin a competing catalog/index or infrastructure implementation.

## 2. Consolidation and archive rules

| Document/material | Disposition |
|---|---|
| Current approved | Incorporate unique requirements into the target document at the correct scope |
| Current incomplete | Preserve relevant clauses, mark missing parts, retain source anchors |
| Partly superseded | Extract still-current content, record replacement, archive original |
| Duplicate | Consolidate distinct requirements and rationale once; archive redundant versions |
| Conflicting | Resolve with owner decisions, code evidence where applicable, or flag explicitly |
| Supporting research/receipt | Keep as reference/evidence, not normative authority |
| Old agent instructions | Archive or retire from automatic context; update canonical replacement |
| Unclear status | Hold for review; do not promote or delete silently |

Maintain one disposition record mapping source document/section → new spec/requirement or archive/reference. Retain provenance and original evidence. Do not delete original historical evidence merely because it is old. Extract the current obligations, separate design and contracts from schemas and operational material, then remove the mixed or superseded content from active discovery. A clean navigation pointer is acceptable only while an actual consumer needs that path; remove unnecessary pointers after reference verification. For retired runtime code, use the owner-approved clean retirement process, verify dependencies, remove obsolete callers and deploy/config references, and distinguish historical references from active fallback code. No unauthorized service deletion or corpus deletion.


**OWNER — subsequent clarification:** preserve every important source in the archive and reconcile its surviving requirements before retiring the corresponding active authority, especially graph, table and schema specifications. Disposition is at clause, contract, table, field, edge and constraint level, not only document level. Preserve exact original source revisions, including applied migration SQL and historical receipts; promote current contract meaning into its one authoritative scoped home, and remove superseded normative instructions from active routing once their applicable obligations have been preserved; reserve owner confirmation for genuine unresolved material conflicts and final overall direction. Do not silently drop a field, relationship or provenance requirement because a document is old. Historical migrations remain reproducible; do not rewrite already-applied migrations or confuse documentation archival with schema removal.

## 3. Engineering enforcement

**OWNER.** Hard mechanisms must make agents follow the correct specs and preserve boundaries. **TARGET.** Implement via existing tooling first; the precise integration is TBD-007.

| Concern | Proposed hard mechanism | Evidence required |
|---|---|---|
| Competing specs | Validate unique IDs, active revision and scope; fail conflicting authority | Index/contract validation |
| Wrong component writes | Schema constraints, service credentials, import/dependency and API contract checks | Rejected unauthorized operation or static check |
| Shared config drift | Shared registry validation; prohibit duplicate hardcoded settings/fallbacks | All callers resolve one definition |
| Context omission or stale discovery | Existing scope hooks, repository/CI checks and retrieval filters; current paths and exact owners; exclude archived and superseded documents from normal discovery | Applicable versions and dependency scope recorded; negative test returns no retired document as active authority |
| Duplicated assignments | Existing coordination mechanism with claim/ownership checks, explicit path/scope coordination | Handoff resumes same assignment; conflicting write scope blocked or coordinated |
| False completion | Actual acceptance evidence required; receipts linked to governing requirements and commit | Real workflow results and source links |
| Zombie implementations | Detect retired service/config/code references in active paths; reconcile callers, then remove | Active path inventory and verified retirement |
| Data integrity | Structural manifests, source/locator checks, typed schemas, durable workflow transitions | Complete atomic group, recovery and provenance checks |

Engineering checks belong in the development/release path; do not add artificial manual gates to the operational workflow. Deterministic controls can establish observable compliance, not guarantee that a model cognitively understood every document. Reuse existing repository/CI, contracts, service permissions, harness hooks, agent bridge and durable workflow mechanisms; don't create new services simply to implement governance.

## 4. Initial acceptance requirements

The following are review-ready behavioral requirements recovered from repeated owner corrections. IDs are proposed until reconciled with the existing requirement registry. Each must be mapped to the appropriate subsystem contract and executable or real-workflow acceptance evidence. Synthetic tests supplement, not replace, representative real-source acceptance. Use approved non-destructive data and environment; no live cutover authorized by this document.

| ID | Requirement | Acceptance condition |
|---|---|---|
| A-01 | Atomic preservation | Adopt a multi-resource package; member list, relative paths, original filenames and dependency references remain intact after placement |
| A-02 | Detection boundary | Detect candidate from real source format; no relocation, destructive changes, premature extraction or message-body indexing before adoption; bounded preview/metadata follows approved contract |
| A-03 | Nested completeness | Identify missing dependent attachment/member; higher-level adoption suppresses included candidate duplicates; provisionally recognized Takeout is not recursively claimed by unrelated detectors |
| A-04 | Actionable search | Shared search finds external/unadopted material; user can inspect, manually select file/directory, type it, and add to a container without redundant search service |
| A-05 | Copy quality | Default search returns one good copy; damaged, zero-filled, empty and duplicate occurrences separately accessible; readable file not wrongly rejected without evidence |
| A-06 | Stable identity | Container identity created once, Go consumes existing identity, package and catalog links persist across move and retry; no competing IDs |
| A-07 | Metadata and relocation | Approved adoption produces appropriate directory/manifest, actual move and registered locator; no original renames or hidden-copy workaround; conflicting destination reported, not overwritten |
| A-08 | Durable transitions | Approval reaches workflow, failure does not advance to processing, retry resumes correctly, selected runs only, completed item removed from queue |
| A-09 | Shared typing | Same format registry/type IDs and meaning across detection, preview, parser selection, extraction and derived records; mixed packages choose parser by package format |
| A-10 | Container workspace | Original/associated files and structured derived records are discoverable using one container identity; no forced record-to-file duplication |
| A-11 | Source continuity | Normalized and extracted records link exactly to source occurrence/version and coordinates; duplicate content retains every valid occurrence |
| A-12 | Actual messaging workflow | Inspect representative selected thread using native schema and original source links; no mandatory Brain path or redundant review contrary to approved source workflow |
| A-13 | Context vs evidence | Context-first processing does not revive evidence-admission gate; AI-derived claims/lead artifacts are distinguished from evidence |
| A-14 | Intermediate products | Trace a typed record from source through processing to the original handoff's required intermediate product; verify applicable acceptance criteria |
| A-15 | Continuation | New agent receives existing assignment, reads relevant scoped specifications/Engram/handoff, resumes remaining work without creating parallel implementation |
| A-16 | Cross-harness scope | Different harnesses resolve same approved global/local requirements; touching cross-module contract loads required scope; obsolete rules not automatically loaded |
| A-17 | Retirement | Retired components not active or reachable by production callers; retained historical docs clearly archived; no silent data deletion |

## 5. Required unresolved decisions (single TBD register)

| ID | Decision or required work | Current direction / constraints | Resolution point |
|---|---|---|---|
| TBD-001 | SurrealFS ↔ Drive storage integration | Keep SurrealFS and Drive; evaluate existing OpenList/WebDAV, Rclone, native API/buckets/adapters. Preserve identity, atomicity and provenance. Do not deploy competing layers. | After structural/document restructuring and initial refactor, per owner |
| TBD-002 | Catalog, Holdings and DuckDB design | Owner selected one Holdings runtime with DuckLake/PG/B2, DuckDB adapter/ELT, Tantivy external text, embedded SurrealKV relationship projection and API/MCP via ContextForge. Resolve schema/locator contracts, operational state and workflow boundaries, consumers, migration implementation and verified parity in assigned catalog lane. | Before catalog/search/intake implementation |
| TBD-003 | Actual persistence and data ownership | SurrealDB Platform index, Reference knowledge, Brain context, Analysis and native search; PostgreSQL owns operational processing state, checkpoints, receipts, DuckLake metadata and required infrastructure dependencies. Temporal owns workflow execution history. Verify qualified schema ownership, permissions, readers/writers and forward migration; no blanket migration. | Before schema/ownership refactor |
| TBD-004 | Existing container/package metadata contract | Recover exact `.propria` manifests, identifiers, catalog membership, lifecycle, parent directory naming and representation rules; do not invent another schema. | Before package/placement contract publication |
| TBD-005 | Detection, sniffing, preview and index boundaries | Distinguish independent external catalog/index reconciliation from Container Studio detection and selected/adopted ingestion. Define allowed external extraction scope, bounded preview, provenance and privacy; preserve atomic groups. | Before detector refactor |
| TBD-006 | Physical migration and selective B2 retention | Identify target account, all sources/locations, immutable/critical retention, compatibility, source occurrences, recoverability and safe transfer protocol. | After storage contracts; no migration now |
| TBD-007 | Existing cross-harness context and enforcement | Verify installed harness semantics, scoped rules, existing restructure, Git/local state, assignment bridge and current CI; choose minimal enforcement. | During document consolidation and before broad refactor |
| TBD-008 | Actual component and engine inventory | Map Go/Temporal/Proffer, Intake, Container Studio, Holdings, Brain, Probata and other actual modules/services, owners and active deployments. Resolve redundant code and wrappers. | Before affected subsystem refactors |
| TBD-009 | Drive library taxonomy / Projects / Notebooks / Skills | Confirm designated cleaner account and available current features, map existing hierarchy and authoritative-spec references; avoid separate libraries and unsafe sorting. | Before bulk import / native setup |
| TBD-010 | Existing source and acceptance requirements | Finish transcript/repository review, recover all owner corrections, exact intermediate-work and tri-temporal graph contracts, source-specific routes. | Before final baseline publication |

TBDs are required engineering work, not optional features, not assumed solved, and not permission to choose an arbitrary implementation. This register is part of the checkpoint, not an additional task system.

## 6. Current verification limits and next action

Read the [source map](00_START_HERE.md). Initial Engram searches and seven full relevant conversations were reviewed. Root/hard rules/retired registry were fetched. Local DuckDB transcript queries yielded useful owner corrections and exposed stale log path assumptions. No exhaustive raw transcript extraction, full blueprint/handoff review, comprehensive active task check, or live schema/behavior inspection has yet been completed. The continuation below records the bounded repository comparison and source disposition work that has now occurred. The earlier review checkpoint made no repository or runtime changes. The owner-approved archive-first activation now preserves the tracked documentation snapshot and establishes the working specification and progressive-discovery routes. No runtime tests, case-data moves, schema applies, service changes or Docstore publication have been performed by this lane.

Next agent: do not begin another specification set. Open this index, resolve existing active assignment and actual existing docs, extend the recovery and disposition mapping in place, preserve owner decisions and corrections, then integrate this candidate set into the agreed authoritative locations. Keep technical integration choices deferred as directed. Resume at Stage 1.


## 7. November 27 storage/search transition gates

**Observed:** Unity file Delta v7 has seven active parts and 3,204,376 records (763,361,052 bytes of active Parquet); historical archive and R2 comparisons are in [the recovery receipt](../archive/documentation-reconciliation-20261127/review-checkpoint-r6/Propria_Index_Recovery_2026-11-27.md). A separate code index was reported at 86,595 entries and 442,715 edges in the Nov 16 receipt; counts must be reread before migration. Unity is still running. Earlier recovery observed DuckDB 2.0, an extension filesystem permission error and S3-compatible B2 403. The later R10 decision record reports extensions loaded from a dedicated writable devbox directory, a persistent local catalog, a successful 1,000-real-record existing-PG-backed pilot (`holdings_ducklake`), Tantivy 0.27.0 in an isolated dependency directory and the 10,000-record SurrealKV pilot. These are reported smoke/pilot results, not a new runtime verification by this lane. Production B2 S3 access, one Holdings container, ContextForge registration, full migration and service cutovers remain pending. Embedded SurrealKV serves a relationship projection in the current target, not the inventory authority.

| Gate | Pass condition |
|---|---|
| G1 — preserve baseline | Immutable/recoverable Unity and Delta metadata, active parts, code tables, historical copy/source/member/quality/zero-hash receipts and vector mappings retained; capture versioned inventory of consumers and owners |
| G2 — candidate storage | DuckLake extension works in existing DuckDB; isolated PG metadata catalog and dedicated B2 prefix; scoped credentials; create/read/update/rollback and restore test; no source ownership transfer or vacuum of existing Delta files |
| G3 — row/identity reconciliation | Import active and historical datasets with version/source lineage, count checks plus representative content and locator joins, repeat-run idempotency, unresolved gaps recorded; no new identities simply from paths |
| G4 — Holdings projections | Bounded representative external extraction/search, exact locator resolution, duplicate/content coverage, archive member handling, failures recorded, disk budget, rebuild/restore proven for Tantivy and embedded SurrealKV structural links; no second catalog authority |
| G5 — SurrealDB boundary | Verify one v4 instance target and per-namespace/table migration without losing identity, membership, ingested search, graph routes, scoped permissions or existing agent-memory services; archived external vector consumers reconciled or explicitly dispositioned |
| G6 — Holdings parity | One runtime, shared API/MCP through existing ContextForge, existing PG metadata/state and Temporal history ownership; external and ingested scopes distinguish access, primary good-copy selection, recovery queries, package preview/adoption; existing DuckDB ELT consumers reconciled |
| G7 — Drive migration pilot | Inventory destination before transfer, deduplicate during migration, preserve atomic group, native IDs, comparable digest/byte checks and receipts; B2 final platform/Vault retention policy verified; source removal only under authorized verified move/retention rules |
| G8 — cutover and retirement | Reconciled code index and all other Unity consumers; rollback readback proven, active adapters/config switched, owner-approved retirement of Unity and Delta; no premature delete or cleanup |

This revision resolves technology direction, not all schema or live deployment details. Do not promote the candidate docs to repository canon without reconciling the existing specification hierarchy, active assignments and current code. Do not resume the obsolete full SurrealKV inventory replay. Preserve the embedded structural projection role under R10.


## 8. Source audit and implementation backlog

The [November 28 three-audit disposition](../receipts/2026-11-28-three-audit-reconciliation.md) reconciles all ten UI findings, all 22 modularity/hardcoding findings and the donor report with its four ledgers and VPS continuation. It corrects the missing complete audit reread before commit `60e5528380`, maps current documentation changes, and distinguishes later scoped repairs from remaining acceptance. Use it with A-04/A-08/A-09/A-10/A-11/A-17 and TBD-008; it does not close those obligations, finish the full repository review or finalize v1. Existing task owners and reserved owner-participation design topics remain in force.

The full earlier audit (including graph declaration comparison, native message writer/hash discrepancy, Brain pack provenance, identity import, format registry, Docstore schema divergence, and module dispositions) is preserved in [revision 6](../archive/documentation-reconciliation-20261127/review-checkpoint-r6/PRP-005_Reconciliation_and_Compliance.md). It is historical research, not a competing active specification. The archive manifest and exact source references enable further requirement extraction. The initial archive snapshot is a bounded inventory, not proof of complete 28-day historical or semantic review.

| Obligation | Stele tasks |
|---|---|
| Processing state and qualified schema/access reconciliation | TASK-15, TASK-16 |
| Shared identity and efficient native message matching | TASK-17, TASK-18 |
| Registry, parser gaps, Container Studio and native message/SBV | TASK-19, TASK-20, TASK-21 |
| AI P1/P2/P3 and typed Analysis artifacts | TASK-22, TASK-23 |
| Holdings recovery, Drive migration and SurrealFS bridge | TASK-24, TASK-25, TASK-26 |
| Runtime inventory, progressive AGENTS and enforcement | TASK-27, TASK-28 |
| Geo recovery/integration, substantive analysis, Evidence and Reference | TASK-29, TASK-30, TASK-31, TASK-32 |
| Docstore redesign and publication | TASK-33, TASK-34 |
| Existing Codex auth, OVH infrastructure, Brain routing, legal integration | TASK-35, TASK-36, TASK-37, TASK-38 |

See [TASK-11](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-11) for the complete original TBD and acceptance-ID crosswalk and live ownership. All backlog records retain scope, evidence, dependencies and acceptance criteria. Registration is not implementation authorization. Current archive and routing work does not authorize database migration, runtime changes, data deletion or Docstore publication.

**HITL-01 resolved:** approved docs/specifications structure, standard terminology, progressive root/module/child discovery. Current owner decisions: PostgreSQL processing-state authority, Platform internal index, shared Reference knowledge, Brain context, Analysis Main and Geo with future merge, future Evidence design; no mandatory record-level crypto or unnecessary backward compatibility. Do not ask again about these settled directions. The remaining material decisions and detailed audit continue.
