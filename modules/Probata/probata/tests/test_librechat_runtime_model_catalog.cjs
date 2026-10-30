'use strict';

/**
 * Exercise startup model selection with synthetic credentials and mocked Portkey responses.
 * Inputs: isolated fixtures; outputs: node:test assertions; no provider/chat/network calls.
 * Byline: ChatGPT · GPT-6.1-Sol · 2026-10-18.
 */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { buildRuntimeConfig, collectRoutes, catalogModels, LIMITS } = require('../deploy/docker/librechat/runtime-model-catalog.cjs');
const wrapper = path.resolve(__dirname, '../deploy/docker/librechat/start-with-models.cjs');

/** Provide the original automatic endpoint and an unrelated MCP config to preserve. */
function source() {
  return { version: '1.3.13', endpoints: { custom: [{ name: 'Platform (Portkey)', apiKey: 'portkey', baseURL: 'http://gateway.test/v1', headers: { 'x-portkey-config': '${PORTKEY_CHAT_CONFIG}' }, models: { default: ['platform-chat'], fetch: false } }] }, mcpServers: { tools: { headers: { Authorization: 'Bearer ${MCP_TOKEN}' } } } };
}
/** Provide one credential-bound leaf carrying fields that must never force manual routing. */
function leaf(provider = 'openai', api_key = 'synthetic-credential-one', model = 'configured-model', extra = {}) {
  return { provider, api_key, override_params: { model, temperature: 0 }, weight: 5, retry: { attempts: 2 }, ...extra };
}
/** Return a valid synthetic provider catalog without contacting a gateway. */
function response(ids = ['advertised-model']) { return new Response(JSON.stringify({ data: ids.map((id) => ({ id })) })); }
/** Invoke the generator with a materialized synthetic tree and overridable test transport. */
function build(tree, extra = {}) { return buildRuntimeConfig({ sourceConfig: source(), materializedConfig: JSON.stringify(tree), fetchImpl: async () => response(), ...extra }); }

test('hosted Portkey uses cloud auth for discovery and manual routes, without writing the key in YAML', async () => {
  const calls = [];
  const result = await build(leaf('google', 'synthetic-google-provider-key'), {
    gatewayURL: 'https://api.portkey.ai/v1',
    gatewayAPIKey: 'synthetic-opaque-service-key',
    fetchImpl: async (url, options) => { calls.push({ url, options }); return response(['gemini-flash-latest', 'synthetic-opaque-service-key']); },
  });
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, 'https://api.portkey.ai/v1/models');
  assert.equal(calls[0].options.headers.Authorization, 'Bearer synthetic-google-provider-key');
  assert.equal(calls[0].options.headers['x-portkey-api-key'], 'synthetic-opaque-service-key');
  assert.equal(JSON.parse(calls[0].options.headers['x-portkey-config']).api_key, 'synthetic-google-provider-key');
  assert.equal(result.config.endpoints.custom[1].apiKey, '${PORTKEY_API_KEY}');
  assert.equal(result.config.endpoints.custom[0].headers['x-portkey-api-key'], '${PORTKEY_API_KEY}');
  assert.equal(result.config.endpoints.custom[1].headers['x-portkey-api-key'], '${PORTKEY_API_KEY}');
  assert.equal(result.env.LIBRECHAT_ROUTE_1_KEY, undefined);
  assert.deepEqual(result.config.endpoints.custom[1].models.default, ['gemini-flash-latest']);
  assert.equal(JSON.parse(result.env.LIBRECHAT_ROUTE_1_CONFIG).api_key, 'synthetic-google-provider-key');
  assert(!JSON.stringify(result.config).includes('synthetic-opaque-service-key'));
});

test('hosted Portkey fails closed without a cloud key or with plaintext transport', async () => {
  for (const options of [
    { gatewayURL: 'https://api.portkey.ai/v1' },
    { gatewayURL: 'https://api.portkey.ai/v1', gatewayAPIKey: 'portkey' },
    { gatewayURL: 'http://api.portkey.ai/v1', gatewayAPIKey: 'synthetic-opaque-service-key' },
  ]) {
    await assert.rejects(build(leaf(), { ...options, fetchImpl: async () => assert.fail('never contact unready gateway') }), /Hosted Portkey requires HTTPS and a dedicated cloud API key/);
  }
});

