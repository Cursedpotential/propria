# LibreChat and LiteLLM clients

Owner request, 2026-11-14; implementation by Codex chat
`01a1d85b-8b47-7d32-a416-caf74990e1bc`.

LibreChat runs in the existing Coolify application `lli8dzbvgj4wdwrhx7x0foe0`
on ovh-files. Open <https://librechat.tilapia-skilift.ts.net> with the existing
account. The tracked configuration is baked into its pinned upstream image;
deploy from `main` through Coolify. Existing Mongo, uploads and history remain.

The startup catalog reads the existing LiteLLM gateway at
`http://100.72.169.40:4110/v1`. Eight menus expose the default aliases, NVIDIA
NIM, OpenRouter Free, OpenRouter Paid, Mistral, two separate Gemini accounts and
Ollama Cloud. Only chat/coding/reasoning/vision routes enter these menus.
The default remains `nemotron-fast`; paid routes require explicit selection.
Model discovery is bounded and falls back to the baked aliases on failure.
A listed route is not proof that every provider credential or model works.

Nineteen current ContextForge virtual servers replace the two obsolete server
IDs and expand the available tools. The retired Superindex and the empty Think
server are excluded. MCP connections retain bearer authentication and the exact
tailnet host allowlist. Agent creation is enabled; sharing/public creation is
disabled. Agent capabilities cover tools, deferred tools, actions, context,
artifacts and subagents; no additional execution or RAG service was created.

The owner's 27 existing `~/.claude/agents/*.md` definitions were imported privately
through LibreChat's agent API. Instructions and their constraints were retained;
the five SurrealDB roles include their own bundled Markdown references. A runtime
adaptation explains the VPS/MCP execution boundary and preserves original model
labels as source metadata. Agents default to the explicit free
`reasoning/openrouter-free/nvidia/nemotron-3.5-super-vl:free` route. The fast-model
trial returned invented tool-result text; Super VL returned a native function call
with the actual 20-tool agent configuration and executed Context7 in LibreChat.
Each imported agent was read back with matching instructions, model and tools.
These personal definitions remain in the owner's account, not in Git. Import
receipts are in the isolated VPS task directory noted below and shared Engram
`conv_DKNs4YuSyv8NygCdgvAkp`.

## Coding clients on the existing VPS devbox

Run from a terminal in the existing Kasm devbox:

```sh
~/.local/bin/claude-litellm
~/.local/bin/opencode-litellm
~/.local/bin/codex-litellm
```

These launch the installed clients with the existing private key at
`~/.codex/litellm-gateway.key`. Native sign-ins and existing global settings stay
available. Credentials enter only the child environment; source and generated
model catalogs contain no key. These launchers default to the same free Super VL
route as the imported agents. Set `PROPRIA_MODEL` for a specific gateway route,
or use the client's native model selector/argument. Claude's opus/sonnet/haiku
defaults map to the chosen gateway route for this invocation.

Claude uses Anthropic Messages at the gateway root; OpenCode uses the OpenAI
compatible `/v1` provider; Codex uses Responses over HTTP/SSE. The opt-in Codex
profile and local three-route catalog prevent unrelated remote catalog refreshes.
OpenCode's additional provider catalog contains the same 632 chat routes found
at setup time. Refresh it by rerunning the installer after catalog changes.

Restore by copying `deploy/devbox/litellm-client.py` and
`deploy/devbox/install-litellm-clients.py` together into an isolated directory in
the existing devbox, then running the installer there as the administrative
user. It preserves existing contents of replaced managed files in adjacent
`.before-20261114-01a1d85b` files. It does not modify the independent hosted
OpenCode/Codex worker configuration or restart the devbox.

## Verification

Configuration commit `be8941884`; Coolify deployment
`xe8bwtnfdbufxfulakh3lipv` finished, replacement container healthy. Exact proposed
YAML passed the installed LibreChat schema in the VPS devbox; three deployment
contract tests passed. Live startup and authenticated API readback showed eight
menus, 632 chat routes, 19 MCP connections and 233 exposed tools. All 27 agent
definitions passed authenticated field-for-field readback. The actual deployed
browser displayed all eight menus, opened Quick Lookup and executed the native
Context7 resolve-library-id tool, returning the current LiteLLM library results.
The saved conversation `f6b0cb0e-dfc1-4193-8dde-d00a7ca1562f` independently contains
the native tool call `context7-resolve-library-id_mcp_dev-docs` and final answer
`/berriai/litellm`; this is not inferred from assistant prose.
No JavaScript exceptions or failed API requests were observed in that check.

Actual `claude-litellm`, `opencode-litellm` and `codex-litellm` runs returned `OK`
through LiteLLM with exit 0. These are inference compatibility checks; they do
not establish every model's tool/reasoning/vision behavior. The independently
managed remote workers retain their separate earlier execution verification.

Checks ran in existing devbox `6a54ca90b877` on ovh-files (`100.91.190.107`),
under `/home/kasm-user/work/librechat-01a1d85b`. No workstation project execution,
new infrastructure, new model installation, or credential rotation occurred.

Contracts: [LibreChat LiteLLM configuration](https://www.librechat.ai/docs/configuration/librechat_yaml/ai_endpoints/litellm),
[LiteLLM coding-client adapters](https://github.com/BerriAI/litellm/blob/main/litellm/proxy/client/cli/README.md),
[Codex provider and profile configuration](https://learn.chatgpt.com/docs/config-file/config-advanced).
