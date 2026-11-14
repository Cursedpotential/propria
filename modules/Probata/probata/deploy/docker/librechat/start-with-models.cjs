'use strict';

/**
 * Start the pinned LibreChat backend with a secret-free, account-isolated runtime config.
 * Inputs: baked YAML and materialized PORTKEY_CHAT_CONFIG in container environment.
 * Outputs: backend exit status; side effects: bounded discovery and a private temp YAML.
 * Secrets remain in memory and the backend child environment; no secret files are written.
 * This replaces the image's equivalent NODE_ENV=production node api/server/index.js command.
 * Byline: ChatGPT · GPT-6.1-Sol · 2026-10-18.
 */
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { spawn } = require('node:child_process');
const yaml = require('js-yaml');
const { buildRuntimeConfig } = require('./runtime-model-catalog.cjs');

/** Build provider-specific chat menus from the live LiteLLM model catalog.
 * Keep model IDs stable and never select a paid route implicitly.
 * Discovery failure must not prevent LibreChat from starting.
 */
async function buildLiteLLMRuntimeConfig({ sourceConfig, key, signal, fetchImpl = fetch }) {
  const config = structuredClone(sourceConfig);
  const endpoints = config?.endpoints?.custom;
  const primary = endpoints?.find((entry) => entry.name === 'Platform (LiteLLM)');
  if (!primary) throw new Error('LiteLLM platform endpoint is missing');
  primary.models.default = ['nemotron-fast', 'oss-coder'];
  const diagnostics = ['LiteLLM default is Nemotron-fast; paid models are explicit-only'];
  const controller = new AbortController();
  const abort = () => controller.abort();
  signal?.addEventListener('abort', abort, { once: true });
  const timer = setTimeout(abort, 25000);
  const base = primary.baseURL.replace(/\/$/, '');
  const proxyRoot = base.replace(/\/v1$/, '');

  // Bounded independent metadata sources; never send the LiteLLM credential to public hosts.
  async function getJson(url, headers = {}, maxBytes = 16000000) {
    const response = await fetchImpl(url, {
      method: 'GET', redirect: 'error', headers, signal: controller.signal,
    });
    if (!response.ok) throw new Error('metadata-http-' + response.status);
    if (Number(response.headers.get('content-length') || 0) > maxBytes) throw new Error('metadata-too-large');
    const body = await response.text();
    if (body.length > maxBytes) throw new Error('metadata-too-large');
    return JSON.parse(body);
  }
  function count(n) {
    return Number.isSafeInteger(Number(n)) && Number(n) >= 1024 && Number(n) <= 4194304
      ? Number(n) : null;
  }
  function price(n) {
    const val = Number(n);
    return n !== null && n !== undefined && n !== '' && Number.isFinite(val) && val >= 0 && val <= 1
      ? +(val * 1000000).toFixed(9) : null;
  }
  function candidates(id, info) {
    const result = [id, info?.key];
    const key = info?.key || '';
    if (key.includes('/')) result.push(key.slice(key.indexOf('/') + 1));
    const segments = id.split('/');
    if (segments.length >= 3) result.push(segments.slice(2).join('/'));
    if (segments.length >= 4) result.push(segments.slice(3).join('/'));
    return [...new Set(result.filter(Boolean))];
  }

  try {
    const catalog = await getJson(base + '/models', { Authorization: 'Bearer ' + key }, 1048576);
    const models = catalog?.data;
    if (!Array.isArray(models) || models.length > 1800) throw new Error('catalog-invalid');
    const ids = [...new Set(models.map((m) => m?.id).filter((id) => typeof id === 'string' && id.length < 200))];
    const sources = await Promise.allSettled([
      getJson(proxyRoot + '/model/info', { Authorization: 'Bearer ' + key }),
      getJson('https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json'),
      getJson('https://openrouter.ai/api/v1/models'),
    ]);
    const richInfo = sources[0].status === 'fulfilled' && Array.isArray(sources[0].value?.data)
      ? sources[0].value.data : [];
    const byId = new Map(richInfo.map((m) => [m?.model_name, m?.model_info || {}]));
    const registry = sources[1].status === 'fulfilled' ? sources[1].value : {};
    const openRouterList = sources[2].status === 'fulfilled' && Array.isArray(sources[2].value?.data)
      ? sources[2].value.data : [];
    const openRouter = new Map(openRouterList.map((m) => [m.id, m]));
    const stats = { live: 0, registry: 0, openrouter: 0, documented: 0, unresolved: 0 };
    // Provider-documented native baselines, not speculative 1M long-context extensions.
    // NVIDIA NIM native window is 262144 for these variants; GPT-OSS is 131072.
    // Live deployment metadata always takes precedence over these safety fallbacks.
    const documented = {
      'nvidia_nim/nvidia/nemotron-3.5-lightning-30b-a3b': 262144,
      'nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b': 262144,
      'nvidia_nim/openai/gpt-oss-20b': 131072,
      // Stable aliases remain usable even if /model/info temporarily fails.
      'nemotron-fast': 262144,
      'default': 262144,
      'brain-extract': 262144,
      'oss-coder': 131072,
    };
    const tokenConfigs = new Map();
    for (const id of ids) {
      const live = byId.get(id) || {};
      const keys = candidates(id, live);
      const reg = keys.map((k) => registry?.[k]).find((v) =>
        v && typeof v === 'object' && (count(v.max_tokens) || count(v.max_input_tokens)));
      const route = keys.map((k) => openRouter.get(k)).find((v) => count(v?.context_length));
      // Prefer the smaller advertised bound when total and input limits differ.
      const liveLimits = [count(live.max_tokens), count(live.max_input_tokens)].filter(Boolean);
      const registryLimits = [count(reg?.max_tokens), count(reg?.max_input_tokens)].filter(Boolean);
      let context = liveLimits.length ? Math.min(...liveLimits) : null;
      let source = 'live';
      if (!context && registryLimits.length) { context = Math.min(...registryLimits); source = 'registry'; }
      if (!context && route) { context = count(route.context_length); source = 'openrouter'; }
      if (!context) {
        const known = keys.map((k) => documented[k]).find((n) => count(n));
        if (known) { context = known; source = 'documented'; }
      }
      if (!context) { stats.unresolved++; continue; }
      stats[source]++;
      const input = price(live.input_cost_per_token) ?? price(reg?.input_cost_per_token)
        ?? price(route?.pricing?.prompt) ?? 0;
      const output = price(live.output_cost_per_token) ?? price(reg?.output_cost_per_token)
        ?? price(route?.pricing?.completion) ?? 0;
      // LibreChat requires both price fields. Zero means price unavailable in metadata,
      // not evidence of a free model; LiteLLM remains the billing authority.
      tokenConfigs.set(id, { context, prompt: input, completion: output });
    }
    primary.tokenConfig = Object.fromEntries(primary.models.default
      .filter((id) => tokenConfigs.has(id)).map((id) => [id, tokenConfigs.get(id)]));
    const providers = [
      ['nvidia', 'NVIDIA NIM'], ['openrouter-free', 'OpenRouter Free'],
      ['openrouter-paid', 'OpenRouter Paid'], ['mistral', 'Mistral'],
      ['gemini-1', 'Gemini account 1'], ['gemini-2', 'Gemini account 2'],
      ['ollama-cloud', 'Ollama Cloud'],
    ];
    for (const [provider, caption] of providers) {
      const names = ids.filter((id) => new RegExp('^(chat|coding|reasoning|vision)/' + provider + '/').test(id)).sort();
      if (!names.length) continue;
      const tokenConfig = Object.fromEntries(names.filter((id) => tokenConfigs.has(id))
        .map((id) => [id, tokenConfigs.get(id)]));
      endpoints.push({
        name: caption + ' (LiteLLM)',
        apiKey: '${LITELLM_MASTER_KEY}',
        baseURL: primary.baseURL,
        models: { default: names, fetch: false },
        ...(Object.keys(tokenConfig).length ? { tokenConfig } : {}),
        titleConvo: true, titleModel: 'current_model',
        modelDisplayLabel: provider === 'openrouter-paid' ? 'OpenRouter Paid (explicit selection)' : caption,
      });
      diagnostics.push(caption + ': ' + names.length + ' models, ' + Object.keys(tokenConfig).length + ' with context limits');
    }
    diagnostics.push('Model contexts (' + ids.length + ' models): ' + Object.entries(stats)
      .map(([name, n]) => name + '=' + n).join(', '));
    diagnostics.push('Metadata source status (LiteLLM, registry, OpenRouter): ' +
      sources.map((s) => s.status === 'fulfilled' ? 'ok' : 'unavailable').join(', '));
  } catch {
    diagnostics.push('LiteLLM discovery failed; the platform defaults remain available');
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', abort);
  }
  return { config, env: {}, diagnostics };
}