test('manual endpoint preserves selected model and automatic lane, deduplicating repeated leaves', async () => {
  const tree = { strategy: { mode: 'fallback' }, targets: [leaf(), { strategy: { mode: 'loadbalance' }, targets: [leaf('openai', 'synthetic-credential-one', 'second')] }] };
  const original = source();
  const result = await build(tree);
  assert.deepEqual(result.config.endpoints.custom[0], original.endpoints.custom[0]);
  assert.deepEqual(result.config.mcpServers, original.mcpServers);
  assert.equal(result.config.endpoints.custom.length, 2);
  const manual = result.config.endpoints.custom[1];
  assert.equal(manual.apiKey, '${LIBRECHAT_ROUTE_1_KEY}');
  assert.equal(manual.headers['x-portkey-config'], '${LIBRECHAT_ROUTE_1_CONFIG}');
  assert.deepEqual(JSON.parse(result.env.LIBRECHAT_ROUTE_1_CONFIG), { provider: 'openai', api_key: 'synthetic-credential-one' });
  assert.deepEqual(manual.models, { default: ['advertised-model'], fetch: false });
  assert.equal(manual.titleConvo, false);
  assert(!JSON.stringify(result.config).includes('synthetic-credential'));
  assert(!JSON.stringify(result.diagnostics).includes('synthetic-credential'));
});

test('four Gemini accounts have separate discovery auth, catalogs and native chat routes', async () => {
  const calls = [];
  const result = await build({ targets: Array.from({ length: 4 }, (_, i) => leaf('google', `synthetic-google-${i + 1}`, `configured-${i + 1}`)) }, {
    fetchImpl: async (url, options) => {
      calls.push({ url, options });
      const slot = options.headers.Authorization.slice(-1);
      return response([`gemini-account-${slot}`]);
    },
  });
  assert.equal(calls.length, 4);
  assert.equal(result.config.endpoints.custom.length, 5);
  for (let slot = 1; slot <= 4; slot++) {
    const call = calls[slot - 1];
    assert.equal(call.url, 'http://gateway.test/v1/models');
    assert.equal(call.options.method, 'GET');
    assert.equal(call.options.headers.Authorization, `Bearer synthetic-google-${slot}`);
    assert.deepEqual(JSON.parse(call.options.headers['x-portkey-config']), { provider: 'openai', custom_host: 'https://generativelanguage.googleapis.com/v1beta/openai', api_key: `synthetic-google-${slot}` });
    assert.deepEqual(JSON.parse(result.env[`LIBRECHAT_ROUTE_${slot}_CONFIG`]), { provider: 'google', api_key: `synthetic-google-${slot}` });
    assert.equal(result.config.endpoints.custom[slot].name, `Manual ${slot}: Gemini account ${slot}`);
    assert.deepEqual(result.config.endpoints.custom[slot].models.default, [`gemini-account-${slot}`]);
  }
});

test('native Google discovery normalizes resource prefixes while other provider namespaces stay intact', async () => {
  const tree = { targets: [leaf('google', 'synthetic-google-key'), leaf('openai', 'synthetic-openai-key')] };
  const result = await build(tree, { fetchImpl: async () => response(['models/gemini-1.5-flash', 'gemini-1.5-flash', 'gemini-bare', 'vendor/chat-model']) });
  assert.deepEqual(result.config.endpoints.custom[1].models.default, ['gemini-1.5-flash', 'gemini-bare', 'vendor/chat-model']);
  assert.deepEqual(result.config.endpoints.custom[2].models.default, ['models/gemini-1.5-flash', 'gemini-1.5-flash', 'gemini-bare', 'vendor/chat-model']);
  assert.equal(JSON.parse(result.env.LIBRECHAT_ROUTE_1_CONFIG).provider, 'google');
  assert.deepEqual(result.config.endpoints.custom[0], source().endpoints.custom[0]);
  assert.equal(tree.targets[0].override_params.model, 'configured-model');
});

test('different custom hosts stay isolated and metadata labels survive credential rotation', async () => {
  const first = leaf('openai', 'synthetic-shared', 'one', { custom_host: 'https://nim.test/v1', metadata: { label: 'NVIDIA primary' } });
  const second = leaf('openai', 'synthetic-shared', 'two', { custom_host: 'https://proxy.test/v1' });
  const before = await build({ targets: [first, second] });
  const after = await build({ targets: [{ ...first, api_key: 'synthetic-rotated' }, second] });
  assert.equal(before.config.endpoints.custom.length, 3);
  assert.equal(before.config.endpoints.custom[1].name, after.config.endpoints.custom[1].name);
  assert.match(before.config.endpoints.custom[1].name, /NVIDIA primary/);
});

