// Byline: Claude Code · Opus 5.5 · 2026-11-29 (TASK-22)
/** Check the P3 candidate review screen of one real held batch in the existing Linux devbox. No desktop browser.
 * Inputs: P3_PACKAGE, P3_WORKFLOW, P3_FILE, P3_BATCH (and optional P3_CONTAINER), private output directory, the
 * devbox machine credentials. Output: private screenshots and p3-review.json.
 * Effects: GET requests and navigation only. Every non-GET request is blocked (SOURCES_READ_ONLY), so the check can
 * open "Modify to keep" but can never send a P3 decision; only Matt decides.
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { Page, launchChrome, readCredentials, tokenGetter, observed } from "./sources-membership.mjs";

const LOAD_MS = 600000; // the batch is read from the Brain page by page under its rate limit

async function main() {
  if (process.platform !== "linux") throw Error("existing_vps_required");
  process.env.SOURCES_READ_ONLY = "1";
  const out = resolve(process.argv[2]); mkdirSync(out, { recursive: true, mode: 0o700 });
  const query = new URLSearchParams({ package: process.env.P3_PACKAGE, workflow: process.env.P3_WORKFLOW,
    file: process.env.P3_FILE, batch: process.env.P3_BATCH });
  if (process.env.P3_CONTAINER) query.set("container", process.env.P3_CONTAINER);
  const report = { started: new Date().toISOString(), path: "/processing?" + query, network: [] };
  let chrome, page;
  try {
    // The devbox machine identity when its credentials are mounted; else audit.sh's tunnel carries the session.
    const token = process.env.MACHINE_CREDENTIALS_FILE === "/nonexistent" ? null : tokenGetter(readCredentials());
    chrome = await launchChrome(); page = new Page(chrome.port, token, out); await page.open();
    await page.cdp.send("Network.enable");
    page.cdp.on("Network.responseReceived", event => {
      const url = new URL(event.response.url);
      if (url.pathname.includes("/held-batch")) report.network.push({ path: url.pathname, after: url.searchParams.get("after_document"), status: event.response.status });
    });
    const started = Date.now();
    await page.goto(report.path);
    const panel = "document.querySelector('[aria-label=\"P3 candidate review\"]')";
    await page.waitFor(panel, "p3_panel_missing");
    await page.waitFor(`${panel}?.querySelector('li h3') || ${panel}?.querySelector('[role=alert]')`, "p3_first_rows_missing", LOAD_MS);
    report.firstRowsMs = Date.now() - started;
    await page.waitFor(`((m) => m && m[1] === m[2])((${panel}?.innerText || '').match(/read from ([0-9]+) of ([0-9]+) Brain documents/)) || ${panel}?.querySelector('[role=alert]')`, "p3_batch_not_read", LOAD_MS);
    report.loadMs = Date.now() - started;
    report.panel = await page.eval(`(() => { const p = ${panel}; const buttons = [...p.querySelectorAll('button')];
      const count = name => buttons.filter(b => (b.getAttribute('aria-label') || '').startsWith(name)).length;
      return { status: [...p.querySelectorAll('[role=status]')].map(e => e.innerText), alerts: [...p.querySelectorAll('[role=alert]')].map(e => e.innerText),
        items: p.querySelectorAll('li h3').length, drop: count('Drop:'), notNow: count('Not now:'), modify: count('Modify to keep:'),
        approve: buttons.filter(b => b.innerText.trim() === 'Approve').map(b => ({ disabled: b.disabled })),
        summary: [...p.querySelectorAll('span')].map(e => e.innerText).filter(t => / kept · /.test(t)),
        packs: [...new Set([...p.querySelectorAll('p')].map(e => e.innerText).filter(t => t.startsWith('Brain pack ')))],
        sourceLinks: [...p.querySelectorAll('a')].filter(a => a.innerText.startsWith('Open exact source turn')).map(a => a.getAttribute('href')).slice(0, 3) }; })()`);
    await page.shot("p3-review");
    await page.clickElement(`[...document.querySelectorAll('button')].find(b => (b.getAttribute('aria-label') || '').startsWith('Modify to keep:'))`);
    await page.waitFor("document.querySelector('fieldset[aria-label^=\"Corrections for\"]')", "modify_form_missing");
    report.modifyForm = await page.eval(`[...document.querySelector('fieldset[aria-label^="Corrections for"]').querySelectorAll('label')].map(l => ({ field: l.querySelector('span')?.innerText, control: l.querySelector('select,input')?.tagName, options: [...(l.querySelectorAll('option'))].map(o => o.innerText) }))`);
    await page.shot("p3-modify-to-keep");
    const link = report.panel.sourceLinks[0];
    if (link) {
      await page.goto(link.startsWith("/") ? link : new URL(link).pathname + new URL(link).search);
      await page.waitFor("document.body.innerText.length > 200", "source_reader_missing");
      report.sourceReader = await page.eval("({ url: location.pathname + location.search, alerts: [...document.querySelectorAll('[role=alert]')].map(e => e.innerText) })");
      await page.shot("p3-source-turn");
    }
  } catch (error) { report.error = { message: error.message, details: error.details }; }
  finally {
    if (page) { report.browser = page.counts; report.pageErrors = page.errors.slice(0, 10); await page.close().catch(() => {}); }
    chrome?.proc.kill();
  }
  report.requests = observed.length;
  writeFileSync(join(out, "p3-review.json"), JSON.stringify(report, null, 2), { mode: 0o600 });
  console.log(JSON.stringify({ error: report.error, firstRowsMs: report.firstRowsMs, loadMs: report.loadMs, network: report.network, panel: report.panel, modifyForm: report.modifyForm, sourceReader: report.sourceReader, browser: report.browser }));
  process.exitCode = report.error ? 1 : 0;
}
await main();
