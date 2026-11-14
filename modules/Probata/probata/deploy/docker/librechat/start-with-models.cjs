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
  const fallback = { config, env: {}, diagnostics: ['LiteLLM default is Nemotron-fast; paid models are explicit-only'] };
  const controller = new AbortController();
  const abort = () => controller.abort();
  signal?.addEventListener('abort', abort, { once: true });
  const timer = setTimeout(abort, 12000);
  try {
    const url = primary.baseURL.replace(/\/$/, '') + '/models';
    const response = await fetchImpl(url, {
      method: 'GET', redirect: 'error',
      headers: { Authorization: 'Bearer ' + key }, signal: controller.signal,
    });
    if (!response.ok) throw new Error('catalog-fetch-failed');
    if (Number(response.headers.get('content-length') || 0) > 1048576) throw new Error('catalog-too-large');
    const bodyText = await response.text();
    if (bodyText.length > 1048576) throw new Error('catalog-too-large');
    const body = JSON.parse(bodyText);
    const models = body?.data;
    if (!Array.isArray(models) || models.length > 1800) throw new Error('catalog-invalid');
    const ids = models.map((m) => m?.id).filter((id) => typeof id === 'string' && id.length < 200);
    const providers = [
      ['nvidia', 'NVIDIA NIM'],
      ['openrouter-free', 'OpenRouter Free'],
      ['openrouter-paid', 'OpenRouter Paid'],
      ['mistral', 'Mistral'],
      ['gemini-1', 'Gemini account 1'],
      ['gemini-2', 'Gemini account 2'],
      ['ollama-cloud', 'Ollama Cloud'],
    ];
    for (const [provider, caption] of providers) {
      const names = [...new Set(ids.filter((id) => new RegExp('^(chat|coding|reasoning|vision)/' + provider + '/').test(id)))].sort();
      if (!names.length) continue;
      endpoints.push({
        name: caption + ' (LiteLLM)',
        apiKey: '${LITELLM_MASTER_KEY}',
        baseURL: primary.baseURL,
        models: { default: names, fetch: false },
        titleConvo: true, titleModel: 'current_model',
        modelDisplayLabel: provider === 'openrouter-paid' ? 'OpenRouter Paid (explicit selection)' : caption,
      });
      fallback.diagnostics.push(caption + ': ' + names.length + ' selectable chat/coding/vision models');
    }
  } catch {
    fallback.diagnostics.push('LiteLLM provider discovery unavailable; platform default retained');
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', abort);
  }
  return fallback;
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