test('failure is value-free and falls back only to exact matching original IDs', async () => {
  const result = await build({ targets: [leaf(), leaf('openai', 'synthetic-credential-one', 'z-ai/glm-5.1'), leaf('groq', 'synthetic-groq', 'groq-only')] }, {
    fetchImpl: async () => { throw new Error('provider body with synthetic-credential-one'); },
  });
  assert.deepEqual(result.config.endpoints.custom[1].models.default, ['configured-model']);
  assert.deepEqual(result.config.endpoints.custom[2].models.default, ['groq-only']);
  assert.match(result.config.endpoints.custom[1].modelDisplayLabel, /\(configured list\)/);
  assert(!JSON.stringify(result.diagnostics).includes('synthetic-credential'));
  const success = await build(leaf());
  assert.equal(success.config.endpoints.custom[1].name, result.config.endpoints.custom[1].name);
});

test('capability metadata and namespaced glm-5.1 ban filter catalogs without guessed lists', () => {
  assert.deepEqual(catalogModels({ data: [
    { id: 'chat', capabilities: { completion_chat: true } },
    { id: 'embedding', capabilities: { completion_chat: false } },
    { id: 'listed-without-metadata' }, { id: 'glm-5.1' }, { id: 'z-ai/glm-5.1-preview' },
    { id: 'glm-5.2' }, { id: 'google-chat', supportedGenerationMethods: ['generateContent'] },
    { id: 'google-embedding', supportedGenerationMethods: ['embedContent'] },
    { id: 'speech', architecture: { output_modalities: ['audio'] } },
    { id: 'synthetic-credential-one' },
  ] }, ['synthetic-credential-one']), ['chat', 'listed-without-metadata', 'glm-5.2', 'google-chat']);
});

test('empty, unresolved and malformed leaf credentials retain automatic availability without echoing values', async () => {
  for (const key of ['', '  ', '$GEMINI_API_KEY', '${KEY}', 'secret\nheader']) {
    const result = await build(leaf('google', key), { fetchImpl: async () => assert.fail('invalid leaf must not discover') });
    assert.deepEqual(result.config, source());
    assert.deepEqual(result.env, {});
    assert.deepEqual(result.diagnostics, ['leaf 1: manual route skipped; invalid-credential']);
  }
  assert.deepEqual(collectRoutes(leaf('openai', 'synthetic-key', 'one', { custom_host: 'https://user:password@host.test/v1' })), []);
  assert.throws(() => collectRoutes({ targets: Array.from({ length: LIMITS.routes + 1 }, (_, i) => leaf('openai', `synthetic-key-${i}`)) }), /route count/);
});

test('malformed leaves are omitted while valid siblings discover without changing the automatic route', async () => {
  const calls = [];
  const result = await build({ targets: [
    leaf('google', '$UNRESOLVED'), leaf('bad/provider', 'synthetic-invalid-provider'),
    leaf('openai', 'synthetic-invalid-host', 'one', { custom_host: 'https://user:password@host.test/v1' }),
    leaf('groq', 'synthetic-valid-sibling', 'groq-only'),
  ] }, { fetchImpl: async (_url, options) => { calls.push(options); return response(['groq-discovered']); } });
  assert.equal(calls.length, 1);
  assert.equal(calls[0].headers.Authorization, 'Bearer synthetic-valid-sibling');
  assert.equal(result.config.endpoints.custom.length, 2);
  assert.deepEqual(result.config.endpoints.custom[0], source().endpoints.custom[0]);
  assert.deepEqual(Object.keys(result.env), ['LIBRECHAT_ROUTE_1_KEY', 'LIBRECHAT_ROUTE_1_CONFIG']);
  assert.deepEqual(result.diagnostics.slice(0, 3), [
    'leaf 1: manual route skipped; invalid-credential', 'leaf 2: manual route skipped; invalid-provider',
    'leaf 3: manual route skipped; invalid-custom-host',
  ]);
  assert(!JSON.stringify(result.config).includes('synthetic-invalid'));
  assert(!JSON.stringify(result.diagnostics).includes('synthetic-invalid'));
});

