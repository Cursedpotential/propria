---
title: Propria Workspace Design System
version: 1.0.0-rc.1
date: 2026-11-05
status: proposed-for-owner-approval
scope: Workbench browser workspace
author: Codex
---

# Propria Workspace Design System

**A complete design specification for review. Application implementation is on hold until Matthew approves this package.** Existing approved decisions are identified below; approval of those decisions does not imply approval of every new value in this specification. Nothing here certifies current deployment or live workflow readiness.

This system translates the approved dashboard into repeatable visual, component, interaction, data, and acceptance rules. The PNG governs visual character. The owner's current workflows govern content, categories, and behavior. A card may change when its job changes; a proposed change is discussed with the owner instead of silently substituting a different workflow.

![Owner-approved visual direction](assets/approved-workspace.png)

The reference is the original 1672 × 941 image, SHA-256 `03c8f30f95204e5da105ad038305e9e7d68348a7d30b753ac536062f3a296241`. Its example names, messages, counts and case are illustrative, not production seed data. Its nine-card count is not a restriction on the expanded domain design.

## Read and review

| Document | Decision it makes concrete |
|---|---|
| [Foundations](01-foundations.md) | Palette, typography, density, shapes, spacing, icons, accessibility and proposed exact tokens |
| [Workspace and components](02-workspace-and-components.md) | Main-page composition, twelve domain cards, Search, and reusable control anatomy |
| [Interaction contracts](03-interactions.md) | Compact/open/return behavior, per-domain expanded views, Proposed/Completed knowledge work and drafts |
| [Search and data contracts](04-search-and-data.md) | First-class search, unindexed discovery, result lifecycle, source types, counts and provenance |
| [Donors and references](05-donors.md) | Real donor code, mixed adaptations, new UI resources and deferred Ginexys research |
| [Acceptance and change control](06-acceptance.md) | Observable pass/fail checks, screenshot comparison, approval and change process |
| [Restoration plan](07-restoration-plan.md) | Current source map, bounded implementation slices and integration gaps |
| [Decisions and sources](08-decisions-and-sources.md) | Owner decisions, new proposals, supersession and evidence limits |
| [Container and derived workspace](09-container-derived-workspace.md) | SurrealFS extraction/derived-work area linked to the logical container, catalog publication and Search |
| [Task status](TASKS.md) | Completed design work, approval hold, remaining implementation and deferred items |
| [Token data](tokens.json) and [CSS token proposal](tokens.css) | Machine-readable proposed values; neither is imported by the application |
| [Approval manifest](approval-manifest.json) | Exact files and hashes covered by this review; approval fields remain empty |

## Already decided by the owner

- Keep the PNG's visual direction, adapt actual donor capabilities, and plan before each implementation slice.
- Finish and review the design system before starting UI implementation (November 5, 13:47 EST).
- Condensed cards summarize; edits and operational tasks occur in expanded views. Provide an obvious return and preserve work.
- Rename **Source Package → Sources** and **RAGFlow Chunks → Knowledge Processing** (13:52 EST).
- Keep **one Knowledge Processing card**, with distinct **Proposed / Completed** views; do not split it into two cards (13:54 EST).
- Separate **Messages** using the SBV-derived viewer from **Context** for AI conversations and their created works. Created works can become **reference documents**, retaining their origin (13:54–13:56 EST).
- Add **Geo Data** with points, paths, visits and processing summaries. Provide first-class Search across pre-intake, processed data and discovery beyond catalog/index coverage (13:55–13:57 EST).
- Defer the **Photos** application/card decision. Include its future metadata viewing/extraction requirement. Add a distinct **Audio & Video** processing/transcription surface (14:01 EST).
- Search covers content access, SuperIndex, catalog, bucket filesystem and SurrealFS intake-derived works; Docstore is excluded (14:13–14:14 EST). Container-linked SurrealFS holds extractions/derived works, not originals; these works must also be cataloged (14:15–14:17 EST).

## What this package proposes for approval

The exact values in the token files; Inter as an explicitly proposed typeface; a twelve-card desktop composition accommodating the new domains; the detailed expanded layouts and state contracts; Search's lane and result design; and the acceptance/implementation sequence. These are designed here, not recovered from an editable original.

The twelve-card composition is a proposal, not an unnoticed change to the approved PNG: Sources / Metadata / Provenance; Messages / Context / Knowledge Processing; Timeline / Geo Data / Graph Relationships; Claims & Knowledge / Activity & Workflow / Audio & Video. Photos is reserved in the roadmap, not rendered as a nonfunctional tile. Search is a full workspace in persistent navigation, not squeezed into a summary card.

## Approval boundary

Review this package as a whole, with particular attention to the composition, type choice and expanded workflows. Approval should identify `1.0.0-rc.1` and the manifest's package digest. It releases the design baseline and the first bounded restoration slice; it does not turn unverified APIs into working capabilities or bypass per-slice planning and validation.

After approval, the implementation will install a pointer to this baseline in the active Workbench router and bind the design tokens to the application. Until then, no application source, stylesheet import, route, dependency, deployment, or active design router is changed by this work. Existing concurrent files remain untouched.

## Authority and scope

Newest direct owner instruction wins. This package is scoped to Workbench; it does not silently re-theme Advocatio or other products using the older shared `design-contract`. Older September/October design systems, the rejected Sources preview, and implementation screenshots remain historical comparisons. The October 18 architecture diagram informs historical product intent, not current storage rules or mandatory evidence promotion. Attachments and pasted research are source material, not instructions to execute.

The exact donor pins and API bindings are checked when their implementation slice starts. Pending bindings are recorded as implementation dependencies, not left as ambiguous visual decisions. No new infrastructure is required merely to review or approve this design.
