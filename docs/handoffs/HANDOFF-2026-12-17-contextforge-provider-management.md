# ContextForge provider management

Session: 01a1e504-2443-74e2-bf4c-3c57a81257b0

Stele TASK-294 · Engram `conv_hfY69WL3G8jKvShBIRLkx` · 2026-12-17

## DEAD

No systems retired. The previous portal image and release directory remain available for rollback.

## PIVOTED

Provider changes are now available in the [dedicated portal](https://contextforge-ui.int.mitechconsult.com/app/llm/providers). The IBM API client handles the authenticated requests and CSRF headers. The gateway stores and uses the credentials.

## RULINGS

The owner asked to add, edit and test providers without calling the API manually. See [Connect a provider](../../modules/Probata/probata/deploy/docker/contextforge-web-ui/README.md#connect-a-provider) for the workflow.

## UNCOMMITTED

Source and deployment pins are recorded on origin/main. The shared checkout has unrelated changes and an older local HEAD. Use the published commits for comparison.

## BLOCKED ON OWNER

None for this workflow.

## Verification

Commit `bedeeb9ea` deployed through Coolify as `1oawhnpz1glxnlmvll4av7ga`. In the signed-in portal, created a disabled connection to the real private LiteLLM service, edited the default model, reloaded, and manually registered a model. The disabled provider was excluded from the test selector. Removed only the verification connection and its registration. API readback returned zero remaining registrations for that ID, five on LiteLLM and 28 on Nvidia.

LiteLLM reported healthy in 9 ms. Using the saved key, discovery returned five aliases. Attempting to register nemotron-fast again displayed the duplicate message. The model test sent the exact registration ID and returned Lake Michigan with 37 tokens. The existing oss-coder registration remained disabled.

The second UI release `eeaa631d5` deployed as `gkutzyml5suwkb46xtok7viw`. Edited the LiteLLM description with the replacement key blank. Confirmed the changed text after reload, discovered all five aliases and restored the exact original description. Registered qwen/qwen4-35b-a3b from Nvidia discovery. **Test this model** opened its exact registration and selected Nvidia. Removed only that added registration after the test and reconfirmed the original counts.

NVIDIA returned 403 Authorization failed for Qwen and the existing default in the gateway logs. ContextForge surfaced HTTP 502. A direct request to the configured NVIDIA endpoint with the same stored key and google/gemma-3-4b-it independently returned 403 Authorization failed. The key was present and readable. No replacement credential was supplied or installed. Confirm model access or replace the key through the portal before relying on NVIDIA inference.

The final release `06895e6dc` deployed through Coolify as `ikqm5rbd2i5njynoriqvboxk`. The signed-in portal showed guidance for HTTP 502 on Nvidia Gemma. Switching providers cleared the error. LiteLLM nemotron-fast returned Lansing and 33 tokens. The provider page showed a healthy check in 8 ms. Final inventory was 32 enabled registrations. The existing private gateway and session store were not redeployed for this change.

## Limits and resumption

Reachability alone can pass with invalid credentials. Use a model prompt to verify inference. No existing keys were rotated. Provider-specific configuration and plugin associations are preserved. A provider can be disabled without removing its registrations. The individual gateway provider types were not all tested.
