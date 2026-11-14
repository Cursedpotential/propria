# Agent Chat implementation and live validation

Owner: Matt Salem. Implementation: Codex, 2026-11-13.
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
- Protocol regressions: **19 passed**, including stream ordering and expired-run
  recovery. The minimal environment reports one existing `asyncio_mode` option warning.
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

## Remaining acceptance

Actual saved conversation/model/tool checks, deployment revision, served browser
journey, WebMCP execution, screenshots and scoped probe cleanup will be recorded
here after they are observed. Store tests needing direct service credentials are
not claimed from the devbox's machine-login preflight.

Coordination is saved and independently read back in Engram
`conv_zEjtwPgVpZ4byL9BDld9h`. That does not establish Docstore publication.

This intermediate receipt makes no deployment or owner-acceptance claim.
