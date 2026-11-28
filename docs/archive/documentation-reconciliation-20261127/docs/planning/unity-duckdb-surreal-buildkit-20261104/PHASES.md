# Build sequence and completion gates

These are future implementation phases. None is marked runtime-complete by creating this kit.

| Phase | Lane | Dependency | Hard exit criterion |
|---|---|---|---|
| P0 | Shared | Explicit implementation scope | Worker reads one selected source version and independently reads a committed Unity-registered table batch using the actual VPS/B2 configuration; exact versions and source revision recorded. |
| B1 | Backend | P0 | Existing detector/reassembly code runs from Unity-backed inventory for one bounded export; every observed occurrence is classified or explicitly unresolved, with complete coverage reported honestly. |
| F0 | Frontend | Contract | Existing Workbench can typecheck the contract/client changes and display all documented processing/error states without inventing successful results. |
| B2 | Backend | B1 | One selected export publishes a durable batch with native-to-normalized loss accounting, branches/parts, exact source pointers, and missing attachments preserved; replay does not duplicate logical records. |
| B3 | Backend | B2 | Surreal reads back the published messages/relationships, resumes an interrupted projection, and returns an exact resolvable original reference for a selected message. |
| F1 | Frontend | B3 + F0 | In the real Workbench, the owner can find the export, open a message in its full conversation and branch, inspect attachment gaps, and open its exact original. |
| B4 | Backend | B1; placement scope | One reviewed whole-container plan completes copy/verify/location publication/readback with stable IDs and explicit collision/stale-source behavior. |
| F2 | Frontend | B4 + F1 | The existing UI previews the same guarded plan that executes and reads back its verified final location and unresolved status. |
| B5 | Backend/shared | B3 + F1; cutover scope | Source inventory and consumer parity are reconciled, Unity is the selected source authority, old si IDs resolve, and rollback does not lose source or annotation data. |

P0-B3/F1 is the first useful vertical slice. B4/F2 adds physical organization. B5 widens the catalog cutover. Do not postpone the first usable source-reading journey until every domain or every provider is modeled.

Detailed ownership and commands: PHASES.backend.md, PHASES.frontend.md, PROMPTS.backend.md, PROMPTS.frontend.md. GOTCHAS.md IDs are required inputs to each phase. Review existing authorization before asking for anything again; the present task authorizes the scaffold, not execution against the owner's corpus.
