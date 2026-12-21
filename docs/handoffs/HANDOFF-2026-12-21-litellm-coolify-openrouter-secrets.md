# LiteLLM OpenRouter secrets and Super VL provider fallback

Session: 01a251bb-a525-75a0-9726-89cfafd08f9f
Date: 2026-12-21
Stele: TASK-307, TASK-348

- **DEAD** · The active ARM LiteLLM app no longer mounts or runs the prior credential-exporting shell bootstrap. Its protected historical file is retained for the documented rollback.
- **PIVOTED** · ARM LiteLLM reads provider and deployment settings through Coolify runtime variables and mounts its equivalent config from `LITELLM_CONFIG_FILE`.
- **RULINGS** · Use the unrestricted OpenRouter key upstream in LiteLLM, and apply client model restrictions within LiteLLM. Preserve restricted keys for their platform scopes. Store variables and secrets in Coolify.
- **UNCOMMITTED** · The ARM deployment definition is published on `codex/task-348-litellm-arm` at `08fb87fff87704f782c0bf5f4ccc7560ed5abba3`. Model priority is managed in the live LiteLLM routing database. Secret values are held in Coolify.
- **BLOCKED ON OWNER** · No separate new embedding credential or separate free-only decision credential was identified in the scoped key search. The decision-only credential verified for both free and paid decision models. LiteLLM already restricts its client keys.

## Coolify records and readback

The Propria project holds three hidden OpenRouter secrets verified with the provider before saving.

| Project variable | Scope |
| --- | --- |
| `OPENROUTER_UNRESTRICTED_API_KEY` | LiteLLM upstream OpenRouter credential |
| `OPENROUTER_TEXT_API_KEY` | Restricted free/cheap text models, including free Super VL |
| `OPENROUTER_DECISION_API_KEY` | Decision-only account scope, including free and paid decision models |

The app `jvlmoripwsywlv0cnwl3mlzu` resolves `OPENROUTER_API_KEY` from `{{project.OPENROUTER_UNRESTRICTED_API_KEY}}`. Its additional runtime variables replace prior boot-script exports. Fifteen sensitive application entries are hidden and runtime-only. Exact in-process comparison confirmed the unrestricted key and 24 other live values against their authorized inputs. The active Compose and Think sources passed a targeted literal credential signature check. The mounted runtime configuration had matching SHA-256 `13d4adbdc2016edbb62efb0598d5312fbf24ec020ce631763574bcffebfa288f` and did not contain the live credential values.

Coolify rollout `ofnespjsqkqxmkzscfl4o8d6` started the app with a Docker volume in place of the config bind, temporarily interrupting LiteLLM. Explicit bind syntax fixed the mount in `c3r1sw7wjczb5q49xxxnn9jw`. The final unrestricted-key deployment `qvtgptvxtdn1umi6jk9qkfmm` was healthy with zero restarts.

## Routing verification

The `nvidia/nemotron-3.5-super-vl-120b-a12b` group has NVIDIA NIM at priority 1 and the free OpenRouter route for the same model at priority 2. Both current routes are NVIDIA-hosted. Think retains its separate Nemotron Lightning model fallback. Retrieval of the ordered group selected NVIDIA NIM and answered. A direct call to the exact priority-two deployment ID `5dc88971-4886-4a62-a646-fae5eb60af02` through live LiteLLM answered and returned that ID. The primary was not deliberately taken down to force automatic failover. The installed Think auxiliary review completed through Super VL in 6,774 ms.

A live Raven free decision returned probability 0.99 and a registered paid chat deployment returned HTTP 403 under the platform client key. The platform key still listed 90 permitted models. The OpenRouter free Super VL text request succeeded. The public image failed through OpenRouter's NVIDIA route at the provider, including when sent inline, so text success does not establish vision availability.
