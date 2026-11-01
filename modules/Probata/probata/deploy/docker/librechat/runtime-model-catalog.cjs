'use strict';

/**
 * Derive isolated manual routes and bounded provider-advertised catalogs at startup.
 * Inputs: the baked LibreChat config and already-materialized Portkey chat tree.
 * Outputs: secret-free config, child-only secret env, and value-free diagnostics.
 * Invalid manual leaves are omitted; invalid/bounded-out trees retain the baked config.
 * Side effects: model-list GETs through Portkey only; never sends chat requests.
 * Pick this for bounded provider discovery with isolated accounts and native Google chat.
 * Byline: ChatGPT · GPT-6.1-Sol · 2026-10-18.
 */
const LIMITS = Object.freeze({ routes: 64, leaves: 512, depth: 16, models: 4096, bytes: 1048576 });
const SECRET_REFERENCE = /\$(?:\{[^}]*\}|[A-Za-z_][A-Za-z0-9_]*)/;

/** Mark a local constant diagnostic code without exposing transport exception messages. */
function catalogError(code) {
  return Object.assign(new Error('Model catalog unavailable'), { catalogCode: code });
}

/** Validate a materialized credential without including its value in errors. */
function credential(value) {
  if (typeof value !== 'string' || !value.trim() || SECRET_REFERENCE.test(value) || /[\r\n]/.test(value)) {
    throw new Error('Portkey credential is empty or contains an unresolved reference');
  }
  return value;
}

/** Accept a credential-free host URL; malformed inputs fail without being echoed. */
function hostURL(value) {
  try {
    const url = new URL(value);
    if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password || url.search || url.hash || SECRET_REFERENCE.test(value)) {
      throw new Error();
    }
    return value.replace(/\/$/, '');
  } catch {
    throw new Error('Portkey custom host is invalid');
  }
}

/** Keep public labels/IDs printable and prevent credential values reaching config or logs. */
function publicText(value, secrets, maxLength = 200) {
  return typeof value === 'string' && value.length > 0 && value.length <= maxLength &&
    !/[\x00-\x1f\x7f]/.test(value) && !SECRET_REFERENCE.test(value) &&
    !secrets.some((secret) => value.includes(secret));
}

/** Apply the owner blanket ban from gateway/portkey/configs/chat.json (2026-09-25). */
function allowedModel(id) {
  return !/(?:^|[/:])glm-5\.1(?:$|[-:@/])/i.test(id);
}

/** Flatten only the existing materialized tree, deduplicating provider/host/credential triples. */
function collectRoutes(tree, { diagnostics = [] } = {}) {
  const routes = [];
  let leaves = 0;
  /** Visit bounded target branches; only leaves supply credentials and configured IDs. */
  function visit(node, depth = 0) {
    if (!node || typeof node !== 'object' || Array.isArray(node) || depth > LIMITS.depth) {
      throw new Error('Portkey target tree is invalid or exceeds bounds');
    }
    if (node.targets !== undefined) {
      if (!Array.isArray(node.targets) || !node.targets.length) throw new Error('Portkey targets are invalid');
      for (const target of node.targets) visit(target, depth + 1);
      return;
    }
    if (++leaves > LIMITS.leaves) throw new Error('Portkey target tree exceeds bounds');
    if (typeof node.provider !== 'string' || !/^[a-z0-9-]+$/.test(node.provider)) {
      diagnostics.push(`leaf ${leaves}: manual route skipped; invalid-provider`);
      return;
    }
    let key;
    let host;
    try { key = credential(node.api_key); } catch {
      diagnostics.push(`leaf ${leaves}: manual route skipped; invalid-credential`);
      return;
    }
    try { host = node.custom_host === undefined ? undefined : hostURL(node.custom_host); } catch {
      diagnostics.push(`leaf ${leaves}: manual route skipped; invalid-custom-host`);
      return;
    }
    let route = routes.find((entry) => entry.provider === node.provider && entry.custom_host === host && entry.api_key === key);
    if (!route) {
      if (routes.length >= LIMITS.routes) throw new Error('Portkey route count exceeds bounds');
      route = { provider: node.provider, api_key: key, ...(host ? { custom_host: host } : {}), configured: [], label: node.metadata?.label ?? node.label ?? node.name };
      routes.push(route);
    }
    const id = node.override_params?.model;
    if (typeof id === 'string' && !route.configured.includes(id)) route.configured.push(id);
  }
  visit(tree);
  const secrets = routes.map((route) => route.api_key);
  const counts = new Map();
  for (const route of routes) {
    const hostname = route.custom_host ? new URL(route.custom_host).hostname : undefined;
    const knownHosts = { 'integrate.api.nvidia.com': 'NVIDIA NIM', 'ollama.com': 'Ollama Cloud' };
    const knownProviders = { google: 'Gemini', groq: 'Groq', cerebras: 'Cerebras', openrouter: 'OpenRouter', 'mistral-ai': 'Mistral', openai: 'OpenAI' };
    const family = knownHosts[hostname] ?? hostname ?? knownProviders[route.provider] ?? route.provider[0].toUpperCase() + route.provider.slice(1);
    if (!publicText(family, secrets)) throw new Error('Portkey route label is invalid');
    const ordinal = (counts.get(family) ?? 0) + 1;
    counts.set(family, ordinal);
    route.label = publicText(route.label, secrets, 100) ? route.label : `${family} account ${ordinal}`;
    route.configured = route.configured.filter((id) => publicText(id, secrets) && allowedModel(id));
  }
  return routes;
}

