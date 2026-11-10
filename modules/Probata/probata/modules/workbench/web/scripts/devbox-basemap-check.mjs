/** Checks, in the devbox's headless Chrome, that picking another basemap in Geo Data really swaps the map style.
 * Byline: Claude Code · Fable 5.2 · 2026-11-10. Owner 12:54: "it doesn't change when you select a new style".
 * Inputs: argv[2] = page URL (default the devbox dev server), argv[3] = basemap value (default "satellite").
 * Output: one JSON line: map state, the chosen style, tile requests seen for it, console errors. Exit 1 on failure.
 * Effects: starts one headless Chrome with a throwaway profile and stops it. Runs in the devbox only, never on the desktop.
 * Usage (in the devbox): node scripts/devbox-basemap-check.mjs
 */
import { spawn } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const url = process.argv[2] ?? "http://127.0.0.1:5173/workspace?view=geo&g_start=2024-04-14&g_end=2024-04-20";
const choice = process.argv[3] ?? "satellite";
const expect = { satellite: "arcgisonline", "satellite-plain": "arcgisonline", "esri-streets": "arcgisonline", topo: "arcgisonline", osm: "tile.openstreetmap.org", streets: "voyager", "carto-light": "positron" }[choice] ?? choice;
const port = 9333;
const chrome = spawn("google-chrome", ["--headless=new", "--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
  `--remote-debugging-port=${port}`, `--user-data-dir=${mkdtempSync(join(tmpdir(), "basemap-check-"))}`, "--window-size=1300,900", "about:blank"], { stdio: "ignore" });
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
let failed = true;
try {
  let target;
  for (let i = 0; i < 40 && !target; i++) { await sleep(250); try { target = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === "page"); } catch { /* not up yet */ } }
  if (!target) throw new Error("Chrome did not start");
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
  let id = 0; const pending = new Map(); const requests = []; const errors = [];
  ws.onmessage = event => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) { pending.get(message.id)(message.result ?? message.error); pending.delete(message.id); }
    if (message.method === "Network.requestWillBeSent") requests.push(message.params.request.url);
    if (message.method === "Runtime.exceptionThrown") errors.push(message.params.exceptionDetails.exception?.description ?? message.params.exceptionDetails.text);
    if (message.method === "Runtime.consoleAPICalled" && message.params.type === "error") errors.push(message.params.args.map(a => a.value ?? a.description).join(" "));
  };
  const send = (method, params = {}) => new Promise(resolve => { const n = ++id; pending.set(n, resolve); ws.send(JSON.stringify({ id: n, method, params })); });
  const evaluate = async expression => (await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true })).result?.value;
  await send("Network.enable"); await send("Runtime.enable"); await send("Page.enable");
  await send("Page.navigate", { url });
  let state = "";
  for (let i = 0; i < 80; i++) {
    await sleep(500);
    state = await evaluate(`(() => { const m = document.querySelector('.pw-geo-map'); return !m ? 'no map yet' : (document.querySelector('.pw-geo-map-state')?.textContent ?? 'ready'); })()`);
    if (state === "ready") break;
  }
  const before = requests.length;
  const selected = await evaluate(`(() => { const s = [...document.querySelectorAll('select')].find(x => [...x.options].some(o => o.value === ${JSON.stringify(choice)}));
    if (!s) return 'no basemap select'; Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(s, ${JSON.stringify(choice)});
    s.dispatchEvent(new Event('change', { bubbles: true })); return s.value; })()`);
  await sleep(6000);
  const after = requests.slice(before).filter(r => r.includes(expect));
  const layers = await evaluate(`document.querySelector('.pw-geo-map-canvas')?.dataset.geoLayers ?? document.querySelector('[data-geo-layers]')?.dataset.geoLayers ?? 'not reported'`);
  if (process.env.DEBUG_MAP) console.log(await evaluate("JSON.stringify([...document.querySelectorAll('.pw-geo-map-canvas')].map(e => [e.className, e.getAttribute('data-geo-layers'), e.childElementCount]))"));
  failed = state !== "ready" || after.length === 0 || layers !== "present";
  console.log(JSON.stringify({ mapState: state, selected, expected: expect, styleRequestsAfterChange: after.length, sample: after.slice(0, 2), dataLayersAfterChange: layers, errors: errors.slice(0, 5) }));
  ws.close();
} catch (error) {
  console.log(JSON.stringify({ error: String(error) }));
} finally {
  chrome.kill();
}
process.exit(failed ? 1 : 0);
