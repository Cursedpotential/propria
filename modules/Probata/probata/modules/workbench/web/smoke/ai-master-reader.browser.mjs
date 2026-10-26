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
const receiptRoot = resolve(process.env.U04_RECEIPTS_DIR || "u04-receipts");
await mkdir(receiptRoot, { recursive: true });
await mkdir("test-browser-profiles", { recursive: true });
const profile = await mkdtemp(resolve("test-browser-profiles/u04-browser-"));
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
    await story("partial-master");
    assert.equal(await evaluate("document.documentElement.scrollWidth <= innerWidth"), true);
    assert.equal(await evaluate("document.querySelectorAll('article').length"), 7);
    await screenshot("reader-" + width + ".png");
    await evaluate(`[...document.querySelectorAll('button')].find(e => e.textContent.includes('Open tool activity')).focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.querySelector('[aria-label="Tool inspection"]')`);
    assert.equal(await evaluate(`document.querySelector('[aria-label="Tool inspection"]').textContent.includes('Document written.')`), true);
    await activate("Back to reading position");
    await waitFor(`!document.querySelector('[data-reader-inspector]')`);
    // A branch choice retains the common request and distinct repeated turn.
    await evaluate(`document.querySelector('select').focus()`);
    await key("End", "End", 35);
    await key("Enter", "Enter", 13);
    await waitFor(`document.querySelector('select').value === 'branch:alternative'`);
    assert.equal(await evaluate("document.querySelectorAll('article').length"), 4);
    assert.equal(await evaluate(`[...document.querySelectorAll('article')].filter(e => e.textContent.includes('Please write the complete document.')).length`), 2);
    assert.equal(await evaluate(`[...document.querySelectorAll('article')].some(e => e.textContent.includes('Here is the main draft.'))`), false);
    assert.equal(await evaluate(`document.body.textContent.includes('Unsupported segment; retained fields:')`), true);
    const returnTop = await openSource();
    assert.equal(await evaluate(`document.querySelector('[data-testid="opened-source"]').textContent.includes('generation 3')`), true);
    assert.equal(await evaluate(`document.activeElement.getAttribute('aria-label')`), "Source inspection");
    await activate("Back to reading position");
    await waitFor(`!document.querySelector('[data-reader-inspector]')`);
    assert.equal(await evaluate(`document.querySelector('select').value`), "branch:alternative");
    assert.equal(await evaluate(`document.activeElement.dataset.readerFocus`), "source:turn:request:0");
    assert.equal(await evaluate(`document.querySelector('article details').open`), true);
    assert.equal(await evaluate(`[...document.querySelectorAll('[data-testid="ai-master-reader"] div')].find(e => getComputedStyle(e).overflowY === 'auto').scrollTop`), returnTop, "exact inner reading scroll is restored");
    // Whole generated work opens from the same master even with failed extraction.
    await tab("Files");
    await activate("complete-work.txt");
    await waitFor(`document.querySelector('[aria-label="File inspection"] pre')?.textContent.endsWith('END OF COMPLETE WORK')`);
    assert.equal(await evaluate(`document.querySelector('[aria-label="File inspection"] pre').textContent.endsWith('END OF COMPLETE WORK')`), true);
    assert.ok(await evaluate(`document.querySelector('[aria-label="File inspection"] pre').textContent.length`) > 15000);
    assert.equal(await evaluate("document.documentElement.scrollWidth <= innerWidth"), true);
    await screenshot("complete-work-" + width + ".png");
    await activate("Back to reading position");
    await waitFor(`document.activeElement.dataset.readerFocus === 'file:asset:document'`);
    await activate("missing-image.png");
    await waitFor(`document.querySelector('[aria-label="File inspection"]').textContent.includes('Image bytes were not present')`);
    await activate("Back to reading position");
    await tab("Properties");
    assert.equal(await evaluate(`document.body.textContent.includes('Complementary export contributed this complete work.')`), true);
    assert.equal(await evaluate(`document.body.textContent.includes('Missing image; completeness remains pending.')`), true);
    await evaluate(`[...document.querySelectorAll('button')].find(e => e.textContent.includes('conversation.md')).focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.querySelector('[aria-label="Source inspection"]').textContent.includes('original bytes are unavailable')`);
    assert.equal(await evaluate(`Boolean(document.querySelector('[data-testid="opened-source"]'))`), false);
    await activate("Back to reading position");
    await tab("Results");
    assert.equal(await evaluate(`document.querySelector('[role="tabpanel"][data-state="active"]').textContent.includes('semantica: failed')`), true);
    await tab("Original");
    assert.equal(await evaluate(`document.querySelector('select').value`), "branch:alternative");
    await evaluate(`${axeSource}\ntrue;`);
    const accessibility = await accessibilityCheck();
    assert.deepEqual(accessibility.violations, []);
    results.push({ width, rawTurns: true, branchAncestors: true, repeatedTurnsRetained: true, completeWork: true, unsupportedSegment: true, missingFile: true, sourcePin: true, purgedOriginalHonesty: true, focusReturn: true, partialResults: true, accessibility });
  }
  for (const width of [390, 1440]) {
    await command("Emulation.setDeviceMetricsOverride", { width, height: 1000, deviceScaleFactor: 1, mobile: false }, session);
    await command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/iframe.html?id=packages-ai-master-opening--source-and-return&viewMode=story` }, session);
    await waitFor(`document.querySelector('#source-draft')`);
    await evaluate(`document.querySelector('#source-draft').focus()`);
    await command("Input.insertText", { text: "preserved " }, session);
    const draft = await evaluate(`document.querySelector('#source-draft').value`);
    await activate("Open retained source");
    await waitFor(`document.activeElement.closest('[data-master-unit]')?.dataset.masterUnit === 'unit:2'`);
    assert.equal(await evaluate(`document.querySelector('select').value`), "ready");
    assert.equal(await evaluate(`document.querySelector('[data-testid="ai-master-reader"] select').value`), "branch:alternative");
    assert.equal(await evaluate(`document.querySelectorAll('article').length`), 2);
    assert.equal(await evaluate(`document.documentElement.scrollWidth <= innerWidth`), true);
    assert.equal(await evaluate(`document.querySelector("[data-source-match]").textContent`), "Tool result");
    await evaluate(`${axeSource}\ntrue;`);
    const hostAccessibility = await accessibilityCheck();
    assert.deepEqual(hostAccessibility.violations, []);
    results.push({ width, hostAccessibility });
    await screenshot("opened-generation-" + width + ".png");
    await activate("Source reference");
    await waitFor(`document.querySelector('[aria-label="Exact source reference"]')`);
    assert.equal(await evaluate(`document.querySelector('[aria-label="Exact source reference"] input').value`), JSON.stringify({ ...{ master_id: "master:synthetic", generation: 1 }, unit_id: "unit:2", branch_id: "branch:alternative" }));
    await key("Escape", "Escape", 27);
    await tab("Results");
    assert.equal(await evaluate(`document.body.textContent.includes('Extraction results are not connected')`), true);
    await activate("Back to results");
    await waitFor(`!document.querySelector('[data-testid="ai-master-reader"]')`);
    assert.equal(await evaluate(`document.activeElement.textContent`), "Open retained source");
    assert.equal(await evaluate(`document.querySelector('#source-draft').value`), draft);
    for (const [mode, message] of [["stale", "does not match"], ["unsupported", "requires a portable"], ["retry", "interrupted"]]) {
      await evaluate(`document.querySelector('#read-mode').value = '${mode}'; document.querySelector('#read-mode').dispatchEvent(new Event('change', { bubbles: true }))`);
      await activate("Open retained source");
      await waitFor(`document.querySelector('[role="alert"]')?.textContent.includes('${message}')`);
      assert.equal(await evaluate(`Boolean(document.querySelector('[data-testid="ai-master-reader"]'))`), false);
      if (mode === "retry") {
        await activate("Retry opening");
        await waitFor(`document.activeElement.closest('[data-master-unit]')?.dataset.masterUnit === 'unit:2'`);
      }
      await activate("Back to results");
      await waitFor(`document.activeElement.textContent === 'Open retained source'`);
    }
    results.push({ width, u03RecordProjection: true, exactGenerationAndBranch: true, wrongGenerationRejected: true, unsupportedVersionRejected: true, readRetry: true, searchDraftAndFocusReturn: true });
  }
  await command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/iframe.html?id=packages-ai-master-opening--generation-race&viewMode=story` }, session);
  await waitFor(`document.querySelector('[data-testid="race-state"]')`);
  await activate("Open generation 2");
  await waitFor(`document.querySelector('[data-testid="ai-master-reader"]')?.textContent.includes('generation 2')`);
  await activate("Deliver older response");
  await waitFor(`document.querySelector('[data-testid="race-state"]').textContent.includes('Old response returned')`);
  assert.equal(await evaluate(`document.querySelector('[data-testid="race-state"]').textContent.includes('Old request cancelled')`), true);
  assert.equal(await evaluate(`document.querySelector('[data-testid="ai-master-reader"]').textContent.includes('generation 2')`), true);
  await command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/iframe.html?id=packages-ai-master-opening--later-page&viewMode=story` }, session);
  await waitFor(`document.activeElement.dataset.masterUnit === 'large:60'`);
  assert.equal(await evaluate(`document.querySelectorAll('article').length`), 5);
  assert.equal(await evaluate(`document.querySelector('nav[aria-label="Conversation pages"]').textContent.includes('61–65 of 65')`), true);
  results.push({ cancelledOldRead: true, lateResponseCannotReplaceGeneration: true, exactUnitBeyondFirstPage: true });
  await command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/iframe.html?id=packages-ai-master-opening--unicode-source&viewMode=story` }, session);
  await waitFor(`document.querySelector('[data-source-match]')?.textContent === 'café'`);
  assert.ok(await evaluate(`document.querySelector('[data-master-unit="unit:2"]').textContent.includes('FULL END')`));
  assert.ok(await evaluate(`document.querySelector('[data-master-unit="unit:2"]').textContent.length > 16000`));
  results.push({ unicodeCodepointHighlight: true, fullTextNotTruncatedByMatch: true });
  await command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/iframe.html?id=packages-ai-master-opening--partial-context&viewMode=story` }, session);
  await waitFor(`document.querySelector('[data-testid="ai-master-reader"]')`);
  assert.equal(await evaluate(`document.querySelectorAll('article').length`), 2);
  assert.equal(await evaluate(`document.body.textContent.includes('Attachment read issue: asset:shared: missing bytes')`), true);
  assert.equal(await evaluate(`document.body.textContent.includes('records/partial.jsonl: unavailable')`), true);
  results.push({ directU03ContextShape: true, missingAssetAndShardIssuesVisible: true, availableRawTextRemainsReadable: true });
  await command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/iframe.html?id=packages-retained-text-preview--read-retry&viewMode=story` }, session);
  await waitFor(`document.querySelector('[role="alert"]')?.textContent.includes('read interrupted')`);
  await activate("Retry file read");
  await waitFor(`document.querySelector('[data-testid="retained-text-preview"] pre')?.textContent.includes('legitimate retained file')`);
  assert.equal(await evaluate(`document.querySelector('[data-testid="retained-text-preview"] pre').textContent`), '{"code":102,"message":"legitimate retained file"}');
  await command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/iframe.html?id=packages-retained-text-preview--unknown-encoding&viewMode=story` }, session);
  await waitFor(`document.querySelector('[role="alert"]')?.textContent.includes('known text encoding')`);
  assert.equal(await evaluate(`Boolean(document.querySelector('[data-testid="retained-text-preview"] pre'))`), false);
  results.push({ ragflowActualTextViewer: true, byteReadRetry: true, legitimateJsonNeverTreatedAsServiceError: true, unknownEncodingVisible: true });
  await story("no-extraction");
  await tab("Results");
  await waitFor(`document.body.textContent.includes('Extraction results are not connected')`);
  await tab("Original");
  assert.equal(await evaluate("document.querySelectorAll('article').length"), 7);
  await story("empty");
  await waitFor(`document.body.textContent.includes('No retained turns are loaded')`);
  results.push({ noExtractionRequired: true, emptyState: true });
  for (const width of [390, 1440]) {
    await command("Emulation.setDeviceMetricsOverride", { width, height: 1000, deviceScaleFactor: 1, mobile: false }, session);
    await command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/iframe.html?id=packages-ai-context-page--package-reader-return&viewMode=story` }, session);
    await waitFor(`document.querySelector('[data-testid="package-item-editor"]')`);
    assert.equal(await evaluate("document.documentElement.scrollWidth <= innerWidth"), true);
    await evaluate(`document.querySelector('[aria-label="Review reason"]').focus()`);
    await command("Input.insertText", { text: "Preserved review draft" }, session);
    await activate("Read this result in source");
    await waitFor(`document.querySelector('[data-source-match]')?.textContent === 'Tool result'`);
    assert.equal(await evaluate(`document.querySelector('[data-testid="context-package-workspace"]').closest('[hidden]') !== null`), true);
    await screenshot(`package-source-${width}.png`);
    await activate("Back to package results");
    await waitFor(`document.activeElement.textContent === 'Read this result in source'`);
    assert.equal(await evaluate(`document.querySelector('[aria-label="Review reason"]').value`), "Preserved review draft");
    assert.equal(await evaluate(`document.querySelector('[aria-label="Selected item content"] h2').textContent`), "Synthetic exact result");
    await screenshot(`package-results-${width}.png`);
    await activate("Read retained source");
    await waitFor(`document.querySelector('[data-testid="ai-master-reader"]')`);
    await activate("Back to package results");
    await waitFor(`document.activeElement.textContent === 'Read retained source'`);
    assert.equal(await evaluate(`document.querySelector('[aria-label="Review reason"]').value`), "Preserved review draft");
    results.push({ width, actualReadPageComposition: true, exactResultSource: true, editorDraftAndSelectionPreserved: true, keyboardReturnAndReopen: true });

    for (const scenario of ["results-unavailable", "retained-read-retry"]) {
      await command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/iframe.html?id=packages-ai-context-page--${scenario}&viewMode=story` }, session);
      await waitFor(`[...document.querySelectorAll('button')].some(e => e.textContent === 'Read retained source')`);
      if (scenario === "results-unavailable") await waitFor(`document.body.textContent.includes('Synthetic extraction results unavailable')`);
      await activate("Read retained source");
      if (scenario === "retained-read-retry") {
        await waitFor(`document.querySelector('[role="alert"]')?.textContent.includes('retained read interrupted')`);
        await activate("Retry opening");
      }
      await waitFor(`document.querySelector('[data-testid="ai-master-reader"]')`);
      assert.equal(await evaluate(`document.querySelectorAll('[data-master-unit]').length`), 4);
      await activate("Back to package results");
      await waitFor(`document.activeElement.textContent === 'Read retained source'`);
    }
    results.push({ width, rawIndependentOfExtractionFailure: true, packageReadRetry: true });
  }
  await command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/iframe.html?id=packages-ai-context-page--archive-package&viewMode=story` }, session);
  await waitFor(`[...document.querySelectorAll('button')].some(e => e.textContent === 'Read retained source')`);
  await activate("Read retained source");
  await waitFor(`document.querySelector('[aria-label="Package pages"]')`);
  assert.equal(await evaluate(`document.querySelectorAll('[data-master-unit]').length`), 6);
  assert.equal(await evaluate(`document.querySelector('[data-testid="ai-master-reader"]').textContent.includes('Archive member; not a conversation turn')`), true);
  assert.equal(await evaluate(`document.querySelector('[data-testid="ai-master-reader"]').textContent.includes('opaque')`), true);
  await tab("Properties");
  assert.equal(await evaluate(`document.body.textContent.includes('Contribution comparison has not been supplied')`), true);
  assert.equal(await evaluate(`document.querySelector('[data-testid="ai-master-reader"]').textContent.includes('Already included')`), false);
  await screenshot("archive-contributions.png");
  await command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/iframe.html?id=packages-ai-context-page--archive-missing-asset&viewMode=story` }, session);
  await waitFor(`[...document.querySelectorAll('button')].some(e => e.textContent === 'Read retained source')`);
  await activate("Read retained source");
  await waitFor(`document.body.textContent.includes('Synthetic archive byte read unavailable')`);
  await tab("Files");
  await waitFor(`document.body.textContent.includes('Synthetic missing binding')`);
  results.push({ u03ColdReadArchive: true, sixPackageUnitsRetained: true, opaqueMembersDistinctFromTurns: true, missingBindingVisible: true, noInferredContributionDecision: true });
  for (const width of [390, 1440]) {
    await command("Emulation.setDeviceMetricsOverride", { width, height: 1000, deviceScaleFactor: 1, mobile: false }, session);
    await command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/iframe.html?id=packages-ai-context-page--chunk-result-inspection&viewMode=story` }, session);
    await waitFor(`document.querySelector('[data-testid="context-package-workspace"]') && [...document.querySelectorAll('button')].some(e => e.textContent === 'Results')`);
    await activate("Results");
    await waitFor(`document.querySelector('[aria-label="Chunk and result inspection"] [data-result-id="result:exact"]')`);
    assert.equal(await evaluate(`document.querySelector('[data-result-id="result:exact"] [aria-label="Result text"]').textContent.endsWith('RESULT-END <script>literal content</script>')`), true);
    assert.equal(await evaluate(`document.querySelector('[data-result-id="result:exact"] [aria-label="Result text"] script') === null`), true);
    await activate("Preview");
    assert.equal(await evaluate(`Boolean(document.querySelector('[data-result-id="result:exact"] .line-clamp-4'))`), true);
    await activate("Full text");
    assert.equal(await evaluate(`document.querySelector('[data-result-id="result:exact"] .line-clamp-4') === null`), true);
    await evaluate(`document.querySelector('[data-result-id="result:exact"] summary').focus()`);
    await key("Enter", "Enter", 13);
    assert.equal(await evaluate(`document.querySelector('[data-result-id="result:exact"] details').textContent.includes('receipt:synthetic:chunk:1')`), true);
    assert.equal(await evaluate(`document.querySelector('[data-result-id="result:exact"] details').textContent.includes('portable-ai-source/v1')`), true);
    await activate("Load next section page");
    await waitFor(`document.body.textContent.includes('Synthetic next result page interrupted')`);
    assert.equal(await evaluate(`document.querySelectorAll('[data-result-id]').length`), 2);
    await activate("Load next section page");
    await waitFor(`document.querySelector('[data-result-id="result:page2"]')`);
    assert.equal(await evaluate(`document.querySelectorAll('[data-result-id]').length`), 3);
    await evaluate(`document.querySelector('[data-result-id="result:page2"] button').focus()`);
    await key("Enter", "Enter", 13);
    await waitFor(`document.querySelector('[data-result-id="result:page2"] button').getAttribute('aria-pressed') === 'true'`);
    await activate("Read this result in source");
    await waitFor(`document.querySelector('[data-testid="ai-master-reader"]')`);
    await activate("Back to package results");
    await waitFor(`document.querySelector('[data-result-id="result:page2"] button').getAttribute('aria-pressed') === 'true'`);
    assert.equal(await evaluate(`document.activeElement.textContent`), "Read this result in source");
    await activate("Items");
    await activate("Results");
    assert.equal(await evaluate(`document.querySelector('[data-result-id="result:page2"] button').getAttribute('aria-pressed')`), "true");
    assert.equal(await evaluate("document.documentElement.scrollWidth <= innerWidth"), true);
    await screenshot(`chunk-results-${width}.png`);
    results.push({ width, actualRagflowCards: true, completeLiteralText: true, exactStageReceiptAndSource: true, pageFailureAndRetry: true, distinctRepeatedResults: true, sourceReturnAndReopen: true });
  }
  const crossformat = JSON.parse(await readFile("src/lib/fixtures/u04-crossformat-master.json", "utf8"));
  const nativeMapping = crossformat.loaded.manifest.extensions["propria.locators"].find(row => row.contract === "ai-master-locator/v2" && row.source_version_id === "source:html" && row.native_locator === "dom:role/0");
  const expectedNative = crossformat.expected.find(row => row.ref.source_id === nativeMapping.source_version_id && row.ref.locator === nativeMapping.native_locator);
  for (const width of [390, 1440]) {
    await command("Emulation.setDeviceMetricsOverride", { width, height: 1000, deviceScaleFactor: 1, mobile: false }, session);
    for (const scenario of ["cross-format", "missing-contribution"]) {
      await command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/iframe.html?id=packages-native-source-contribution--${scenario}&viewMode=story` }, session);
      await waitFor(`document.querySelector('[data-testid="ai-master-reader"]')`);
      await evaluate(`[...document.querySelectorAll('[data-master-unit]')].find(e => e.dataset.masterUnit === ${JSON.stringify(nativeMapping.unit_id)}).querySelector('details summary').focus()`);
      await key("Enter", "Enter", 13);
      await evaluate(`[...document.querySelectorAll('button[data-native-source-id]')].find(e => e.dataset.nativeSourceId === ${JSON.stringify(nativeMapping.source_version_id)} && e.dataset.nativeLocator === ${JSON.stringify(nativeMapping.native_locator)}).focus()`);
      await key("Enter", "Enter", 13);
      await waitFor(`document.querySelector('[aria-label="Source inspection"]')`);
      if (scenario === "cross-format") {
        assert.deepEqual(await evaluate(`JSON.parse(document.querySelector('[data-testid="native-source-value"]').textContent)`), expectedNative.value);
        assert.equal(await evaluate(`document.querySelector('[aria-label="Retained source contribution"]').textContent.includes('rendered_text')`), true);
        assert.equal(await evaluate("document.documentElement.scrollWidth <= innerWidth"), true);
        await screenshot(`native-v2-${width}.png`);
      } else {
        assert.equal(await evaluate(`Boolean(document.querySelector('[data-testid="native-source-value"]'))`), false);
        assert.equal(await evaluate(`document.querySelector('[aria-label="Source inspection"]').textContent.includes('contribution is missing or ambiguous')`), true);
      }
      await activate("Back to reading position");
      await waitFor(`document.activeElement.dataset.nativeSourceId === 'source:html'`);
      assert.ok(await evaluate(`document.querySelectorAll('[data-master-unit]').length > 0`));
    }
    results.push({ width, nativeV2MatchesPythonValue: true, nativeAndRenderedCoordinatesRemainDistinct: true, missingV2NeverUsesPrimaryValue: true, rawContextSurvivesContributionFailure: true });
  }
  assert.deepEqual(requests.filter(request => request.method !== "GET"), [], "opening and reading must not start processing");
  await writeFile(join(receiptRoot, "browser.json"), JSON.stringify({ scope: "Synthetic portable master and read-only adapter journey; no writer or live API integration", results, requests, profileRetained: profile }, null, 2));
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
