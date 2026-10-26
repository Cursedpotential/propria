// Actual component/browser contract on an authorized VPS; no backend persistence claim.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdir, mkdtemp, writeFile } from "node:fs/promises";
import { resolve } from "node:path";
import test from "node:test";
import react from "@vitejs/plugin-react";
import { createServer } from "vite";

// Reuses the existing matter-flow CDP pipe pattern; never launches on Windows.
class CdpPipe {
  constructor(child) {
    this.child = child; this.id = 0; this.pending = new Map(); this.buffer = Buffer.alloc(0);
    child.stdio[4].on("data", chunk => {
      this.buffer = Buffer.concat([this.buffer, chunk]);
      let end;
      while ((end = this.buffer.indexOf(0)) !== -1) {
        const raw = this.buffer.subarray(0, end).toString();
        this.buffer = this.buffer.subarray(end + 1);
        if (!raw) continue;
        const message = JSON.parse(raw), request = this.pending.get(message.id);
        if (!request) continue;
        this.pending.delete(message.id); clearTimeout(request.timer);
        if (message.error) request.reject(new Error(message.error.message)); else request.accept(message.result);
      }
    });
  }
  command(method, params = {}, sessionId) {
    const id = ++this.id;
    return new Promise((accept, reject) => {
      const timer = setTimeout(() => reject(new Error(`CDP timeout ${method}`)), 10000);
      this.pending.set(id, { accept, reject, timer });
      this.child.stdio[3].write(JSON.stringify({ id, method, params, sessionId }) + "\0");
    });
  }
}
const skip = process.platform === "win32" || !process.env.SMOKE_BROWSER;
test("retained graph inspector preserves account/source callbacks at phone and desktop widths", { skip, timeout: 60000 }, async () => {
  const output = resolve("u16-browser-receipts");
  await mkdir(output, { recursive: true });
  const profile = await mkdtemp(resolve("../", "u16-browser-profile-"));
  const vite = await createServer({ configFile: false, appType: "custom", plugins: [react()],
    resolve: { alias: { "@": resolve("src") } }, server: { host: "127.0.0.1", port: 0, strictPort: false,
      watch: { ignored: ["**/u16-browser-receipts/**", "**/*.log"] } } });
  vite.middlewares.use("/__graph_test__", async (req, res) => {
    res.setHeader("Content-Type", "text/html");
    res.end(await vite.transformIndexHtml(req.url, '<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"></head><body><div id="root"></div><script type="module" src="/smoke/retained-graph-harness.tsx"></script></body></html>'));
  });
  await vite.listen();
  const url = `http://127.0.0.1:${vite.httpServer.address().port}/__graph_test__`;
  const browser = spawn(process.env.SMOKE_BROWSER, ["--headless=new", "--no-sandbox", "--disable-gpu",
    "--no-first-run", "--remote-debugging-pipe", `--user-data-dir=${profile}`, "about:blank"],
  { stdio: ["ignore", "ignore", "ignore", "pipe", "pipe"] });
  const cdp = new CdpPipe(browser);
  try {
    const { targetId } = await cdp.command("Target.createTarget", { url: "about:blank" });
    const { sessionId } = await cdp.command("Target.attachToTarget", { targetId, flatten: true });
    await cdp.command("Page.enable", {}, sessionId);
    await cdp.command("Page.bringToFront", {}, sessionId);
    await cdp.command("Emulation.setFocusEmulationEnabled", { enabled: true }, sessionId);
    const evaluate = async expression => {
      const result = await cdp.command("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true }, sessionId);
      if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails));
      return result.result.value;
    };
    const wait = async expression => {
      for (let attempt = 0; attempt < 150; attempt++) {
        if (await evaluate(`Boolean(document.body) && (${expression})`)) return;
        await new Promise(resolve => setTimeout(resolve, 50));
      }
      throw new Error(`DOM condition timed out: ${expression}; body=${await evaluate("document.body.innerText.slice(0,1000)")}`);
    };
    for (const width of [390, 1440]) {
      await cdp.command("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: width === 390 }, sessionId);
      await cdp.command("Page.navigate", { url }, sessionId);
      await wait("document.body.innerText.includes('Zoë says Alex might not visit next Tuesday.')");
      assert.equal(await evaluate("document.documentElement.scrollWidth <= innerWidth"), true);
      await evaluate("document.querySelector('summary').focus()");
      assert.equal(await evaluate("document.activeElement.tagName"), "SUMMARY");
      await cdp.command("Input.dispatchKeyEvent", { type: "keyDown", key: "Enter", code: "Enter", windowsVirtualKeyCode: 13, text: "\r", unmodifiedText: "\r" }, sessionId);
      await cdp.command("Input.dispatchKeyEvent", { type: "keyUp", key: "Enter", code: "Enter", windowsVirtualKeyCode: 13 }, sessionId);
      await wait("document.querySelector('details').open");
      await evaluate("[...document.querySelectorAll('button')].find(b=>b.textContent.includes('Open original')).focus()");
      await cdp.command("Input.dispatchKeyEvent", { type: "keyDown", key: "Enter", code: "Enter", windowsVirtualKeyCode: 13, text: "\r", unmodifiedText: "\r" }, sessionId);
      await cdp.command("Input.dispatchKeyEvent", { type: "keyUp", key: "Enter", code: "Enter", windowsVirtualKeyCode: 13 }, sessionId);
      await wait("document.querySelector('output') !== null");
      const pin = await evaluate("JSON.parse(document.querySelector('output').textContent)");
      assert.equal(pin.start, 27); assert.equal(pin.end, 70); assert.equal(pin.source_refs[0].source_id, "synthetic-version-2");
      assert.equal(await evaluate("JSON.parse(document.querySelector('pre[aria-label=\"Exact callback selection\"]').textContent).collection_revision"), "9007199254740993");
      const screenshot = await cdp.command("Page.captureScreenshot", {}, sessionId);
      await writeFile(resolve(output, `inspector-${width}.png`), Buffer.from(screenshot.data, "base64"));
      await evaluate("[...document.querySelectorAll('button')].find(b=>b.textContent.includes('Next candidates')).click()");
      await wait("document.body.innerText.includes('Alex says he will visit tomorrow.')");
      assert.equal(await evaluate("JSON.parse(document.querySelector('pre[aria-label=\"Exact callback selection\"]').textContent).collection_revision"), "9007199254740993");
      assert.equal(await evaluate("document.querySelectorAll('[data-candidate-id]').length"), 1);
      assert.equal(await evaluate("document.body.innerText.includes('Unknown / not extracted')"), true);
      await cdp.command("Page.navigate", { url: url + "?unavailable=1" }, sessionId);
      await wait("document.body.innerText.includes('Exact source reader binding is unavailable.')");
      assert.equal(await evaluate("[...document.querySelectorAll('button')].find(b=>b.textContent.includes('Open original')).disabled"), true);
      await cdp.command("Page.navigate", { url: url + "?unsupported=1" }, sessionId);
      await wait("document.querySelectorAll('[data-candidate-id]').length === 6");
      assert.equal(await evaluate("document.body.innerText.includes('6 shown on this page · 6 candidates · 0 remaining')"), true);
      assert.equal(await evaluate("document.querySelectorAll('button').length"), 0);
      assert.equal(await evaluate("document.documentElement.scrollWidth <= innerWidth"), true);
      await evaluate("document.querySelector('summary').focus()");
      await cdp.command("Input.dispatchKeyEvent", { type: "keyDown", key: "Enter", code: "Enter", windowsVirtualKeyCode: 13, text: "\r", unmodifiedText: "\r" }, sessionId);
      await cdp.command("Input.dispatchKeyEvent", { type: "keyUp", key: "Enter", code: "Enter", windowsVirtualKeyCode: 13 }, sessionId);
      await wait("document.querySelector('details').open");
      assert.deepEqual(await evaluate("[...document.querySelectorAll('pre[aria-label=\"Retained unsupported value\"]')].map(p=>JSON.parse(p.textContent))"),
        [null, "unparsed account", 42, false, ["unparsed account"], { source_spans: 7 }]);
      for (const mismatch of ["wrong", "missing", "number", "alias", "overflow", "legacy", "result"]) {
        await cdp.command("Page.navigate", { url: url + "?mismatch=" + mismatch }, sessionId);
        await wait("document.querySelector('[role=alert]')?.textContent.includes('selected collection revision')");
        assert.equal(await evaluate("document.querySelectorAll('[data-candidate-id], button, output').length"), 0, mismatch);
        assert.equal(await evaluate("document.body.innerText.includes('Zoë says')"), false, mismatch);
      }
    }
    await writeFile(resolve(output, "verification.json"), JSON.stringify({ widths: [390, 1440], keyboard: true,
      exactCallback: true, pagination: true, unavailable: true, unsupportedValues: 6,
      unsupportedKeyboardInspection: true, exactRevisionCallbacks: "9007199254740993",
      rejectedSelections: ["wrong", "missing", "number", "alias", "overflow", "legacy", "result"],
      backendPersistence: false }, null, 2));
  } finally {
    browser.kill("SIGTERM");
    await vite.close();
  }
});
