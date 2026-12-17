# Hosted ContextForge client verification

Session: `01a1e504-2443-74e2-bf4c-3c57a81257b0`.

| Field | State |
| --- | --- |
| DEAD | None in this continuation. |
| PIVOTED | Recovered the existing ContextForge workspace release in propria-plugins and its existing Coolify application on Hetzner. |
| RULINGS | Finish ContextForge first. Then compare the hosted Court Filing System with the original installed plugin and restore its features in the hosted rewrite. |
| UNCOMMITTED | No ContextForge runtime changes from this continuation. |
| BLOCKED ON OWNER | None for ChatGPT. Claude and Gemini acceptance remain separate. The shared gateway and hosted library have outstanding gaps. |

The [existing ContextForge workspace source](https://github.com/Cursedpotential/propria-plugins/tree/cd9ef4508a28c2aa81058199c9914095ce65e819/plugins/contextforge) was deployed in Coolify application `ztxdxcjhoqib7aw1iay8ep1p`. The [existing route template](../../modules/Probata/probata/deploy/hetzner/proxy/contextforge-workspace.yaml.in) identifies the private virtual server and direct upstream. The configured [OAuth discovery](https://contextforge.mcp.mitechconsult.com/.well-known/oauth-protected-resource/mcp) returned 200 and the main endpoint rejected an anonymous request with a matching 401 challenge.

## Signed-in verification and comparison

The [ChatGPT workspace](https://chatgpt.com/mcp-app/asdk_app_6b2351c3af088191882111cb4d639e7e/contextforge-workspace-open-workspace) rendered 19 virtual servers. Selecting ContextForge showed its three tools. Code Mode returned healthy version 1.1.2. Operations listed 35 entries and Skills listed eight. The current Codex connector independently returned matching membership. This completes the ChatGPT read check in the [release handoff](HANDOFF-2026-12-16-contextforge-workspace.md). No production writes were exercised in this comparison.

The owner's reference is the SurrealDB workspace in Engram `conv_PKP5PJV-aCve1h5JhYkxZ`. Both apps expose Search, Execute and Open Workspace. Both named endpoints listed an HTML app and server card, zero prompts and zero resource templates under MCP 2025-11-25.

| Check | Live result |
| --- | --- |
| Skill discovery | Direct ContextForge upstream advertised the Skills extension and answered both `skills/list` and `skills/get`. The named gateway omitted the extension and returned -32601 for both. The SurrealDB named route also failed `skills/list`. Both returned -32601 for `tasks/list` and advertised no resource subscriptions. |
| Skill retrieval | `cf.skills_list()` and its second page returned eight manifests. All eight known SKILL.md URIs read through the named endpoint and matched their SHA-256 digests. |
| Exact operation lookup | SurrealDB Search for `query` returned input and output schemas and annotations. ContextForge Search for `register_gateway` returned a signature, description, example and write flag. Code Mode dispatches only registered functions. The live REST schema includes prompt and resource creation, but no corresponding Code Mode operation exists. |
| Documentation | Search indexed 168 files. The bundled SOURCE.md lists selected IBM pages from main commit `8cd35d5`. Full installed-version coverage is outstanding. |
| Optional features | Runtime settings enabled MCP Apps, A2A and elicitation passthrough. Experimental gRPC translation, I/O validation and dataplane publishing were off. This check did not change any flags or test an elicitation round trip. |

Keep the three entry points. Check Skills capability negotiation and forwarding at the shared gateway with the existing access checks. Retest discovery on both named routes. Compare operation schemas and coverage with the installed REST API and reconcile the documentation inventory before claiming parity. Track shared changes separately from the queued Court work.

Coordinate on [TASK-291](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-291) before touching the existing release or adding a connector. Engram `conv_2JFCh-nLegZPJvybT0w-a` records the owner messages. The Court Filing System request is in [the follow-up queue](../URGENT-TODO.md) after ContextForge.
