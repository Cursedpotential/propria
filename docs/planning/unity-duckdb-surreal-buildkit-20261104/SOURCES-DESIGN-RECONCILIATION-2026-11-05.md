# Sources structure reconciliation — 2026-11-05

> **CURRENT DISPOSITION: DESIGN HOLD.** The prototype reviewed below was subsequently explicitly rejected. E:/AI_Workspace/2026-11-05/con/propria-workspace-preview.html is historical rejected work, never the target to adopt. The owner also ordered the old design system to stop being referenced. The earlier PNG/layout recommendations and proposed presentation component names in this comparison are not active design guidance. Preserve the reusable backend/state contracts and isolated test receipts only. Before a new UI proposal, map exact code-donor components and functionality-donor interactions to the actual current owner mockup; do not invent a replacement layout. Reader-chat rejection was independently read from user messages 01a1acb4-2ab2-7233-8c54-c41b53973994 and 01a1acb5-1b16-7b30-b699-061cf1ad8e0a. All sections below are the historical comparison explaining what was rejected, not an implementation brief.

Status: design comparison and implementation handoff, not approval to release the current UI. Preserve source commit 11fd9e0a7 and the membership contracts. Finish the isolated verification already authorized by Matthew; hold production UI wiring/deployment while the shared reader owner produces the coherent redesigned prototype.

## Current authority and inspected evidence

The owner in reader chat 01a18259-68a7-7621-8356-c86b7ed29fce said: "Every update that you do. You get closer and closer to the original design that we rejected. That we completely redesigned. Absolutely redesigned from the ground up. Every single update you do drifts closer to the old shit that I hated." He then asked: "But if the design is that much different and the UI elements are even different and the overall structure is different. Wooden wiring. A new back end to the wrong front end actually be counterproductive."

These exact messages were read through Codex read_thread, turn 01a1ac8a-fced-7b20-b3bb-8ea198312105. The current reader turn is building a reviewable prototype using the dashboard PNG and Sources research. This report does not mistake a matching palette or working endpoint for owner acceptance.

Inspected images: F:/Users/matts/Downloads/Propria Intelligence Workspace Dashboard.png and the actual Sources build screenshot at modules/Probata/probata/.local/sources-membership-browser-20261105/out4/sources-wide.png. The reference supplies a single shell, selected-source context and stable nine-card hierarchy. The latest owner rule makes condensed cards read-only; illustrative controls in the PNG do not override that rule. The Sources screenshot is an expanded view, so its lack of nine cards is not itself a defect.

Sources interaction authority remains the direct messages in this chat: independent file/folder checkboxes; folder is not automatically a container; the right pane organizes groups/exclusions/destinations; Stage precedes Accept; Accept commits membership metadata; physical saving/moving can happen days later as a separate step; previews may read Head or Tail.

## Actual component composition and structural mismatches

Current expanded chain: app/unit-workspace/page.tsx → SourcesView → SourcesModule/SourcesHeader → IntakeMode → SourcesFrame → VaultTreePane, AssemblyBrowser or StudioVaultFile, AssemblyPane. These are current source facts, not the redesigned target.

| Observed structure | Required reconciliation | Owner / reusable boundary |
|---|---|---|
| The page renders Source Package and Back to all cards; nested SourcesHeader renders Sources and a second Back to all cards. Both appear in the actual screenshot. | One expanded-view heading, one return control and one selected-source context. Remove nested application chrome from the final composition. | Shared shell/reader owner owns the page and expanded header. Sources owner supplies content and assembly controls. |
| Intake/Catalog mode tabs are followed by Discover/Containers/Packages/Missing links screens. This exposes the older app's organization inside the new shell. | Prototype the owner workflow first: browse and inspect, organize, stage/accept, later placement, and reopen accepted membership. Do not treat the existing tab hierarchy as a requirement. No new top-level dashboard card. | Shared design owner chooses presentation. Sources state/API can be reused without these wrappers. |
| SourcesCompactCard reports global proposed/accepted counts and offers Open Intake plus Catalog. | A read-only summary of the selected scope or the window's actual work/output, with a clear Open action. Distinguish pending, accepted and physically placed; no edit/process controls in card form. | Replace compact presentation in the shared card contract; retain relevant data queries only after scope is explicit. |
| /sources renders UnitIntakeWorkspace, while /workspace?source_mode=intake opens the new Sources composition. The browser probe reached two different workflows. | One canonical Sources experience and deliberate legacy-route handling preserving source locators. A renamed route is insufficient if it opens the rejected workflow. | Router/shared shell owner; Sources owner provides the expanded body. |
| Accepted container target, checked references and preview focus are independent, but the outer context can still say No source selected while a real folder is open. | Keep those states separate, while presenting their meaning explicitly: browsing location, organizing target and selected source/version. Use one shared source binding when opening the full reader. Never invent a B2 pin from a mounted path. | Shared context contract with reader/native owner; assembly retains exact observations. |
| Every pending file has its own package-name text input, and accepted packages/members form long repeated field lists. | Prototype explicit package groups and an included/excluded review area, with item-level edits expanded on demand. Preserve precise membership semantics rather than simply restyling the repeated form. | Sources presentation replacement; retain typed membership client, revision commands, draft reconciliation and conflict recovery. |
| SourcesFrame uses fixed CSS columns. Narrow mode can hide Locations, but pane resizing and remembered dimensions are absent. | One reusable expanded split workspace with collapsible Locations and accessible resizing, aligned to the reviewed desktop layout. | Shared layout owner with Sources integration. Existing CSS is an isolated tested iteration, not final layout authority. |
| The center preview and right draft are independent, which fits the requested workflow. Head/Tail reads are bounded. | Retain this behavior. Full original/processed reading must enter the redesigned Viewer and return with selection, revision and reading position intact. | Keep preview/client contracts; shared Viewer owns presentation and navigation. |

