# Frontend phases

Current visual and interaction authority is [Propria Workspace Design System](../../design/workspace-system/README.md), approved in [APPROVAL.md](../../design/workspace-system/APPROVAL.md). Read it before these older integration phases. "Existing UI" below names integration entry points and services, not permission to preserve the retired shell or rejected layouts. Current slice ownership and independent live proof remain required.

## F0: existing UI contract integration

Own: current Workbench src/lib client types and the existing intake/catalog components. Proposed catalog-ingest-client.ts belongs beside studio-client.ts, not in a new app. Use contracts/run-status.schema.json and CONTRACT.md. Do not mount synthetic fallback data in the real UI.

Gotchas: A7, A8, A9. Dependency: common contract; no dependency on backend internals.

Exit: Existing Workbench can typecheck the contract/client changes and display all documented processing/error states without inventing successful results.

## F1: complete the source-reading journey

Own: intake-mode.tsx, catalog-mode.tsx and the current unit workspace/reader integration, after inspecting their effective local instructions. Display source versus normalized versus projected status separately. Retain branch navigation, missing-attachment explanation and exact source opening.

Gotchas: S5, A5, A6, A7. Dependency: B3 + F0.

Exit: In the real Workbench, the owner can find the export, open a message in its full conversation and branch, inspect attachment gaps, and open its exact original.

## F2: placement preview and receipt

Own: placement plan/action/status UI in existing source/container surfaces. Bind plan and membership revision into the command; show actionable collisions and stale-plan errors. Do not make the owner choose parsers or manually classify every message.

Gotchas: S1, S4, A7. Dependency: B4 + F1.

Exit: The existing UI previews the same guarded plan that executes and reads back its verified final location and unresolved status.

Run the module's real npm build and smoke commands, then use the real deployed API and UI for acceptance. A screenshot or successful typecheck is not the end-to-end result.
