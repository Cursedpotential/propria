# ContextForge and LiteLLM catalog · 2026-12-17

Session: 01a1e504-2443-74e2-bf4c-3c57a81257b0

Stele TASK-294 · Engram conv_JEDPuGFUYAU4Ip34jvarZ

> You can leave all the decision models open, just make sure that we lean towards free ones first.

> And can light LLM just pass the fucking model? Name on to the whatever is calling it. Rather than having. Maybe an abstracted light classification that we gave a certain category of model?

## DEAD

Retired deployment instructions for this gateway were removed from active use in `301650bee`. The runtime uses Hetzner.

## PIVOTED

Both chat connections now use private LiteLLM. The authenticated parser uses a fixed multipart route. See the [gateway guide](../../modules/Probata/probata/deploy/litellm-model-gateway/README.md) for setup, key scope and request shapes.

## RULINGS

Keep decision selection free first. Keep ordinary paid OpenRouter chat out of the ContextForge selection. See [provider management](../../modules/Probata/probata/deploy/docker/contextforge-web-ui/README.md) and the gateway guide.

## UNCOMMITTED

No pending catalog source changes. Key grants, pass-through configuration and provider records are live service state. Other sessions' work and the shared index were left alone.

## BLOCKED ON OWNER

Hosted subscription use requires a decision on sharing and interactive authorization. The OpenAI API project returned credit_balance_exhausted. Google attempts returned key or billing errors. No account or billing changes were made.

## Objective and live checks

Expose exact model IDs and keep specialist calls separate from chat. Portal release `0.4.0-providers-5` from `67f831973` deployed through Coolify `d3h9dxvc9d4j6ryin9esrbyh`. The [portal](https://contextforge-ui.int.mitechconsult.com/app/llm/providers) showed 6 free OpenRouter chat routes, 10 NVIDIA chat routes and OpenAI disabled. Both provider defaults answered Lansing. Both APIs returned Columbus and preserved each selected ID, including the opaque router ID `openrouter/free`. The MCP model test returned Michigan.

The key covers 85 model IDs including four compatibility aliases. The parser has its own permission. All eight free decision routes responded, including Raven with question instructions. The 50 paid decision routes were listed and left untested. Three embedding routes returned vectors and four rerankers ranked the relevant passage first. The NVIDIA sample yielded 3,256 characters through the authorized parser. Anonymous access returned 401. The database export check covered 171 server routes in `f194c3e3a`.

## Resume

Use the guide to recheck price and availability at the next catalog refresh. No recurring refresh was scheduled. Retest the disabled providers only after account issues are resolved. TASK-294 also covers desktop, CLI and virtual server acceptance outside this provider change.
