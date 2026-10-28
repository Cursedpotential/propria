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
      ? { config: sourceConfig, env: {}, diagnostics: ['LiteLLM model routes selected; Portkey discovery disabled'] }
      : await buildRuntimeConfig({ sourceConfig, materializedConfig: env.PORTKEY_CHAT_CONFIG, signal: controller.signal });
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

module.exports = { start };
