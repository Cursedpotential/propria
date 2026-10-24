// Byline: Codex · GPT-6 · 2026-10-24.
// VPS-only actual Sources/Read journey against isolated synthetic HTTP records; profiles retained.
// Run after build-storybook: SMOKE_BROWSER=/opt/google/chrome/chrome node smoke/document-reader.browser.mjs
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { mkdir, mkdtemp, readFile, writeFile } from "node:fs/promises";
import { extname, join, resolve, sep } from "node:path";
import { createRequire } from "node:module";

if (process.platform === "win32" || !process.env.SMOKE_BROWSER) {
  throw new Error("U04 browser checks require an explicitly configured VPS browser; Windows is prohibited.");
}
const root = resolve("storybook-static");
const receiptRoot = resolve(process.env.U04_DOCUMENT_RECEIPTS_DIR || "u04-document-receipts");
await mkdir(receiptRoot, { recursive: true });
await mkdir("test-browser-profiles", { recursive: true });
const profile = await mkdtemp(resolve("test-browser-profiles/u04-browser-"));
const mime = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml" };

const exactBody = "A😀\nfirst\r\n\nUser: this remains narrative prose.\n<script>never executable</script>\nEnd of complete source.";
const attempts = new Map();
const uploads = [];
const submissions = [];
const resumes = [];
/** Return synthetic document receipts over HTTP; actual clients and components remain unchanged. */
function readFixture(url) {
  if (url.pathname === '/api/matters') return { data: [], total: 0 };
  if (url.pathname === '/api/proffer/sources') return { objects: [], prefixes: [], available_roots: [], active_root_id: '', search_complete: true, scanned_count: 0 };
  if (url.pathname === '/api/proffer/resources') return { items: [] };
  const match = decodeURIComponent(url.pathname).match(/^\/api\/context\/sources\/workflows\/context-source:([^/]+)(\/document)?$/);
  if (!match) return null;
  const [, scenario, body] = match;
  const workflow_id = 'context-source:' + scenario;
  if (body) {
    const count = attempts.get(scenario) || 0; attempts.set(scenario, count + 1);
    if (scenario === 'retry' && count === 0) return { failure: true };
    return { workflow_id, source_version_ref: 'document-version-1', body_ref: 'file:///synthetic/document/body.txt', text: scenario === 'submitted' ? uploads.at(-1) : exactBody, ...(scenario === 'full' ? { title: 'Retained synthetic account', attribution: 'owner_account', source_ref: 'upload://' + 'a'.repeat(64), source_workflow_id: 'context-source:original', run_id: 'synthetic-current-run', generation_ref: 'file:///synthetic/original/generation/', pipeline_recipe: 'synthetic-recipe' } : {}), search_status: scenario === 'partial' ? 'publication_partial_or_unknown' : 'verified' };
  }
  return { workflow_id, run_id: 'synthetic-partial-run', status: scenario === 'partial' ? 'partial' : 'complete', source_version_ref: 'document-version-1', retained_ref: 'file:///synthetic/document/retained.json', decoded_ref: 'file:///synthetic/document/decoded.json', body_ref: 'file:///synthetic/document/body.txt', search_status: scenario === 'partial' ? 'publication_partial_or_unknown' : 'verified', ...(scenario === 'partial' ? { reason: 'document_published_failed' } : { verification_ref: 'file:///synthetic/document/verified.json' }) };
}