/** Run discovery, pass generated references to one backend, and forward shutdown/exit signals. */
async function start({ env = process.env, sourcePath = env.CONFIG_PATH || '/app/librechat.yaml' } = {}) {
  const controller = new AbortController();
  let child;
  let shutdownSignal;
  let directory;
  /** Abort startup or forward shutdown to the direct backend process. */
  const shutdown = (signal) => {
    shutdownSignal = signal;
    controller.abort();
    if (child) child.kill(signal);
  };
  const onTerm = () => shutdown('SIGTERM');
  const onInt = () => shutdown('SIGINT');
  process.on('SIGTERM', onTerm);
  process.on('SIGINT', onInt);
  try {
    const sourceConfig = yaml.load(await fs.readFile(sourcePath, 'utf8'));
    const result = env.LITELLM_MASTER_KEY
      ? await buildLiteLLMRuntimeConfig({ sourceConfig, key: env.LITELLM_MASTER_KEY, signal: controller.signal })
      : await buildRuntimeConfig({ sourceConfig, materializedConfig: env.PORTKEY_CHAT_CONFIG, gatewayURL: env.PORTKEY_BASE_URL, gatewayAPIKey: env.PORTKEY_API_KEY, signal: controller.signal });
    if (shutdownSignal) return { signal: shutdownSignal };
    directory = await fs.mkdtemp(path.join(os.tmpdir(), 'librechat-models-'));
    const configPath = path.join(directory, 'librechat.yaml');
    await fs.writeFile(configPath, yaml.dump(result.config, { noRefs: true, lineWidth: -1 }), { mode: 0o600 });
    for (const diagnostic of result.diagnostics) console.info(`[model-catalog] ${diagnostic}`);
    if (shutdownSignal) return { signal: shutdownSignal };
    const childEnv = Object.fromEntries(Object.entries(env).filter(([key]) => !key.startsWith('LIBRECHAT_ROUTE_')));
    child = spawn(process.execPath, ['api/server/index.js'], {
      stdio: 'inherit', env: { ...childEnv, ...result.env, CONFIG_PATH: configPath, NODE_ENV: 'production' },
    });
    return await new Promise((resolve, reject) => {
      child.once('error', reject);
      child.once('exit', (code, signal) => resolve({ code, signal }));
    });
  } finally {
    process.removeListener('SIGTERM', onTerm);
    process.removeListener('SIGINT', onInt);
    if (directory) await fs.rm(directory, { recursive: true, force: true });
  }
}

if (require.main === module) {
  start().then(({ code, signal }) => {
    if (signal) process.kill(process.pid, signal);
    else process.exitCode = code ?? 1;
  }).catch(() => {
    // Parser, transport and filesystem errors can contain inputs: print no exception text.
    console.error('[model-catalog] Startup failed: check baked config and materialized Portkey credentials');
    process.exitCode = 1;
  });
}

module.exports = { start, buildLiteLLMRuntimeConfig };
