// U09 actual SPA + U04 typed reader integration; HTTP fixtures contain synthetic prose only.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { readFile, mkdir, mkdtemp, writeFile } from "node:fs/promises";
import { resolve, join, extname } from "node:path";
import test from "node:test";

class Cdp {
  constructor(child) {
    this.child = child; this.id = 0; this.pending = new Map(); this.buffer = Buffer.alloc(0);
    child.stdio[4].on("data", chunk => {
      this.buffer = Buffer.concat([this.buffer, chunk]);
      let at;
      while ((at = this.buffer.indexOf(0)) >= 0) {
        const raw = this.buffer.subarray(0, at).toString(); this.buffer = this.buffer.subarray(at + 1);
        if (!raw) continue;
        const value = JSON.parse(raw), pending = this.pending.get(value.id);
        if (pending) { clearTimeout(pending.timer); this.pending.delete(value.id); value.error ? pending.reject(Error(value.error.message)) : pending.resolve(value.result); }
      }
    });
  }
  command(method, params = {}, sessionId) {
    const id = ++this.id;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(Error(`CDP timeout ${method}`)), 15000);
      this.pending.set(id, { resolve, reject, timer });
      this.child.stdio[3].write(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) }) + "\0");
    });
  }
}
const skip = process.platform === "win32" ? "VPS browser only" : !process.env.SMOKE_BROWSER ? "Set SMOKE_BROWSER on the authorized VPS" : false;
for (const width of [1280, 390]) test(`retained document -> passage search -> actual full reader -> exact return at ${width}px`, { skip, timeout: 90000 }, async () => {
  const workflow = "context-source:synthetic-current-attempt", original = "context-source:synthetic-original";
  const version = "f085575c-fddb-4b13-a707-fc3b15fd825b", bodyRef = "file:///synthetic/retained/body.raw";
  const text = "# Opening pickup 😀\r\nOwner account, with café and 漢字.\r\n" + "A complete middle paragraph remains available.\r\n\r\n".repeat(220) + "# Closing pickup 🧭\r\nThis ending remains in the complete source.\r\n";
  const points = Array.from(text), requests = [];
  const passage = (id, start, end) => ({ object_id: id, text: points.slice(start, end).join(""), score: 1,
    locator: { contract: "context-document-passage/v1", workflow_id: workflow, source_workflow_id: original,
      source_version_ref: version, body_ref: bodyRef, coordinate_system: "unicode_codepoints", start, end,
      quote: points.slice(start, end).join(""), source_ref: "b2://synthetic/narrative.md", provider_version_id: "synthetic-provider-version",
      source_kind: "narrative", source_format: "markdown", attribution: "owner_account", prepared_ref: "file:///synthetic/retained/prepared.json" } });
  const first = passage("opening", 0, 55), last = passage("closing", points.length - 63, points.length);
  let searchFail = true, readFail = false, staleSearch = false, staleVersion = false, staleBody = false;
  const root = resolve(process.env.SMOKE_DIST || "dist");
  const server = createServer(async (req, res) => {
    const url = new URL(req.url, "http://fixture");
    if (url.pathname.startsWith("/api/")) {
      requests.push({ url, method: req.method }); res.setHeader("content-type", "application/json");
      const failure = (status, detail) => { res.writeHead(status); res.end(JSON.stringify({ detail })); };
      if (url.pathname.startsWith("/api/imported/documents/") && url.pathname.endsWith("/search")) {
        if (searchFail) return failure(503, "Controlled passage-search interruption");
        if (staleSearch) return failure(409, "The retained source changed. Reopen the document.");
        const next = url.searchParams.has("cursor");
        res.end(JSON.stringify({ contract: "context-document-search/v1", binding: { workflow_id: workflow, source_workflow_id: original, source_version_ref: version, body_ref: bodyRef },
          query: url.searchParams.get("q"), collection: "WbU09SyntheticDocuments", items: [next ? last : first], next_cursor: next ? null : "synthetic-next",
          window_limit_reached: false, note: "Passages from this exact retained document." })); return;
      }
      if (url.pathname.endsWith("/document")) {
        if (readFail) return failure(503, "Controlled retained-body interruption");
        res.end(JSON.stringify({ workflow_id: workflow, source_workflow_id: original, source_version_ref: staleVersion ? "different-version" : version,
          body_ref: staleBody ? "file:///different/body.raw" : bodyRef, text, title: "Synthetic complete narrative", attribution: "owner_account",
          source_ref: "b2://synthetic/narrative.md", search_status: "verified" })); return;
      }
      if (url.pathname.startsWith("/api/context/sources/workflows/")) {
        res.end(JSON.stringify({ workflow_id: workflow, source_workflow_id: original, run_id: "synthetic-run", status: "complete", source_version_ref: version,
          search_status: "verified", verification_ref: "file:///synthetic/verified.json" })); return;
      }
      res.end("{}"); return;
    }
    try { const path = url.pathname.startsWith("/assets/") ? join(root, url.pathname) : join(root, "index.html");
      res.setHeader("content-type", ({ ".js": "text/javascript", ".css": "text/css", ".html": "text/html" })[extname(path)] || "application/octet-stream"); res.end(await readFile(path));
    } catch { res.writeHead(404); res.end(); }
  });
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  const profiles = resolve("../../..", "to_be_deleted"); await mkdir(profiles, { recursive: true });
  const profile = await mkdtemp(join(profiles, "u09-document-browser-"));
  const env = { ...process.env }; delete env.DISPLAY; delete env.WAYLAND_DISPLAY;
  const child = spawn(process.env.SMOKE_BROWSER, ["--headless=new", "--ozone-platform=headless", "--no-first-run", "--no-default-browser-check", "--remote-debugging-pipe", `--user-data-dir=${profile}`, "about:blank"], { env, stdio: ["ignore", "ignore", "pipe", "pipe", "pipe"] });
  const cdp = new Cdp(child);
  const { targetId } = await cdp.command("Target.createTarget", { url: "about:blank" });
  const { sessionId } = await cdp.command("Target.attachToTarget", { targetId, flatten: true });
  await cdp.command("Runtime.enable", {}, sessionId);
  const evaluate = async expression => { const result = await cdp.command("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true, userGesture: true }, sessionId);
    if (result.exceptionDetails) throw Error(JSON.stringify(result.exceptionDetails)); return result.result?.value; };
  const wait = async expression => { for (let i = 0; i < 180; i++) { if (await evaluate(expression)) return; await new Promise(resolve => setTimeout(resolve, 70)); }
    throw Error(`Timed out: ${expression}. ${await evaluate("document.body.innerText")}`); };
  const click = text => evaluate(`(()=>{const e=[...document.querySelectorAll('button,a')].find(e=>e.textContent.trim()===${JSON.stringify(text)});if(!e)throw Error('Missing control');e.click()})()`);
  const navigate = url => cdp.command("Page.navigate", { url }, sessionId);
  const origin = `http://127.0.0.1:${server.address().port}`;
  const initial = origin + "/read?" + new URLSearchParams({ document_workflow: workflow, document_version: version, document_body_ref: bodyRef, mode: "LIVE" });
  try {
    await cdp.command("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: width < 600 }, sessionId);
    await navigate(initial);
    await cdp.command("Page.bringToFront", {}, sessionId);
    await wait("!!document.querySelector('[aria-label=\"Full document text\"]')");
    assert.equal(await evaluate("document.querySelector('[aria-label=\"Full document text\"]').textContent"), text);
    await click("Search this document");
    await wait("!!document.querySelector('[aria-label=\"Search retained document\"]')");
    assert.equal(await evaluate("new URLSearchParams(location.search).get('document_workflow')"), workflow);
    assert.equal(await evaluate("document.querySelector('[aria-label=\"Search corpus\"]').value"), "document");
    await evaluate("(()=>{const e=document.querySelector('[aria-label=\"Search retained document\"]');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,'pickup');e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));})()");
    await click("Find passages");
    await wait("document.body?.innerText.includes('Controlled passage-search interruption')");
    searchFail = false; await click("Try again").catch(() => click("Retry"));
    await wait("!!document.getElementById('document-result-opening')");
    assert.equal(requests.find(request => request.url.pathname.endsWith('/search')).url.searchParams.get('source_version_ref'), version);
    const openByKeyboard = async id => {
      await evaluate(`document.getElementById('document-result-${id}').focus()`);
      await cdp.command("Input.dispatchKeyEvent", { type: "keyDown", key: "Enter", code: "Enter", windowsVirtualKeyCode: 13, nativeVirtualKeyCode: 13, text: "\r", unmodifiedText: "\r" }, sessionId);
      await cdp.command("Input.dispatchKeyEvent", { type: "keyUp", key: "Enter", code: "Enter", windowsVirtualKeyCode: 13 }, sessionId);
    };
    await openByKeyboard("opening");
    await wait("!!document.querySelector('mark[aria-label=\"Requested passage\"]')");
    assert.equal(await evaluate("document.querySelector('mark').textContent"), first.text);
    assert.equal(await evaluate("document.querySelector('[aria-label=\"Full document text\"]').textContent"), text);
    const passageUrl = await evaluate("location.href");
    await click("Back to search");
    await wait("document.activeElement?.id==='document-result-opening'");
    await click("Load more");
    await wait("!!document.getElementById('document-result-closing')");
    await openByKeyboard("closing");
    await wait(`document.querySelector('mark')?.textContent===${JSON.stringify(last.text)}`);
    assert.equal(await evaluate("document.querySelector('[aria-label=\"Full document text\"]').textContent"), text);
    const lastUrl = await evaluate("location.href");
    await click("Back to search");
    await wait("document.activeElement?.id==='document-result-closing'");
    assert.equal(await evaluate("new URLSearchParams(location.search).get('document_q')"), "pickup");
    const shot = await cdp.command("Page.captureScreenshot", { format: "png" }, sessionId);
    const screenshot = resolve(`u09-document-search-${width}.png`); await writeFile(screenshot, Buffer.from(shot.data, "base64"));
    const returnUrl = await evaluate("location.href");
    await navigate(returnUrl);
    await wait("document.activeElement?.id==='document-result-closing'");
    readFail = true; await navigate(lastUrl);
    await wait("document.body?.innerText.includes('Controlled retained-body interruption')");
    assert.equal(await evaluate("!!document.querySelector('[aria-label=\"Full document text\"]')"), false);
    readFail = false; await click("Retry document read");
    await wait(`document.querySelector('mark')?.textContent===${JSON.stringify(last.text)}`);
    staleVersion = true; await navigate(passageUrl);
    await wait("document.body?.innerText.includes('returned source version does not match')");
    assert.equal(await evaluate("!!document.querySelector('[aria-label=\"Full document text\"]')"), false);
    staleVersion = false; staleBody = true; await navigate(passageUrl);
    await wait("document.body?.innerText.includes('returned body reference does not match')");
    assert.equal(await evaluate("!!document.querySelector('[aria-label=\"Full document text\"]')"), false);
    staleBody = false; staleSearch = true; await navigate(returnUrl);
    await wait("document.body?.innerText.includes('retained source changed')");
    assert.equal(await evaluate("!!document.getElementById('document-result-opening')"), false);
    assert.ok(requests.every(request => request.method === "GET"));
    assert.ok(requests.every(request => !request.url.pathname.includes("ai-topics") && !request.url.pathname.endsWith("/imported/search")));
    console.log(JSON.stringify({ width, screenshot, actualU04Reader: true, originalWorkflowDistinct: true, fullCodepoints: points.length, requests: requests.length, mutations: 0 }));
  } finally {
    await cdp.command("Browser.close").catch(() => {}); child.kill(); await new Promise(resolve => server.close(resolve));
  }
});
