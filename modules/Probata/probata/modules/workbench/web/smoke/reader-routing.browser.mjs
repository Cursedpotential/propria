// Byline: Codex · GPT-6 · 2026-10-20.
// VPS-only synthetic Storybook journey. No API writes; browser profiles are retained.
// Run after build-storybook: SMOKE_BROWSER=/opt/google/chrome/chrome node smoke/review-controls.browser.mjs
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
const receiptRoot = resolve(process.env.U04_ROUTING_RECEIPTS_DIR || "u04-routing-receipts");
await mkdir(receiptRoot, { recursive: true });
await mkdir("test-browser-profiles", { recursive: true });
const profile = await mkdtemp(resolve("test-browser-profiles/u04-browser-"));
const mime = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml" };

const version = "00000000-0000-4000-8000-000000000004";
const human = "human-" + version;
const nativeSource = "fixture://synthetic-human.xml";
const decodedSource = "b2://synthetic/path with spaces/sms+original.xml";
/** Serve isolated synthetic records over HTTP to the unchanged production clients.
 * Inputs: exact API path/query. Output: fixture response or explicit 404.
 * Effects: no persistence or processing. No component, hook or client substitutions.
 */
function readFixture(url) {
  if (url.pathname === "/api/context/categories") return { items: [{ id: "synthetic-category", label: "Synthetic human packages", domain: "context", category: "messages", count: 1 }], next_cursor: null };
  if (url.pathname === "/api/context/packages") return { items: [{ handle: human, package_ref: "package:human", source_ref: nativeSource, source_version_ref: version, source_type: "human_sms", label: "Synthetic native package", revision: "r1" }], next_cursor: null };
  if (url.pathname === "/api/context/packages/" + human) return { package_ref: "package:human", source_ref: nativeSource, source_version_ref: version, source_type: "human_sms", revision: "r1", metadata: {}, sections: [{ id: "messages", label: "Messages", count: 1, available: true }], items: [{ id: "human-result:1", kind: "message", label: "Native package result", fields: { text: "Retained human package text" }, source_refs: [{ source_version_ref: version, locator: "record:0" }], edges: [], review_state: "unreviewed", revision: "r1", capabilities: [] }], next_cursor: null, capabilities: [] };
  if (url.pathname === "/api/context/previews/" + human) return { preview_handle: human, source_version_ref: version, source_ref: nativeSource, workflow_id: "workflow:synthetic-human", manifest_ref: "manifest:synthetic-human:1", stages: [{ stage: "verified", status: "complete", manifest_ref: "manifest:synthetic-human:1", records: 1, pending: 0, published: 1, verified: 1 }] };
  if (url.pathname === "/api/context/previews/" + human + "/content") return { records: [{ ordinal: 0, status: "complete", native: { sender_address: "synthetic-sender", participants: ["synthetic-sender", "self"], body: "Actual native viewer reads this human message", occurred_at: null, source_locator: "record:0" } }], next_offset: null, total: 1 };
  if (url.pathname === "/api/proffer/decoded/manifest" && url.searchParams.get("source_ref") === decodedSource) return { source_ref: decodedSource, decoded_at: null, decoder: "synthetic", records: 2, rejected: 0, media_objects: 0, media_bytes: 0, threads: [{ file: "thread.ndjson", thread: "synthetic-sender", chunk: 0, participants: ["self", "synthetic-sender"], records: 2, first_occurred_at: null, last_occurred_at: null }] };
  if (url.pathname === "/api/proffer/decoded/thread" && url.searchParams.get("source_ref") === decodedSource) { const offset = Number(url.searchParams.get("offset")); return { file: "thread.ndjson", offset, total_records: 2, messages: [{ ordinal: offset, kind: "sms", status: "complete", occurred_at: null, sender: "self", participants: ["self", "synthetic-sender"], body: offset ? "Decoded second page via actual HTTP" : "Decoded first page via actual HTTP", attachments: [], missing_attachments: 0 }], next_offset: offset ? null : 1 }; }
  return null;
}

