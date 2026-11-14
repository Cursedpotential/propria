# Agent Chat component map

Owner selection: TanStack AI and Ant Design X, 2026-11-13, chat
`01a1d764-0e25-7de1-92e6-1b57078cbaf9`. The previous Vercel chat was planned source,
not a deployed integration. React/Vite remains the application framework.

| Component / library | Current responsibility |
|---|---|
| `agent-chat.tsx` / `agent-chat.css` | Expanded chat, saved-session history, composer, actual tool events, errors and interrupted-action recovery; compact read-only summary. |
| `@ant-design/x` | Controlled `Conversations`, `Bubble.List`, and `Sender` presentation. |
| `@ant-design/x-markdown` | Message markdown with raw HTML escaped. |
| `antd` | Local `ConfigProvider` adapting Ant components to approved workspace colors; no global reset. |
| `@tanstack/ai-react` | Stream lifecycle, message/tool state, client action execution and WebMCP registration. |
| `@tanstack/react-query` | Session list/detail/config reads, session creation and invalidation. |
| TanStack Router | Shareable `view=chat` and `chat=<session-id>` state; source coordinates survive navigation. |

Versions and integrity are pinned in the Workbench `package-lock.json`.
`lib/agent-chat-client.ts` owns the same-origin `/api/agent-chat` contract.
`lib/agent-workspace-tools.ts` exposes actual navigation and retained-source reads
to both chat and compatible browser WebMCP agents. Unsupported browsers retain
the direct client-tool path.

The existing Context reader retains `view=context`; it is reachable from Agent
Chat and exact source links. Its reader behavior and source-type boundaries are
independent of composing a new agent conversation.

Backend: `server/api/agent_chat_routes.py`, mounted by Workbench `app/assembly.py`.
`server/agent_chat/` validates AG-UI wire messages and stores subject-owned sessions
in the existing `propria.platform.agent_chat_session` table. The model stream uses
`server/core/llm.py` and the existing LiteLLM proxy. Browser state is a working
projection; the API transcript is loaded again after refresh. Chat is context.

Verification includes pure protocol tests, existing-service store/model tests,
the Workbench build/lint/smoke/Storybook commands and the served browser journey
on the existing VPS devbox. Source/build success and deployed behavior are
separate states; see the task receipt for the latest actual results.
