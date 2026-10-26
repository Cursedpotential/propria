// U09 controlled browser journey. Uses the real built SPA; fixture APIs never reach the case corpus.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { readFile, mkdir, mkdtemp, writeFile } from "node:fs/promises";
import { resolve, join, extname } from "node:path";
import test from "node:test";

// CDP pipe pattern retained from matter-flow.smoke.test.mjs (same repository/base).
class Cdp {
  constructor(child) {
    this.child = child; this.id = 0; this.pending = new Map(); this.buffer = Buffer.alloc(0);
    child.stdio[4].on("data", (chunk) => {
      this.buffer = Buffer.concat([this.buffer, chunk]);
      let at;
      while ((at = this.buffer.indexOf(0)) >= 0) {
        const raw = this.buffer.subarray(0, at).toString(); this.buffer = this.buffer.subarray(at + 1);
        if (!raw) continue;
        const message = JSON.parse(raw), pending = this.pending.get(message.id);
        if (message.method === "Runtime.consoleAPICalled" && ["error", "warning"].includes(message.params.type)) console.log("Browser diagnostic", JSON.stringify(message.params.args.map(arg => arg.description ?? arg.value)).slice(0, 1400));
        if (pending) { clearTimeout(pending.timer); this.pending.delete(message.id); message.error ? pending.reject(new Error(message.error.message)) : pending.resolve(message.result); }
      }
    });
  }
  command(method, params = {}, sessionId) {
    const id = ++this.id;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => { this.pending.delete(id); reject(new Error(`CDP timeout ${method}`)); }, 10000);
      this.pending.set(id, { resolve, reject, timer });
      this.child.stdio[3].write(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) }) + "\0");
    });
  }
}
const skip = process.platform === "win32" ? "Browser checks never run on Windows" : !process.env.SMOKE_BROWSER ? "Set SMOKE_BROWSER on VPS only" : false;
for (const width of [1280, 390]) test(`AI search inspection and reviewable human handoff at ${width}px`, { skip, timeout: 90000 }, async () => {
  const requests = [];
  let fail = true;
  let humanPageFail = true;
  let inspectionFail = true;
  let neighborsFail = true;
  let mapFail = true;
  let mapUrl;
  const hit = { object_id: "synthetic-topic-a", title: "Synthetic pickup conversation", body: "Owner: original pickup message\nAssistant: check the independent message.", service: "chatgpt", topics: ["history"], score: 1,
    source_version_id: "synthetic-v1", source_uri: "b2://synthetic/export.json", open_unavailable_reason: null,
    locator: { contract: "ai-topic-source/v1", source_version_id: "synthetic-v1", source_uri: "b2://synthetic/export.json", conversation_id: "native-a", index_conversation_digest: "index-a", first_turn: 0, last_turn: 2, master_generation: null, branch_id: null, exact_match_turn: null, precision: "indexed_turn_range", origin: "ai", promotion_policy: "forbidden" } };
  const neighbor = { ...hit, object_id: "synthetic-neighbor", title: "Separate related conversation", source_version_id: "synthetic-v2",
    locator: { ...hit.locator, source_version_id: "synthetic-v2", index_conversation_digest: "index-b", conversation_id: "native-b" }, distance: 0.125 };
  const root = resolve(process.env.SMOKE_DIST || "dist");
  const server = createServer(async (req, res) => {
    const url = new URL(req.url, "http://fixture");
    if (url.pathname.startsWith("/api/")) {
      requests.push(url);
      res.setHeader("content-type", "application/json");
      if (url.pathname.startsWith("/api/imported/ai-topics/") && url.pathname.endsWith("/map")) {
        if (mapFail) { res.writeHead(503); res.end(JSON.stringify({ detail: "Controlled map interruption" })); return; }
        res.end(JSON.stringify({ contract: "ai-vector-map/v1", collection: "AiChatChunks20261002", anchor_id: hit.object_id, vector_name: "text_nim",
          projection: { method: "centered-pca-svd-2d/v1", point_count: 2, input_dimensions: 2, explained_variance: [1, 0] },
          points: [{ object_id: hit.object_id, x: -0.6, y: -0.2, item: hit }, { object_id: neighbor.object_id, x: 0.6, y: 0.2, item: neighbor }] })); return;
      }
      if (url.pathname.startsWith("/api/imported/ai-topics/") && url.pathname.endsWith("/inspect")) {
        if (inspectionFail) { res.writeHead(503); res.end(JSON.stringify({ detail: "Controlled inspection interruption" })); return; }
        const active = url.pathname.includes("synthetic-neighbor") ? neighbor : hit;
        res.end(JSON.stringify({ collection: "AiChatChunks20261002", object_id: active.object_id,
          properties: { source_version_id: active.source_version_id, text: active.body, ordinary_numeric_ids: [1, 2], service: active.service },
          vectors: { text_nim: [0.123456789, -0.25], colbert: [[1, 2], [3, 4]] }, item: active, origin: "ai", promotion_policy: "forbidden" })); return;
      }
      if (url.pathname.startsWith("/api/imported/ai-topics/") && url.pathname.endsWith("/neighbors")) {
        if (neighborsFail) { res.writeHead(503); res.end(JSON.stringify({ detail: "Controlled neighborhood interruption" })); return; }
        res.end(JSON.stringify({ collection: "AiChatChunks20261002", object_id: hit.object_id, vector_name: "text_nim", items: [neighbor] })); return;
      }
      if (url.pathname === "/api/imported/ai-topics/search") {
        if (fail) { res.writeHead(503); res.end(JSON.stringify({ detail: "Controlled search interruption" })); return; }
        const next = url.searchParams.has("cursor");
        res.end(JSON.stringify({ query: url.searchParams.get("q"), corpus: "ai_topics", mode: "keyword", collection: "AiChatChunks20261002", items: next ? [{ ...hit, object_id: "synthetic-topic-b" }] : [hit], next_cursor: next ? null : "fixture-next", window_limit_reached: false, note: "Synthetic topic index. Master/branch mapping unavailable." })); return;
      }
      if (url.pathname === "/api/imported/search") {
        const next = Number(url.searchParams.get("offset")) > 0;
        if (next && humanPageFail) { res.writeHead(503); res.end(JSON.stringify({ detail: "Controlled human paging interruption" })); return; }
        res.end(JSON.stringify({ query: url.searchParams.get("q"), items: [{ id: next ? "message-b" : "message-a", body: "Independent human pickup message", sender: "Synthetic participant", thread_id: "fixture-thread", at: null, kind: "conversation", origin_system: null }], next_offset: next ? null : 20, mode: "keyword", note: "Synthetic human sources" })); return;
      }
      res.end("{}"); return;
    }
    try {
      const path = url.pathname.startsWith("/assets/") ? join(root, url.pathname) : join(root, "index.html");
      res.setHeader("content-type", ({ ".js": "text/javascript", ".css": "text/css", ".html": "text/html" })[extname(path)] || "application/octet-stream");
      res.end(await readFile(path));
    } catch { res.writeHead(404); res.end(); }
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const profiles = resolve("../../..", "to_be_deleted");
  await mkdir(profiles, { recursive: true });
  const profile = await mkdtemp(join(profiles, "u09-browser-"));
  const browserEnv = { ...process.env };
  delete browserEnv.DISPLAY; delete browserEnv.WAYLAND_DISPLAY;
  const child = spawn(process.env.SMOKE_BROWSER, ["--headless=new", "--use-gl=angle", "--use-angle=swiftshader-webgl", "--ozone-platform=headless", "--enable-webgl", "--ignore-gpu-blocklist", "--enable-unsafe-swiftshader", "--no-first-run", "--no-default-browser-check", "--remote-debugging-pipe", `--user-data-dir=${profile}`, "about:blank"], { env: browserEnv, stdio: ["ignore", "ignore", "pipe", "pipe", "pipe"] });
  const cdp = new Cdp(child);
  let browserDiagnostics = "";
  child.stderr.on("data", chunk => { if (browserDiagnostics.length < 6000) browserDiagnostics += chunk.toString(); });
  const { targetId } = await cdp.command("Target.createTarget", { url: "about:blank" });
  const { sessionId } = await cdp.command("Target.attachToTarget", { targetId, flatten: true });
  await cdp.command("Runtime.enable", {}, sessionId);
  const evaluate = async (expression) => {
    const result = await cdp.command("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true, userGesture: true }, sessionId);
    if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails));
    return result.result?.value;
  };
  const wait = async (expression) => {
    for (let i = 0; i < 200; i++) { if (await evaluate(expression)) return; await new Promise((r) => setTimeout(r, 75)); }
    console.log("Browser stderr", browserDiagnostics);
    throw new Error(`Timed out: ${expression}. Body: ${await evaluate("document.body.innerText")}`);
  };
  const click = (text) => evaluate(`(()=>{const e=[...document.querySelectorAll('button')].find(e=>e.textContent.includes(${JSON.stringify(text)})); if(!e) throw Error('Missing button');e.click()})()`);
  const set = (selector, value, tag = "HTMLInputElement") => evaluate(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});Object.getOwnPropertyDescriptor(${tag}.prototype,'value').set.call(e,${JSON.stringify(value)});e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))})()`);
  try {
    await cdp.command("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: width < 600 }, sessionId);
    await cdp.command("Browser.grantPermissions", { origin: `http://127.0.0.1:${server.address().port}`, permissions: ["clipboardReadWrite", "clipboardSanitizedWrite"] });
    await cdp.command("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/m/search` }, sessionId);
    await wait("!!document.querySelector('[aria-label=\"Search corpus\"]')");
    await set('[aria-label="Search corpus"]', "ai", "HTMLSelectElement");
    await wait("document.body.innerText.includes('Search AI conversation topics')");
    await set('section[aria-label="AI topic search"] input[type="search"]', "pickup");
    await set('section[aria-label="AI topic search"] select', "chatgpt", "HTMLSelectElement");
    await click("Search topics");
    await wait("document.body.innerText.includes('Controlled search interruption')");
    fail = false;
    await click("Try again").catch(() => click("Retry"));
    await wait("document.body.innerText.includes('Synthetic pickup conversation')");
    const aiRequests = requests.filter((u) => u.pathname.includes("ai-topics/search"));
    assert.equal(aiRequests[0].searchParams.get("service"), "chatgpt");
    await evaluate("document.querySelector('summary').click()");
    await wait("document.body.innerText.includes('synthetic-v1')");
    assert.equal(await evaluate("[...document.querySelectorAll('button')].find(e=>e.textContent.includes('Open indexed')).disabled"), true);
    assert.equal(requests.filter(u => u.pathname.endsWith("/inspect")).length, 0);
    await click("Load properties and vectors");
    await wait("document.body.innerText.includes('AI object inspection is unavailable')");
    inspectionFail = false;
    await click("Try again");
    await wait("document.body.innerText.includes('2 × 2 dimensions')");
    assert.equal(requests.find(u => u.pathname.endsWith("/inspect")).searchParams.get("source_version_id"), "synthetic-v1");
    assert.equal(requests.find(u => u.pathname.endsWith("/inspect")).searchParams.get("index_conversation_digest"), "index-a");
    await set('section[aria-label="Index property inspector"] input', "source_version");
    await wait("document.body.innerText.includes('1 matching properties')");
    await click("Raw JSON");
    await wait("document.querySelector('[aria-label=\"Complete index properties JSON\"]').textContent.includes('ordinary_numeric_ids')");
    await click("Copy vector text_nim");
    await wait("document.body.innerText.includes('Copied complete text_nim vector.')");
    assert.deepEqual(JSON.parse(await evaluate("navigator.clipboard.readText()")), [0.123456789, -0.25]);
    assert.equal(await evaluate("[...document.querySelectorAll('button')].find(e=>e.textContent==='Map colbert').disabled"), true);
    await click("Map text_nim");
    await wait("document.body.innerText.includes('The embedding map is unavailable')");
    mapFail = false;
    await click("Try again");
    await wait("document.querySelector('[aria-label=\"Embedding neighborhood plot\"]')?.dataset.ready === 'true'");
    assert.equal(requests.find(u => u.pathname.endsWith('/map')).searchParams.get('source_version_id'), 'synthetic-v1');
    assert.equal(requests.find(u => u.pathname.endsWith('/map')).searchParams.get('index_conversation_digest'), 'index-a');
    await evaluate("document.querySelector('input[aria-label=\"Select Separate related conversation\"]').click()");
    await wait("document.querySelector('[aria-label=\"Source-linked embedding map\"]').innerText.includes('2 selected.')");
    await evaluate("document.querySelector('input[aria-label=\"Select Synthetic pickup conversation\"]').click()");
    await wait("document.querySelector('[aria-label=\"Source-linked embedding map\"]').innerText.includes('1 selected.')");
    await click("Lasso selection");
    await evaluate("document.querySelector('[aria-label=\"Embedding neighborhood plot\"]').scrollIntoView({block:'center'});new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))");
    const rect = await evaluate("(()=>{const r=document.querySelector('[aria-label=\"Embedding neighborhood plot\"]').getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}})()");
    const polygon = [[0.02,0.02],[0.98,0.02],[0.98,0.98],[0.02,0.98],[0.02,0.02]];
    await cdp.command('Input.dispatchMouseEvent', { type: 'mouseMoved', x: rect.x+rect.w*0.02, y: rect.y+rect.h*0.02 }, sessionId);
    await cdp.command('Input.dispatchMouseEvent', { type: 'mousePressed', button:'left', buttons:1, clickCount:1, x:rect.x+rect.w*0.02,y:rect.y+rect.h*0.02 },sessionId);
    for(const [x,y] of polygon) { await new Promise(r=>setTimeout(r,50)); await cdp.command('Input.dispatchMouseEvent',{type:'mouseMoved',button:'left',buttons:1,x:rect.x+rect.w*x,y:rect.y+rect.h*y},sessionId); }
    await cdp.command('Input.dispatchMouseEvent',{type:'mouseReleased',button:'left',buttons:0,clickCount:1,x:rect.x+rect.w*0.02,y:rect.y+rect.h*0.02},sessionId);
    await wait("document.querySelector('[aria-label=\"Source-linked embedding map\"]').innerText.includes('2 selected.')");
    mapUrl = await evaluate("location.href");
    assert.ok(new URL(mapUrl).searchParams.get('map_selected').includes('synthetic-neighbor'));
    const mapScreenshot = await cdp.command("Page.captureScreenshot", { format: "png" }, sessionId);
    const mapScreenshotPath = resolve(`u09-vector-map-${width}-${Date.now()}.png`);
    await writeFile(mapScreenshotPath, Buffer.from(mapScreenshot.data, "base64"));
    console.log(JSON.stringify({ width, mapScreenshot: mapScreenshotPath, actualReglLasso: true }));
    await evaluate("document.querySelector('[data-slot=dialog-close]').click()");
    await wait("!document.querySelector('[role=dialog]')");
    await click("Find neighbors in text_nim");
    await wait("document.body.innerText.includes('AI vector neighbors are unavailable')");
    neighborsFail = false;
    await click("Try again");
    await wait("document.body.innerText.includes('Separate related conversation')");
    await click("Inspect neighbor");
    await wait("document.body.innerText.includes('Inspecting neighbor: Separate related conversation')");
    await click("Load properties and vectors");
    await wait("document.body.innerText.includes('synthetic-v2')");
    assert.equal(requests.find(u => u.pathname.includes('synthetic-neighbor') && u.pathname.endsWith('/inspect')).searchParams.get('source_version_id'), 'synthetic-v2');
    await click("Return to search result");
    await wait("document.body.innerText.includes('Refresh properties and vectors') && !document.body.innerText.includes('Inspecting neighbor:')");
    await click("Load more");
    await wait("document.body.innerText.includes('2 loaded results')");
    assert.equal(await evaluate("document.querySelectorAll('article').length"), 2);
    assert.equal(await evaluate("document.documentElement.scrollWidth <= innerWidth"), true);
    await evaluate("document.querySelector('summary').focus()");
    assert.equal(await evaluate("document.activeElement.tagName"), "SUMMARY");
    await evaluate("document.querySelector('[aria-label=\"Vector and property inspection\"]').scrollIntoView({block:'start'});new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))");
    const screenshot = await cdp.command("Page.captureScreenshot", { format: "png" }, sessionId);
    const screenshotPath = resolve(`u09-vector-inspection-${width}-${Date.now()}.png`);
    await writeFile(screenshotPath, Buffer.from(screenshot.data, "base64"));
    console.log(JSON.stringify({ width, screenshot: screenshotPath, donorInspectionAndNeighbors: true }));
    await click("Find in human messages");
    await wait("document.body.innerText.includes('Review and edit these words')");
    assert.equal(requests.filter((u) => u.pathname === "/api/imported/search").length, 0);
    await set('[aria-label="Search imported messages"]', "original pickup");
    await evaluate("document.querySelector('form[role=search]').requestSubmit()");
    await wait("document.body.innerText.includes('Independent human pickup message')");
    assert.equal(requests.find((u) => u.pathname === "/api/imported/search").searchParams.get("corpus"), "human");
    assert.equal(await evaluate("document.querySelector('a[href*=fixture-thread]').getAttribute('href')"), "/m/thread/fixture-thread?focus=message-a");
    await click("Load more");
    await wait("document.body.innerText.includes('Controlled human paging interruption')");
    assert.equal(await evaluate("!!document.querySelector('a[href*=message-a]')"), true);
    humanPageFail = false;
    await click("Try again");
    await wait("!!document.querySelector('a[href*=message-b]')");
    assert.equal(await evaluate("!!document.querySelector('a[href*=message-a]')"), true);
    await cdp.command("Page.navigate", { url: mapUrl }, sessionId);
    await wait("document.querySelector('[aria-label=\"Embedding neighborhood plot\"]')?.dataset.ready === 'true'");
    await wait("document.querySelector('[aria-label=\"Source-linked embedding map\"]').innerText.includes('2 selected.')");
    assert.equal(await evaluate("[...document.querySelectorAll('[aria-label=\"Map sources\"] button')].every(e=>e.disabled)"), true);
    assert.equal(await evaluate("document.documentElement.scrollWidth <= innerWidth"), true);
  } finally {
    await cdp.command("Browser.close").catch(() => {});
    child.unref(); server.closeAllConnections(); await new Promise((resolve) => server.close(resolve));
    // Preserve the browser profile in quarantine; only the owner deletes it.
  }
});