/** Build a single-target route with no overrides, strategy, fallback, weights or retry tree. */
function manualConfig(route) {
  return { provider: route.provider, ...(route.custom_host ? { custom_host: route.custom_host } : {}), api_key: route.api_key };
}

/** Use Google's documented OpenAI models surface for discovery while preserving native chat. */
function discoveryConfig(route) {
  return route.provider === 'google' && !route.custom_host
    ? { provider: 'openai', custom_host: 'https://generativelanguage.googleapis.com/v1beta/openai', api_key: route.api_key }
    : manualConfig(route);
}

/** Read at most one bounded JSON response; never retain or report provider error bodies. */
async function readCatalog(response) {
  if (!response.ok) throw catalogError(Number.isInteger(response.status) && response.status >= 100 && response.status <= 599 ? `http-${response.status}` : 'http');
  const reader = response.body?.getReader();
  if (!reader) throw catalogError('invalid-response');
  const chunks = [];
  let size = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > LIMITS.bytes) throw catalogError('response-limit');
      chunks.push(Buffer.from(value));
    }
    return JSON.parse(Buffer.concat(chunks).toString('utf8'));
  } finally {
    await reader.cancel().catch(() => {});
  }
}

/** Normalize advertised IDs, using chat capability metadata only when the provider supplies it. */
function catalogModels(body, secrets, { nativeGoogle = false } = {}) {
  if (!Array.isArray(body?.data) || body.data.length > LIMITS.models) throw catalogError('invalid-catalog');
  const ids = body.data.filter((model) => {
    if (Array.isArray(model?.supportedGenerationMethods)) return model.supportedGenerationMethods.includes('generateContent');
    if (Array.isArray(model?.supported_endpoint_types)) return model.supported_endpoint_types.includes('chat');
    if (Array.isArray(model?.architecture?.output_modalities)) return model.architecture.output_modalities.includes('text');
    if (typeof model?.capabilities?.completion_chat === 'boolean') return model.capabilities.completion_chat;
    return true;
  }).map((model) => {
    const id = model?.id;
    // Portkey's native Google adapter already adds /models/ to the selected ID.
    return nativeGoogle && typeof id === 'string' ? id.replace(/^models\//, '') : id;
  }).filter((id) => publicText(id, secrets) && allowedModel(id));
  const result = [...new Set(ids)];
  if (!result.length) throw catalogError('empty-catalog');
  return result;
}

/** Discover one account through Portkey with real bearer auth and abortable deadline. */
async function discover(route, gatewayURL, { fetchImpl, signal, timeoutMs, secrets, hostedKey }) {
  const controller = new AbortController();
  let rejectAbort;
  const aborted = new Promise((_, reject) => { rejectAbort = reject; });
  /** Cancel both fetch and the awaiting caller, including an uncooperative transport. */
  const abort = () => { controller.abort(); rejectAbort(catalogError('timeout-or-cancelled')); };
  signal.addEventListener('abort', abort, { once: true });
  const timer = setTimeout(abort, timeoutMs);
  try {
    if (signal.aborted) abort();
    return await Promise.race([
      (async () => {
        const response = await fetchImpl(`${gatewayURL.replace(/\/$/, '')}/models`, {
          method: 'GET', redirect: 'error', signal: controller.signal,
          headers: { Authorization: `Bearer ${route.api_key}`, ...(hostedKey ? { 'x-portkey-api-key': hostedKey } : {}), 'x-portkey-config': JSON.stringify(discoveryConfig(route)) },
        });
        return catalogModels(await readCatalog(response), secrets, { nativeGoogle: route.provider === 'google' });
      })(),
      aborted,
    ]);
  } finally {
    clearTimeout(timer);
    signal.removeEventListener('abort', abort);
  }
}

/** Append manual endpoints, returning derived secrets only in a separate child environment map. */
async function buildRuntimeConfig({ sourceConfig, materializedConfig, gatewayURL: configuredGatewayURL, gatewayAPIKey, fetchImpl = fetch, signal = new AbortController().signal, timeoutMs = 5000, totalTimeoutMs = 20000, concurrency = 4 }) {
  const config = structuredClone(sourceConfig);
  const auto = config?.endpoints?.custom?.find((endpoint) => endpoint.headers?.['x-portkey-config'] === '${PORTKEY_CHAT_CONFIG}');
  if (!auto) throw new Error('Baked Platform Portkey endpoint is missing');
  const gatewayURL = hostURL(configuredGatewayURL || auto.baseURL);
  const address = new URL(gatewayURL);
  const isHosted = address.hostname === 'api.portkey.ai';
  if (isHosted && (address.protocol !== 'https:' || !gatewayAPIKey || gatewayAPIKey === 'portkey')) {
    throw new Error('Hosted Portkey requires HTTPS and a dedicated cloud API key');
  }
  const hostedKey = isHosted ? credential(gatewayAPIKey) : undefined;
  // Portkey Cloud authenticates via x-portkey-api-key, independently of upstream provider keys.
  if (hostedKey) auto.headers['x-portkey-api-key'] = '${PORTKEY_API_KEY}';
  let routes;
  const skipped = [];
  try {
    routes = collectRoutes(JSON.parse(materializedConfig), { diagnostics: skipped });
  } catch {
    return { config, env: {}, diagnostics: ['manual catalog unavailable: invalid source tree or bounds; automatic endpoint retained'] };
  }
  if (!routes.length) return { config, env: {}, diagnostics: skipped };
  const secrets = [...routes.map((route) => route.api_key), ...(hostedKey ? [hostedKey] : [])];
  const env = {};
  const diagnostics = new Array(routes.length);
  const endpoints = new Array(routes.length);
  const controller = new AbortController();
  /** Propagate caller shutdown to all active discovery requests. */
  const abort = () => controller.abort();
  signal.addEventListener('abort', abort, { once: true });
  if (signal.aborted) abort();
  const totalTimer = setTimeout(abort, totalTimeoutMs);
  let next = 0;
  /** Drain route work with bounded parallelism, retaining each account's own fallback list. */
  async function worker() {
    while (next < routes.length) {
      const index = next++;
      const route = routes[index];
      let models = route.configured;
      let status = 'configured list';
      let failure;
      try {
        if (controller.signal.aborted) throw catalogError('timeout-or-cancelled');
        models = await discover(route, gatewayURL, { fetchImpl, signal: controller.signal, timeoutMs, secrets, hostedKey });
        status = 'provider list; chat unproven';
      } catch (error) {
        // Provider bodies, exceptions, URLs and credentials are deliberately never logged.
        const safeCodes = /^(?:http(?:-[1-5][0-9]{2})?|invalid-response|response-limit|invalid-catalog|empty-catalog|timeout-or-cancelled)$/;
        failure = safeCodes.test(error?.catalogCode) ? error.catalogCode : 'unavailable';
      }
      diagnostics[index] = `route ${index + 1}: ${status}; ${models.length} models${failure ? `; discovery ${failure}` : ''}`;
      if (!models.length) {
        diagnostics[index] += '; endpoint omitted';
        continue;
      }
      const prefix = `LIBRECHAT_ROUTE_${index + 1}`;
      if (!hostedKey) env[`${prefix}_KEY`] = route.api_key;
      env[`${prefix}_CONFIG`] = JSON.stringify(manualConfig(route));
      endpoints[index] = {
        name: `Manual ${index + 1}: ${route.label}`,
        apiKey: hostedKey ? '${PORTKEY_API_KEY}' : '${' + prefix + '_KEY}', baseURL: auto.baseURL,
        headers: { 'x-portkey-config': '${' + prefix + '_CONFIG}', ...(hostedKey ? { 'x-portkey-api-key': '${PORTKEY_API_KEY}' } : {}) },
        models: { default: models, fetch: false },
        titleConvo: false, modelDisplayLabel: `${route.label} (${status})`,
      };
    }
  }
  try {
    await Promise.all(Array.from({ length: Math.max(1, Math.min(concurrency, 4, routes.length)) }, worker));
  } finally {
    clearTimeout(totalTimer);
    signal.removeEventListener('abort', abort);
  }
  config.endpoints.custom.push(...endpoints.filter(Boolean));
  return { config, env, diagnostics: [...skipped, ...diagnostics] };
}

module.exports = { buildRuntimeConfig, collectRoutes, manualConfig, discoveryConfig, catalogModels, LIMITS };