const server = createServer(async (request, response) => {
  try {
    const apiUrl = new URL(request.url, "http://localhost");
    if (apiUrl.pathname.startsWith("/api/")) {
      if (request.method === 'POST' && apiUrl.pathname === '/api/proffer/upload') {
        const chunks = []; for await (const chunk of request) chunks.push(chunk);
        const bytes = Buffer.concat(chunks); uploads.push(bytes.toString('utf8'));
        response.writeHead(201, { 'content-type': 'application/json' }).end(JSON.stringify({ acquisition_ref: 'upload://' + 'a'.repeat(64), sha256: 'a'.repeat(64), byte_length: bytes.length, matter_mode: 'LIVE' })); return;
      }
      if (request.method === 'POST' && apiUrl.pathname.endsWith('/document/resume')) {
        const chunks = []; for await (const chunk of request) chunks.push(chunk);
        resumes.push({ key: request.headers['idempotency-key'], body: JSON.parse(Buffer.concat(chunks).toString('utf8')) });
        response.writeHead(202, { 'content-type': 'application/json' }).end(JSON.stringify({ workflow_id: 'context-source:full', run_id: 'synthetic-resumed-run' })); return;
      }
      if (request.method === 'POST' && apiUrl.pathname === '/api/context/sources') {
        const chunks = []; for await (const chunk of request) chunks.push(chunk);
        submissions.push({ key: request.headers['idempotency-key'], body: JSON.parse(Buffer.concat(chunks).toString('utf8')) });
        if (submissions.length === 1) { response.writeHead(503, { 'content-type': 'application/json' }).end(JSON.stringify({ detail: 'Synthetic starter unavailable' })); return; }
        response.writeHead(202, { 'content-type': 'application/json' }).end(JSON.stringify({ workflow_id: 'context-source:submitted', run_id: 'synthetic-run-1' })); return;
      }
      if (request.method !== "GET") { response.writeHead(405).end(); return; }
      const value = readFixture(apiUrl);
      if (value?.failure) { response.writeHead(503, { "content-type": "application/json" }).end(JSON.stringify({ detail: "Synthetic retained reader unavailable" })); return; }
      response.writeHead(value ? 200 : 404, { "content-type": "application/json" }).end(JSON.stringify(value ?? { detail: "No synthetic record at this path" })); return;
    }
    const path = resolve(root, `.${decodeURIComponent(new URL(request.url, "http://localhost").pathname)}`);
    if (!path.startsWith(root + sep)) { response.writeHead(403).end(); return; }
    const data = await readFile(path);
    response.writeHead(200, { "content-type": mime[extname(path)] || "application/octet-stream" }).end(data);
  } catch { response.writeHead(404).end(); }
});
await new Promise((done) => server.listen(0, "127.0.0.1", done));
const browser = spawn(process.env.SMOKE_BROWSER, [
  "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
  "--remote-debugging-pipe", `--user-data-dir=${profile}`, "about:blank",
], { stdio: ["ignore", "ignore", "pipe", "pipe", "pipe"] });

// Same pipe protocol as the retained matter-flow.smoke.test.mjs sibling.
let nextId = 1;
let buffer = Buffer.alloc(0);
const pending = new Map();
const requests = [];
const browserErrors = [];
browser.stderr.on("data", (chunk) => browserErrors.push(chunk.toString()));
// Reject pending protocol requests if Chrome cannot start (e.g. wrong container user).
for (const stream of [browser.stdio[3], browser.stdio[4]]) {
  stream.on("error", (error) => {
    for (const waiter of pending.values()) {
      clearTimeout(waiter.timer);
      waiter.reject(new Error(`${error.message}\n${browserErrors.join("")}`));
    }
    pending.clear();
  });
}
browser.stdio[4].on("data", (chunk) => {
  buffer = Buffer.concat([buffer, chunk]);
  let end;
  while ((end = buffer.indexOf(0)) !== -1) {
    const raw = buffer.subarray(0, end).toString();
    buffer = buffer.subarray(end + 1);
    if (!raw) continue;
    const message = JSON.parse(raw);
    if (message.method === "Network.requestWillBeSent") requests.push({ method: message.params.request.method, url: message.params.request.url });
    const waiter = pending.get(message.id);
    if (waiter) {
      pending.delete(message.id);
      clearTimeout(waiter.timer);
      if (message.error) waiter.reject(new Error(JSON.stringify(message.error)));
      else waiter.accept(message.result);
    }
  }
});

/** Send one bounded browser command; returns its result and rejects timeout/protocol errors. */
function command(method, params = {}, sessionId) {
  const id = nextId++;
  return new Promise((accept, reject) => {
    const timer = setTimeout(() => { pending.delete(id); reject(new Error(`Timeout: ${method}`)); }, 15000);
    pending.set(id, { accept, reject, timer });
    browser.stdio[3].write(`${JSON.stringify({ id, method, params, sessionId })}\0`);
  });
}
let session;
/** Evaluate fixture DOM state in the VPS browser; exceptions fail the journey. */
async function evaluate(expression) {
  const result = await command("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true }, session);
  if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails));
  return result.result?.value;
}
/** Await a specific rendered condition without treating elapsed time as success. */
async function waitFor(expression) {
  const until = Date.now() + 15000;
  while (Date.now() < until) {
    if (await evaluate(`Boolean(document.body && (${expression}))`)) return;
    await new Promise((done) => setTimeout(done, 75));
  }
  throw new Error(`Condition not met: ${expression}`);
}
/** Deliver an actual keyboard event to the focused control, including modifier state. */
async function key(key, code, virtualKey, modifiers = 0) {
  await command("Input.dispatchKeyEvent", { type: "keyDown", key, code, windowsVirtualKeyCode: virtualKey, nativeVirtualKeyCode: virtualKey, modifiers,
    ...(key === "Enter" ? { text: "\r", unmodifiedText: "\r" } : {}),
  }, session);
  await command("Input.dispatchKeyEvent", { type: "keyUp", key, code, windowsVirtualKeyCode: virtualKey, modifiers }, session);
}
/** Capture the actual viewport as a durable visual-check artifact. */
async function screenshot(name) {
  await evaluate(`Promise.allSettled(document.getAnimations().map(animation => animation.finished)).then(() => true)`);
  const image = await command("Page.captureScreenshot", { format: "png" }, session);
  await writeFile(join(receiptRoot, name), Buffer.from(image.data, "base64"));
}

