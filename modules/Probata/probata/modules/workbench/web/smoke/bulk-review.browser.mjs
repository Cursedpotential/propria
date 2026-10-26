// Byline: Codex · GPT-6 · 2026-10-21.
// VPS-only synthetic Storybook journey. No API writes; browser profiles are retained.
// Run after build-storybook: SMOKE_BROWSER=/opt/google/chrome/chrome node smoke/bulk-review.browser.mjs
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { mkdir, mkdtemp, readFile, writeFile } from "node:fs/promises";
import { extname, join, resolve, sep } from "node:path";
import { createRequire } from "node:module";

if (process.platform === "win32" || !process.env.SMOKE_BROWSER) {
  throw new Error("U10 browser checks require an explicitly configured VPS browser; Windows is prohibited.");
}
const root = resolve("storybook-static");
const receiptRoot = resolve(process.env.U10_RECEIPT_DIR || "u10-receipts");
await mkdir(receiptRoot, { recursive: true });
await mkdir("to_be_deleted", { recursive: true });
const profile = await mkdtemp(resolve("to_be_deleted/u10-browser-"));
const mime = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml" };
const server = createServer(async (request, response) => {
  try {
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
  // Let roving-focus timers run while the arrow key is still held; Radix radio
  // selection observes that state when its deferred focus event arrives.
  await evaluate("new Promise(done => setTimeout(() => requestAnimationFrame(() => done(true)), 0))");
  await command("Input.dispatchKeyEvent", { type: "keyUp", key, code, windowsVirtualKeyCode: virtualKey, modifiers }, session);
  // Radix roving focus defers some moves to the next task. Settle those and the
  // following paint before the next test explicitly focuses a different control.
  await evaluate("new Promise(done => setTimeout(() => requestAnimationFrame(() => done(true)), 0))");
}
/** Capture the actual viewport as a durable visual-check artifact. */
async function screenshot(name) {
  await evaluate(`Promise.allSettled(document.getAnimations().map(animation => animation.finished)).then(() => true)`);
  const image = await command("Page.captureScreenshot", { format: "png" }, session);
  await writeFile(join(receiptRoot, name), Buffer.from(image.data, "base64"));
}
/** Focus a labeled editor input and type through Chrome's keyboard protocol. */
async function typeInput(label, value) {
  await evaluate(`[...document.querySelectorAll('label')].find(e => e.firstChild.textContent.trim() === ${JSON.stringify(label)}).querySelector('input, textarea').focus()`);
  await key("a", "KeyA", 65, 2);
  await key("Backspace", "Backspace", 8);
  if (value) await command("Input.insertText", { text: value }, session);
}
/** Choose a native select option with keyboard events, preserving normal React change handling. */
async function selectOption(label, index) {
  await evaluate(`[...document.querySelectorAll('label')].find(e => e.firstChild.textContent.trim() === ${JSON.stringify(label)}).querySelector('select').focus()`);
  await key("Home", "Home", 36);
  for (let step = 0; step < index; step++) await key("ArrowDown", "ArrowDown", 40);
  await key("Enter", "Enter", 13);
}
/** Choose a Leave/Set/Clear radio using the donor's roving keyboard focus. */
async function chooseAction(label, index) {
  await evaluate(`[...document.querySelectorAll('fieldset')].find(e => e.querySelector(':scope > legend')?.textContent === ${JSON.stringify(label)}).querySelector('[role="radio"]').focus()`);
  await key("Home", "Home", 36);
  for (let step = 0; step < index; step++) await key("ArrowRight", "ArrowRight", 39);
}
/** Activate a named button with Enter rather than bypassing its event flow. */
async function pressButton(text) {
  await evaluate(`[...document.querySelectorAll('button')].find(e => e.textContent === ${JSON.stringify(text)}).focus()`);
  await key("Enter", "Enter", 13);
}
/** Wait for the saved scalar and note readback after a field save. */
async function saveField(expected) {
  await pressButton("Save field and note for 23 sources");
  await waitFor(`document.querySelector('[data-testid="field-readback"]')?.textContent === ${JSON.stringify(expected)} && !document.body.textContent.includes('Saving independent review changes')`);
}
// Adapted from U18's retained VPS CDP harness; only U10 journeys follow.
const results = [];
const require = createRequire(import.meta.url);
const axeSource = await readFile(require.resolve("axe-core/axe.min.js"), "utf8");
try {
  const target = await command("Target.createTarget", { url: "about:blank" });
  session = (await command("Target.attachToTarget", { targetId: target.targetId, flatten: true })).sessionId;
  await command("Page.enable", {}, session);
  for (const width of [390, 1440]) {
    await command("Emulation.setDeviceMetricsOverride", { width, height: 1000, deviceScaleFactor: 1, mobile: false }, session);
    await command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/iframe.html?id=review-saved-source-selection--cross-page-and-lost-response&viewMode=story` }, session);
    await waitFor(`document.querySelector('[data-review-mark="hindsight"] button[role="radio"]') && !document.body.textContent.includes('Reading saved review marks')`);
    assert.equal(await evaluate("document.documentElement.scrollWidth <= innerWidth"), true);
    for (const mark of ["hindsight", "evidence_candidate", "send_to_surreal"]) {
      await evaluate(`document.querySelector('[data-review-mark="${mark}"] button[role="radio"]').focus()`);
      await key("ArrowRight", "ArrowRight", 39);
      await waitFor(`document.querySelectorAll('[data-review-mark="${mark}"] button[role="radio"]')[1].getAttribute('aria-checked') === 'true'`);
    }
    assert.equal(await evaluate(`document.querySelector('[data-review-mark="known_original"] button[role="radio"]').getAttribute('aria-checked')`), "true");
    await evaluate(`[...document.querySelectorAll('button')].find(e => e.textContent === 'Save marks for 23 sources').focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.body.textContent.includes('67 changes saved; 0 rejected; 1 unknown.')`);
    await waitFor(`document.querySelector('[aria-label="Skipped changes"]')?.textContent.includes('AI context cannot become evidence')`);
    await evaluate(`[...document.querySelectorAll('button')].find(e => e.textContent === 'Reconcile unknown saves').focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.body.textContent.includes('68 changes saved; 0 rejected; 0 unknown.')`);
    await evaluate(`[...document.querySelectorAll('button')].find(e => e.textContent === 'Next').focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.body.textContent.includes('Page 2 of 3')`);
    assert.equal(await evaluate(`document.querySelector('[aria-label="Selected sources"] li p').textContent`), "Hindsight, Evidence candidate, Send to Surreal");
    await evaluate(`document.querySelector('[aria-label="Selected sources"] button').focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.body.textContent.includes('fixture://source/messages-10 at $')`);
    await screenshot(`bulk-review-${width}.png`);
    await typeInput("Metadata field name", "score");
    await chooseAction("Value action", 1);
    await selectOption("Value type", 1);
    await typeInput("Field value", "invalid");
    assert.equal(await evaluate(`[...document.querySelectorAll('button')].find(e => e.textContent === 'Save field and note for 23 sources').disabled`), true);
    await typeInput("Field value", "0");
    await chooseAction("Note action", 1);
    await typeInput("Optional note", "Preserved note");
    await evaluate(`document.querySelector('[aria-label="Metadata and notes"]').scrollIntoView({block:'center'})`);
    await screenshot(`bulk-scalar-${width}.png`);
    await pressButton("Save field and note for 23 sources");
    await waitFor(`document.body.textContent.includes('22 changes saved; 0 rejected; 1 unknown.')`);
    await pressButton("Reopen saved selection");
    await waitFor(`document.body.textContent.includes('22 changes saved; 0 rejected; 1 unknown.') && !document.body.textContent.includes('Reading saved review marks')`);
    assert.equal(await evaluate(`document.querySelector('[aria-label="Metadata and notes"]').disabled`), true);
    await pressButton("Reconcile unknown saves");
    await waitFor(`document.body.textContent.includes('23 changes saved; 0 rejected; 0 unknown.')`);
    await typeInput("Metadata field name", "score");
    await waitFor(`document.querySelector('[data-testid="field-readback"]')?.textContent === 'score: 0; Note: "Preserved note"'`);
    await pressButton("Next");
    await waitFor(`document.body.textContent.includes('Page 2 of 3')`);
    assert.equal(await evaluate(`[...document.querySelectorAll('[data-testid="field-readback"]')].every(e => e.textContent === 'score: 0; Note: "Preserved note"')`), true);
    await selectOption("Show in saved selection", 3);
    assert.equal(await evaluate(`document.querySelector('[aria-label="Selected sources"]').textContent.includes('AI-export')`), false);
    await chooseAction("Value action", 1);
    await selectOption("Value type", 2);
    await saveField('score: false; Note: "Preserved note"');
    await chooseAction("Value action", 1);
    await selectOption("Value type", 3);
    await saveField('score: null; Note: "Preserved note"');
    await chooseAction("Value action", 2);
    await saveField('score: Cleared; Note: "Preserved note"');
    await chooseAction("Value action", 1);
    await selectOption("Value type", 0);
    await typeInput("Field value", "");
    await saveField('score: ""; Note: "Preserved note"');
    await chooseAction("Note action", 2);
    await saveField('score: ""; Note: null');
    await selectOption("Show in saved selection", 0);
    assert.equal(await evaluate(`document.querySelector('[data-testid="field-readback"]').textContent`), 'score: ""; Note: null');
    await selectOption("Show in saved selection", 3);
    await selectOption("Edit target", 3);
    await chooseAction("Note action", 1);
    await typeInput("Optional note", "Review context only");
    await saveField('Evidence candidate: true; Note: "Review context only"');
    await selectOption("Show in saved selection", 0);
    await waitFor(`document.body.textContent.includes('Page 1 of 3')`);
    assert.equal(await evaluate(`document.querySelector('[data-testid="field-readback"]').textContent`), 'Evidence candidate: Not set; Note: "Review context only"');
    assert.equal(await evaluate(`document.body.textContent.includes('23 saved sources from 24 matches. 1 excluded.')`), true);
    await evaluate(`document.querySelector('[aria-label="Metadata and notes"]').scrollIntoView({block:'center'})`);
    await screenshot(`bulk-editor-${width}.png`);
    assert.equal(await evaluate("document.documentElement.scrollWidth <= innerWidth"), true);
    await evaluate(`${axeSource}\ntrue;`);
    const accessibility = await evaluate(`axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa'] } }).then(r => ({ violations: r.violations.map(v => ({ id: v.id, nodes: v.nodes.map(n => n.target) })), incomplete: r.incomplete.map(v => v.id) }))`);
    assert.deepEqual(accessibility.violations, []);
    results.push({ width, independentKeyboardChoices: true, crossPageMarks: true, aiRefusalIsolated: true, lostResponseRetry: true, exactSourceReturn: true, scalarZeroFalseNullEmptyClear: true, noteLeaveClearAndMarkNoteOnly: true, invalidNumberBlocked: true, frozenExclusion: true, reopenUnknownRecovery: true, crossPageMetadata: true, filterDoesNotNarrowSave: true, overflow: false, accessibility });
  }
  await writeFile(join(receiptRoot, "browser.json"), JSON.stringify({ scope: "Synthetic component interaction only; PostgreSQL proof is separate", results, profileRetained: profile }, null, 2));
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
