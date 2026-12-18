**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Agent Chat component map

Owner selection: TanStack AI and Ant Design X, 2026-11-13, chat
`01a1d764-0e25-7de1-92e6-1b57078cbaf9`. The previous Vercel chat was planned source,
not a deployed integration. React/Vite remains the application framework.

| Component / library                 | Current responsibility                                                                                                                                                              |
| ----------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `agent-chat-controller.tsx`         | One durable session, TanStack stream, drafts, model mutation and recovery above both presentation hosts.                                                                            |
| `agent-chat.tsx` / `agent-chat.css` | One surface moved between the right-side dock (`docked`) and the full Agent Chat page (`expanded`); full messages, composer, model/history controls, actual tool events and errors. |
| `@ant-design/x`                     | `Bubble.List` and controlled `Sender` presentation.                                                                                                                                 |
| `@ant-design/x-markdown`            | Message markdown with raw HTML escaped.                                                                                                                                             |
| `antd`                              | Local `ConfigProvider` reads inherited workspace tokens; searchable session/model `Select` controls. No global reset.                                                               |
| `@tanstack/ai-react`                | Stream lifecycle, message/tool state, client action execution and WebMCP registration.                                                                                              |
| `@tanstack/react-query`             | Session list/detail/config reads, session creation and invalidation.                                                                                                                |
| TanStack Router                     | Shareable `view=chat` and `chat=<session-id>` state; source coordinates survive navigation.                                                                                         |

Versions and integrity are pinned in the Workbench `package-lock.json`.
Owner correction, November14 at03:12–03:15EST: the compact card must contain a
working text field and recent replies. It is a working surface, with the same
card frame, cobalt outgoing bubbles and controls when expanded. This supersedes
the earlier read-only chat summary rule, without changing other module ownership.
Owner choice, 2026-11-22 19:06 EST ("Go with A: right-side chat dock"): the compact card is replaced by a
right-side dock beside every workspace view; the dock keeps the working composer and replies.
The controller is mounted once outside the movable portal: expansion and client
tool navigation must preserve the selected chat, draft and response in progress.

`lib/agent-chat-client.ts` owns the same-origin `/api/agent-chat` contract.
`lib/agent-workspace-tools.ts` exposes actual navigation and retained-source reads
to both chat and compatible browser WebMCP agents. Unsupported browsers retain
the direct client-tool path.

The existing Context reader retains `view=context`; it is reachable from Agent
Chat and exact source links. Its reader behavior and source-type boundaries are
independent of composing a new agent conversation.

Backend: `server/api/agent_chat_routes.py`, mounted by Workbench `app/assembly.py`.
`server/agent_chat/` validates AG-UI wire messages and stores subject-owned sessions
in the existing `propria.platform.agent_chat_session` table. Model choices come
from the actual proxy catalog and persist on idle sessions; active/pending-tool
turns keep their executed alias. Unknown tool support remains unknown; a model
explicitly advertised as text-only receives no client tools. The model stream uses
`server/core/llm.py` and the existing LiteLLM proxy. Browser state is a working
projection; the API transcript is loaded again after refresh. Chat is context.

Verification includes pure protocol tests, existing-service store/model tests,
the Workbench build/lint/smoke/Storybook commands and the served browser journey
on the existing VPS devbox. Source/build success and deployed behavior are
separate states; see the task receipt for the latest actual results.
