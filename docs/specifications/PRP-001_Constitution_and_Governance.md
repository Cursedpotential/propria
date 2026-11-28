# PRP-001 — Project constitution & governance

**Status:** working specification baseline · 2026-11-27 owner-directed restructuring · [navigation](00_START_HERE.md). Approved owner decisions govern; proposed details remain TARGET/TBD. Final owner review remains open.

## 1. Purpose

**OWNER / RECOVERED.** Propria is a unified information-intelligence platform, not a collection of demos, independent donor apps or competing storage systems. Its machinery exists to make source-linked information usable and produce the intermediate work products that support actual analysis and investigation. Engineering is successful only when the intended workflow and information products function together.

The existing original Intermediate Work Products handoff and corrected SurrealQL graph design govern the processing of all source types, workflows, tools, derived works and tables (root `AGENTS.md`, Nov 21 directive; R1, R4, R5). Preserve that content during consolidation, not a reduced approximation that happens to fit current code.

The governing outputs currently identified in root instructions are: typed assertions, event candidates, observations, recollections, thoughts, questions and evidence leads; behavior records with contradictions and changed accounts; six intermediate artifacts (Conversation Analysis Packet, Event Reconciliation Record, Evidence Assessment Card, Issue Analysis Card, Investigation Gap Ticket, Change Impact Record); and eight living outputs (Evidence and Assertions; Chronology and Events; People and Witnesses; Parenting and Orders; Issues and Proof; Investigation and Discovery; Case Strategy; Litigation and Hearing Package). These names are recovered, not a substitute for their full specifications.

## 2. Non-negotiable principles

**OWNER / RECOVERED.** The following principles apply globally and should remain concise in automatically loaded instructions.

1. **Preserve structure and source continuity.** Original filenames, dependent files, relative paths, multipart exports and atomic groups must remain intact. No flattening, arbitrary redistribution or premature extraction. Preserve provenance through every transformation.
2. **One project, one implementation of each shared responsibility.** Do not create parallel services, registries, data contracts, engines, catalogs or documentation authorities. A shared value is defined once and consumed everywhere; no hardcoded fallback that masks a missing definition.
3. **Specifications govern implementation.** Fix code to meet the agreed design, not the reverse. A design change must be explicit, traceable and reconciled with related specifications.
4. **Resume existing work.** Inspect prior decisions, assignments, uncommitted changes and receipts before creating or modifying anything. A new session is not a new project.
5. **Keep the workflow simple.** Use deterministic programmatic transitions; do not bypass the established route for a one-off success. Avoid redundant gates, approval screens and needless model involvement.
6. **Preserve relevant mature internals.** Adopt tested donor schemas, algorithms, and functionality into a unified architecture. Repair or refactor incomplete useful code; do not merely clone wrappers or discard mature implementations because integration is difficult.
7. **Verify actual behavior.** A service, schema, report, successful API response or passing test does not alone establish completion. Use source-linked acceptance evidence for the real workflow. Unknown is acceptable; invented certainty is not.
8. **Minimize cost and moving parts.** Use existing infrastructure and the paid 5 TB Drive allocation where appropriate. Do not put every object, backup or duplicate into paid B2 storage by default.
9. **Separate development and runtime knowledge.** The Google ecosystem is the development knowledge workspace and general library, not the Propria execution platform.
10. **Retire obsolete authority and implementations.** Historical material remains preserved but cannot silently govern new work. Dead runtime systems are removed cleanly within the authorized scope rather than left as active fallbacks.

These principles do not authorize deleting data, applying schemas, stopping services, or migrating storage without the required authorization and coordination. Engineering enforcement must not add unnecessary gates to the end-user workflow.

## 3. Authority model

**OWNER.** Consolidate current material into a cohesive, condensed specification set. Archive obsolete material. Establish clear definitions and boundaries, and enforce them with hard mechanisms.

**TARGET.** Engineering authority is version-controlled in the existing monorepo. The root contains a short authoritative index, global rules and platform map; subsystem specifications sit near the implementation or in the existing authoritative specification location with explicit scope references. Machine-readable contracts and executable acceptance criteria are part of the engineering source. Drive and Google Notebooks hold or reference working knowledge, research and historical documents; they must not become a second independently editable engineering authority. Engram preserves owner decisions and continuity, and a recorded owner correction must be incorporated through the specification change process, not left as an undocumented alternative.

