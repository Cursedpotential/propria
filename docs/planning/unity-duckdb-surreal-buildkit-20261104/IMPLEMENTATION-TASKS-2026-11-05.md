# First native export implementation tasks

## Follow-up native reader and Studio membership

| Task | Status |
|---|---|
| Resolve one explicitly included member of a saved Studio package revision and retain the exact source selection through projection | Source implemented. A real embedded Studio membership test adopted an export, excluded it in the next revision, and retried the original revision with identical pins. The real SurrealDB freeze, conflict, completion and legacy receipt checks passed. |
| Reopen an original or ingested conversation by generation in Workbench | Native adapter implemented. Focused ESLint and the earlier Workbench build passed. The approved design assigns AI conversations to expanded Context, with the canonical route and mount coordinated with the reader and shell owners. Authenticated end-to-end readback remains open. |
| Coordinate the worker and Platform release | Keep this patch separate from the current membership and Viewer rollout. Ship the receipt-preserving `superindex-worker` before exposing Studio native dispatch. Reopen a completed frozen run and the prior direct draft after release. |

### Backend release boundary

Commit `d0ea453dce759cc0c8e1b14ae3c2639bd03b32ba` on shared local `main` records the five files matched to the verified VPS candidate. The worker build inputs are `modules/Consignatio/Intake/backend/Dockerfile` and `modules/Consignatio/Intake/backend/src/casebible_index/investigation/native_chatgpt_delta.py`. The Platform API inputs are `native_chatgpt_api.py` and `native_chatgpt_selection.py` in that investigation directory. The focused regression is `modules/Consignatio/Intake/backend/tests/test_native_chatgpt_selection.py`. Placement owns its separate workflow, activity registration and runtime configuration.

The Workbench draft in `modules/Probata/probata/modules/workbench/web/src/components/intake/native-chatgpt-panel.tsx` is a separate integration boundary. Workspace System 1.0.0-rc.1 assigns native AI turns and branches to expanded Context and keeps human Messages in the SBV reader. The existing native adapter supplies the exact unit, member, generation, conversation, branch and message selection. The reader and shell owners coordinate its mount and the return route to Sources or Search. Before enabling Studio dispatch, verify the combined worker on the server. After release, verify the completed frozen receipt and reopen the earlier direct export through the authenticated reader.

### Server-side backend verification

- Existing `ovh-files-ts` devbox, isolated source-only snapshot `/home/kasm-user/workbench-audit/native-backend-fcba5e5be39c-r2`. Base `8609bac1194577e6a40f713dfbfdfadcc2038dd8`; archive SHA-256 `c178246fd49d9bb612a0c804feb8e2e8120e796bb43167a6cb48b823cd9ee32d`. The host verified the archive and the devbox verified all five backend candidate files before and after pytest.
- `TEST-RECEIPT-VPS.txt`: **5 passed** on Linux/Python 3.12.3 using real embedded SurrealDB. Covers a Studio-authored saved bundle after a later exclusion, exact generation retry, package and source scope, conflicting receipt pins, worker completion and legacy receipt compatibility.
- `INGESTED-READ-VERIFIED.txt`: the production reader query against a synthetic SurrealDB projection reconstructed the ordered parts and preserved a non-message branch node. Rows from another generation or source version stayed out of the result. The test environment resolved `jsonschema>=4.26.0,<5` to 4.26.0.
- This is backend candidate verification. The combined worker image, live dispatch, and post-release authenticated readback remain separate.

### Studio dispatch release gate

The Platform API blocks new saved-Studio native export runs until `PROPRIA_NATIVE_CHATGPT_STUDIO_DISPATCH_ENABLED=1` is explicitly configured. Enable it only after the receipt-preserving Superindex worker is live and verified. Existing generation reads and the direct-draft path remain available. The guard rejects a signed-in Studio request before membership reads or Temporal dispatch.

The server rerun passed all six tests, including the new disabled-dispatch regression, with real embedded SurrealDB. The retained snapshot is `/home/kasm-user/workbench-audit/native-backend-gate-a3ccfc02` on `ovh-files-ts`. Archive SHA-256 `70a3c0bfc15f2e1d9cc9982bd36384804fd18865f22e72986aa3e30df0d7c725`. Both candidate code files matched their manifest before and after the run.