test('invalid JSON, structural errors and tree bounds discard partial manual routes and retain automatic config', async () => {
  const routeOverflow = { targets: Array.from({ length: LIMITS.routes + 1 }, (_, i) => leaf('openai', `synthetic-key-${i}`)) };
  const leafOverflow = { targets: Array.from({ length: LIMITS.leaves + 1 }, () => leaf()) };
  let depthOverflow = leaf();
  for (let i = 0; i <= LIMITS.depth; i++) depthOverflow = { targets: [depthOverflow] };
  for (const materializedConfig of ['secret malformed JSON', JSON.stringify({ targets: [leaf(), null] }), JSON.stringify({ targets: [] }), JSON.stringify(routeOverflow), JSON.stringify(leafOverflow), JSON.stringify(depthOverflow)]) {
    const result = await buildRuntimeConfig({ sourceConfig: source(), materializedConfig, fetchImpl: async () => assert.fail('invalid tree must not discover partial routes') });
    assert.deepEqual(result.config, source());
    assert.deepEqual(result.env, {});
    assert.deepEqual(result.diagnostics, ['manual catalog unavailable: invalid source tree or bounds; automatic endpoint retained']);
  }
  await assert.rejects(buildRuntimeConfig({ sourceConfig: { endpoints: { custom: [] } }, materializedConfig: '{}' }), /endpoint is missing/);
});

test('timeout cancels transport and falls back even if transport ignores cancellation', async () => {
  let requestSignal;
  const result = await build(leaf(), { timeoutMs: 20, fetchImpl: (_url, options) => { requestSignal = options.signal; return new Promise(() => {}); } });
  assert(requestSignal.aborted);
  assert.deepEqual(result.config.endpoints.custom[1].models.default, ['configured-model']);
});

test('total deadline bounds queued work, concurrency stays bounded, and caller cancellation propagates', async () => {
  let active = 0;
  let maximum = 0;
  let calls = 0;
  const signals = [];
  const result = await build({ targets: Array.from({ length: 8 }, (_, i) => leaf('google', `synthetic-key-${i}`)) }, {
    timeoutMs: 1000, totalTimeoutMs: 30, concurrency: 2,
    fetchImpl: (_url, options) => {
      calls++; maximum = Math.max(maximum, ++active); signals.push(options.signal);
      options.signal.addEventListener('abort', () => active--);
      return new Promise(() => {});
    },
  });
  assert.equal(maximum, 2);
  assert.equal(calls, 2);
  assert(signals.every((signal) => signal.aborted));
  assert.equal(result.config.endpoints.custom.length, 9);
  const controller = new AbortController();
  controller.abort();
  await build(leaf(), { signal: controller.signal, fetchImpl: async () => { assert.fail('cancelled startup must not fetch'); } });
});

test('failed empty or oversized catalogs omit empty endpoints and continue processing other accounts', async () => {
  const empty = leaf('google', 'synthetic-first');
  delete empty.override_params;
  const result = await build({ targets: [empty, leaf('groq', 'synthetic-second')] }, { concurrency: 1, fetchImpl: async () => response([]) });
  assert.equal(result.config.endpoints.custom.length, 2);
  assert.match(result.diagnostics[0], /omitted/);
  const large = await build(leaf(), { fetchImpl: async () => new Response('x'.repeat(LIMITS.bytes + 1)) });
  assert.match(large.config.endpoints.custom[1].modelDisplayLabel, /configured list/);
});

test('tracked chat tree produces ten isolated manual accounts with only original fallback IDs', async () => {
  const raw = await fs.readFile(path.resolve(__dirname, '../deploy/docker/gateway/portkey/configs/chat.json'), 'utf8');
  const slots = new Map();
  const tree = JSON.parse(raw.replace(/\$[A-Z][A-Z0-9_]*/g, (reference) => {
    if (!slots.has(reference)) slots.set(reference, `synthetic-materialized-${slots.size + 1}-credential`);
    return slots.get(reference);
  }));
  const result = await build(tree, { fetchImpl: async () => new Response('provider error must not be read', { status: 401 }) });
  assert.equal(result.config.endpoints.custom.length, 11);
  const googleRoutes = Object.entries(result.env).filter(([key, value]) => key.endsWith('_CONFIG') && JSON.parse(value).provider === 'google');
  assert.equal(googleRoutes.length, 4);
  assert.equal(new Set(googleRoutes.map(([, value]) => JSON.parse(value).api_key)).size, 4);
  assert.deepEqual(result.config.endpoints.custom.slice(1).map((endpoint) => endpoint.name.replace(/^Manual [0-9]+: /, '')), [
    'NVIDIA NIM account 1', 'Ollama Cloud account 1', 'Gemini account 1', 'Gemini account 2', 'Gemini account 3', 'Gemini account 4',
    'Groq account 1', 'Cerebras account 1', 'OpenRouter account 1', 'Mistral account 1',
  ]);
  assert(result.diagnostics.every((diagnostic) => diagnostic.includes('http-401')));
  assert(!JSON.stringify(result.config).includes('synthetic-materialized'));
});