const results = [];
const require = createRequire(import.meta.url);
const axeSource = await readFile(require.resolve("axe-core/axe.min.js"), "utf8");
/** Serialize with Storybook's own accessibility addon; only its explicit busy error is retried. */
async function accessibilityCheck() {
  const deadline = Date.now() + 15000;
  while (true) {
    try { return await evaluate(`axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa'] } }).then(r => ({ violations: r.violations.map(v => ({ id: v.id, nodes: v.nodes.map(n => n.target) })), incomplete: r.incomplete.map(v => v.id) }))`); }
    catch (error) {
      if (!String(error).includes("Axe is already running") || Date.now() >= deadline) throw error;
      await new Promise(done => setTimeout(done, 100));
    }
  }
}
/** Activate a rendered button with a real Enter keystroke. */
async function activate(text) {
  await evaluate(`[...document.querySelectorAll('button')].find(e => e.textContent.trim() === ${JSON.stringify(text)}).focus()`);
  await key("Enter", "Enter", 13);
}
try {
  const target = await command("Target.createTarget", { url: "about:blank" });
  session = (await command("Target.attachToTarget", { targetId: target.targetId, flatten: true })).sessionId;
  await command("Page.enable", {}, session);
  await command("Network.enable", {}, session);
  for (const width of [390, 1440]) {
    await command("Emulation.setDeviceMetricsOverride", { width, height: 1000, deviceScaleFactor: 1, mobile: false }, session);
    const navigate = async scenario => {
      await command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/iframe.html?id=packages-document-reader-routing--${scenario}&viewMode=story` }, session);
    };
    if (width === 1440) await evaluate('sessionStorage.clear()');
    await navigate('sources');
    await waitFor(`document.querySelector('[data-testid="document-context-entry"] summary')`);
    await evaluate(`document.querySelector('[data-testid="document-context-entry"] summary').focus()`);
    await key('Enter', 'Enter', 13);
    await waitFor(`document.querySelector('[data-testid="document-context-entry"]').open`);
    if (width === 390) {
      await evaluate(`document.querySelector('[data-testid="document-context-entry"] textarea').focus()`);
      await command('Input.insertText', { text: exactBody }, session);
    } else {
      await evaluate(`[...document.querySelectorAll('[name="document-input"]')][1].focus()`);
      await key(' ', 'Space', 32);
      await waitFor(`document.querySelector('[data-testid="document-context-entry"] input[type="file"]')`);
      const inputDocument = await command('DOM.getDocument', {}, session);
      const inputNode = await command('DOM.querySelector', { nodeId: inputDocument.root.nodeId, selector: '[data-testid="document-context-entry"] input[type="file"]' }, session);
      const sourcePath = join(profile, 'synthetic-original.md');
      await writeFile(sourcePath, exactBody);
      await command('DOM.setFileInputFiles', { nodeId: inputNode.nodeId, files: [sourcePath] }, session);
    }
    await activate('Add document to context');
    if (width === 390) {
      await waitFor(`document.body.textContent.includes('Synthetic starter unavailable')`);
      await activate('Retry document submission');
    }
    await waitFor(`document.body.textContent.includes('Search publication verified') && [...document.querySelectorAll('a')].some(e => e.textContent === 'Open full document')`);
    await screenshot(`document-sources-${width}.png`);
    await evaluate(`[...document.querySelectorAll('a')].find(e => e.textContent === 'Open full document').focus()`);
    await key('Enter', 'Enter', 13);
    await waitFor(`document.querySelector('[aria-label="Full document text"]')`);
    assert.equal(await evaluate(`document.querySelector('[aria-label="Full document text"]').textContent`), width === 390 ? exactBody.replaceAll('\r\n', '\n') : exactBody);
    results.push({ width, scenario: width === 390 ? 'sources-paste-retry' : 'sources-file', passed: true });
    for (const scenario of ['full', 'passage', 'partial', 'retry', 'wrong-version', 'wrong-body', 'invalid-range']) {
      if (scenario === 'retry') attempts.delete('retry');
      await navigate(scenario);
      if (scenario === 'retry') {
        await waitFor(`document.body.textContent.includes('Synthetic retained reader unavailable')`);
        await activate('Retry document read');
      }
      if (scenario === 'wrong-version' || scenario === 'wrong-body') {
        await waitFor(`document.body.textContent.includes('does not match this document link')`);
        assert.equal(await evaluate(`Boolean(document.querySelector('[aria-label="Full document text"]'))`), false);
      } else {
        await waitFor(`document.querySelector('[aria-label="Full document text"]')`);
        assert.equal(await evaluate(`document.querySelector('[aria-label="Full document text"]').textContent`), exactBody);
        assert.equal(await evaluate(`document.querySelectorAll('article script').length`), 0);
        if (scenario === 'passage') assert.equal(await evaluate(`document.querySelector('mark').textContent`), Array.from(exactBody).slice(3, 8).join(''));
        if (scenario === 'invalid-range') {
          assert.equal(await evaluate(`document.querySelectorAll('mark').length`), 0);
          assert.equal(await evaluate(`document.body.textContent.includes('valid character range')`), true);
        }
        if (scenario === 'partial') {
          await waitFor(`document.body.textContent.includes('Processing incomplete')`);
          assert.equal(await evaluate(`document.body.textContent.includes('Search publication verified')`), false);
          await activate('Resume document processing');
          await waitFor(`document.body.textContent.includes('Recovery requested')`);
          assert.equal(await evaluate(`[...document.querySelectorAll('a')].find(e => e.textContent === 'Open resumed document').getAttribute('href').includes('context-source%3Afull')`), true);
        }
        if (scenario === 'full') {
          assert.equal(await evaluate("document.querySelector('[aria-label=\"Retained document\"] h1').textContent"), 'Retained synthetic account');
          assert.equal(await evaluate("document.body.textContent.includes('context-source:original') && document.body.textContent.includes('owner_account')"), true);
          await waitFor(`document.body.textContent.includes('Search publication verified')`);
          await evaluate(axeSource);
          const accessibility = await accessibilityCheck();
          assert.deepEqual(accessibility.violations, []);
          await screenshot(`document-full-${width}.png`);
          assert.ok(await evaluate(`document.documentElement.scrollWidth <= innerWidth`));
        }
      }
      results.push({ width, scenario, passed: true });
    }
    await navigate('passage');
    await waitFor(`document.querySelector('mark')`);
    assert.equal(await evaluate(`document.querySelector('[aria-label="Full document text"]').textContent`), exactBody);
    await screenshot(`document-passage-${width}.png`);
  }
  assert.equal(resumes.length, 2);
  assert.deepEqual(resumes[0], resumes[1]);
  assert.deepEqual(resumes[0].body, { run_id: 'synthetic-partial-run', source_version_ref: 'document-version-1' });
  assert.equal(uploads.length, 2);
  assert.deepEqual(uploads, [exactBody.replaceAll('\r\n', '\n'), exactBody]);
  assert.equal(submissions.length, 3);
  assert.equal(submissions[0].key, submissions[1].key);
  assert.deepEqual(submissions[0].body, submissions[1].body);
  assert.equal(submissions[2].body.declared_format, 'markdown');
  assert.ok(submissions.every(s => s.body.source_kind === 'narrative' && s.body.source_ref === 'upload://' + 'a'.repeat(64) && !('text' in s.body) && !('source_sha256' in s.body)));
  assert.deepEqual(requests.filter(r => r.method !== 'GET' && !['/api/proffer/upload', '/api/context/sources'].includes(new URL(r.url).pathname) && !new URL(r.url).pathname.endsWith('/document/resume')), []);
  await writeFile(join(receiptRoot, 'browser.json'), JSON.stringify({ passed: true, results, requests: requests.filter(r => new URL(r.url).pathname.startsWith('/api/')), scope: 'Actual Read route and document clients; synthetic HTTP responses; no production writes' }, null, 2));
  console.log(JSON.stringify({ passed: true, results }));
} catch (error) {
  const page = await evaluate(`({ text: document.body.innerText, focused: document.activeElement?.outerHTML })`).catch(() => null);
  await screenshot("failure.png").catch(() => {});
  await writeFile(join(receiptRoot, "browser-failure.json"), JSON.stringify({ error: String(error), page, browserErrors: browserErrors.slice(-5), results }, null, 2));
  throw error;
} finally {
  await command("Browser.close").catch(() => browser.kill());
  server.close();
}
