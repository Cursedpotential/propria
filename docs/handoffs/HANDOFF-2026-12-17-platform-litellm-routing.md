# Platform inference through LiteLLM

Session: 01a1e504-2443-74e2-bf4c-3c57a81257b0

[TASK-294](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-294) · Engram `conv_JEDPuGFUYAU4Ip34jvarZ`

## DEAD

The former Platform, Proffer and Surreal workspace inference keys are blocked. Direct upstream credentials were removed from the deployed Platform and Proffer model paths.

## PIVOTED

The hosted OpenCode worker uses LiteLLM. The standalone devbox OpenCode profile retains independent providers and lists 16 Propria chat choices. Its existing default was preserved.

## RULINGS

> Change. Change default chat in Nematron Ultra. Lightning is more for classification and things. Umm. And yet search is broken right now. That's fine, we're rebuilding stuff.

> Lighting is good for classification, summaries, you know, stuff like that. Actual chat ultra is better.

The [model role settings](../../config/shared-variables.json) now distinguish conversation from classification and short summaries. Both ContextForge provider defaults were read back as Ultra and each answered through the portal's chat endpoint. The hosted OpenCode small model is Lightning. Explicit Platform requests returned Lansing from Ultra chat and Copilot, Geography and neutral from Lightning classification and sentiment, and a short accurate summary from Lightning.

**Release hold.** No Platform API or Workbench replacement during vault migration. Coordinate with the migration and receipt rollout owners in TASK-294 before releasing. Coolify project settings and runtime references are ready. The running Platform still had the previous defaults at verification. Once released, verify the model IDs again without passing explicit selections. Leave search to the rebuild.

See the [engineering standard](../specifications/standards/engineering.md) and [shared inference guide](../../modules/Probata/probata/deploy/litellm-model-gateway/README.md) for the policy, credential refresh procedure and checks.

> No, but there's five different places that there's a light LLM key. We really only need one light LLM key and just give all of the consumers a fucking variable to pull that fucking key.

> Open code is the exception to light LLM. Add it as a provider, but at the same time it can connect to the individual providers separately because it may end up being its own gateway at some point. Or proxy rather.

> More worried about like call. From inside the application or the platform are you know platform based search or functions that call on LLMS. Those all need to be through right LLM.

## UNCOMMITTED

No pending source changes for this delivery after publication. The shared checkout has unrelated work and an older local branch. Releases used only the relevant API and worker changes. Live credentials, the devbox profile and Coolify settings remain outside Git.

## BLOCKED ON OWNER

None for this routing change.

## Objective and evidence

Use one application credential and one model policy across deployed Propria functions. The protected Coolify project variable feeds the MCP runtime. The guide explains how to refresh stored consumers on rotation. The agent transport and administrator have separate credentials. The consumer check passed. LiteLLM denied an ordinary paid OpenRouter chat model and the retired coder route with HTTP 403.

Platform and Proffer returned 2,048-dimensional embeddings. Both hosted workers answered a public geography question. ContextForge and the Surreal workspace also returned answers. The interactive devbox model list was checked. Independent OpenCode providers, the Windows client, unrelated scripts and every catalog entry were outside the live tests.

On the final release, chat returned Lansing with and without an explicit model and reported the LiteLLM route. Classification returned Geography and sentiment returned neutral. Copilot answered through the free provider and rejected direct OpenRouter selection with HTTP 400. The API was healthy with zero restarts and the deployment pin was restored to HEAD.

For `court hearing` with a limit of two, both vector and combined search returned two file-system matches and zero placed-file matches. Both scopes reported incomplete coverage. Filename-only search returned HTTP 501 describing the unavailable catalog. Platform combined search had previously failed with HTTP 502 before reaching the vector operation. No current location or copy quality was verified.

## References and resumption

- Both Codex coordinators confirmed the six moves and an idle writer before the Platform release. Coolify deployment `mwmiljarjfovykvgmscniyng` finished at 05:38:51 UTC on 2026-12-18 and deployed `fec49e939`, which includes `880e2bbed`. The Platform container was healthy with zero restarts during verification. The release owner reported two earlier LiteLLM memory-pressure interruptions. LiteLLM was healthy during the model checks.
- Live requests omitted the model. Platform chat answered through LiteLLM with Ultra Free configured. Copilot returned Ultra Free and answered correctly. Agent Chat selected Ultra Free on a new session. Its first answer was browser-search JSON in plain text. A separate new session streamed the correct answer and saved it with the Ultra Free model ID. Classification returned Geography and sentiment returned neutral, each with Lightning in the response. Both release chats received the results.

## Agent Chat tool request fix awaiting rollout

- Main `0ca783454` contains the fix. The scoped release is `972148877` on top of deployed `fec49e939`. It changes only two Agent Chat Python modules. Both compile in the devbox. The prompt now describes the tools available for the turn. The server holds a leading JSON object or fenced block until it can distinguish a reply from a tool request. Native tool calls still use the existing browser protocol. An unmatched textual request results in a visible error.
- Live LiteLLM reproduction returned a native navigation call with a tool declared and a fabricated navigation request as text without tools. Ultra answered the unsupported public-search prompt in plain language using the revised instructions. On the earlier live release, the actual Workbench browser verified a normal answer and `get_workspace_context` request, browser tool result and final answer read back from the saved conversation. The patched release still needs those same checks plus an unsupported public-search request in the browser.
- The release owner has the scoped revision and was asked to send clearance or the deployment ID. Hetzner memory pressure interrupted both LiteLLM and the attachment audit. The audit resumed and the release window remains pending. Keep the recorded Ultra Free default. Test through `https://workbench.tilapia-skilift.ts.net/workspace?view=chat` from the devbox browser after Coolify finishes and runtime is healthy.

- Main changes include `64b3ceaa7`, `001e8c344`, `aea93669e`, `7d1539084`, `527e5a509` and `94cdc26b8`.
- Coolify MCP runtime deployment `dwtt4fu0hb2czjprttv7rcj3`. Proffer release `0b563567e`, deployment `7nqtfinfh0cgbk7mrcznkjrn`. Platform search release `c6f80710b`, deployment `fwhoj5gl0xrp1igcfc0xuvsf`. Chat release `996345c4c`, deployment `hnfz3rvkd90owpitudiupw6j`.
- Existing production images supplied missing build bases. Coolify still selects `platform-api:inference-base-e072e12e9685` and `platform-proffer-worker:inference-base-29a6a58ae1f2`. Preserve these tags until the regular build bases are available. The workstation devbox launcher now takes the runtime host and identity from settings or explicit arguments.
- Resume catalog work separately. Recheck filename matches, current paths, copy quality and the vector coverage of placed files against the active catalog. Keep TASK-294 open for the wider work.
