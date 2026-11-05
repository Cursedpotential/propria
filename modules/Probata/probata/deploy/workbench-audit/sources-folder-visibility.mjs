/** Inspect the owner's exact Sources folder at 685px and desktop width using real read APIs.
 * Inputs: optional SOURCES_DIST and output directory. Output: private screenshots, listing and DOM geometry receipt.
 * Effects: read-only API/navigation on the existing VPS; no discovery scan, membership edit, or physical move.
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";
import { Page, snapshotServer, launchChrome, readCredentials, tokenGetter, observed } from "./sources-membership.mjs";

/** Capture actual folder visibility without treating an empty/missing/error response as successful content. */
async function main() {
  if (process.platform !== "linux") throw Error("existing_vps_required");
  process.env.SOURCES_READ_ONLY = "1";
  const out = resolve(process.argv[2]); mkdirSync(out, { recursive: true, mode: 0o700 });
  const query = new URLSearchParams({ studio_root: "vault-v1", studio_path: "CaseManagement/Legal_Knowledge_Base_Obsidian/Case_Strategy" });
  const report = { mode: process.env.SOURCES_DIST ? "candidate" : "hosted", dist: process.env.SOURCES_DIST, captures: [] };
  let server, chrome, page;
  try {
    const token = tokenGetter(readCredentials());
    if (process.env.SOURCES_DIST) server = await snapshotServer(process.env.SOURCES_DIST, token);
    chrome = await launchChrome(); page = new Page(chrome.port, token, out); await page.open();
    report.network = [];
    await page.cdp.send("Network.enable");
    page.cdp.on("Network.responseReceived", event => {
      const url = new URL(event.response.url);
      if (url.pathname.startsWith("/api/")) report.network.push({ path: url.pathname, query: url.search, status: event.response.status, headersMs: event.response.timing?.receiveHeadersEnd });
    });
    await page.cdp.send("Emulation.setDeviceMetricsOverride", { width: 685, height: 941, deviceScaleFactor: 1, mobile: false });
    const navigationStarted = Date.now();
    await page.goto("/workspace?" + query);
    await page.waitFor("document.querySelector('.src-module')", "sources_module_missing");
    report.surfaceMs = Date.now() - navigationStarted;
    const listingStarted = Date.now();
    report.tree = await page.api("/api/studio/api/tree?" + new URLSearchParams({ root: "vault-v1", path: query.get("studio_path") }));
    report.explicitListingMs = Date.now() - listingStarted;
    for (const width of [685, 1672]) {
      await page.cdp.send("Emulation.setDeviceMetricsOverride", { width, height: 941, deviceScaleFactor: 1, mobile: false });
      await sleep(1800);
      const dom = await page.eval(`({ url:location.href, text:document.body.innerText.slice(0,24000), panels:['.src-frame','.src-frame__left','.src-frame__centre','.src-frame__right','.studio-browser__files','[aria-label="Select source files"]'].map(selector=>{const e=document.querySelector(selector);if(!e)return {selector,exists:false};const r=e.getBoundingClientRect(),s=getComputedStyle(e);return {selector,exists:true,display:s.display,visibility:s.visibility,x:r.x,y:r.y,width:r.width,height:r.height,scrollWidth:e.scrollWidth,clientWidth:e.clientWidth}}), rows:[...document.querySelectorAll('.studio-browser__files tbody tr')].map(e=>e.innerText), alerts:[...document.querySelectorAll('[role=alert]')].map(e=>e.innerText), horizontalOverflow:document.documentElement.scrollWidth>innerWidth })`);
      report.captures.push({ width, dom });
      await page.shot("sources-folder-" + width);
    }
  } catch (error) { report.error = { message: error.message, details: error.details }; }
  finally {
    if (page) { report.browser=page.counts; await page.close().catch(()=>{}); }
    chrome?.proc.kill(); server?.closeAllConnections(); server?.close();
  }
  report.requests=observed;
  writeFileSync(join(out,"folder-visibility.json"),JSON.stringify(report,null,2),{mode:0o600});
  console.log(JSON.stringify({mode:report.mode,error:report.error,treeCount:report.tree?.count,entries:report.tree?.entries?.length,captures:report.captures.map(c=>({width:c.width,panels:c.dom.panels,rows:c.dom.rows.length,alerts:c.dom.alerts,overflow:c.dom.horizontalOverflow}))}));
  process.exitCode=report.error?1:0;
}
await main();
