# SurrealDB in the ChatGPT sidebar

## DEAD
No services retired.

## PIVOTED
The named SurrealDB route uses ContextForge direct_proxy. Cached discovery kept the MCP Apps UI URI but dropped OpenAI entrypoints. The same hosted server declares the three public names and accepts the old local names. No second plugin, shared gateway restart or replacement stack.

## RULINGS
One hosted plugin with native sidebar access. See TASK-291 and the [existing ChatGPT app](https://chatgpt.com/mcp-app/asdk_app_6b22d25b27c481919faa517ba78af498/surreal-workspace-open-workspace).

## UNCOMMITTED
No pending release edits. The shared Propria checkout predates origin/main. Pushed only the reviewed files using a separate index against origin/main.

## BLOCKED ON OWNER
None for the ChatGPT web sidebar.

## Objective and evidence
- [Plugin source](https://github.com/Cursedpotential/propria-plugins/commit/71a702994d06fb7db4c053fcfac6196d66846466) reached Coolify deployment vja6qw2uw8axyuyuxeazdqyv. [Named route](https://github.com/Cursedpotential/propria/commit/83a37009ba727392de86c1cdf62121295e47182e) matched the live Coolify proxy configuration. Only the surreal-workspace gateway changed mode. The team and bearer binding remained the same.
- Public discovery negotiated 2025-11-25, returned three tools and global openai/ui on the workspace. Empty input opened analysis. UI resource returned text/html;profile=mcp-app. Anonymous POST returned 401. Signed-in ChatGPT web reported Tools refreshed. Enabled SurrealDB in Customize sidebar, reloaded, clicked the persisted entry and inspected 4 nodes and 3 links from analysis/main. Editing enabled Save. Discarded the unsaved change.
- The plugin created mcp_deployment_receipt:surreal_workspace_220_71a7029 in Cloud main/main. A separate plugin query read back the release and route commits. Verified session identity and table counts for 14 databases in 11 namespaces via docs. Agent Memory returned an inline trace.
- Matched 33 SKILL.md files and 10 agent adapter files between the ChatGPT package and hosted library. Three are entry skills, 27 supporting skills and three upstream Kiro files. The five roles run as instructed workflows in standard ChatGPT. No autonomous agent workers verified.

## Specifications and resumption
[OpenAI extensions](https://developers.openai.com/plugins/build/extensions) and [entrypoint specification](https://github.com/openai/mcp-extensions/blob/main/docs/spec.md) define global launch. [MCP extension stages](https://modelcontextprotocol.io/extensions/overview) list beta Tasks, Skills, Server Cards and Events, and experimental interceptors, variants, tool annotations, file uploads and filesystems. No beta or experimental capabilities were enabled.
If discovery regresses, verify the named endpoint's tools/list, then refresh the existing app in ChatGPT settings and check More → Customize sidebar. Desktop and mobile were not tested.