## What should carry forward

- Typed revisioned membership client and exact enumeration traversal, including incomplete-coverage handling.
- Independent pending selection, explicit include/exclude decisions, manual grouping and accepted membership revisions.
- Stage freezes the reviewed command. Accept sends the exact idempotent command; unknown acknowledgements retain its retry identity. Confirmed rejections can be revised without losing choices.
- Synchronous accepted-draft reconciliation, including navigation/unmount recovery.
- Bounded Head/Tail backend reads, explicit ranges and decoding notes; canonical/legacy path-cache correction.
- The separate future Placement API boundary. No placement button is wired until the real contract and redesigned entry/return flow are verified.

## Next presentation work, held for the coherent prototype

1. Shared design owner shows the nine-card overview and expanded Sources/Viewer/Placement transitions together, including one return route and persistent context.
2. Map the prototype to new or replaced presentation components: shared ExpandedWorkspaceLayout, SourceSummaryCard, SourcesOrganizerView, package-group review, and separate PlacementView. These are proposed responsibilities, not prescribed final component names.
3. Reuse the tested state/client contracts behind those components; remove obsolete nested headers/screens from the user flow after the replacement is approved. Preserve source files/history; do not overwrite concurrent work.
4. Verify the actual user journey from card to selection, grouping, Stage, Accept, later Placement and back, with a real committed source revision. Compile success, a screenshot and a successful endpoint remain separate checks.

No additional production UI wiring or deployment was performed for this reconciliation. The owner-approved cf99 isolated VPS verification continues solely to validate the small preview compatibility fix and preserve useful contract evidence.

## Review of the new shared prototype

Read E:/AI_Workspace/2026-11-05/con/propria-workspace-preview.html, SHA256 730f17719f529282727f9be4493401dc80f3e715a8fac495f6e0ebd3d39b9407. This is a source inspection, not a browser-render claim. Its single shell, read-only summary cards, independent preview/checkbox state and first-class Original file / Ingested view / Side by side presentation address several structural problems above.

Before wiring, correct these specific Sources contract gaps in that prototype:

1. The `add` handler immediately copies checked entries into `saved`, increments `membershipRevision`, clears selection and displays "Saved membership." The right pane only has Add selected. Replace this implied one-step commitment with explicit **Stage selection → review frozen choices → Accept membership**. Only Accept advances the durable accepted revision. The owner's later physical Save/Move remains separate.
2. The folder checkbox is currently one symbolic `folder` member added to the set. The real interface needs explicit direct/recursive scope, complete enumeration and mixed state, with item-level exclusions. A folder must not implicitly become a package/container.
3. The example working container is fixed, and the panel lacks explicit package-group, exclude and reassignment decisions. The production Sources organizer needs those controls and must distinguish removing a pending item from accepting an exclusion.
4. Placement is mentioned in Activity text but has no reviewable entry/return view. Add its separate source-to-destination plan, later action and return-state behavior to the coherent prototype before connecting the placement API. It must not be implied by Add selected or Accept.
5. Use "accepted membership revision" for the durable processing input rather than ambiguously calling a committed revision a draft. Preserve draft choices independently. Processing still belongs to Activity and uses exact accepted revision/source bindings.

The reader prototype owner retains presentation ownership. This lane retains membership/selection semantics and reusable client/state implementation. No edits were made to the prototype by this lane.
