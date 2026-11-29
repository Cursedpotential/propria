# Part 1 — Propria UI/UX implementation handoff

**Owner direction: November 29, 2026. Primary task: [TASK-73](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-73).** Give this handoff to the main UI/UX chat. Give Part 2 to its structural donor agent when needed. Link both handoffs and their resulting integration notes back to TASK-73.

Companion: [Part 2 — donor structural agent prompt](HANDOFF-2026-11-29-donor-structural-agent-task73.md).

## Your role and outcome

Own the coherent Propria user experience, frontend integration and visual design. The owner specifically assigns **SBV, Retab, Extend and Timesketch** to the UI chat, including their useful UI behavior and how they look in Propria. This is an ownership assignment, not a finding that their complete integrations already work.

Build a usable, source-grounded workspace for discovering and reconstructing material, adopting packages, reading documents and communications, reviewing extraction, investigating relationships and timelines, and developing living work products. Preserve the full agreed functionality while making it manageable. The 110-capability work-product scope must survive the simplification of the interface.

Use the actual donor implementations and existing Propria capabilities. Integrate them into one experience with shared selection, source context, navigation and state. Do not replace mature donor functionality with superficial visual imitations or create separate competing applications.

The owner rejects the existing Search, Container Studio and intake screen organization. Reuse their working contracts and code while redesigning the interaction. The seven original concept mockups are the direction to develop, not finished implementation specifications.

## Working authority and context

The canonical repository is Cursedpotential/propria. The clean main checkout verified during the November 29 synchronization is E:\AI_Workspace\Projects\Propria-fresh. The previous shared checkout, E:\AI_Workspace\Projects\Propria, retains other lanes' pending work. Build, process, test and run integrations on the existing authorized VPS/devbox; the workstation is a control endpoint.

This handoff's code inspection baseline is d395aef952c955897545551ea171632cdceb3a5f. Check current main, applicable AGENTS.md instructions and current Stele ownership before editing. The shared checkout has concurrent work and an older local HEAD; a dirty status does not by itself identify changes absent from current main. Preserve other agents' changes and use the established scoped publication workflow.

Read the current Git versions of the documents below, starting with the sections needed for the active screen. Docstore currently has indexing/currency gaps, so its results alone do not establish the latest specification.