Authority levels: project principles → platform responsibilities → subsystem specifications → interface/data contracts → task and verification records. A lower-level document may add local detail but must not silently override a parent invariant. Use the index’s OWNER, RECOVERED, TARGET, TBD and OBSERVED vocabulary for decision authority. Draft, proposed, implemented, deployed, verified, superseded and archived describe a separate lifecycle dimension; none implies owner approval. A current decision may supersede an earlier one without rewriting historical evidence.

## 4. Decision and change discipline

**TARGET.** Each approved requirement should have a stable ID, scope, owning component, source or decision reference, effective revision and acceptance condition. Use the existing decision register/IDs and tooling wherever applicable; do not establish a competing registry. Every material change states what is superseded, what remains, dependent contracts and implementation/migration effects. Conflicts are explicit rather than decided by the newest file timestamp or an agent's confidence.

An agent proposal is not an owner decision. A receipt describes a bounded observation at a point in time. A future architecture is not a claim about the current deployed state. Maintain these distinctions in both code and documentation.

## 5. Active versus retired technology

**RECOVERED, R3.** SuperIndex is dead; Holdings is the shared discovery interface, not a rename of old SuperIndex internals. Its earlier Unity-based backing is superseded as the target by the November 27 DuckLake/Tantivy and SurrealDB search split. Weaviate and Neo4j are dead; SurrealDB replaces their platform vector/graph functions. Xplorer, the old walk/as-live process, Agno and AgentOS are retired. The tri-temporal model replaces walk/as-live behavior. Do not reintroduce retired components or their active fallback paths. The current registry reports some external deployment cleanup still outstanding; do not claim it has all happened.

Memsearch, Engram, code-index tools and agent coordination are development/agent infrastructure, not automatically platform data-processing components. Preserve this boundary. Unity/Delta is a retirement target after verified migration, not a completed retirement. The November 27 decision record (R10, D01–D20; E15) calls for one replaceable Holdings runtime and one ingested SurrealDB 4 instance as the validated target; embedded SurrealKV is an external structural relationship projection, not a competing inventory or standalone SurrealDB deployment. Reuse existing PostgreSQL for DuckLake metadata and Holdings operational state. Preserve existing shared-agent memory services unless separately reconciled and retired. Deduplicate during migration to Drive; B2 is platform operational storage and protected Vault, not the permanent bulk library. Catalog migration and related deployment are assigned to the other conversation; Logto/authentication is assigned to Codex. See PRP-003 and PRP-005. Do not alter either lane here.

## 6. Authority, terminology and source navigation

HITL-01 is accepted: use `docs/specifications/` for the five shared specification areas, `docs/blueprint/` for navigation and architecture views, `docs/decisions/` for ADRs, `docs/planning/` for current plans and `docs/archive/` for historical material. Local module documents, executable schemas and migrations stay with their owners. See the [approved documentation ADR](../decisions/2026-11-27-documentation-structure-and-terminology.md). Use established engineering terminology and IETF BCP 14: MUST and MUST NOT indicate requirements, SHOULD and SHOULD NOT recommendations with justified exceptions, MAY an option. Proposals must be marked as such.

Stele holds current decisions, gaps, task ownership and acceptance tracking (project `propria-bhian`); Engram holds original discussions and dated handoffs (project `Propria`). Verify implementation claims against exact source and live receipts. The repository remains the engineering specification source. Neither memory system replaces executable contracts or owner authority.

## 7. Archive-first consolidation and final authority

**OWNER, November 27:** establish the working structure now, preserve old documentation in its owning archive, then continue the requirement-level audit from that archive. Active routing uses explicit module paths and progressively disclosed detail, not junctions. Windows archive junctions are navigation-only aliases to module-owned archive directories; portable links remain the authoritative routing.

Do not infer that archival makes all old clauses obsolete. The original Intermediate Work Products handoff, approved graph designs, owner rulings, applied migrations and still-needed scoped contracts retain their governing significance until their precise replacements are reconciled. Preserve traceable source and dispositions for every surviving requirement. A draft or observed implementation cannot override an explicit owner decision. Obtain HITL confirmation of the final overall direction and genuine material conflicts before final specification publication. No blanket runtime, data, DDL or deletion authorization follows from the documentation reset. See [PRP-005](PRP-005_Reconciliation_and_Compliance.md) and the [historical reconciliation checkpoint](../archive/documentation-reconciliation-20261127/review-checkpoint-r6/PRP-005_Reconciliation_and_Compliance.md).
