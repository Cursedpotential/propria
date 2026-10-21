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
  throw new Error("U18 browser checks require an explicitly configured VPS browser; Windows is prohibited.");
}
const root = resolve("storybook-static");
const receiptRoot = resolve(process.env.U18_RECEIPT_DIR || "u18-receipts");
await mkdir(receiptRoot, { recursive: true });
await mkdir("to_be_deleted", { recursive: true });
const profile = await mkdtemp(resolve("to_be_deleted/u18-browser-"));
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
/** Load one static synthetic story and wait for its source text to render. */
async function story(name) {
  await command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/iframe.html?id=platform-review-controls--${name}&viewMode=story` }, session);
  await waitFor(`document.querySelector('article[aria-label="Conversation"]')`);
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
try {
  const target = await command("Target.createTarget", { url: "about:blank" });
  session = (await command("Target.attachToTarget", { targetId: target.targetId, flatten: true })).sessionId;
  await command("Page.enable", {}, session);
  for (const width of [390, 1440]) {
    await command("Emulation.setDeviceMetricsOverride", { width, height: 1000, deviceScaleFactor: 1, mobile: false }, session);
    await story("ready");
    assert.equal(await evaluate("document.documentElement.scrollWidth <= innerWidth"), true, "page must fit viewport");
    const reading = await evaluate(`(() => { const e = document.querySelector('article'); const s = getComputedStyle(e); return { width: e.getBoundingClientRect().width, fontSize: s.fontSize, lineHeight: s.lineHeight }; })()`);
    assert.ok(reading.width >= (width === 390 ? 340 : 500), "readable source region");
    assert.equal(reading.fontSize, "16px");
    assert.equal(reading.lineHeight, "24px");
    // Select by keyboard, then operate the modal and return to exactly its trigger.
    await evaluate(`document.querySelector('[role="checkbox"]').focus()`);
    await key(" ", "Space", 32);
    await waitFor(`document.querySelector('[role="checkbox"]').getAttribute('aria-checked') === 'true'`);
    assert.equal(await evaluate(`document.querySelectorAll('[role="checkbox"]')[1].getAttribute('aria-checked')`), "false");
    assert.equal(await evaluate(`document.querySelectorAll('[role="checkbox"]')[2].disabled`), true);
    await evaluate(`[...document.querySelectorAll('button')].find(e => e.textContent === 'Source details').focus()`);
    assert.equal(await evaluate("document.activeElement.textContent"), "Source details");
    await key("Enter", "Enter", 13);
    await waitFor(`document.querySelector('[role="dialog"]')`);
    assert.equal(await evaluate(`document.querySelector('[role="dialog"]').contains(document.activeElement)`), true);
    for (let i = 0; i < 5; i++) {
      await key("Tab", "Tab", 9, i % 2 ? 8 : 0);
      assert.equal(await evaluate(`document.querySelector('[role="dialog"]').contains(document.activeElement)`), true, "modal focus trap");
    }
    await screenshot(`drawer-${width}.png`);
    const drawer = await evaluate(`(() => { const r = document.querySelector('[role="dialog"]').getBoundingClientRect(); return { width: r.width, left: r.left, right: r.right, viewport: innerWidth }; })()`);
    assert.ok(drawer.width <= drawer.viewport + 0.5 && drawer.left >= -0.5 && drawer.right <= drawer.viewport + 0.5,
      `drawer fits viewport after its transition: ${JSON.stringify(drawer)}`);
    await key("Escape", "Escape", 27);
    await waitFor(`!document.querySelector('[role="dialog"]') && document.activeElement.textContent === 'Source details'`);
    assert.equal(await evaluate(`document.querySelector('[role="checkbox"]').getAttribute('aria-checked')`), "true");
    // Manual-activation tabs keep source until Enter, and skip unavailable attachments.
    await evaluate(`document.querySelector('[role="tab"]').focus()`);
    await key("ArrowRight", "ArrowRight", 39);
    await waitFor(`document.activeElement.textContent === 'Extracted results'`);
    assert.equal(await evaluate(`document.querySelector('[role="tab"][aria-selected="true"]').textContent`), "Source");
    await key("Enter", "Enter", 13);
    await waitFor(`document.querySelector('[role="tab"][aria-selected="true"]').textContent === 'Extracted results'`);
    await key("End", "End", 35);
    await waitFor(`document.activeElement.textContent === 'Extracted results'`);
    await evaluate(`[...document.querySelectorAll('button')].find(e => e.textContent === 'Read supporting turn').focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.activeElement.getAttribute('aria-label') === 'Conversation'`);
    await screenshot(`source-${width}.png`);
    await evaluate(`${axeSource}\ntrue;`);
    const accessibility = await evaluate(`axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa'] } }).then(r => ({ violations: r.violations.map(v => ({ id: v.id, nodes: v.nodes.map(n => n.target) })), incomplete: r.incomplete.map(v => v.id) }))`);
    assert.deepEqual(accessibility.violations, [], "WCAG A/AA automated violations");
    results.push({ width, reading, drawer, keyboardSelection: true, independentMarks: true, disabledRationale: true, focusTrapAndReturn: true, resultTabs: true, supportReturn: true, overflow: false, accessibility });
  }
  await command("Emulation.setDeviceMetricsOverride", { width: 390, height: 1000, deviceScaleFactor: 1, mobile: false }, session);
  for (const state of ["loading", "empty", "error"]) {
    await story(state);
    await evaluate(`document.querySelectorAll('[role="tab"]')[1].focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.querySelector('[role="tabpanel"][data-state="active"] [role="${state === "error" ? "alert" : "status"}"]')`);
    if (state === "error") {
      await evaluate(`[...document.querySelectorAll('button')].find(e => e.textContent === 'Retry fixture').focus()`);
      await key("Enter", "Enter", 13);
      await waitFor(`document.body.textContent.includes('Fixture retry requested. No processing was started.')`);
    }
    assert.equal(await evaluate("document.documentElement.scrollWidth <= innerWidth"), true, `${state} fits phone viewport`);
    await screenshot(`result-${state}-390.png`);
    results.push({ resultState: state, rendered: true, width: 390, overflow: false });
  }
  await command("Emulation.setDeviceMetricsOverride", { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false }, session);
  await story("ready");
  await evaluate(`document.documentElement.classList.add('dark')`);
  await screenshot("source-dark-1440.png");
  // The continuation exercises actual copied donor code, using the same browser harness.
  const fixtureOrigin = `http://127.0.0.1:${server.address().port}`;
  await command("Browser.grantPermissions", { origin: fixtureOrigin, permissions: ["clipboardReadWrite", "clipboardSanitizedWrite"] });
  for (const width of [390, 1440]) {
    await command("Emulation.setDeviceMetricsOverride", { width, height: 1000, deviceScaleFactor: 1, mobile: false }, session);
    await command("Page.navigate", { url: `${fixtureOrigin}/iframe.html?id=platform-review-workspace-donors--compare&viewMode=story` }, session);
    await command("Page.bringToFront", {}, session);
    await waitFor(`document.querySelector('h2')?.textContent === 'Compare the proposed planting dates'`);
    assert.equal(await evaluate("document.documentElement.scrollWidth <= innerWidth"), true);
    assert.equal(await evaluate(`[...document.querySelectorAll('button')].find(e => e.textContent === 'Add question').disabled`), true);
    await evaluate(`document.querySelector('[role="checkbox"]').focus()`);
    await key(" ", "Space", 32);
    await waitFor(`document.querySelector('[role="checkbox"]').getAttribute('aria-checked') === 'true'`);
    await evaluate(`[...document.querySelectorAll('button')].find(e => e.textContent === 'Add question').focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.body.textContent.includes('Add question requested for one exact fixture source. Not saved.')`);
    await evaluate(`document.querySelector('#comparison-draft').focus()`);
    await command("Input.insertText", { text: "Which account anchors next Saturday?" }, session);
    await waitFor(`document.querySelector('#comparison-draft').value === 'Which account anchors next Saturday?'`);
    await evaluate(`[...document.querySelectorAll('button')].find(e => e.textContent === 'Source reference').focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.querySelector('[role="dialog"][aria-label="Exact source reference"]')`);
    const copyButton = `[...document.querySelectorAll('button')].find(e => e.textContent === 'Copy reference')`;
    await evaluate(`${copyButton}.focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.body.textContent.includes('Reference copied.')`);
    assert.equal(await evaluate("navigator.clipboard.readText()"), "fixture://garden/master/generation-3/branches/main/turns/1");
    await evaluate(`Object.defineProperty(navigator.clipboard, 'writeText', { configurable: true, value: () => Promise.reject(new DOMException('Fixture permission denied', 'NotAllowedError')) }); ${copyButton}.focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.querySelector('[role="alert"]')?.textContent.includes('Could not copy.')`);
    assert.equal(await evaluate(`document.body.textContent.includes('Reference copied.')`), false);
    await screenshot(`source-reference-error-${width}.png`);
    await evaluate(`[...document.querySelectorAll('button')].find(e => e.textContent === 'Open source').focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.body.textContent.includes('Exact source open requested (fixture only).')`);
    await key("Escape", "Escape", 27);
    await waitFor(`!document.querySelector('[role="dialog"]') && document.activeElement.textContent === 'Source reference'`);
    if (width === 390) {
      assert.equal(await evaluate(`document.querySelector('[data-slot="resizable-handle"]') === null`), true);
      assert.ok(await evaluate(`document.querySelector('section[aria-label="Conversation account"]').getBoundingClientRect().width >= 340`), "phone comparison uses full readable width");
      await evaluate(`document.querySelector('[role="tab"]').focus()`);
      await key("ArrowRight", "ArrowRight", 39);
      await waitFor(`document.activeElement.textContent === 'Delivery account'`);
      await key("Enter", "Enter", 13);
      await waitFor(`document.querySelector('[role="tab"][aria-selected="true"]').textContent === 'Delivery account'`);
      await key("ArrowLeft", "ArrowLeft", 37);
      await waitFor(`document.activeElement.textContent === 'Conversation account'`);
      await key("Enter", "Enter", 13);
      await waitFor(`document.querySelector('[role="tab"][aria-selected="true"]').textContent === 'Conversation account'`);
    } else {
      const handle = `document.querySelector('[data-slot="resizable-handle"]')`;
      const before = await evaluate(`${handle}.getAttribute('aria-valuenow')`);
      await evaluate(`${handle}.focus()`);
      await key("ArrowRight", "ArrowRight", 39);
      await waitFor(`${handle}.getAttribute('aria-valuenow') !== ${JSON.stringify(before)}`);
    }
    await evaluate(`[...document.querySelectorAll('button')].find(e => e.textContent === 'Inspect attachment').focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.querySelector('[role="dialog"]') && document.querySelector('[data-testid="attachment-payload-missing"]')`);
    await evaluate(`document.querySelector('[aria-label="Inspected content"]').scrollTop = 10000`);
    const inspector = await evaluate(`(() => { const d = document.querySelector('[role="dialog"]'); const footer = [...d.querySelectorAll('button')].find(e => e.textContent === 'Close inspection').getBoundingClientRect(); const b = d.querySelector('[aria-label="Inspected content"]'); return { scrollHeight: b.scrollHeight, height: b.clientHeight, scrollTop: b.scrollTop, footerBottom: footer.bottom, footerTop: footer.top, viewport: innerHeight }; })()`);
    assert.ok(inspector.scrollHeight > inspector.height && inspector.scrollTop > 0);
    assert.ok(inspector.footerTop >= 0 && inspector.footerBottom <= inspector.viewport, "donor footer remains visible while body scrolls");
    await screenshot(`inspection-${width}.png`);
    await key("Escape", "Escape", 27);
    await waitFor(`!document.querySelector('[role="dialog"]') && document.activeElement.textContent === 'Inspect attachment'`);
    assert.equal(await evaluate(`document.querySelector('#comparison-draft').value`), "Which account anchors next Saturday?");
    assert.equal(await evaluate(`document.querySelector('[role="checkbox"]').getAttribute('aria-checked')`), "true");
    await screenshot(`workspace-${width}.png`);
    await evaluate(`${axeSource}\ntrue;`);
    const accessibility = await evaluate(`axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa'] } }).then(r => ({ violations: r.violations.map(v => ({ id: v.id, targets: v.nodes.map(n => n.target) })), incomplete: r.incomplete.map(v => v.id) }))`);
    assert.deepEqual(accessibility.violations, []);
    if (width === 390) {
      await command("Emulation.setDeviceMetricsOverride", { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false }, session);
      await waitFor(`document.querySelector('[data-slot="resizable-handle"]')`);
      assert.equal(await evaluate(`document.querySelector('#comparison-draft').value`), "Which account anchors next Saturday?");
      assert.equal(await evaluate(`document.querySelector('[role="checkbox"]').getAttribute('aria-checked')`), "true");
      await command("Emulation.setDeviceMetricsOverride", { width: 390, height: 1000, deviceScaleFactor: 1, mobile: false }, session);
      await waitFor(`document.querySelector('[role="tab"][aria-selected="true"]')?.textContent === 'Conversation account'`);
      assert.equal(await evaluate(`document.querySelector('#comparison-draft').value`), "Which account anchors next Saturday?");
    }
    results.push({ continuation: true, width, clipboardExact: true, clipboardDenial: true, selectionActions: true, responsiveComparison: true, resizeKeyboard: width === 1440, inspector, sbvAttachmentReused: true, focusReturn: true, parentDraftRetained: true, viewportChangeRetainsParentState: width === 390, accessibility });
  }
  await command("Page.navigate", { url: `${fixtureOrigin}/iframe.html?id=platform-review-workspace-donors--no-comparison&viewMode=story` }, session);
  await waitFor(`document.querySelector('#empty-comparison-title')`);
  await evaluate(`[...document.querySelectorAll('button')].find(e => e.textContent === 'Choose another source').focus()`);
  await key("Enter", "Enter", 13);
  await waitFor(`document.body.textContent.includes('Source chooser requested (fixture only).')`);
  await screenshot("empty-comparison.png");
  results.push({ donorEmptyRecovery: true });
  // Additional copied Origin disclosures/radios: real keyboard input, no mark writes.
  for (const width of [390, 1440]) {
    await command("Emulation.setDeviceMetricsOverride", { width, height: 1000, deviceScaleFactor: 1, mobile: false }, session);
    await command("Page.navigate", { url: `${fixtureOrigin}/iframe.html?id=platform-extraction-review-donors--mixed-coverage&viewMode=story` }, session);
    await waitFor(`document.querySelector('[data-review-extractor="go-kimi"]')`);
    assert.equal(await evaluate(`document.body.textContent.includes('3 of 8 turns processed.')`), true);
    assert.equal(await evaluate(`document.body.textContent.includes('Coverage unavailable (turns).')`), true);
    assert.equal(await evaluate(`document.body.textContent.includes('1 turns processed; total unavailable.')`), true);
    const extractor = (id) => `document.querySelector('[data-review-extractor="${id}"] [data-slot="accordion-trigger"]')`;
    await evaluate(`${extractor("semantica")}.focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`${extractor("semantica")}.getAttribute('aria-expanded') === 'true'`);
    assert.equal(await evaluate(`${extractor("go-kimi")}.getAttribute('aria-expanded')`), "true", "expanding failed tool keeps other result open");
    await waitFor(`document.querySelector('[role="alert"]')?.textContent.includes('provider timeout')`);
    await key("ArrowDown", "ArrowDown", 40);
    await waitFor(`document.activeElement === ${extractor("langextract")}`);
    await key(" ", "Space", 32);
    await waitFor(`${extractor("langextract")}.getAttribute('aria-expanded') === 'true'`);
    assert.equal(await evaluate(`document.body.textContent.includes('This tool result remains separate')`), true);
    const mark = (id, value) => `document.querySelector('[data-review-mark="${id}"] [role="radio"][value="${value}"]')`;
    await evaluate(`${mark("hindsight", "leave")}.focus()`);
    await key("ArrowRight", "ArrowRight", 39);
    await waitFor(`${mark("hindsight", "set")}.getAttribute('aria-checked') === 'true'`);
    assert.equal(await evaluate(`${mark("known-original", "leave")}.getAttribute('aria-checked')`), "true");
    await evaluate(`${mark("known-original", "clear")}.focus()`);
    await key(" ", "Space", 32);
    await waitFor(`${mark("known-original", "clear")}.getAttribute('aria-checked') === 'true'`);
    assert.equal(await evaluate(`${mark("evidence-candidate", "set")}.disabled`), true);
    assert.ok(await evaluate(`${mark("evidence-candidate", "set")}.getAttribute('aria-describedby')`));
    await evaluate(`${mark("evidence-candidate", "leave")}.focus()`);
    await key("ArrowRight", "ArrowRight", 39);
    await waitFor(`${mark("evidence-candidate", "clear")}.getAttribute('aria-checked') === 'true'`);
    assert.equal(await evaluate(`${mark("surreal", "leave")}.getAttribute('aria-checked')`), "true");
    await evaluate(`[...document.querySelectorAll('button')].find(e => e.textContent === 'Preview requested choices').focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.querySelector('[data-testid="choice-preview"]')?.textContent.includes('No items have been changed.')`);
    assert.equal(await evaluate(`document.querySelector('[data-testid="choice-preview"]').textContent.includes('Hindsight: set; Known original: clear; Evidence candidate: clear; Send to SurrealDB: leave')`), true);
    // Revising a choice invalidates the caller-owned preview; no stale apply claim.
    await evaluate(`${mark("hindsight", "leave")}.focus()`);
    await key(" ", "Space", 32);
    await waitFor(`!document.querySelector('[data-testid="choice-preview"]')`);
    await evaluate(`[...document.querySelectorAll('button')].find(e => e.textContent === 'Open original source').focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.body.textContent.includes('Exact original requested: fixture://garden/master/generation-3/branches/main.')`);
    assert.equal(await evaluate("document.documentElement.scrollWidth <= innerWidth"), true);
    await evaluate(`${axeSource}\ntrue;`);
    const accessibility = await evaluate(`axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa'] } }).then(r => ({ violations: r.violations.map(v => ({ id: v.id, targets: v.nodes.map(n => n.target) })), incomplete: r.incomplete.map(v => ({ id: v.id, nodes: v.nodes.map(n => ({ target: n.target, summary: n.failureSummary })) })) }))`);
    assert.deepEqual(accessibility.violations, []);
    await evaluate(`document.querySelector('[data-review-mark="hindsight"]').scrollIntoView({ block: 'start' })`);
    await screenshot(`bulk-marks-${width}.png`);
    await evaluate(`document.querySelector('[data-review-extractor="go-kimi"]').scrollIntoView({ block: 'start' })`);
    await screenshot(`extraction-coverage-${width}.png`);
    if (width === 390) {
      await evaluate(`document.querySelector('[role="tab"]').focus()`);
      await key("Enter", "Enter", 13);
      await waitFor(`document.querySelector('[role="tab"][aria-selected="true"]')?.textContent === 'Original'`);
      await waitFor(`document.body.textContent.includes('We have not agreed on the planting date.')`);
      assert.equal(await evaluate(`${mark("known-original", "clear")}.getAttribute('aria-checked')`), "true");
    }
    results.push({ increment: "extraction-bulk", width, independentToolPanels: true, coverageUnknownPreserved: true, failedToolDoesNotBlockOriginal: true, independentLeaveSetClear: true, disabledSetSkippedByKeyboard: true, clearStillAvailable: true, previewInvalidatedOnEdit: true, overflow: false, accessibility });
  }
  for (const scenario of ["conflicting-coverage", "no-results"]) {
    await command("Page.navigate", { url: `${fixtureOrigin}/iframe.html?id=platform-extraction-review-donors--${scenario}&viewMode=story` }, session);
    await waitFor(`document.querySelector('h2')?.textContent === 'Compare original with separate extractor results'`);
    await waitFor(`document.body.textContent.includes(${JSON.stringify(scenario === "conflicting-coverage" ? "Conflicting coverage: processed 9, total 8 turns." : "No extractor results supplied. Original source reading remains available.")})`);
    assert.equal(await evaluate("document.documentElement.scrollWidth <= innerWidth"), true);
    await screenshot(`${scenario}.png`);
    results.push({ increment: "extraction-bulk", scenario, rendered: true });
  }
  await writeFile(join(receiptRoot, "browser.json"), JSON.stringify({ scope: "Synthetic Storybook controls only; no persistence or product integration", results, profileRetained: profile }, null, 2));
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
