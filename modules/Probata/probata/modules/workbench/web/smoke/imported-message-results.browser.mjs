// Byline: Codex · GPT-6 · 2026-10-20.
// VPS-only production application journey with synthetic HTTP. Profiles are retained.
// Run after npm run build: SMOKE_BROWSER=/opt/google/chrome/chrome node smoke/imported-message-results.browser.mjs
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { mkdir, mkdtemp, readFile, writeFile } from "node:fs/promises";
import { extname, join, resolve, sep } from "node:path";

if (process.platform === "win32" || !process.env.SMOKE_BROWSER) {
  throw new Error("U04 browser checks require an explicitly configured VPS browser; Windows is prohibited.");
}
const root = resolve("dist");
const receiptRoot = resolve(process.env.IMPORTED_RESULTS_RECEIPTS_DIR || "imported-results-receipts");
await mkdir(receiptRoot, { recursive: true });
await mkdir("test-browser-profiles", { recursive: true });
const profile = await mkdtemp(resolve("test-browser-profiles/imported-results-browser-"));
const mime = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml" };

const version = "00000000-0000-4000-8000-000000000004";
const source = { id: "source/+==", file_name: "synthetic-human.xml", format: "SMS", device: null, owner: "self", owner_name: "Synthetic owner", casevault_key: "fixture://human.xml", files: 1, raw: 2, normalized: 2, committed: 2, messages: 2, calls: 0, first_at: null, last_at: null, imported_at: null, status: "committed", status_counts: { committed: 2 }, split: null, failed_attempts: 0 };
const threadId = "thread/+==";
const first = "00000000-0000-4000-8000-000000000001";
const second = "00000000-0000-4000-8000-000000000002";
const participant = { id: "speaker", label: "Synthetic speaker", mine: false, person: null };
const message = id => ({ id, at: "2026-10-24T12:00:00Z", body: id === first ? "Latest imported human text <script>window.injected=true</script>" : "Earlier imported human text", sender: participant, outgoing: false, party: "first_party", attachments: 0, certainty: "recorded", attribution: { raw_sender: "speaker", raw_recipients: ["self"], raw_participants: [], direction: "received", source_owner: "self", source_owner_basis: "synthetic", acquisition_basis: "synthetic", authorship_kind: "human", basis: "synthetic", status: "recorded", scope: "source", source_version_id: version, generation_id: "00000000-0000-4000-8000-000000000005", record_ordinal: id === first ? 1 : 0, preview_handle: null } });
/** Serve isolated existing Imported DTOs over HTTP without processing or writes.
 * Input: actual production GET path. Output: synthetic page or explicit absence.
 * Effects: none; native package routes are intentionally unavailable in this journey.
 */
function readFixture(url) {
  if (url.pathname === "/api/matters") return { total: 1, data: [{ id: version, name: "Synthetic matter", matter_mode: "LIVE" }] };
  if (url.pathname === "/api/matters/" + version) return { id: version, name: "Synthetic matter", matter_mode: "LIVE", court_cases: [] };
  if (url.pathname === "/api/imported/sources") return { items: [source], total: 1, next_offset: null, totals: { files: 1, raw: 2, normalized: 2, committed: 2 }, run_state_available: true };
  if (url.pathname === "/api/imported/sources/" + encodeURIComponent(source.id) + "/threads") return { source, items: [{ id: threadId, title: participant.label, participants: [participant], files: 1, records: 2, messages: 2, calls: 0, first_at: null, last_at: null, last_message: "Latest imported human text", party: "first_party", first_party_messages: 2, third_party_messages: 0 }], next_offset: null };
  if (url.pathname === "/api/imported/threads/" + encodeURIComponent(threadId) + "/messages") {
    const id = url.searchParams.get("cursor") || url.searchParams.get("around") === second ? second : first;
    return { thread_id: threadId, source, conversation: "actual synthetic conversation", items: [message(id)], older_cursor: id === first ? "older-page" : null, newer_cursor: null, focus: url.searchParams.get("around") };
  }
  if (url.pathname === "/api/imported/threads/" + encodeURIComponent(threadId) + "/extractions") return { thread_id: threadId, extractors: [] };
  if (url.pathname === "/api/extractors") return { extractors: [] };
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
    const data = await readFile(extname(path) ? path : join(root, "index.html"));
    response.writeHead(200, { "content-type": mime[extname(path)] || "text/html" }).end(data);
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
    if (await evaluate(`Boolean(${expression})`)) return;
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
    await command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/read?${new URLSearchParams({ source: source.id, thread: threadId, mode: "LIVE" })}` }, session);
    await waitFor(`document.querySelector('[aria-label="Messages"]') && document.body.textContent.includes('Latest imported human text')`);
    assert.equal(await evaluate(`Boolean(document.querySelector('[aria-label="Imported message results"]'))`), false);
    await evaluate(`[...document.querySelectorAll('[aria-label="Message display"] a')].find(e => e.textContent === 'Results').focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.querySelector('[aria-label="Imported message results"]') && document.querySelector('[aria-label="Chunk and result inspection"]')`);
    await activate("Load earlier messages");
    await waitFor(`document.querySelectorAll('[data-result-id]').length === 2`);
    await evaluate(`document.querySelector('[data-result-id="${second}"] button').focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`location.search.includes('around=${second}') && document.querySelector('[data-result-id="${second}"]')`);
    assert.equal(await evaluate(`window.injected === true`), false);
    await evaluate(`document.querySelector('[aria-label="Imported message results"]').scrollIntoView({block:'start'})`);
    await screenshot(`imported-results-${width}.png`);
    const reopen = await evaluate(`location.href`);
    await command("Page.navigate", { url: reopen }, session);
    await waitFor(`document.querySelector('[aria-label="Imported message results"]') && document.querySelector('[aria-label="Selected Imported result"]')`);
    const reference = await evaluate(`document.querySelector('[aria-label="Selected Imported result"]').textContent`);
    assert.ok(reference.includes(version));
    assert.ok(reference.includes('record_ordinal'));
    assert.ok(reference.includes('00000000-0000-4000-8000-000000000005'));
    const original = await evaluate(`[...document.querySelectorAll('a')].find(e => e.textContent === 'Open original conversation at this message').getAttribute('href')`);
    const target = new URL(original, 'http://fixture.invalid');
    assert.equal(target.searchParams.get('source'), source.id);
    assert.equal(target.searchParams.get('thread'), threadId);
    assert.equal(target.searchParams.get('around'), second);
    assert.equal(target.searchParams.get('message_view'), null);
    await evaluate(`[...document.querySelectorAll('a')].find(e => e.textContent === 'Open original conversation at this message').focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.querySelector('[aria-label="Messages"]') && document.getElementById('read-message-${second}')`);
    assert.equal(await evaluate(`Boolean(document.querySelector('[aria-label="Imported message results"]'))`), false);
    results.push({ width, defaultConversationPreserved: true, actualImportedHttp: true, ragflowResults: true, olderPaging: true, keyboardSelection: true, reopenedResultsAndSelection: true, exactSuppliedPins: true, originalConversationLink: true });
  }
  assert.deepEqual(requests.filter(r => r.method !== "GET"), []);
  const apiReads = requests.filter(r => new URL(r.url).pathname.startsWith('/api/'));
  assert.ok(apiReads.some(r => new URL(r.url).pathname.endsWith('/messages')));
  assert.equal(apiReads.some(r => /context\/packages|retry|extract$|send-to-surreal/.test(new URL(r.url).pathname)), false);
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
