# Owner approval and implementation release

## Workbench palette update · 2026-12-26

The owner approved the message viewer's black canvas, neutral surfaces, teal actions, gray message bubbles and fine edge highlights across Workbench. [Tokens 1.1.0](tokens.json) and [their CSS projection](tokens.css) supersede the November palette. Keep the existing TanStack data and interaction stack. In a raw conversation, show the contact once in its heading. Unified bubbles show the contact and available number, followed by a platform link to the original row. One inline Eastern date/time field jumps on Enter.

## Current scope after the November 28 UI review

The November 5 release record below preserves approval of the original design baseline. Continue to use the [approved workspace visual reference](assets/approved-workspace.png) and current shared tokens, density and accessible control primitives where applicable. For current Search, Container Studio and Intake workflow requirements use [PRP-002 §§4–5](../../specifications/PRP-002_System_Architecture.md#4-end-to-end-intended-workflow) and its owning contracts. The owner rejected the existing interfaces on November 28. The [UI audit and concepts](../ui-ux-audit-20261128/README.md) document redesign direction and exploratory proposals. [TASK-72](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-72) covers isolated synthetic frontend prototypes and proposed read-only adapter seams. Production wiring, backend changes, deployment and live data changes require applicable separate authority. Geo and Dawarich are deferred to their own owner discussion.

The historical package digest identifies the originally reviewed bytes, not the current state of every file in this directory. Later donor and workflow dispositions govern their own scope; this administrative update does not change the reviewed token or asset files or claim current manifest parity.

The owner requested a smaller, tighter menu on November 12 at 11:22 EST. Commit `890c06954cabc82aae5c3ad8d58c3afe076802fa` records the applied dimensions implementing that direction: sidebar 182px to 164px and navigation rows 47px to 32px. The application projection retains these two implemented overrides; the original reviewed token file and its manifest remain preserved. Token parity checks compare the baseline plus these exact overrides, with equivalent hexadecimal color capitalization normalized. The direction is the owner's; the exact dimensions are the recorded implementation.

## November 5 release record

Matthew said **“Begin.”** in the design-system chat on 2026-11-05 at **14:26 EST**, after the completed package was written, checked and described. This authorizes implementation of the completed design baseline through its bounded slice plans. The owner independently instructed the Docstore/backend/coordinator chats to coordinate with the design-kit chat and resume work.

Approved review version: `1.0.0-rc.1`.

Exact reviewed package digest: `c4fdec8d40f9ae5ce528da0752b0ce94f4a551ddafdde7847eea51b35c19609f` (13 governed files, recorded in `approval-manifest.json`).

This approval record supersedes the pending-approval wording retained inside the reviewed document bytes. Those files preserve the exact specification reviewed; this separate administrative record does not silently change token values, card scope or workflow requirements. The existing manifest's reviewed file hashes remain authoritative. A later content change must receive a new revision and appropriate review.

Implementation is authorized; implementation, integration, browser testing, deployment and final owner acceptance are not yet complete. Material deviations still require discussion. No infrastructure upgrade, source deletion, source move or unrelated product redesign is granted by this approval.

Initial ownership: this design/UI chat owns main workspace shell, approved scoped tokens and compact overview restoration. Existing Sources, reader, backend and Docstore owners retain their lanes and coordinate adapters/contracts rather than overwriting each other's changes.
