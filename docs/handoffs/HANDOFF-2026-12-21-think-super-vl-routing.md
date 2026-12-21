# Unified Thinking Super VL routing and OpenRouter checks

Session: 01a251bb-a525-75a0-9726-89cfafd08f9f
Date: 2026-12-21
Stele: TASK-307, TASK-346

- **DEAD** · No route retired.
- **PIVOTED** · Unified Thinking auxiliary review now uses Nemotron 3.5 Super VL via LiteLLM and NVIDIA NIM as its primary. Nemotron 3.5 Lightning remains its fallback.
- **RULINGS** · The owner asked to try Super VL and prefers retaining the same model on an alternate provider before switching models. Use existing managed provider and runtime configuration.
- **UNCOMMITTED** · No application code changed. Coolify holds the runtime model choice and LiteLLM holds the workspace model grant.
- **BLOCKED ON OWNER** · To add OpenRouter Super VL as a same-model alternative, an OpenRouter credential must be authorized for the model. The supplied credential was used in memory for live probes and excluded from this record. The gateway's current upstream OpenRouter credential also returned HTTP 401.

## Deployed and verified

The existing Think runtime was deployed through Coolify release `eldka288djiuaqxcpfcg7yam`. The live LiteLLM `propria-inference` allowlist received only the already registered NIM Super VL model. The installed Think connector completed a text review through `nvidia/nemotron-3.5-super-vl-120b-a12b` in 6,049 ms with `fallback_used: false`. A short workspace-key probe took 3.03 s and a separate concise review took 13.33 s. The existing Lightning workspace route returned a real answer in 3.51 s. The runtime reported healthy with zero restarts.

Independently forwarded public image inputs received NVIDIA HTTP 503, reporting that the content safety screening service was temporarily unavailable. Think's auxiliary input currently accepts text. Keep the model routed for text reviews, and retest vision as a separate operation when NVIDIA's image path recovers.

## OpenRouter key results

The authenticated user catalog returned 21 entries. Eleven are explicit free model IDs and one is the free router. Free Nemotron Lightning and Nano Omni produced answers for zero reported cost in 0.57 s and 0.58 s respectively. Free Ultra was listed and returned an upstream HTTP 400. Both Super VL IDs returned HTTP 404 and explicitly reported that the model was blocked by policy. These are one-shot latency probes from Hetzner. The prices below are the key-filtered catalog's advertised input and output dollars per million tokens. Models other than the named Nemotron probes were catalogued only. [OpenRouter Super VL](https://openrouter.ai/nvidia/nemotron-3.5-super-vl) · [NVIDIA NIM Super VL](https://build.nvidia.com/nvidia/nemotron-3.5-super-vl-120b-a12b)

| Model ID | USD per 1M input tokens | USD per 1M output tokens |
| --- | ---: | ---: |
| `deepseek/deepseek-v4.1-flash-1214:batch` | 0.045 | 0.196 |
| `google/gemma-4-26b-a4b-it:free` | 0 | 0 |
| `google/gemma-4-31b-it:free` | 0 | 0 |
| `liquid/lfm-3-1.7b:free` | 0 | 0 |
| `meta/muse-ember` | 0.1 | 0.5 |
| `meta/muse-ember-1.1` | 0.07 | 0.35 |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | 0 | 0 |
| `nvidia/nemotron-3-ultra-550b-a55b:free` | 0 | 0 |
| `nvidia/nemotron-3.5-lightning:free` | 0 | 0 |
| `openrouter/free` | 0 | 0 |
| `prime-intellect/intellect-4:free` | 0 | 0 |
| `qwen/qwen4-35b-a3b` | 0.02 | 0.15 |
| `recursive/flint-v1.1:free` | 0 | 0 |
| `scaledown/extract` | 0.04 | 0 |
| `scaledown/summarize` | 0.04 | 0 |
| `scaledown/toolcall-fast:free` | 0 | 0 |
| `scaledown/toolcall:free` | 0 | 0 |
| `tencent/hy4` | 0.417 | 1.2505 |
| `thinkingmachines/inkling-2-small` | 0.15 | 0.5 |
| `upstage/solar-mini-4-5` | 0.03 | 0.12 |
| `z-ai/glm-5.3:free` | 0 | 0 |
