/** Walks the Geo Data Trips tab in the devbox's headless Chrome: the tab list (two-phone tab hidden by default), the
 * noise and two-phone switches (off by default), the Trips table, a route's trips, and one trip's day on the map.
 * Byline: Claude Code · Fable 5.2 · 2026-11-10.
 * Inputs: argv[2] = page URL (default the devbox dev server). Output: one JSON line; exit 1 when a step fails.
 * Effects: starts one headless Chrome with a throwaway profile and stops it. Runs in the devbox only, never on the desktop.
 * Usage (in the devbox): node scripts/devbox-geo-trips-check.mjs [url]
 */
import { spawn } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const base = new URL(process.argv[2] ?? "http://127.0.0.1:5173/workspace?view=geo");
const url = `${base.origin}${base.pathname}?view=geo&g_start=2024-04-01&g_end=2024-04-30`;
const port = 9336;
const chrome = spawn("google-chrome", ["--headless=new", "--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
  `--remote-debugging-port=${port}`, `--user-data-dir=${mkdtempSync(join(tmpdir(), "geo-trips-check-"))}`, "--window-size=1500,1000", "about:blank"], { stdio: "ignore" });
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const out = { errors: [] };
let failed = true;
try {
  let target;
  for (let i = 0; i < 40 && !target; i++) { await sleep(250); try { target = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === "page"); } catch { /* not up yet */ } }
  if (!target) throw new Error("Chrome did not start");
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
  let id = 0; const pending = new Map();
  ws.onmessage = event => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) { pending.get(message.id)(message.result ?? message.error); pending.delete(message.id); }
    if (message.method === "Runtime.exceptionThrown") out.errors.push(message.params.exceptionDetails.exception?.description?.slice(0, 200) ?? message.params.exceptionDetails.text);
  };
  const send = (method, params = {}) => new Promise(resolve => { const n = ++id; pending.set(n, resolve); ws.send(JSON.stringify({ id: n, method, params })); });
  const evaluate = async expression => (await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true })).result?.value;
  const until = async (expression, tries = 60) => { for (let i = 0; i < tries; i++) { const v = await evaluate(expression); if (v) return v; await sleep(500); } return null; };
  const rows = `(() => { const t = document.querySelector('.pw-geo-grid-bar span')?.textContent ?? ''; return t && !t.startsWith('0 rows'); })()`;
  const where = `({ tab: document.querySelector('.pw-geo-module > .pw-module-tabs button[aria-pressed=true]')?.textContent, banner: document.querySelector('.pw-geo-follow span')?.textContent?.slice(0, 130) ?? null,
    bar: document.querySelector('.pw-geo-grid-bar span')?.textContent ?? null, columns: [...document.querySelectorAll('.pw-geo-columns label')].map(l => l.textContent),
    inspector: document.querySelector('.pw-geo-inspector')?.textContent?.slice(0, 40) ?? null, failed: document.querySelector('.pw-status--error')?.textContent ?? null })`;
  const rowClick = async () => {
    await evaluate(`document.querySelector('.pw-geo-module > .pw-geo-grid [role=region] canvas')?.scrollIntoView({ block: 'center' })`);
    await sleep(1200);
    const at = await evaluate(`(() => { const c = document.querySelector('.pw-geo-module > .pw-geo-grid [role=region] canvas'); if (!c) return null; const r = c.getBoundingClientRect(); return { x: Math.round(r.left + 260), y: Math.round(r.top + 34 + 16) }; })()`);
    if (!at) return;
    for (const type of ["mouseMoved", "mousePressed", "mouseReleased"]) await send("Input.dispatchMouseEvent", { type, x: at.x, y: at.y, button: "left", buttons: type === "mousePressed" ? 1 : 0, clickCount: 1 });
    await sleep(2500);
  };
  await send("Runtime.enable"); await send("Page.enable");
  await send("Page.navigate", { url });
  if (!(await until(`!!document.querySelector('.pw-geo-maptab')`, 120))) throw new Error("page did not load");
  out.start = await evaluate(`({ tabs: [...document.querySelectorAll('.pw-geo-module > .pw-module-tabs button')].map(b => b.textContent),
    switches: Object.fromEntries([...document.querySelectorAll('.pw-geo-maprow .pw-geo-check')].map(l => [l.textContent.replace(/ \\(.*/, ''), l.querySelector('input').checked])) })`);
  await evaluate(`[...document.querySelectorAll('.pw-geo-module > .pw-module-tabs button')].find(b => b.textContent === 'Trips')?.click()`);
  await until(rows, 40);
  out.trips = await evaluate(where);
  await rowClick(); await until(`document.querySelector('.pw-geo-follow')`, 20); await until(rows, 30);
  out.route = await evaluate(where);
  await rowClick(); await until(`document.querySelector('.pw-geo-maptab')`, 20); await sleep(2500);
  out.day = await evaluate(where);
  await evaluate(`[...document.querySelectorAll('.pw-geo-follow button')].find(b => b.textContent.startsWith('Back'))?.click()`); await sleep(2000);
  out.back1 = await evaluate(`({ tab: document.querySelector('.pw-geo-module > .pw-module-tabs button[aria-pressed=true]')?.textContent })`);
  await evaluate(`[...document.querySelectorAll('.pw-geo-follow button')].find(b => b.textContent.startsWith('Back'))?.click()`); await sleep(2000);
  out.back2 = await evaluate(`({ tab: document.querySelector('.pw-geo-module > .pw-module-tabs button[aria-pressed=true]')?.textContent })`);
  failed = !out.start.tabs.includes("Trips") || out.start.tabs.some(t => t.startsWith("Dual")) || out.start.switches.noise !== false || out.start.switches["two phones"] !== false
    || !/rows/.test(out.trips?.bar ?? "") || out.route?.tab !== "Trips on a route" || !/^SelectedVisit/.test(out.day?.inspector ?? "") || out.back2?.tab !== "Trips";
  ws.close();
} catch (error) {
  out.error = String(error);
} finally {
  chrome.kill();
}
console.log(JSON.stringify(out));
process.exit(failed ? 1 : 0);
