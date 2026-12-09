# Think graph and reasoning workspace

Session: 01a251bb-a525-75a0-9726-89cfafd08f9f

December 8, 2026 · [TASK-307](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-307) · Engram `conv_m7p2CEjuFID_zwZbmd5kM`

## Owner decisions

- One owner-only Think connector. Manual graphs and memory use a new namespace in the existing Analysis SurrealDB instance. Each reasoning run opens its own persistent embedded SurrealKV database on the Think server.
- Keep graph search and editing, graph/tree/steps views with current reasoning stage, and code mode for normal graph workflows. See [Think runtime and workflows](../../modules/think/README.md).

## Verified

- The existing private marketplace release is Think 3.0.1 at `f2f461617e5176da4fddcd227c2ac41c6bb2dd12`. The existing private [Unified Thinking app](https://chatgpt.com/plugins/plugin_asdk_app_6b188c6cfa408191868fa21da3b78c3c) is at `pluginrel_6b18aecc686c8191bba453b8bc03f69c` with the same connector binding and a live saved-graph read.
- The existing Analysis instance hosts `think/workspace`. The scoped service editor read its own database and was denied on `analysis/main`. The owner-private Think connector exposed 25 tools. Anonymous reads returned 401 and a distinct authenticated non-owner received zero tools and resources.
- JavaScript code mode created hosted graph `3f7999ac853146a5ba320172127461b9` and wrote a source document from dynamic variables. Search, source read, revision, memory write and recall passed through the live connector.
- Coolify activity `381` finished at Think source revision `23baf472a2d97166a3aa91149828c2e4d5de3e8d`. Live `resources/read` returned the MCP App bundle with SHA-256 `2d7d0ac2a15d1e7ddf21d5b0162170ebe8113a2518aab69cd16166950e840d8d`.
- Refreshed the existing ChatGPT connector to 25 tools and used `graph_open` in a [real ChatGPT conversation](https://chatgpt.com/c/6b18b4f2-3db4-83e9-bd93-87cef32f5d91). The widget showed the saved run, current observation, checkpoint, Steps and Tree. Switched to the manual graph, added and revised a source-linked node, and read both exact nodes and the `revises` edge directly from Analysis SurrealDB.
- Native `codex exec` completed a Think graph read through the signed-in Unified Thinking app. Both desktop clients report Think 3.0.1 installed and enabled. The package-specific `think` MCP entry in Codex still requires its own OAuth sign-in. Claude Code listed its existing connector as connected and reported no signed-in model account, so native model tool acceptance remains open.
- Graph of Thoughts, Tree of Thoughts, Sequential Thinking and ReAct each created a separate run. Sequential run `dbbc8cd85e44410b9e704b2362065123` resumed its saved checkpoint after service restart. The ReAct run recorded corpus retrieval and its observation. The tree run retained two grounded alternatives.
- Export copied that sequential run to hosted graph `ed7fbb0ffdf1c660a3529f6e6b2cebad3cf8bf3cd6ba2d8eabf9b3b2793ce8cd` with four entries and two edges. Direct database readback, stable retry ID, evidence source locator and digest all matched the saved run.

## Open

- Claude.ai opened its account sign-in page in the test browser. Verify the existing or new owner-only custom connector and open a saved graph after the owner signs in. Codex and Claude Code have Think 3.0.1 installed. Keep signed-in desktop aliases until authenticating and reading through the package entries.
- Track the broader Platform API generation contract through [TASK-291](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-291).

## Dead, pivoted, uncommitted

- Existing legacy Think graphs remain readable from `/data/think.skv` and can be exported explicitly.