const server = createServer(async (request, response) => {
  try {
    const apiUrl = new URL(request.url, "http://localhost");
    if (apiUrl.pathname.startsWith("/api/")) {
      if (request.method !== "GET") { response.writeHead(405).end(); return; }
      const value = readFixture(apiUrl);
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
/** Load one static synthetic story and wait for its source text to render. */
async function story(name) {
  await command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/iframe.html?id=packages-ai-master-reader--${name}&viewMode=story` }, session);
  await waitFor(`document.querySelector('[data-testid="ai-master-reader"]')`);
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
/** Activate an existing tab by keyboard; wait for its actual selected state. */
async function tab(label) {
  await evaluate(`[...document.querySelectorAll('[role="tab"]')].find(e => e.textContent === ${JSON.stringify(label)}).focus()`);
  await key("Enter", "Enter", 13);
  await waitFor(`document.querySelector('[role="tab"][aria-selected="true"]').textContent === ${JSON.stringify(label)}`);
}
/** Open a source using its native locator and the current generation. */
async function openSource() {
  await evaluate(`document.querySelector('article details summary').focus()`);
  await key("Enter", "Enter", 13);
  await waitFor(`document.querySelector('article details').open`);
  await evaluate(`document.querySelector('article [data-reader-focus]').focus()`);
  const top = await evaluate(`[...document.querySelectorAll('[data-testid="ai-master-reader"] div')].find(e => getComputedStyle(e).overflowY === 'auto').scrollTop`);
  await key("Enter", "Enter", 13);
  await waitFor(`document.querySelector('[data-testid="opened-source"]')`);
  return top;
}
try {
  const target = await command("Target.createTarget", { url: "about:blank" });
  session = (await command("Target.attachToTarget", { targetId: target.targetId, flatten: true })).sessionId;
  await command("Page.enable", {}, session);
  await command("Network.enable", {}, session);
  for (const width of [390, 1440]) {
    await command("Emulation.setDeviceMetricsOverride", { width, height: 1000, deviceScaleFactor: 1, mobile: false }, session);
    const navigate = async name => {
      await command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/iframe.html?id=packages-actual-reader-routing--${name}&viewMode=story` }, session);
    };
    await navigate("category");
    await waitFor(`[...document.querySelectorAll('a')].some(e => e.textContent.includes('Synthetic native package'))`);
    assert.equal(await evaluate(`document.body.textContent.includes('Synthetic human packages')`), true);
    await evaluate(`[...document.querySelectorAll('a')].find(e => e.textContent.includes('Synthetic native package')).focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.querySelector('[data-testid="context-package-workspace"]') && document.body.textContent.includes('Retained human package text')`);
    await activate("Original viewer");
    await waitFor(`document.querySelector('[aria-label="Native human message preview"]') && [...document.querySelectorAll('button')].some(e => e.textContent.trim() === 'Conversation')`);
    await activate("Conversation");
    await waitFor(`document.body.textContent.includes('Actual native viewer reads this human message')`);
    assert.equal(await evaluate(`Boolean(document.querySelector('[aria-label="AI package workspace"]'))`), false);
    await screenshot(`native-package-route-${width}.png`);
    await navigate("human");
    await waitFor(`document.querySelector('[aria-label="Native human message preview"]') && [...document.querySelectorAll('button')].some(e => e.textContent.trim() === 'Conversation')`);
    assert.equal(await evaluate(`Boolean(document.querySelector('[data-testid="context-package-workspace"]'))`), false);
    assert.equal(await evaluate(`Boolean(document.querySelector('[aria-label="AI package workspace"]'))`), false);
    const link = await evaluate(`[...document.querySelectorAll('a')].find(e => e.textContent === 'Open full extracted package').getAttribute('href')`);
    assert.equal(new URL(link, 'http://localhost').searchParams.get('package'), human);
    await activate("Conversation");
    await waitFor(`document.body.textContent.includes('Actual native viewer reads this human message')`);
    await navigate("decoded");
    await waitFor(`document.body.textContent.includes('Decoded first page via actual HTTP')`);
    assert.equal(await evaluate(`document.body.textContent.includes('sms+original.xml')`), true);
    const back = await evaluate(`[...document.querySelectorAll('a')].find(e => e.textContent === 'Back to Sources').getAttribute('href')`);
    assert.equal(new URL(back, 'http://localhost').searchParams.get('root'), 'synthetic-root');
    await activate("Next messages");
    await waitFor(`document.body.textContent.includes('Decoded second page via actual HTTP')`);
    assert.equal(await evaluate(`document.body.textContent.includes('Decoded first page via actual HTTP')`), false);
    await activate("Previous messages");
    await waitFor(`document.body.textContent.includes('Decoded first page via actual HTTP')`);
    await screenshot(`decoded-route-${width}.png`);
    results.push({ width, actualCategoryLanding: true, actualNativeHumanViewer: true, actualPackageWorkspace: true, actualDecodedViewer: true, originalLinkPreserved: true, pageReplacement: true, noComponentOrClientSubstitution: true });
  }
  assert.deepEqual(requests.filter(r => r.method !== "GET"), []);
  const apiReads = requests.filter(r => new URL(r.url).pathname.startsWith('/api/'));
  assert.ok(apiReads.some(r => new URL(r.url).pathname === '/api/context/previews/' + human + '/content'));
  assert.ok(apiReads.some(r => new URL(r.url).pathname === '/api/proffer/decoded/thread' && new URL(r.url).searchParams.get('source_ref') === decodedSource));
  assert.equal(apiReads.some(r => /ai-context|atomic-tool|workflow.*start/.test(new URL(r.url).pathname)), false);
  await writeFile(join(receiptRoot, "browser.json"), JSON.stringify({ scope: "Actual reader components/router/query hooks/HTTP clients; isolated synthetic HTTP records; no production writes", results, requests: apiReads, profileRetained: profile }, null, 2));
  console.log(JSON.stringify({ passed: true, results }, null, 2));

} catch (error) {
  const page = await evaluate(`({ text: document.body.innerText, focused: document.activeElement?.outerHTML })`).catch(() => null);
  await screenshot("failure.png").catch(() => {});
  await writeFile(join(receiptRoot, "browser-failure.json"), JSON.stringify({ error: String(error), page, browserErrors: browserErrors.slice(-5), results }, null, 2));
  throw error;
} finally {
  await command("Browser.close").catch(() => browser.kill());
  server.close();
}
