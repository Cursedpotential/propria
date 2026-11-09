/** Check retained Sources activation/reconnection against real read APIs in the existing Linux devbox.
 * Inputs: SOURCES_DIST and private output directory, existing machine credentials.
 * Outputs: browser receipt and screenshots. Effects: GET requests, local form draft, navigation and audit-proxy disconnect.
 * Never changes server records or injects fabricated backend responses. A missed external mutation remains a separate gate.
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { resolve, join } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";
import { Page, snapshotServer, launchChrome, readCredentials, tokenGetter, observed, button, fieldByLabel } from "./sources-membership.mjs";

/** Poll actual proxy observations with a bounded deadline; return no synthetic event or response. */
async function waitFor(check, label) {
  const deadline = Date.now() + 45000;
  while (Date.now() < deadline) { if (check()) return; await sleep(200); }
  throw new Error(label);
}

/** Fail this exact browser assertion without substituting expected state. */
function requireValue(condition, label) { if (!condition) throw new Error(label); }

/** Exercise the real retained panel and stream; unavailable membership proofs are explicitly blocked. */
async function main() {
  requireValue(process.platform === "linux" && process.env.SOURCES_DIST, "existing_linux_candidate_required");
  process.env.SOURCES_READ_ONLY = "1";
  const out = resolve(process.argv[2]); mkdirSync(out, { recursive: true, mode: 0o700 });
  const report = { started: new Date().toISOString(), snapshot: process.env.SOURCES_DIST, checks: [] };
  let server, chrome, page;
  const check = async (name, run) => {
    try { report.checks.push({ name, status: "pass", details: await run() }); }
    catch (error) { report.checks.push({ name, status: "fail", error: error.message }); }
  };
  const reads = () => ({
    studio: observed.filter(r => r.path === "/api/studio/api/containers" && r.status === 200).length,
    catalog: observed.filter(r => r.path === "/api/unit-catalog" && r.status === 200).length,
    streams: observed.filter(r => r.path === "/api/live" && r.status === 200).length,
  });
  try {
    const token = tokenGetter(readCredentials());
    server = await snapshotServer(process.env.SOURCES_DIST, token);
    chrome = await launchChrome(); page = new Page(chrome.port, token, out); await page.open();
    // Observe native instances without replacing their network behavior or events.
    await page.cdp.send("Page.addScriptToEvaluateOnNewDocument", { source: `(() => {
      const NativeEventSource = window.EventSource;
      window.sourcesAuditStreams = [];
      window.EventSource = class extends NativeEventSource {
        constructor(...args) { super(...args); window.sourcesAuditStreams.push(this); }
      };
    })();` });
    const query = new URLSearchParams({ view: "units", source_mode: "intake", studio_root: "vault-v1/Evidence", studio_path: "Call data/SMS Backup & Restore Data" });
    await page.goto("/workspace?" + query);
    await page.waitFor("document.querySelector('[aria-label=\"Organize selection\"]')", "sources_missing");
    const catalog = await page.api("/api/unit-catalog");
    const units = Array.isArray(catalog) ? catalog : catalog.items ?? [];
    const selection = units.flatMap(unit => Object.values(unit.versions ?? {})).map(version => version.selection).find(pin => pin?.unit_id && pin?.version_id && pin?.occurrence_id);
    requireValue(selection, "existing_catalog_source_pin_unavailable");
    query.set("context_unit", selection.unit_id); query.set("version", selection.version_id); query.set("occurrence", selection.occurrence_id);
    if (selection.generation_id) query.set("generation", selection.generation_id);
    await page.goto("/workspace?" + query);
    await page.waitFor("document.querySelector('[aria-label=\"Organize selection\"]')", "pinned_sources_missing");
    report.selectedSource = selection;
    await waitFor(() => { const r = reads(); return r.studio > 0 && r.catalog > 0 && r.streams > 0; }, "initial_real_reads_or_stream_missing");
    // Enter a local, unsaved container-name draft. Never click Create/Stage/Accept.
    await page.eval(`(() => { const el = ${fieldByLabel("New container name")}; if (!el) throw Error('name_field_missing'); Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, 'Sources return check - unsaved'); el.dispatchEvent(new Event('input', { bubbles: true })); })()`);
    await page.waitFor(`(${fieldByLabel("New container name")})?.value === 'Sources return check - unsaved'`, "draft_input_missing");
    const retained = await page.eval(`(() => { window.sourcesAuditPanel = document.querySelector('[aria-label="Organize selection"]'); return { params: ['context_unit','occurrence','version','generation','studio_root','studio_path','studio_file'].map(k => [k,new URLSearchParams(location.search).get(k)]), storage: ['propria.sources.assembly.v1','propria.sources.staged-command.v1','propria.sources.pending-command.v1'].map(k => [k,sessionStorage.getItem(k)]) }; })()`);
    await sleep(1000);
    await check("retained-panel-hide-reopen-refresh", async () => {
      await page.clickElement(button("Back to all cards"));
      await page.waitFor("!document.querySelector('.pw-grid').hidden", "overview_missing");
      await page.waitFor("window.sourcesAuditStreams.length > 0 && window.sourcesAuditStreams.every(source => source.readyState === EventSource.CLOSED)", "hidden_sources_kept_native_stream_open");
      const closedNativeStreams = await page.eval("window.sourcesAuditStreams.length");
      const before = reads();
      await page.clickElement("document.querySelector('#pw-open-package')");
      await waitFor(() => { const r = reads(); return r.studio > before.studio && r.catalog > before.catalog && r.streams > before.streams; }, "activation_did_not_refresh_both_families");
      requireValue(await page.eval("window.sourcesAuditPanel === document.querySelector('[aria-label=\"Organize selection\"]')"), "sources_panel_remounted");
      requireValue(await page.eval(`(${fieldByLabel("New container name")})?.value === 'Sources return check - unsaved'`), "local_draft_lost");
      const after = await page.eval(`({ params: ['context_unit','occurrence','version','generation','studio_root','studio_path','studio_file'].map(k => [k,new URLSearchParams(location.search).get(k)]), storage: ['propria.sources.assembly.v1','propria.sources.staged-command.v1','propria.sources.pending-command.v1'].map(k => [k,sessionStorage.getItem(k)]) })`);
      requireValue(JSON.stringify(after) === JSON.stringify(retained), "source_or_command_storage_changed");
      await page.shot("sources-return-refresh");
      return { before, after: reads(), closedNativeStreams, samePanel: true, localNameDraftRetained: true, sourceParametersAndCommandStorageUnchanged: true, populatedMembershipDraft: false };
    });
    await sleep(1000);
    await check("real-stream-reconnect-refresh", async () => {
      const before = reads();
      requireValue(server.disconnectLive() > 0, "no_live_stream_to_disconnect");
      await waitFor(() => { const r = reads(); return r.streams > before.streams && r.studio > before.studio && r.catalog > before.catalog; }, "reconnect_did_not_refresh_both_families");
      requireValue(await page.eval(`(${fieldByLabel("New container name")})?.value === 'Sources return check - unsaved'`), "reconnect_lost_local_draft");
      return { before, after: reads(), realProxyStreamDropped: true };
    });
    await check("pending-file-does-not-lock-other-selections", async () => {
      process.env.SOURCES_HOLD_ENUMERATION = "1";
      const boxes = ".studio-browser__files tbody input[type=checkbox]";
      requireValue(await page.eval(`document.querySelectorAll(${JSON.stringify(boxes)}).length > 1`), "multiple_actual_files_required");
      await page.clickElement(`document.querySelector(${JSON.stringify(boxes)})`);
      await waitFor(() => page.heldRequests.length > 0, "selection_request_not_observed");
      await page.waitFor(`document.querySelector(${JSON.stringify(boxes)}).disabled`, "pending_file_not_marked_busy");
      requireValue(await page.eval(`[...document.querySelectorAll(${JSON.stringify(boxes)})].slice(1).every(input=>!input.disabled)`), "unrelated_checkboxes_locked");
      requireValue(await page.eval(`!(${fieldByLabel("New container name")}).disabled && !(${fieldByLabel("New container name")}).closest('fieldset').disabled`), "organization_pane_locked");
      requireValue(await page.eval(`(${button("Stage selection")}).disabled`), "stage_enabled_with_pending_observation");
      return { oneRealRequestHeldBeforeTransmission: true, unrelatedFileCheckboxesEnabled: true, organizationEditable: true, stageDisabled: true, backendObservationWritten: false };
    });
    report.checks.push({ name: "missed-external-record-update-and-populated-membership-draft", status: "blocked", reason: "Read-only candidate check does not mutate backend records. Deployed membership enumeration was unavailable; no fabricated membership/staged command was injected." });
    await check("no-application-writes", async () => {
      requireValue(observed.every(r => r.method === "GET"), "non_get_application_request");
      requireValue(page.counts.runtime_errors === 0, "browser_runtime_errors");
      return { observedApplicationWrites: 0, runtimeErrors: 0 };
    });
  } catch (error) {
    report.checks.push({ name: "setup", status: "fail", error: error.message });
    if (page) { report.dom = await page.eval("document.body.innerText.slice(0,12000)").catch(() => null); await page.shot("sources-refresh-failure").catch(() => {}); }
  } finally {
    if (page) { report.browser = page.counts; report.errors = page.errors; await page.close().catch(() => {}); }
    chrome?.proc.kill(); server?.closeAllConnections(); server?.close();
  }
  report.requests = observed; report.finished = new Date().toISOString();
  writeFileSync(join(out, "sources-live-refresh.json"), JSON.stringify(report, null, 2), { mode: 0o600 });
  console.log(JSON.stringify({ output: out, checks: report.checks }));
  process.exitCode = report.checks.some(c => c.status === "fail") ? 1 : 0;
}
await main();
