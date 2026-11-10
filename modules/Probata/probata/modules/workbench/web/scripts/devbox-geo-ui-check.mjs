/** Clicks through three Geo Data features in the devbox's headless Chrome and reports what happened: the Anomalies tab
 * (charts drawn), the Columns menu on a table (hide a column), and following a Review finding to its day on the map.
 * Byline: Claude Code · Fable 5.2 · 2026-11-10.
 * Inputs: argv[2] = page URL (default the devbox dev server). Output: one JSON line; exit 1 when any check fails.
 * Effects: starts one headless Chrome with a throwaway profile and stops it. Runs in the devbox only, never on the desktop.
 * Usage (in the devbox): node scripts/devbox-geo-ui-check.mjs
 */
import { spawn } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const url = process.argv[2] ?? "http://127.0.0.1:5173/workspace?view=geo";
const port = 9334;
const chrome = spawn("google-chrome", ["--headless=new", "--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
  `--remote-debugging-port=${port}`, `--user-data-dir=${mkdtempSync(join(tmpdir(), "geo-ui-check-"))}`, "--window-size=1500,1000", "about:blank"], { stdio: "ignore" });
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const out = {};
let failed = true;
try {
  let target;
  for (let i = 0; i < 40 && !target; i++) { await sleep(250); try { target = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === "page"); } catch { /* not up yet */ } }
  if (!target) throw new Error("Chrome did not start");
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
  let id = 0; const pending = new Map(); const errors = [];
  ws.onmessage = event => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) { pending.get(message.id)(message.result ?? message.error); pending.delete(message.id); }
    if (message.method === "Runtime.exceptionThrown") errors.push(message.params.exceptionDetails.exception?.description?.slice(0, 200) ?? message.params.exceptionDetails.text);
  };
  const send = (method, params = {}) => new Promise(resolve => { const n = ++id; pending.set(n, resolve); ws.send(JSON.stringify({ id: n, method, params })); });
  const evaluate = async expression => (await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true })).result?.value;
  const until = async (expression, tries = 60) => { for (let i = 0; i < tries; i++) { const v = await evaluate(expression); if (v) return v; await sleep(500); } return null; };
  const clickTab = label => evaluate(`(() => { const b = [...document.querySelectorAll('.pw-geo-module > .pw-module-tabs button')].find(x => x.textContent === ${JSON.stringify(label)}); if (b) b.click(); return !!b; })()`);
  await send("Runtime.enable"); await send("Page.enable");
  await send("Page.navigate", { url });
  out.loaded = !!(await until(`!!document.querySelector('.pw-geo-scope')`));

  // 1. Anomalies tab: panels and drawn charts.
  await clickTab("Anomalies");
  await until(`document.querySelectorAll('.pw-geo-chart svg').length >= 3`, 80);
  out.anomalies = await evaluate(`({ panels: [...document.querySelectorAll('.pw-geo-chart h3')].map(h => h.textContent), drawn: document.querySelectorAll('.pw-geo-chart svg').length, summary: document.querySelector('.pw-geo-scope-summary')?.textContent?.slice(0, 220), failed: document.querySelector('.pw-status--error')?.textContent ?? null })`);

  // 2. Columns menu on the Visits table: hide the first column.
  await clickTab("Visits");
  await until(`!!document.querySelector('.pw-geo-columns')`);
  out.columns = await evaluate(`(async () => { const d = document.querySelector('.pw-geo-columns'); d.open = true; const boxes = [...d.querySelectorAll('input[type=checkbox]')]; const before = d.querySelector('summary').textContent;
    boxes[0].click(); await new Promise(r => setTimeout(r, 400)); const after = document.querySelector('.pw-geo-columns summary').textContent; const saved = Object.keys(localStorage).filter(k => k.startsWith('geo-grid:'));
    [...document.querySelectorAll('.pw-geo-columns button')].find(b => b.textContent === 'Reset columns')?.click(); return { choices: boxes.length, before, after, saved }; })()`);

  // 3. Review: click the first finding (the table is a canvas, so this is a real mouse click) and expect the follow banner.
  await clickTab("Review");
  await until(`(() => { const t = document.querySelector('.pw-geo-grid-bar span')?.textContent ?? ''; return t && !t.startsWith('0 rows'); })()`, 80);
  const box = await until(`(() => { const c = document.querySelector('.pw-geo-grid [role=region] canvas'); if (!c) return null; c.scrollIntoView({ block: 'center' }); const r = c.getBoundingClientRect(); return r.height > 100 ? { x: Math.round(r.left + 260), y: Math.round(r.top + 34 + 16), at: document.elementFromPoint(r.left + 260, r.top + 50)?.tagName, vh: innerHeight, top: Math.round(r.top) } : null; })()`, 80);
  out.clickAt = box;
  await until(`(() => { const t = document.querySelector('.pw-geo-grid-bar span')?.textContent ?? ''; return t && !t.startsWith('0 rows'); })()`, 80);
  out.reviewRows = await evaluate(`document.querySelector('.pw-geo-grid-bar span')?.textContent`);
  if (box) {
    await sleep(1500);
    for (const type of ["mouseMoved", "mousePressed", "mouseReleased"]) await send("Input.dispatchMouseEvent", { type, x: box.x, y: box.y, button: "left", buttons: type === "mousePressed" ? 1 : 0, clickCount: 1 });
    await until(`!!document.querySelector('.pw-geo-follow')`, 30);
    await sleep(2500);
    out.follow = await evaluate(`({ banner: document.querySelector('.pw-geo-follow span')?.textContent?.slice(0, 160) ?? null, url: location.search, tab: document.querySelector('.pw-geo-module > .pw-module-tabs button[aria-pressed=true]')?.textContent,
      tablePicked: document.querySelector('.pw-geo-maptab .pw-module-tabs button[aria-pressed=true]')?.textContent, counts: document.querySelectorAll('.pw-geo-counts')[1]?.textContent, inspector: document.querySelector('.pw-geo-inspector')?.textContent?.slice(0, 120) })`);
    await evaluate(`[...document.querySelectorAll('.pw-geo-follow button')].find(b => b.textContent === 'Back to the list')?.click()`);
    await sleep(1200);
    out.back = await evaluate(`({ tab: document.querySelector('.pw-geo-module > .pw-module-tabs button[aria-pressed=true]')?.textContent, url: location.search })`);
  }
  out.errors = errors.slice(0, 5);
  failed = !out.loaded || !(out.anomalies?.drawn >= 3) || !out.columns?.after?.includes("hidden") || !out.follow?.banner || out.back?.tab !== "Review";
  ws.close();
} catch (error) {
  out.error = String(error);
} finally {
  chrome.kill();
}
console.log(JSON.stringify(out));
process.exit(failed ? 1 : 0);
