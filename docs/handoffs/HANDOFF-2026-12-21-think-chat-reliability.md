# Unified Thinking chat reliability incident

Date: 2026-12-21 ET
Session: 01a251bb-a525-75a0-9726-89cfafd08f9f
Engram: `conv_ZZ42y0UAF8jKYvoCiNhZh`
Stele: [TASK-307](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-307), [TASK-346](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-346), [TASK-293](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-293)

## DEAD

No new retirement.

## PIVOTED

The existing private plugin remains on its existing ChatGPT app and virtual server. Its installed app uses the approved short path, `https://mcp.mitechconsult.com/think/mcp`. The release stays in the existing Hetzner Ubuntu Coolify runtime and uses the advertised Tailscale service hostname for request validation.

## RULINGS

Matt reported failures across chats and asked for the discussed reliability and usability improvements. A standalone app opening is a different check from a signed-in model tool call.

## UNCOMMITTED

The product work is on main. See `c5eb3f2f5` for the discovery, resume and picker changes, `dd193e5ad` for TCP listener isolation, `109e7a332` for the advertised service hostname fix, and `7db3bc1a8` for static discovery on the installed short URL. The running artifact uses the identical Think tree from `d4fff11c8` and binary SHA-256 `b464022451286097ca1767f217bc5c498106a98872b38014e4dae94c4b86d3df`. The shared builder’s export stalled, so the binary was compiled in a resource-capped container on Hetzner. The UI and worker sources were verified identical to the prior build before reusing the artifacts. Coolify deployment `hzyiwwrgfjkuai7nmc0xlbhg` started the existing Ubuntu runtime with the staged code bind.

## BLOCKED ON OWNER

No owner action is needed for the verified Think workflow. No changes were made to which account or OAuth audience was authorized. The exact SurrealDB legacy aliases still need signed-in queries if alias-specific acceptance is required.

## Evidence

- The fresh [ChatGPT connector check](https://chatgpt.com/c/6b28e09c-0c4c-83e8-bb91-a44da5bcae64) reproduced `-32603: MCP request timed out` after about two minutes on a read-only resume. During that check ContextForge repeatedly rejected expired Logto tokens with HTTP 401 for the private Think virtual server. Issuer discovery and JWKS were reachable. The account reconnection preserved the existing account and Think authorization.
- The first candidate bound the shared runtime's already-used TCP port 8080. The previous binary was restored through Coolify. The next candidate used only Tailscale in the shared runtime, but a private authenticated request returned an invalid-host 403 because the check compared the node name with the service address. The corrected change validates against the service listener FQDN. Existing run data was preserved and a cold backup retained. The mount operation ledger records the source, destination and hashes.
- A reconnect by itself did not recover the managed chat connector. The installed app’s short URL still depended on ContextForge for discovery, and a native login to that URL failed during discovery while the named URL authorized successfully. The short URL now publishes its exact pre-login metadata via the existing static proxy provider. The issuer and scopes are copied from the existing Think document. The named URL remains valid.
- After rollout, the authenticated runtime advertised start and resume, reopened the earlier completed audit, and created run `05fec18e9d3643f5ad4362ad133dac22`. The checkpoint `57d4eaa15c544c3484a413309a5c16da` read back in compact mode with stage Planning and allowed action `branch`. The run picker returned the persisted activity timestamp.
- In the [post-release ChatGPT chat](https://chatgpt.com/c/6b28e9fc-c7d8-83ea-a0bd-f730862ba995) the installed connector returned both workflows and read that exact checkpoint and its summary. The deployed [ChatGPT workspace](https://chatgpt.com/mcp-app/asdk_app_6b188c6cfa408191868fa21da3b78c3c/think-private-upstream-graph-open) opened the same run in React Flow and showed its stage and last activity. The live Commands menu showed `/think`, `/resume` and `/history`.
- The installed managed connector then wrote a second checkpoint, `c0c3cd5a842e498ea07fc5d1d5c607b4`, to that test run. A separate compact resume through the same connector returned the exact ID and summary.
- A fresh Codex CLI OAuth login to the named Think URL succeeded. An actual Codex session called the Think MCP tool and received the same run and checkpoint ID. This test used the existing server entry with per-invocation overrides.
- The earlier SurrealDB legacy proxy configuration was restored through the active Coolify proxy directory using the reviewed template and the active Analysis workspace route. Both exact legacy discovery URLs returned their own resource URL and the existing Logto issuer. Signed-in calls against both legacy audiences remain a separate check.

## Resumption

Use the existing ChatGPT plugin or the named HTTPS URL for external clients. If connection failures recur, check discovery for the exact configured URL first. Correlate the installed chat invocation with ContextForge’s authentication receipt, then check the private Think runtime. Do not infer chat availability from the hosted app or upstream alone.
