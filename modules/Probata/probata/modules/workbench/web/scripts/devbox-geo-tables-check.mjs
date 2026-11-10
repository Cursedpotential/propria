/** Dumps every Geo Data table (each tab's table and each table under the map) for one fixed scope: its label, row count
 * and column titles, so two builds can be compared (the view-spec refactor must change nothing visible). Also clicks a
 * row in the table under the map and reports whether the page scrolled, whether the selection reached the URL, and
 * whether a reload keeps it.
 * Byline: Claude Code · Fable 5.2 · 2026-11-10.
 * Inputs: argv[2] = page URL (default the devbox dev server). Output: one JSON line {tables, select, errors}.
 * Effects: starts one headless Chrome with a throwaway profile and stops it. Runs in the devbox only, never on the desktop.
 * Usage (in the devbox): node scripts/devbox-geo-tables-check.mjs [url] > tables.json
 */
import { spawn } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const base = new URL(process.argv[2] ?? "http://127.0.0.1:5173/workspace?view=geo");
const url = `${base.origin}${base.pathname}?view=geo&g_start=2024-04-01&g_end=2024-04-30`;
const port = 9335;
const chrome = spawn("google-chrome", ["--headless=new", "--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
  `--remote-debugging-port=${port}`, `--user-data-dir=${mkdtempSync(join(tmpdir(), "geo-tables-check-"))}`, "--window-size=1500,1000", "about:blank"], { stdio: "ignore" });
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const out = { tables: {}, select: null, errors: [] };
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
  const click = (selector, label) => evaluate(`(() => { const b = [...document.querySelectorAll(${JSON.stringify(selector)})].find(x => x.textContent === ${JSON.stringify(label)}); if (b) b.click(); return !!b; })()`);
  const table = async () => {
    await until(`(() => { const t = document.querySelector('.pw-geo-grid-bar span')?.textContent ?? ''; return t && !t.startsWith('0 rows'); })()`, 30);
    await sleep(400);
    return evaluate(`({ bar: document.querySelector('.pw-geo-grid-bar span')?.textContent ?? null, columns: [...document.querySelectorAll('.pw-geo-columns label')].map(l => l.textContent),
      note: document.querySelector('.pw-geo-module > .pw-summary-description')?.textContent ?? null, failed: document.querySelector('.pw-status--error')?.textContent ?? null })`);
  };
  await send("Runtime.enable"); await send("Page.enable");
  await send("Page.navigate", { url });
  if (!(await until(`!!document.querySelector('.pw-geo-maptab')`, 120))) throw new Error("page did not load");
  await until(`/visits at/.test(document.querySelector('.pw-geo-counts')?.textContent ?? '')`, 60);
  for (const label of ["Visits", "Activities", "Paths", "Points", "All events"]) {
    await click(".pw-geo-maptab .pw-module-tabs button", label);
    await sleep(300);
    out.tables[`map / ${label}`] = await table();
  }
  for (const label of ["Visits", "Places in scope", "Overnights", "Late night", "All visited locations", "Review"]) {
    await click(".pw-geo-module > .pw-module-tabs button", label);
    await sleep(300);
    out.tables[label] = await table();
  }

  // Row click under the map: no scroll jump, selection in the URL, kept by a reload.
  await click(".pw-geo-module > .pw-module-tabs button", "Map");
  await until(`!!document.querySelector('.pw-geo-maptab')`);
  await click(".pw-geo-maptab .pw-module-tabs button", "Visits");
  await until(`(() => { const t = document.querySelector('.pw-geo-grid-bar span')?.textContent ?? ''; return t && !t.startsWith('0 rows'); })()`, 30);
  const spot = `(() => { const c = document.querySelector('.pw-geo-maptab .pw-geo-grid [role=region] canvas'); if (!c) return null; const r = c.getBoundingClientRect(); return { x: Math.round(r.left + 260), y: Math.round(r.top + 34 + 16), top: Math.round(r.top) }; })()`;
  await evaluate(`document.querySelector('.pw-geo-maptab .pw-geo-grid [role=region] canvas')?.scrollIntoView({ block: 'center' })`);
  await sleep(1200);
  const before = await evaluate(spot);
  if (before) {
    for (const type of ["mouseMoved", "mousePressed", "mouseReleased"]) await send("Input.dispatchMouseEvent", { type, x: before.x, y: before.y, button: "left", buttons: type === "mousePressed" ? 1 : 0, clickCount: 1 });
    await sleep(1500);
    const after = await evaluate(spot);
    const read = `({ search: location.search, inspector: document.querySelector('.pw-geo-inspector')?.textContent?.slice(0, 60) ?? null })`;
    const clicked = await evaluate(read);
    await send("Page.reload");
    await sleep(1500);
    await until(`!!document.querySelector('.pw-geo-maptab')`, 120);
    await until(`/^SelectedVisit/.test(document.querySelector('.pw-geo-inspector')?.textContent ?? '')`, 40);
    out.select = { topBefore: before.top, topAfter: after?.top, scrolled: before.top !== after?.top, clicked, reloaded: await evaluate(read) };
  }

  // Drill-down: a place lists its visits, a visit opens its day on the map, and Back returns one step at a time.
  const rowClick = async () => {
    const at = await evaluate(`(() => { const c = document.querySelector('.pw-geo-module > .pw-geo-grid [role=region] canvas'); if (!c) return null; c.scrollIntoView({ block: 'center' }); const r = c.getBoundingClientRect(); return { x: Math.round(r.left + 260), y: Math.round(r.top + 34 + 16) }; })()`);
    if (!at) return false;
    await sleep(1200);
    const now = await evaluate(`(() => { const r = document.querySelector('.pw-geo-module > .pw-geo-grid [role=region] canvas').getBoundingClientRect(); return { x: Math.round(r.left + 260), y: Math.round(r.top + 34 + 16) }; })()`);
    for (const type of ["mouseMoved", "mousePressed", "mouseReleased"]) await send("Input.dispatchMouseEvent", { type, x: now.x, y: now.y, button: "left", buttons: type === "mousePressed" ? 1 : 0, clickCount: 1 });
    await sleep(2500);
    return true;
  };
  const where = `({ tab: document.querySelector('.pw-geo-module > .pw-module-tabs button[aria-pressed=true]')?.textContent, banner: document.querySelector('.pw-geo-follow span')?.textContent?.slice(0, 110) ?? null,
    bar: document.querySelector('.pw-geo-grid-bar span')?.textContent ?? null, inspector: document.querySelector('.pw-geo-inspector')?.textContent?.slice(0, 40) ?? null, loc: new URLSearchParams(location.search).get('g_loc') })`;
  await send("Page.navigate", { url });
  await until(`!!document.querySelector('.pw-geo-maptab')`, 120);
  await click(".pw-geo-module > .pw-module-tabs button", "Places in scope");
  await until(`(() => { const t = document.querySelector('.pw-geo-grid-bar span')?.textContent ?? ''; return t && !t.startsWith('0 rows'); })()`, 40);
  const drill = { places: await evaluate(where) };
  await rowClick(); await until(`document.querySelector('.pw-geo-follow')`, 20); await sleep(1500); drill.instances = await evaluate(where);
  await rowClick(); await until(`document.querySelector('.pw-geo-maptab')`, 20); await sleep(2500); drill.day = await evaluate(where);
  await evaluate(`[...document.querySelectorAll('.pw-geo-follow button')].find(b => b.textContent.startsWith('Back'))?.click()`); await sleep(2000); drill.back1 = await evaluate(where);
  await evaluate(`[...document.querySelectorAll('.pw-geo-follow button')].find(b => b.textContent.startsWith('Back'))?.click()`); await sleep(2000); drill.back2 = await evaluate(where);
  out.drill = drill;
  ws.close();
} catch (error) {
  out.error = String(error);
} finally {
  chrome.kill();
}
console.log(JSON.stringify(out));
process.exit(out.error ? 1 : 0);