test('startup wrapper passes only env references in temp YAML and preserves backend exit status', async (t) => {
  const temp = await fs.mkdtemp(path.join(os.tmpdir(), 'librechat-wrapper-test-'));
  t.after(() => fs.rm(temp, { recursive: true, force: true }));
  await fs.mkdir(path.join(temp, 'api/server'), { recursive: true });
  await fs.writeFile(path.join(temp, 'config.yaml'), JSON.stringify(source()));
  await fs.writeFile(path.join(temp, 'fetch.cjs'), "global.fetch = async () => new Response(JSON.stringify({data:[{id:'advertised-model'}]}));");
  await fs.writeFile(path.join(temp, 'api/server/index.js'), `
    const assert = require('node:assert/strict');
    const fs = require('node:fs');
    const raw = fs.readFileSync(process.env.CONFIG_PATH, 'utf8');
    assert(!raw.includes('synthetic-credential-one'));
    assert.equal(process.env.NODE_ENV, 'production');
    assert.equal(process.env.PORTKEY_CHAT_CONFIG, process.env.EXPECTED_TREE);
    if (process.env.TEST_AUTO_ONLY) {
      assert(!raw.includes('LIBRECHAT_ROUTE_'));
      assert.equal(process.env.LIBRECHAT_ROUTE_1_KEY, undefined);
    } else {
      assert(raw.includes('LIBRECHAT_ROUTE_1_KEY'));
      assert.equal(process.env.LIBRECHAT_ROUTE_1_KEY, 'synthetic-credential-one');
      assert.equal(JSON.parse(process.env.LIBRECHAT_ROUTE_1_CONFIG).override_params, undefined);
    }
    fs.writeFileSync('runtime-path.txt', process.env.CONFIG_PATH);
    if (process.env.TEST_SIGNAL) { fs.writeFileSync('backend-ready.txt', 'ready'); setInterval(() => {}, 1000); }
    else process.exit(37);
  `);
  /** Start an isolated synthetic child instead of an application stack; capture no secret values. */
  function run(signalMode = false, autoOnly = false) {
    return new Promise((resolve, reject) => {
      const tree = autoOnly ? JSON.stringify(leaf('google', '$UNRESOLVED')) : JSON.stringify(leaf());
      const child = spawn(process.execPath, ['--require', path.join(temp, 'fetch.cjs'), wrapper], {
        cwd: temp, env: { ...process.env, CONFIG_PATH: path.join(temp, 'config.yaml'), PORTKEY_CHAT_CONFIG: tree, EXPECTED_TREE: tree, ...(signalMode ? { TEST_SIGNAL: '1' } : {}), ...(autoOnly ? { TEST_AUTO_ONLY: '1' } : {}) },
      });
      const deadline = setTimeout(() => child.kill('SIGKILL'), 5000);
      let output = '';
      const readyTimer = signalMode ? setInterval(async () => {
        try { await fs.access(path.join(temp, 'backend-ready.txt')); child.kill('SIGTERM'); } catch { /* Wait for the synthetic backend. */ }
      }, 10) : undefined;
      child.stdout.on('data', (data) => {
        output += data;
        if (signalMode && output.includes('backend-ready')) child.kill('SIGTERM');
      });
      child.stderr.on('data', (data) => { output += data; });
      child.once('error', reject);
      child.once('close', (code, signal) => { clearInterval(readyTimer); clearTimeout(deadline); resolve({ code, signal, output }); });
    });
  }
  const normal = await run();
  assert.equal(normal.code, 37, normal.output);
  assert(!normal.output.includes('synthetic-credential-one'));
  const runtimePath = await fs.readFile(path.join(temp, 'runtime-path.txt'), 'utf8');
  await assert.rejects(fs.access(runtimePath));
  const automaticOnly = await run(false, true);
  assert.equal(automaticOnly.code, 37, automaticOnly.output);
  const terminated = await run(true);
  assert.equal(terminated.signal, 'SIGTERM', terminated.output);
});
