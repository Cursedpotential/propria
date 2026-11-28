---
title: Documentation structure and engineering terminology
date: 2026-11-27
status: accepted
implementation: pending
decision_id: HITL-01
scope: Propria monorepo
author: ChatGPT · GPT-6.2 · 2026-11-27
---
# Documentation structure and engineering terminology

## Context and decision outcome

The owner approved familiar engineering terminology and the proposed shared specification structure, subject to validation against established practice, on 2026-11-27. The owner also directed that this decision be recorded for a later AGENTS.md rewrite, not that the rewrite occur now.

Use `docs/specifications/` for approved cross-module specifications, replacing the proposed term and destination `docs/canon/`. Preserve the existing five PRP subject areas and their ongoing consolidation. This is an accepted organizational decision, not approval of every existing draft, schema, or implementation. The actual relocation, final specification publication, and agent-instruction changes remain pending the consolidation and owner review.

## Terminology

| Term | Meaning |
| --- | --- |
| Specification | Authoritative system requirements |
| Architecture | System structure and component interactions |
| Contract | Interface, data structure, or behavioral guarantee |
| Schema | Machine-readable data definition |
| ADR | Architecture decision record: context, decision, rationale, consequences, and status |
| Standard | Engineering rules and conventions |
| Runbook | Operational procedure |
| Archive | Historical or superseded material |

Prefer established engineering vocabulary over coined terms. Preserve project-specific product names and necessary domain terms. Define their meaning once in the shared glossary. Existing identifiers are not automatically renamed.

## Target repository organization

| Path | Responsibility |
| --- | --- |
| `docs/specifications/` | Shared governing requirements, including the five existing PRP subject areas; detailed shared contracts and standards are linked or maintained here without duplicating executable definitions |
| `docs/blueprint/` | Existing architecture overview, diagrams and specification navigation; reuse rather than create a second architecture index |
| `docs/decisions/` | Append-oriented ADR history and explicit supersession references |
| `docs/planning/` | Active implementation plans and scoped work; not a competing requirements authority |
| `docs/archive/` | Superseded documentation, with replacement references and retained provenance |
| Existing module documentation directories | Component-specific architecture, contracts, standards, runbooks and operational guidance |
| Existing module schema, registry and migration paths | Executable schemas, API contracts, versioned migrations and generated artifacts near their owning implementation |
| Root and scoped `AGENTS.md` | Short navigation and applicable constraints, not copies of full specifications |

These are ownership and routing conventions, not an instruction to relocate every file. Existing functional paths remain unless a verified, coordinated change is warranted. The existing blueprint index remains the entry point until replacement routing is validated. The former canon draft remains historical/provisional material until its individual requirements have been reconciled. An applied migration MUST NOT be edited merely to match a new documentation layout.

## Requirements language and authority

Use uppercase MUST, MUST NOT, SHOULD, SHOULD NOT and MAY with the meanings described by IETF BCP 14 (RFC 2119 and RFC 8174). Lowercase words retain ordinary meaning. Reserve mandatory language for genuine requirements; SHOULD exceptions require a documented rationale.

Agents MUST distinguish approved normative requirements, proposals, historical/superseded decisions, and observations of actual implementation. A proposal is not approved because it appears in a specification-shaped file. A successful source change is not proof of deployed functionality. Each contract has one governing definition and references its owning executable artifacts. On conflict, the latest applicable explicit owner decision prevails; unresolved substantive conflicts go through HITL review. Continue independent work while awaiting a decision.

## Validation against established practice

- [arc42 overview](https://arc42.org/overview/) — supports structured architecture documentation covering context, constraints, building blocks, runtime, deployment, crosscutting concepts, decisions, quality, risks and glossary. Apply these topics within the existing PRPs, not as twelve new competing specifications.
- [Markdown Architecture Decision Records](https://adr.github.io/madr/) — supports versioned structured decision records and a separate decisions directory; it explicitly does not mandate a repository layout.
- [Microsoft Well-Architected: maintain an ADR](https://learn.microsoft.com/en-us/azure/well-architected/architect-role/architecture-decision-record) — supports maintaining decision rationale, status, history and an accessible shared documentation repository.
- [Backstage TechDocs](https://backstage.io/docs/features/techdocs/creating-and-publishing/) — supports docs-as-code, component-local documentation and an index; it allows configurable documentation directory names.
- [RFC 2119](https://www.rfc-editor.org/info/rfc2119/) and [RFC 8174](https://datatracker.ietf.org/doc/html/rfc8174) — establish requirement keywords and the capitalization convention.

Validated 2026-11-27. These references support the principles, not a universal requirement to use the exact Propria directory names. The owner-approved layout is a pragmatic application of those principles; no new documentation framework or deployment is required by this decision.

## Deferred implementation and confirmation

During the existing specification reconciliation, preserve all surviving requirements, reconcile contradictory graph/schema/identity/temporal contracts, and map each obsolete document to a replacement or historical disposition. Verify relative links, ownership, source/version references, and active versus archived status. Do not treat this ADR as DDL or data-migration authorization.

For the later AGENTS.md rewrite, incorporate a short pointer to the approved specifications and the shared glossary; explain normative versus informative content, precedence, scoped module guidance, and the requirement to consult current specifications before changing contracts. Do not paste the full standards into every harness or module instruction file. Reuse the existing progressive-disclosure structure and verify actual harness discovery behavior.

No AGENTS.md rewrite, folder rename, archival move, schema apply, or Docstore publication is authorized by this record alone. Publish the reconciled specifications into Docstore only after consolidation and HITL approval, Codex server repairs, and the Docstore redesign. Retain the original decision and source trace in the repository and Engram.

## Existing source routing

- [Current specification index](../blueprint/index.md)
- [Original canon proposal (archived)](../archive/documentation-reconciliation-20261127/docs/canon/README.md) — destination superseded by this decision; content still requires reconciliation.
- [Owner rulings](../OWNER-RULES.md)
- [Root AGENTS.md](../../AGENTS.md)
- Engram continuation: `conv_GlYqCzeRluIh_rqQ2-qOW`.

## Owner-approved archive-first activation

The owner directed the working structure to be established before the remaining historical audit, with previous documents preserved in the archive and continued requirement extraction from that source. Active module discovery uses explicit references, not junctions. Windows navigation junctions belong only under the parent archive and point to the module's own archive. Portable links to physical module archives remain the repository navigation. Begin updating root and module AGENTS.md to retain progressive discovery: root → relevant shared specification → owning module → exact local contract/dependency. The full cross-harness rewrite and enforcement verification remain TASK-28. The new working baseline does not imply final approval of all draft clauses. Final owner review and Docstore publication dependencies remain unchanged.
