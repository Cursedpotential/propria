# Hosted ContextForge client verification

Session: `01a1e504-2443-74e2-bf4c-3c57a81257b0`.

| Field | State |
| --- | --- |
| DEAD | None in this continuation. |
| PIVOTED | Recovered the existing ContextForge workspace release in propria-plugins and its existing Coolify application on Hetzner. |
| RULINGS | Finish ContextForge first. Then compare the hosted Court Filing System with the original installed plugin and restore its features in the hosted rewrite. |
| UNCOMMITTED | No ContextForge runtime changes from this continuation. |
| BLOCKED ON OWNER | The existing ChatGPT ContextForge app reached Logto consent for Propria ContextForge Workspace. Owner authorization and the signed-in smoke test remain. |

The [existing ContextForge workspace source](https://github.com/Cursedpotential/propria-plugins/tree/cd9ef4508a28c2aa81058199c9914095ce65e819/plugins/contextforge) was deployed in Coolify application `ztxdxcjhoqib7aw1iay8ep1p`. The [existing route template](../../modules/Probata/probata/deploy/hetzner/proxy/contextforge-workspace.yaml.in) identifies the private virtual server and direct upstream. The configured [OAuth discovery](https://contextforge.mcp.mitechconsult.com/.well-known/oauth-protected-resource/mcp) returned 200 and the main endpoint rejected an anonymous request with a matching 401 challenge.

With the established owner gateway credential, the named endpoint returned three tools and the MCP App resource. The workspace code tool returned live gateway health and the virtual server inventory. The registration skill search found the shipped skill, and the documentation search returned matching hosted references. The [existing ContextForge app](https://chatgpt.com/plugins/plugin_asdk_app_6b2351c3af088191882111cb4d639e7e) reached the correct Logto consent screen. After consent, open the workspace in ChatGPT, run a live inventory read, and verify that it renders in the client.

Coordinate on [TASK-291](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-291) before touching the existing release or adding a connector. Engram `conv_2JFCh-nLegZPJvybT0w-a` records the owner messages. The Court Filing System request is in [the follow-up queue](../URGENT-TODO.md) after ContextForge.