Owner instruction: reconcile first, then start. Implementation chat: `01a1abf5-278a-7c73-bb7a-c1b87d04e88c`. Baseline main: `fd0265314`.

TaskCreate/TaskUpdate are not exposed in this session; this file is the session task list. A checked box requires the recorded live check. Source/test completion is recorded separately from deployment and product acceptance.

| Task | Status | Completion evidence required |
|---|---|---|
| R1: Reconcile kit, latest decisions, current main and reusable seams | Source reconciliation written; live audit in progress | Exact source findings and conflicts in RECONCILIATION-2026-11-05.md |
| P0: Verify actual Unity/DuckDB/Delta/B2 and worker compatibility | Exact B2 GET, source-volume and synthetic external Delta v1 readback passed. Both queues polled after deployment and the Python worker loaded Delta/httpfs. Direct B2 log writes fail on `If-None-Match`; attached Unity SQL fails credential vending | Existing production Activity worker reads the exact source and published Delta generation |
| B1: Select one native ChatGPT export through existing catalog; freeze source/member references | One direct draft registered and independently read back with exact source pin and membership revision 1. No container/home is assigned. This proves the bounded registration, while full Sources assembly remains separate | Coordinator to open the saved draft in the live Workbench |
| B2: Native normalization with mapping branches, parts, metadata and loss accounting | The real export published and independently reopened at Delta snapshot version 1 per table: 23 conversations, 658 mapping nodes and 635 ordered message parts | Separate interrupted-run recovery test remains open |
| DuckDB compatibility floor | Declared `>=2.0.0` per owner; health probe accepts 2.x or newer; `uv lock --check --offline` resolved 331 packages | Verify worker health/extension compatibility on the deployed build |
| B3: Project completed generation into Surreal and verify source navigation | Temporal completed with a Surreal projection receipt and exact counts. Independent Platform readback opened a conversation and matched one native message to its exact B2 source version and JSON value | Separate interrupted-projection recovery test remains open |
| F1: Existing Workbench opens full conversation, selected branch/message and original | Coordinator started the single live run from Catalog and reached the completed conversation reader. Viewer-card placement and explicit return to the nine-card overview are pending plan review | Verify the proposed Workflow → Conversation / Viewer → Back to all cards path after approval and implementation |
| Preserve PostgreSQL retrieval migration and shared unrelated work | Ongoing | Final explicit-path diff and status |

Live registration receipt, 2026-11-05. The Go and Python queues each had one poller. The replacement Superindex worker imported all three native Activities and loaded Delta/httpfs. Before writing, the deterministic draft lookup returned 404 and exact source/version resolution returned zero matches. One registration request returned 202. Independent GET returned 200 with the same exact provider pin, one member, revision 1, and no home/container assignment. The native status route returned `not_started`. The coordinator owns the first processing click. The registration payload and receipt stay in local runtime storage.

Live run and independent readback, 2026-11-05. Platform release `6dac4983e`; worker release `8a34435d3`. Temporal workflow `native-chatgpt-7699a2fe1b80a8a31572146581f35108c0aefd45801e3e71c7888a8bc9eca58e` completed. Surreal projection receipt `ab822db396849a65b74a05a29d8f356e078c206ed6bcaa30203b9e7100fb4dba` returned 23 conversations, 658 mapping nodes, and 635 message parts. The independent live API read returned 23 conversation choices, opened the first conversation, resolved its active node, and reopened one native message from the exact original version at its JSON pointer. The message values matched. Independent Unity lookup and B2 Delta reads returned the same counts from snapshot version 1 for all tables. Unity batch manifest ID `0538c722-51fd-4d8a-9906-38c69a3d2ffc`; table IDs `47f26add-2e37-4766-bcfd-8e079fb859fb` (conversations), `ffd0b12e-0fe2-4881-a74a-0a709a7b0fed` (mapping nodes), and `f09f1aa5-6791-4eda-ab5e-7e687cddfdf5` (message parts).

Physical placement and global source-authority cutover remain later phases B4/F2/B5. No source is moved by the first parsing slice.