- [Five audit and plan families](https://github.com/Cursedpotential/propria/blob/main/docs/reviews/five-audit-status-20261128/README.md)
- [UI/UX audit, owner amendments and implementation seams](https://github.com/Cursedpotential/propria/blob/main/docs/design/ui-ux-audit-20261128/README.md)
- [Seven original concept mockups](https://github.com/Cursedpotential/propria/blob/main/docs/design/ui-ux-audit-20261128/GALLERY.md)
- [Donor adoption contract](https://github.com/Cursedpotential/propria/blob/main/docs/specifications/donors/adoption-contract.md)
- [Current graph conformance and remaining work](https://github.com/Cursedpotential/propria/blob/main/docs/reviews/five-audit-status-20261128/graph-verification.md)
- [Work-product specification](https://github.com/Cursedpotential/propria/blob/main/modules/Probata/probata/docs/specifications/intermediate-work-products.md)
- [Work-product revision/dependency contract](https://github.com/Cursedpotential/propria/blob/main/modules/Probata/probata/docs/contracts/intermediate-work-products.md)
- [Current Holdings integration handoff](https://github.com/Cursedpotential/propria/blob/main/docs/handoffs/HANDOFF-2026-11-28-holdings-development-plan.md)

Use TASK-73 as the owner-requested anchor for this UI/UX handoff and its delegated structural work. TASK-72 remains related prototype history. Preserve existing task ownership: TASK-20 for Studio; TASK-21 for native communications; TASK-22 for AI-source review and Brain publication; TASK-23 for typed graph/work products; TASK-69 and its existing builders for Holdings; TASK-27 for shared runtime work. Check current owners rather than starting duplicate lanes.

## Experience and visual direction

Create a dense, calm, professional workspace in the existing dark slate/blue visual system. Use installed design tokens and components; preserve keyboard use, focus visibility, meaningful labels, accessible contrast and non-drag alternatives. The owner's font preferences are IBM Sans for display, Source Sans for documents and Source Code Pro for monospace; reconcile these with the existing approved tokens and available assets rather than installing a separate design system.

Keep source reading and navigation efficient. The user should be able to search, inspect a result, open the precise source or revision, compare related material, inspect a candidate or work product, and return without losing selection, filters, position or scope. Use tables, inspectors, synchronized viewers and context panels where they support that work. Do not force every task through a long wizard.

Distinguish physical containment, package membership, logical collections, reconstructed interactions and analytical relationships. Preserve original native threads and independent occurrences when presenting reconstruction. Keep event time, statement/recording time and later knowledge time distinct; unknown and uncertain dates must remain visible.

Show meaningful product states: loading, empty, partial coverage, truncated, unavailable, failed, stale, pending review and completed. A healthy endpoint, queued job, provider write or rendered graph is not automatically a finished user operation. Keep internal engine details out of ordinary flows unless the user needs them to make a decision.

## What can be wired first

Start with this complete journey:

**Search or browse → inspect a selected occurrence → open the exact original/native reader → inspect processing/chunk/review state → return to the same selection.**

| Surface | Start now | Boundary |
|---|---|---|
| Source discovery and inspection | Existing names/search, roots/tree, copies/history, catalog metadata and bounded previews through Propria clients. | Show actual scope and coverage. Keep recorded-version access distinct from opening the current provider file. |
| Adopted-package workspace | Reopen an existing workspace, show membership/manifest, source versions and existing placement/processing receipts. | Reopening and reading must not perform adoption, movement or extraction. |
| Original/native reading | Exact source-reader pagination, original-file access, existing attachments and bounded message previews. | Preserve occurrence, version, generation, record ordinal and return navigation. Do not silently substitute the latest generation. |
| Processing and review inspection | Runs, actual stage/error state, P2 chunk plans and P3 held-candidate/source-span inspection. | Keep queue truncation and unavailable worker/state visible; inspection must not submit a decision. |
| Retained work/context | Existing saved-work text and exact revision/source links. | This does not establish a general living-work editor or completed Reference/Analysis publication path. |

Existing guarded actions also exist: source annotations, metadata/chunk/candidate review controls, Studio proposal decisions and package processing. Reuse their actual operations, revision checks, idempotency behavior and returned receipts. Validate each action's supported state with its owning lane before activating it in the redesigned workflow. Do not create a second approval system.

Useful existing frontend integration points are under the current [Workbench source root](https://github.com/Cursedpotential/propria/tree/main/modules/Probata/probata/modules/workbench/web/src): search-client, studio-client, platform-catalog-client, context-reader-client, unit-assets-client, source-message-preview-client, intake-client, review-client and intermediate-client. Existing callers include the unit workspace, ContextMessageReader, SourceMessagePreview, UnitAssetsPanel, processing page, WaitingOnYou, retained-context and the search inspector. Reuse their data/error handling while changing the presentation.

One concrete frontend defect needs attention if used: the inspected /sources redirect drops query and fragment context. Use the canonical workspace selection helpers or fix that redirect narrowly before relying on it for deep links.

## The four donor lanes you own

| Donor | UI chat's responsibility | Structural/backend coordination |
|---|---|---|
| **SBV** | Integrate the existing engine's complete relevant communications experience: threads, participants, messages, calls, media, attachments, search/filtering, detail, print/export and original-source return. | The engine direction is settled. Preserve native fidelity and coordinate remaining selected-thread/attachment publication with its owner. Delegate code extraction, packaging or interface repair; do not reopen parser design without a demonstrated defect. |
| **Retab and Extend** | Adopt the full relevant functionality of both, including native-format viewing, source alignment, OCR/layout review, structured extraction, annotation, editing, comparison and review. Preserve their distinct useful features in one document workspace. | Delegate import/dependency/worker/asset integration and component restructuring. Shared save, work identity and revision ownership must use the existing Reference/Analysis contracts and work across Analysis and Legal. An open-source UI/SDK does not provide its proprietary hosted service. |
| **Timesketch** | Integrate the near-whole relevant investigative experience: dense event exploration, filters, temporal context, annotations, query history, saved views, stories and applicable analyzers. | Reuse actual fork logic. Existing timeline reads are a starting point; the current timeline-derived graph is not the full typed graph. Coordinate saved-state, analyzer execution and temporal/query semantics with their owners. Preserve the current React/Surreal direction. |

The other donor and component work keeps its existing owners. Dremio-derived catalog components and RAGFlow-derived previews already offer reuse opportunities. RAGFlow belongs in the adopted-package Intake/processing experience. The combined vector workspace remains tied to real supported retrieval APIs. Filestash and Spacedrive are active Holdings component applications with their own owners; a particular plugin/VFS failure does not block every existing Holdings read route.

Keep substantive Geo/Dawarich work deferred. Treat Semantica as legacy/retirement-candidate dependency work, not a new UI integration target. Evidence promotion, substantive analytical methods and unfinished identity/typed-publication semantics retain their owning design and implementation lanes.

## How to use Part 2 — protect this chat's context

You own product decisions, screen composition, interaction and final integration. Use **Part 2, the Donor Structural Agent Prompt**, whenever progress would otherwise require substantial donor-code archaeology or structural changes.

Delegate when the work involves transitive imports, package/module structure, dependency collisions, CSS scope, workers/WASM/assets, browser/server separation, extracting reusable donor behavior, component interfaces, or replacing obsolete donor-specific integration boundaries.

1. Choose one bounded donor capability and define the UI result you need. Do not send an agent to “finish all donors.”
2. Give the agent the complete Part 2 prompt plus the short assignment below. Send relevant source/contract links and existing public types; do not forward this entire conversation or every audit.
3. Agree disjoint owned files. Keep shared shell/selection/transport changes coordinated. Parallel agents may work only where ownership does not overlap.
4. Continue UI work against the existing contract or an explicitly labelled isolated fixture while the agent works. Do not silently substitute fixture data for failed production reads.
5. Receive the agent's compact integration return. Read its public interface, entry point, usage example, verification limits and blocker list. Detailed source exploration, full diffs, logs and ledgers stay in saved project files.
6. Integrate the returned component/module and verify the actual user journey. If the interface is wrong, send a focused follow-up to the same agent rather than restarting its investigation in this chat.
7. If the result needs an unfinished backend contract, retain the useful frontend work and hand the exact missing operation/type to its current owner. Do not implement a competing service or storage model.

Use this assignment shape when dispatching Part 2:

    Donor and capability:
    User-facing result:
    Existing component/client/contract to preserve:
    Expected inputs, callbacks and returned data:
    Exact files or directories the agent owns:
    Files/owners it must coordinate with:
    Required format/source fixture and acceptance behavior:
    Implementation, commit and deployment scope already authorized:

Keep a small integration ledger here and link its durable record to TASK-73: capability, agent, current public interface, artifact/commit, verification status and remaining blocker. Keep long donor feature ledgers and implementation evidence in the repository. TASK-73’s completed audit record does not imply that subsequent UI integration is already complete.

## Delivery and acceptance

Deliver working, reviewable frontend increments with real data on supported paths, preserved source navigation, useful error/empty/partial states and the actual donor functionality selected for the increment. Capture the relevant rendered states and keyboard behavior on the authorized remote environment. Verify code before broadening tests; each test should resolve a real integration risk.

Save and commit owned code, mockup references and integration notes using the project's existing workflow. Preserve original image bytes and historical reports. Record source commit, deployed revision when applicable, verification scope and open dependencies. Keep implemented, tested, deployed and owner-accepted distinct.

The existing prototype/frontend scope does not itself authorize backend schema changes, new services or production rollout. Continue autonomously within the active authorization and coordinate dependencies with their existing owners; only a genuine unresolved product or architectural choice needs to return to the owner.

## Handoff status

- **DEAD:** Preserve the retired-system rulings in the current root AGENTS.md; this handoff reactivates no retired service.
- **PIVOTED:** Donor capabilities belong in the shared Propria experience and existing module contracts.
- **RULINGS:** TASK-73 is the owner-requested anchor. The UI chat owns SBV, Retab, Extend and Timesketch integration and presentation, and delegates bounded structural work using Part 2.
- **UNCOMMITTED:** No application code changes accompany these two handoffs. The previous shared checkout's pending work remains with its existing lane owners; inspect its recovery checkpoint under TASK-74 before reconciling those files.
- **BLOCKED ON OWNER:** No additional decision is needed to begin the verified UI slice or a bounded structural assignment. Record any new contract or product decision in its owning task before changing that scope.
