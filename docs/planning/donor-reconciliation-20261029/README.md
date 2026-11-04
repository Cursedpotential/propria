# Propria donor reconciliation — 29 October 2026

Owner assignment: inspect each discussed donor and reconcile its actual features, examples, cookbooks, plugins and add-ons with the existing Propria code. Identify direct reuse, required adaptation, excluded components and missing integration. This directory contains analysis, not implementation or deployment evidence.

Byline: Codex, coordinating Code Evaluation, Architect and donor research agents.

## Chosen donors and historical references

Owner correction, 30 October: reconcile the chosen donors, not every application mentioned in an old conversation or reference list. The active assignment and canonical SBV identity are in [CHOSEN-DONORS-20261030.md](CHOSEN-DONORS-20261030.md). That register is a bounded current review wave, not a claim that the complete chosen set has been recovered.

`INVENTORY.json` starts with all 127 rows in the older Workbench donor register and later selections in `UNIFIED-TOOLSET-20261028.json`. It now has 155 entries: the reconciled 152-entry snapshot plus three owner-supplied Surreal candidates on 30 October. Entries include aliases and grouped references, not 155 distinct approved or audited donors. Complete conversation coverage and complete source audits remain unfinished.

The inventory is being reconciled against later owner build kits, Engram, Docstore where reachable, source manifests, forks and the current conversation. Every row retains its origin. An absent or unresolved project identity is recorded explicitly rather than filled with a guessed repository.

## Current assignment

| Donor | Reviewer | Status |
|---|---|---|
| INITE Brain | Existing `reconciliation_document` agent | Chosen-donor source reconciliation in progress |
| Taro | Existing `docstore_publication` agent, reassigned from completed publication work | Completed source reconciliation in `CHOSEN-TARO-AUDIT.md`; no application changes or deployment claimed |
| Synapse | Separate chat `01a18cbe-ee89-7d10-a0ce-8c3103b7c6c4` | Active; bounded free Ultra comparison completed and being checked against source |
| RAGFlow | Separate chat `01a18cbf-0c73-7ad3-846f-5dcb4344ea1d` | Active source reconciliation |
| SurrealFS | Separate chat `01a18cbf-267f-7e62-a6e1-b4266afbe6a4` | Active source reconciliation |
| SBV | One canonical entry in the chosen register | Historical aliases consolidated; complete source review not yet assigned |
| Other historical references | No automatic assignment | Recover actual owner selection before adding work |

## Required report contents

1. Exact donor identity, retained revision, current upstream revision and source availability.
2. Feature-by-feature inventory based on inspected implementation, not marketing descriptions.
3. Direct reuse, adapt, omit from integration, or missing: each tied to upstream symbols and current local files.
4. Official examples, cookbooks, sample applications, plugins and add-ons, including what each contributes and whether its source was inspected.
5. Existing Propria code that already implements or duplicates the feature; keep, extend, replace or retire recommendation.
6. Data, identity, API, authorization, workflow and UI integration requirements; dependency and licensing observations.
7. One cohesive application composition, using existing infrastructure and hosted databases.
8. Minimal preflight and concrete live acceptance actions; local tests never establish deployed integration.
9. Gaps, unresolved owner decisions and evidence limits. Source inspected, code adapted, wired, deployed and accepted are separate states.

## Scope and current corrections

- Preserve original packages, source/version identity and all unrelated uncommitted work. Do not delete files, apply database changes, install, deploy or alter host lifecycle during this audit.
- The existing original-file catalog remains active. Canonical originals belong in the B2 Case Vault; a unit is a logical package, not a Docker container.
- Use the existing hosted SurrealDB infrastructure. Embedded tests do not prove hosted integration, and no embedded application fallback is intended.
- Derived works are stored directly in SurrealDB and accessible through SurrealFS. Analyze the actual donor schema before choosing how to avoid duplicate canonical payloads.
- PostgreSQL canonical application records and retention of processed outputs were tentatively reopened by the owner's latest comment. Document the alternatives and affected records; do not silently execute either the earlier deletion plan or a retention migration.
- No Neo4j or Weaviate reintroduction. No new containers. Agent-memory redesign remains deferred.
- Donors feed one Propria application. Inspect actual source before promising an embed, a ready-made connector or complete application reuse.
- The owner requests minimal tests and acceptance through deployed behavior. This planning assignment does not itself deploy the donor integrations.

## Source availability

Engram search returned historical owner and assistant discussions during this audit. Native Docstore search returned HTTP 500 on 29 October. Fresh health, diagnostics, search and memory recall succeeded on 30 October without a repair in this pass; preserve the earlier failure as history. The new reconciliation still requires separate exact publication/index/readback receipts. Local retained source and official upstream repositories remain available.

## Current handoff

Read `RECONCILED-DONOR-ROUTES-20261030.md` for retained work and donor routes, `SURREAL-TOOLS-AND-SKILLS-20261030.md` for the new candidates and installed skills, and `FREE-AGENT-REVIEW.md` before reusing either free-agent output. Successful source tests and commits are not live delivery: Workbench still serves `6818b9dc3a626cdc4af57bd1ee6b984d7373c36f`, and its new unit-list API returns Not Found as of the 30 October check.
