# Agent Chat implementation and live validation

Owner: Matt Salem. Implementation: Codex, 2026-11-13; final live checks 2026-11-14.
Request: repurpose a Context/Knowledge dashboard card for Agent Chat. Owner chose
TanStack AI, WebMCP page control and Ant Design X in chat
`01a1d764-0e25-7de1-92e6-1b57078cbaf9`. Vercel was planned, not deployed.

## Source

- The compact Context card becomes Agent Chat, retaining twelve dashboard cards.
- Exact Context reader links continue using `view=context`; Agent Chat uses `view=chat`.
- Ant Design X supplies the conversation list, messages and composer; TanStack AI
  owns streaming and tool state, with TanStack Query/Router for server/view state.
- Saved sessions use immutable Workbench subject identity and the existing
  `propria.platform` database. Chat does not enter evidence or invoke ingestion.
- Shared tools navigate modules, list/select created containers, open exact
  source versions and read retained source metadata/record pages. WebMCP publishes
  the same handlers in compatible browsers.
- Tool calls wait for actual client results; failures, partial responses and
  interrupted actions remain visible and retained.

## VPS source verification

Exact task-source overlay (23 source/configuration files, including the unchanged
Python configuration) was verified with SHA-256 on `ovh-files`, existing devbox
`devbox-pd3xc78ahqkfswq12bpfqgy1-20261112T152913` (hostname `6a54ca90b877`),
as `kasm-user`. Remote source:
`/home/kasm-user/workbench-audit/agent-chat-20261113/source`.
Runtime: Node 22.23.5 and Python 3.12.3. No workstation checks establish acceptance.

- Targeted Ruff lint and formatting: pass, Ruff 0.15.17, actual module configuration.
- Protocol regressions: **20 passed**, including stream ordering, expired-run
  recovery and the deployed `SEARCH_SURREAL_PASS_FILE` spelling. The minimal
  environment reports one existing `asyncio_mode` option warning.
- Locked frontend installation, TypeScript/Vite production build, Storybook: pass.
- Focused ESLint on chat, tools and changed dashboard files: pass.
- Full lint: two existing errors in unchanged `studio/consolidation.tsx`
  (`set-state-in-effect`, line 48; `eqeqeq`, line 88), and 47 warnings.
- Smoke: **291 tests; 282 passed, one failed, eight skipped**. The failure is the
  existing workspace token projection mismatch (sidebar/navigation dimensions).
  Neither token source nor the consolidation component is modified by this task.
- Task-owned npm/uv caches avoid root-owned shared-cache entries. No shared cache
  permissions changed. One frontend verification command ran at a time.

## Existing-service preflight

- Existing `propria.platform` was independently read with the Platform API's
  mounted search credentials using root authentication. Studio's different
  database and stale legacy Agno settings are not used for chat.
- The existing proxy advertises alias `default`; successful model execution is
  a separate check below.
- The devbox's existing Keycloak service account reaches authenticated Workbench
  OpenAPI. Credentials stay in its existing secret mount; none are transferred.

## Deployment and actual served workflow

- Initial source: main `4c0bada14`. The first deployment exposed a real
  `PASS_FILE`/`PASSWORD_FILE` configuration-name mismatch. Repair `5677b88ba`
  adds compatibility with the existing deployed search secret; no credential
  value, mount, service or database was added.
- Final deployment: Coolify `wrqw4bienj3hs6djzqnk6unf`, existing
  `propria-platform-api` / `rz41wqhpjfh1rj796ixvjhfs`, main `5677b88ba`.
  Finished **2026-11-14 05:05:52 UTC**; independently read back as
  **running:healthy**. This deployment also includes the Catalog lane's
  separately verified `300f5c699`; its acceptance belongs to that lane.
- User entry: <https://workbench.tilapia-skilift.ts.net/workspace?view=chat>.
  Verified in Chrome **157.0.8103.78**, entirely inside the existing VPS devbox.
- Actual New chat, Enter submission, proxy `default` reply and durable readback:
  pass. The first small completion took approximately **2.146 seconds** in this
  run; this is one observation, not a latency benchmark.
- Reload restored the same conversation ID and exact retained messages. A model
  call to `open_workspace_module(module=metadata)` changed the actual interface;
  chat stayed mounted, the real result was submitted, and the model's follow-up
  was saved. Native WebMCP then returned to Agent Chat with that session intact.
- Native `document.modelContext` exposed all seven shared tools. Direct
  `executeTool` navigation to Metadata and back passed. This browser had WebMCP
  enabled; native WebMCP availability still depends on browser support.
- Stop during a response retained one aborted assistant turn. Reload saved chat
  and a subsequent real response completed in the same history. The model
  included the recovery marker along with additional text; no exact-output or
  factual-accuracy guarantee is inferred from that response.
- A truncated history submission was refused with **409**. Another existing
  tailnet principal could not read the machine-owned chat (**404**); an invalid
  bearer was rejected (**401**). Browser automation used the existing devbox
  service account, not the owner's human login.
- Visual review at **1672 × 941** matches the approved workspace palette and
  geometry; chat has no horizontal page overflow. Actual served screenshot:
  `C:/Users/matts/.codex/visualizations/2026/11/14/01a1d764-0e25-7de1-92e6-1b57078cbaf9/agent-chat-live.png`.

Remote artifacts under
`/home/kasm-user/workbench-audit/agent-chat-20261113/browser/`:
`acceptance.json`, `first-response.json`, `tool-continuation.json`,
`recovery-diagnostic.json`, `deployed-first-response.png`,
`deployed-agent-chat.png`, and `network.jsonl`.
The one verification conversation remains under the existing machine principal;
no owner chat or source/corpus record was modified or purged. The opt-in direct
database test module was not run: direct service credentials were not copied
into the devbox. Actual persistence/model behavior was verified through the
deployed authenticated API and user interface instead.

The first apparent reload failure was the automation harness changing from its
temporary machine Authorization header to a different tailnet identity between
driver connections. Independent machine-authenticated readback and a continuously
authenticated reload both passed; this was not a product data-loss result.

Coordination is saved and independently read back in Engram
`conv_zEjtwPgVpZ4byL9BDld9h`. Related Docstore records were checked before this
receipt update. This does not establish Docstore indexing/publication.

The deployed engineering journey above is verified. Owner visual acceptance and
broader arbitrary workspace control are not claimed: the published actions are
the seven navigation/container/source-read tools listed in the implementation.
