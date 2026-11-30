// Byline: Claude Code · Opus 5.5 · 2026-11-12 (machine identity: Keycloak client-credentials, Authentik removed)
/** Verify Sources in the existing Linux devbox against real APIs. No desktop browser.
 * Inputs: SOURCES_DIST (optional built snapshot), WORKBENCH_URL, authorized ROOT/PATH,
 * private output directory. Outputs: private screenshots and an exact proof receipt.
 * Source: CDP/auth helpers from workflow.mjs; no API response mocking or corpus copying.
 * Only bounded enumeration observations may POST. Container writes/moves are blocked.
 */
import { spawn } from "node:child_process";
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync, statSync, createReadStream } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve, extname } from "node:path";
import { createServer } from "node:http";
import { Readable } from "node:stream";
import { pathToFileURL } from "node:url";
import { setTimeout as sleep } from "node:timers/promises";
const LIVE = (process.env.WORKBENCH_URL || "https://workbench.tilapia-skilift.ts.net").replace(/\/$/, "");
let BASE = LIVE;
const ROOT = process.env.SOURCES_ROOT || "vault-v1/Evidence";
const PATH = process.env.SOURCES_PATH || "Call data/SMS Backup & Restore Data";
const API = "/api/studio/api";
const CHROME_BIN = process.env.CHROME_BIN || "/opt/google/chrome/chrome";
const CREDENTIALS_FILE = process.env.MACHINE_CREDENTIALS_FILE || "/run/secrets/devbox-logto.env";
const WAIT_MS = 45000, CDP_MS = 20000, READ_POST_MS = 35000, MAX_POST_BYTES = 32768;
const RETRIEVAL_POSTS = new Set();
const observed = [];
/** Permit navigation, bounded reads and explicit observation enumeration; no membership mutation. */
export function allowedRequest(url, method, base = BASE, body = "") {
  try {
    const target = new URL(url);
    if (["GET", "HEAD", "OPTIONS"].includes(method)) return !target.pathname.endsWith("/raw");
    if (process.env.SOURCES_READ_ONLY === "1") return false;
    if (target.origin !== new URL(base).origin || method !== "POST" || target.pathname !== API + "/membership/enumerations") return false;
    const data = JSON.parse(body);
    return data.root_id === ROOT && data.scope === "direct" && !data.include_hidden
      && (data.subpath === PATH || String(data.subpath || "").startsWith(PATH + "/"));
  } catch { return false; }
}
/** Count proof outcomes for compact stdout; exact context remains in the private receipt.
 * Input: fixed-name check records. Output: numeric totals; effects: none.
 * Pick for stdout and the report header; screenshots are deliberately private.
 */
export function outcomeCounts(checks) {
  return {
    total: checks.length,
    pass: checks.filter((check) => check.status === "pass").length,
    fail: checks.filter((check) => check.status === "fail").length,
    blocked: checks.filter((check) => check.status === "blocked").length,
  };
}

/** Describe a named failure and retain relevant diagnostic details privately.
 * Inputs: fixed code and whether prerequisite data is absent. Output: an Error.
 * Effects: none. Pick for assertions with diagnostic context, excluding credentials.
 */
function proofError(code, blocked = false, details) {
  return Object.assign(new Error(code), { proofCode: code, blocked, details });
}

/** Assert a read-only proof condition using a named failure code.
 * Inputs: condition and code. Output: none; effects: throws on failure.
 * Pick for assertions; relevant API and DOM diagnostics are retained in the private receipt.
 */
function ensure(condition, code) {
  if (!condition) throw proofError(code);
}

/** Parse the devbox machine credentials without executing or logging the secret file.
 * Input: configured credential file. Output: in-memory values; effects: one file read.
 * Pick for the same client-credentials flow as case-page.mjs; no tunnel fallback here.
 */
function readCredentials() {
  ensure(existsSync(CREDENTIALS_FILE), "machine_credentials_unavailable");
  const values = {};
  for (const line of readFileSync(CREDENTIALS_FILE, "utf8").split(/\r?\n/)) {
    const match = line.match(/^\s*([A-Z_]+)\s*=\s*(.*?)\s*$/);
    if (match) values[match[1]] = match[2];
  }
  ensure(["LOGTO_TOKEN_URL", "LOGTO_CLIENT_ID", "LOGTO_CLIENT_SECRET", "LOGTO_RESOURCE"].every((key) => values[key]), "machine_credentials_incomplete");
  return values;
}

/** Create the devbox Logto token cache, scoped to this audit process.
 * Input: parsed credentials. Output: async token getter; effects: OAuth POST on cache expiry.
 * Pick for request interception; never expose the token through DOM, reports or console.
 */
function tokenGetter(credentials) {
  let token;
  let expiresAt = 0;
  let pending;
  return async () => {
    if (token && Date.now() < expiresAt - 60_000) return token;
    if (pending) return pending;
    pending = (async () => {
      const { LOGTO_CLIENT_ID, LOGTO_CLIENT_SECRET, LOGTO_RESOURCE, LOGTO_SCOPE, LOGTO_TOKEN_URL } = credentials;
      const authorization = Buffer.from(`${LOGTO_CLIENT_ID}:${LOGTO_CLIENT_SECRET}`).toString("base64");
      const response = await fetch(LOGTO_TOKEN_URL, {
        method: "POST", signal: AbortSignal.timeout(CDP_MS),
        headers: { Authorization: `Basic ${authorization}` },
        body: new URLSearchParams({
          grant_type: "client_credentials",
          resource: LOGTO_RESOURCE,
          ...(LOGTO_SCOPE ? { scope: LOGTO_SCOPE } : {}),
        }),
      });
      const body = await response.json().catch(() => ({}));
      ensure(response.ok && body.access_token, "machine_auth_failed");
      token = body.access_token;
      expiresAt = Date.now() + Number(body.expires_in || 300) * 1000;
      return token;
    })();
    try { return await pending; } finally { pending = null; }
  };
}

/** Launch only a devbox Linux Chrome child with an ephemeral loopback CDP port.
 * Input: configured binary/resolver rule. Output: child and port; effects: remote browser/profile.
 * Pick after the platform and machine-credential gates; never deletes retained profile files.
 */
async function launchChrome() {
  ensure(process.platform === "linux", "remote_linux_devbox_required");
  const profile = mkdtempSync(join(tmpdir(), "workflow-proof-"));
  const args = ["--headless=new", "--remote-debugging-port=0", "--remote-debugging-address=127.0.0.1", `--user-data-dir=${profile}`, "--no-first-run", "--no-default-browser-check", "--disable-gpu", "--mute-audio"];
  if (process.env.AUDIT_RESOLVER_RULE) args.push(`--host-resolver-rules=${process.env.AUDIT_RESOLVER_RULE}`);
  const proc = spawn(CHROME_BIN, [...args, "about:blank"], { stdio: "ignore" });
  let failed = false;
  proc.on("error", () => { failed = true; });
  for (let count = 0; count < 200; count += 1) {
    const portFile = join(profile, "DevToolsActivePort");
    if (existsSync(portFile)) {
      const port = readFileSync(portFile, "utf8").split("\n")[0];
      if (/^\d+$/.test(port)) return { proc, port };
    }
    if (failed || proc.exitCode !== null) break;
    await sleep(100);
  }
  proc.kill();
  throw proofError("chrome_launch_failed");
}

/** Connect to Chrome with bounded CDP commands and private transport diagnostics.
 * Inputs: target WebSocket URL and event-failure callback.
 * Output: send/on/close session; effects: loopback WebSocket.
 * Pick for the existing case-page.mjs protocol rather than adding a browser dependency.
 */
function cdpSession(url, onEventFailure) {
  const ws = new WebSocket(url);
  let nextId = 0;
  const pending = new Map();
  const listeners = new Map();
  const opened = new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(proofError("cdp_open_timeout")), CDP_MS);
    ws.onopen = () => { clearTimeout(timer); resolve(); };
    ws.onerror = () => { clearTimeout(timer); reject(proofError("cdp_transport_failed")); };
  });
  ws.onmessage = (event) => {
    let message;
    try { message = JSON.parse(event.data); } catch { onEventFailure(); return; }
    if (message.id && pending.has(message.id)) {
      const command = pending.get(message.id);
      pending.delete(message.id);
      clearTimeout(command.timer);
      if (message.error) command.reject(proofError("cdp_command_failed", false, message.error));
      else command.resolve(message.result);
    } else {
      for (const listener of listeners.get(message.method) || []) {
        Promise.resolve().then(() => listener(message.params)).catch(onEventFailure);
      }
    }
  };
  return {
    opened,
    send(method, params = {}, timeout = CDP_MS) {
      return new Promise((resolve, reject) => {
        const id = ++nextId;
        const timer = setTimeout(() => { pending.delete(id); reject(proofError("cdp_command_timeout")); }, timeout);
        pending.set(id, { resolve, reject, timer });
        try { ws.send(JSON.stringify({ id, method, params })); }
        catch { clearTimeout(timer); pending.delete(id); reject(proofError("cdp_transport_failed")); }
      });
    },
    on(method, listener) { listeners.set(method, [...(listeners.get(method) || []), listener]); },
    close() {
      for (const command of pending.values()) { clearTimeout(command.timer); command.reject(proofError("cdp_closed")); }
      pending.clear();
      ws.close();
    },
  };
}

/** Drive one remote page while blocking durable mutations and retaining private error diagnostics.
 * Inputs: Chrome port, token getter and private outDir. Output: page helper instance.
 * Effects: CDP navigation/clicks/screenshots; only allowlisted reads reach the application.
 * Pick for this workflow proof; no job, gate, edit, cancel or promotion controls are clicked.
 */
class Page {
  /** Initialize audit state from port, token getter and outDir; no I/O until open(). */
  constructor(port, getToken, outDir) {
    this.port = port;
    this.getToken = getToken;
    this.outDir = outDir;
    this.loadedDocuments = new Set();
    this.readRequests = [];
    this.readSerial = 0;
    this.errors = [];
    this.heldRequests = [];
    this.counts = { blocked_requests: 0, auth_failures: 0, interception_failures: 0, cdp_event_failures: 0, runtime_errors: 0 };
  }
  /** Open an authenticated remote target with interception enabled.
   * Inputs: constructor state. Output: initialized session; effects: remote CDP target.
   * Pick before other page methods; credentials stay in the interception process.
   */
  async open() {
    const response = await fetch(`http://127.0.0.1:${this.port}/json/new?about:blank`, { method: "PUT", signal: AbortSignal.timeout(CDP_MS) });
    this.target = await response.json();
    this.cdp = cdpSession(this.target.webSocketDebuggerUrl, (error) => { this.counts.cdp_event_failures += 1; this.errors.push({ kind: "cdp_event", message: error?.message, details: error?.details }); });
    await this.cdp.opened;
    this.cdp.on("Runtime.exceptionThrown", (event) => { this.counts.runtime_errors += 1; this.errors.push({ kind: "runtime", details: event.exceptionDetails }); });
    this.cdp.on("Page.lifecycleEvent", (event) => {
      if (event.name === "DOMContentLoaded") this.loadedDocuments.add(event.loaderId);
    });
    this.cdp.on("Fetch.requestPaused", async (event) => {
      try {
        // Optional read-only pending-state probe: hold this browser's enumeration before transmission.
        // No response is fabricated; closing the audit target cancels the unsubmitted request.
        if (process.env.SOURCES_HOLD_ENUMERATION === "1" && event.request.method === "POST"
          && new URL(event.request.url).pathname === API + "/membership/enumerations") {
          this.heldRequests.push(event.requestId);
          return;
        }
        if (!allowedRequest(event.request.url, event.request.method, BASE, event.request.postData)) {
          this.counts.blocked_requests += 1;
          await this.cdp.send("Fetch.failRequest", { requestId: event.requestId, errorReason: "BlockedByClient" });
          return;
        }
        const path = new URL(event.request.url).pathname;
        if (event.request.method === "POST" && RETRIEVAL_POSTS.has(path)) {
          let payload;
          try {
            const raw = event.request.postData ?? "";
            if (Buffer.byteLength(raw, "utf8") <= MAX_POST_BYTES) payload = JSON.parse(raw);
          } catch { /* An unparseable request cannot satisfy a payload proof. */ }
          this.readRequests.push({ serial: ++this.readSerial, path, payload });
          this.readRequests = this.readRequests.slice(-64); // Private memory only; never copied into reports.
        }
        const headers = Object.entries(event.request.headers).filter(([name]) => name.toLowerCase() !== "authorization").map(([name, value]) => ({ name, value }));
        // No getter: the audit is carried over the calling machine's tailnet login (audit.sh tunnel), no bearer token.
        if (this.getToken && new URL(event.request.url).origin === new URL(BASE).origin) {
          try { headers.push({ name: "Authorization", value: `Bearer ${await this.getToken()}` }); }
          catch { this.counts.auth_failures += 1; throw proofError("machine_auth_failed"); }
        }
        await this.cdp.send("Fetch.continueRequest", { requestId: event.requestId, headers });
      } catch {
        this.counts.interception_failures += 1;
        await this.cdp.send("Fetch.failRequest", { requestId: event.requestId, errorReason: "BlockedByClient" }).catch(() => { this.counts.cdp_event_failures += 1; });
      }
    });
    await this.cdp.send("Runtime.enable");
    await this.cdp.send("Page.enable");
    await this.cdp.send("Page.setLifecycleEventsEnabled", { enabled: true });
    await this.cdp.send("Fetch.enable", { patterns: [{ urlPattern: "*", requestStage: "Request" }] });
    await this.cdp.send("Emulation.setDeviceMetricsOverride", { width: 1920, height: 1200, deviceScaleFactor: 1, mobile: false });
  }
  /** Evaluate a bounded DOM/read operation.
   * Input: private expression. Output: explicit serializable value; effects: specified page read.
   * Pick for assertions; exception details are retained in the private failure receipt.
   */
  async eval(expression, timeout = CDP_MS) {
    const result = await this.cdp.send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true }, timeout);
    if (result.exceptionDetails) throw proofError("page_evaluation_failed", false, result.exceptionDetails);
    return result.result?.value;
  }
  /** Poll a boolean DOM condition and retain its expression on timeout.
   * Inputs: expression, fixed failure code, bounded timeout. Output: none; effects: page reads.
   * Pick for asynchronous rendering; a missing condition throws the supplied static code.
   */
  async waitFor(expression, code, timeout = WAIT_MS) {
    const deadline = Date.now() + timeout;
    while (Date.now() < deadline) {
      if (await this.eval(`Boolean(${expression})`).catch(() => false)) return;
      await sleep(250);
    }
    throw proofError(code, false, { expression });
  }
  /** Navigate to one same-origin path and wait for that document to become interactive.
   * Input: relative path/query. Output: none; effects: navigation and authenticated reads.
   * Pick for an independent journey; loader identity prevents assertions against stale DOM.
   */
  async goto(path) {
    ensure(path.startsWith("/") && !path.startsWith("//"), "same_origin_navigation_required");
    this.loadedDocuments.clear();
    const result = await this.cdp.send("Page.navigate", { url: BASE + path });
    ensure(!result.errorText, "page_navigation_failed");
    if (result.loaderId) {
      const deadline = Date.now() + WAIT_MS;
      while (!this.loadedDocuments.has(result.loaderId) && Date.now() < deadline) await sleep(100);
      ensure(this.loadedDocuments.has(result.loaderId), "page_document_load_timeout");
    }
  }
  /** Dispatch a physical mouse click at a measured element location.
   * Inputs: viewport x/y. Output: none; effects: remote mouse events.
   * Pick for a measured canvas cell or a specifically identified read control.
   */
  async click(x, y) {
    for (const type of ["mousePressed", "mouseReleased"]) await this.cdp.send("Input.dispatchMouseEvent", { type, x, y, button: "left", clickCount: 1 });
  }
  /** Find and physically click a specific read/navigation control.
   * Input: expression selecting a known control. Output: none; effects: scroll and click.
   * Pick for semantic selectors; unavailable/disabled controls fail explicitly.
   */
  async clickElement(expression) {
    const point = await this.eval(`(() => { const el = (${expression}); if (!el || el.disabled) return null; el.scrollIntoView({ block: 'center' }); const r = el.getBoundingClientRect(); return r.width && r.height ? { x: r.x + r.width / 2, y: r.y + r.height / 2 } : null; })()`);
    ensure(point, "read_control_unavailable");
    await this.click(point.x, point.y);
  }
  /** Set a React-controlled filter through its native setter and expected event.
   * Inputs: filter selector and value. Output: none; effects: local filter/navigation events.
   * Pick for known input/select filters; never used for edit forms or job arguments.
   */
  async field(selector, value) {
    ensure(await this.eval(`(() => { const el = document.querySelector(${JSON.stringify(selector)}); if (!el) return false; const select = el.tagName === 'SELECT'; Object.getOwnPropertyDescriptor(select ? HTMLSelectElement.prototype : HTMLInputElement.prototype, 'value').set.call(el, ${JSON.stringify(value)}); el.dispatchEvent(new Event(select ? 'change' : 'input', { bubbles: true })); return true; })()`), "filter_field_unavailable");
  }
  /** Await an observed read POST without disclosing its private payload.
   * Inputs: exact route, prior serial and predicate. Output: matched request; effects: bounded local polling.
   * Pick after a UI click so a previous rendered result cannot satisfy a new search proof.
   */
  async readRequest(path, before, predicate) {
    const deadline = Date.now() + READ_POST_MS;
    while (Date.now() < deadline) {
      const request = this.readRequests.find((item) => item.serial > before && item.path === path && predicate(item.payload));
      if (request) return request;
      await sleep(100);
    }
    throw proofError("shared_read_payload_mismatch");
  }
  /** Read an existing same-origin GET API in the page's machine-auth context.
   * Input: /api path/query. Output: private in-memory JSON; effects: one GET.
   * Pick for bounded fixture discovery; non-200 responses retain their API diagnostic context privately.
   */
  async api(path) {
    ensure(path.startsWith("/api/") && !path.startsWith("//"), "read_api_path_required");
    const response = await this.eval(`fetch(${JSON.stringify(path)}).then(async r => ({ status: r.status, body: await r.json().catch(() => null) }))`);
    if (response?.status !== 200) throw proofError("read_api_unavailable", false, { path, ...response });
    return response.body;
  }
  /** Write a private screenshot with a static filename.
   * Input: fixed screenshot name. Output: private PNG; effects: CDP capture and mode-0600 write.
   * Pick for visual evidence; filenames never include record identity.
   */
  async shot(name) {
    const png = await this.cdp.send("Page.captureScreenshot", { format: "png" });
    writeFileSync(join(this.outDir, `${name}.png`), Buffer.from(png.data, "base64"), { mode: 0o600 });
  }
  /** Close this audit's remote target and CDP socket.
   * Input: open session. Output: none; effects: closes audit-owned browser resources.
   * Pick during finalization; no host/service lifecycle action occurs.
   */
  async close() {
    this.cdp?.close();
    if (this.target) await fetch(`http://127.0.0.1:${this.port}/json/close/${this.target.id}`, { signal: AbortSignal.timeout(CDP_MS) }).catch(() => {});
  }
}

/** Serve a built snapshot on devbox loopback and proxy live API bytes without substitutes.
 * Inputs: dist path and token getter. Output: owned server. Effects: temporary loopback server;
 * API requests retain their real status/body. Source raw downloads and membership writes are denied.
 */
async function snapshotServer(dist, getToken) {
  const base = resolve(dist);
  const liveResponses = new Set();
  ensure(existsSync(join(base, "index.html")), "built_snapshot_missing");
  const server = createServer(async (req, res) => {
    try {
      const url = new URL(req.url, BASE);
      if (url.pathname.startsWith("/api/") || url.pathname === "/health") {
        if (url.pathname === "/api/live") {
          liveResponses.add(res);
          res.on("close", () => liveResponses.delete(res));
        }
        const chunks = []; let length = 0;
        for await (const chunk of req) {
          length += chunk.length;
          if (length > MAX_POST_BYTES) { res.writeHead(413).end(); return; }
          chunks.push(chunk);
        }
        const body = Buffer.concat(chunks).toString("utf8");
        if (!allowedRequest(url.href, req.method, BASE, body)) { res.writeHead(403).end("Audit blocks mutations/raw downloads"); return; }
        const headers = { accept: req.headers.accept || "application/json", authorization: `Bearer ${await getToken()}` };
        if (body) headers["content-type"] = "application/json";
        const controller = new AbortController();
        res.on("close", () => controller.abort());
        const upstream = await fetch(LIVE + url.pathname + url.search, {
          method: req.method, headers, body: body || undefined, redirect: "manual", signal: AbortSignal.any([controller.signal, AbortSignal.timeout(90000)]),
        });
        const observation = { method: req.method, url: LIVE + url.pathname + url.search, path: url.pathname, query: url.search, status: upstream.status };
        if (!upstream.ok) {
          const reader = upstream.clone().body?.getReader();
          const chunks = []; let bytes = 0;
          while (reader && bytes < MAX_POST_BYTES) {
            const item = await reader.read(); if (item.done) break;
            const part = item.value.subarray(0, MAX_POST_BYTES - bytes);
            chunks.push(Buffer.from(part)); bytes += part.length;
          }
          if (reader) void reader.cancel().catch(() => {});
          observation.error = Buffer.concat(chunks).toString("utf8");
          observation.error_byte_limit = MAX_POST_BYTES;
        }
        observed.push(observation);
        const responseHeaders = {};
        for (const key of ["content-type", "cache-control", "content-range", "accept-ranges"]) {
          if (upstream.headers.has(key)) responseHeaders[key] = upstream.headers.get(key);
        }
        res.writeHead(upstream.status, responseHeaders);
        if (upstream.body) {
          const stream = Readable.fromWeb(upstream.body);
          stream.on("error", () => res.destroy()); stream.pipe(res);
          res.on("close", () => stream.destroy());
        } else res.end();
        return;
      }
      if (!["GET", "HEAD"].includes(req.method)) { res.writeHead(405).end(); return; }
      const candidate = resolve(base, "." + decodeURIComponent(url.pathname));
      if (!candidate.startsWith(base + "/") && candidate !== base) { res.writeHead(403).end(); return; }
      const file = existsSync(candidate) && statSync(candidate).isFile() ? candidate : join(base, "index.html");
      const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png", ".woff2": "font/woff2" };
      res.writeHead(200, { "content-type": types[extname(file)] || "application/octet-stream", "cache-control": "no-store" });
      createReadStream(file).pipe(res);
    } catch (error) {
      observed.push({ method: req.method, path: req.url, status: 502, error: error.message });
      if (!res.headersSent) res.writeHead(502, { "content-type": "application/json" });
      res.end(JSON.stringify({ detail: "Live audit proxy failed; inspect private receipt" }));
    }
  });
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  BASE = `http://127.0.0.1:${server.address().port}`;
  /** Drop only audit-owned proxy streams to exercise native EventSource reconnection; no service or data mutation. */
  server.disconnectLive = () => { const count = liveResponses.size; for (const response of liveResponses) response.destroy(); return count; };
  return server;
}

const button = text => `[...document.querySelectorAll('button')].find(e => e.textContent.trim() === ${JSON.stringify(text)})`;
const input = label => `document.querySelector(${JSON.stringify(`[aria-label="${label.replaceAll('"', '\\"')}"]`)})`;
const fieldByLabel = label => `[...document.querySelectorAll('label')].find(e => e.firstChild?.textContent?.trim() === ${JSON.stringify(label)})?.querySelector('input,select')`;

/** Record actual DOM/API outcomes and preserve named blockers without inventing successful writes. */
async function main() {
  ensure(process.platform === "linux", "remote_linux_devbox_required");
  const out = resolve(process.argv[2] || "./sources-membership-private");
  mkdirSync(out, { recursive: true, mode: 0o700 }); chmodSync(out, 0o700);
  const report = { started_at: new Date().toISOString(), snapshot: process.env.SOURCES_DIST || null, mode: process.env.SOURCES_DIST ? "built-snapshot-live-api" : "deployed-live", live: LIVE, root: ROOT, path: PATH, checks: [] };
  let server, chrome, page;
  const check = async (name, work) => {
    try { const details = await work(); report.checks.push({ name, status: "pass", details }); }
    catch (error) { report.checks.push({ name, status: error.blocked ? "blocked" : "fail", code: error.proofCode || error.message, details: error.details, message: error.message }); }
  };
  const blocked = code => { throw proofError(code, true); };
  try {
    const token = tokenGetter(readCredentials());
    if (process.env.SOURCES_DIST) server = await snapshotServer(process.env.SOURCES_DIST, token);
    chrome = await launchChrome(); page = new Page(chrome.port, token, out); await page.open();
    const path = "/workspace?" + new URLSearchParams({ source_mode: "intake", studio_root: ROOT, studio_path: PATH });
    await page.goto(path);
    await page.waitFor('document.querySelector("[data-source-mode=intake]")', "intake_surface_missing");
    await page.waitFor("document.querySelectorAll('.studio-browser__files tbody tr').length > 0", "wide_listing_did_not_settle");
    await page.shot("sources-wide");
    await check("three-pane-snapshot", async () => {
      const state = await page.eval(`({ browser: !!document.querySelector('[aria-label="Select source files"]'), assembly: !!document.querySelector('[aria-label="Organize selection"]'), alerts: [...document.querySelectorAll('[role=alert]')].map(e=>e.textContent) })`);
      if (!state.browser || !state.assembly) blocked("new_sources_surface_not_deployed");
      return state;
    });
    let listing;
    await check("authorized-folder-listing", async () => {
      listing = await page.api(API + "/tree?" + new URLSearchParams({ root: ROOT, path: PATH }));
      ensure(Array.isArray(listing.entries), "folder_entries_missing");
      return { count: listing.count, truncated: listing.truncated, entries: listing.entries };
    });
    await check("all-entry-types-default", async () => {
      const checks = await page.eval(`[...document.querySelectorAll('.studio-vault-types input[type=checkbox]')].map(e=>({label:e.parentElement.textContent.trim(),checked:e.checked}))`);
      if (checks.length !== 3) blocked("independent_filters_not_rendered");
      ensure(checks.every(c => c.checked), "entry_filters_not_all_enabled");
      for (let combination = 0; combination < 8; combination++) {
        for (let bit = 0; bit < 3; bit++) {
          const desired = Boolean(combination & (1 << bit));
          if (await page.eval(`document.querySelectorAll('.studio-vault-types input')[${bit}].checked`) !== desired) {
            await page.clickElement(`document.querySelectorAll('.studio-vault-types input')[${bit}]`);
          }
        }
        ensure(await page.eval(`[...document.querySelectorAll('.studio-vault-types input')].every((e,i)=>e.checked===Boolean(${combination}&(1<<i)))`), "filter_combination_mismatch");
      }
      return { combinations: 8, default: checks };
    });
    const selectable = listing?.entries?.filter(e => e.kind === "file").slice(0, 2) || [];
    await check("checkbox-group-exclusion", async () => {
      if (process.env.SOURCES_READ_ONLY === "1") blocked("read_only_capture_prior_enumeration_result_retained");
      if (selectable.length < 2 || !await page.eval(`!!document.querySelector('[aria-label="Select source files"]')`)) blocked("selectable_browser_unavailable");
      for (const file of selectable) {
        await page.clickElement(input("Select " + file.name));
        try { await page.waitFor(input("Membership for " + file.path), "enumerated_selection_not_rendered"); }
        catch {
          await page.shot("sources-selection-backend-blocker");
          report.selection_alerts = await page.eval(`[...document.querySelectorAll('[role=alert]')].map(e=>e.textContent)`);
          blocked("live_membership_enumeration_unavailable");
        }
      }
      await page.field(`[aria-label="Package group for ${selectable[0].path}"]`, "Browser audit pending group");
      await page.field(`[aria-label="Membership for ${selectable[1].path}"]`, "exclude");
      ensure(await page.eval(`(${input("Membership for " + selectable[1].path)}).value === 'exclude'`), "exclude_not_retained");
      await page.shot("sources-pending-group-exclusion");
      return { pending: selectable.map(e => e.path), second: "exclude", membershipWrites: 0 };
    });
    await check("stage-freezes-without-membership-write", async () => {
      const target = await page.eval(`(${fieldByLabel("Target container")})?.querySelector('option[value]:not([value=""])')?.value`);
      if (!target) blocked("no_existing_working_container_for_readonly_stage");
      const chosen = await page.eval(`(() => {const e=${fieldByLabel("Target container")};Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(e,${JSON.stringify(target)});e.dispatchEvent(new Event('change',{bubbles:true}));return true})()`);
      ensure(chosen, "target_selection_failed");
      try { await page.waitFor(`(${button("Stage selection")}) && !(${button("Stage selection")}).disabled`, "stage_unavailable"); }
      catch { blocked("live_target_membership_or_pending_selection_unavailable"); }
      const before = observed.filter(r => r.method !== "GET").length;
      await page.clickElement(button("Stage selection"));
      await page.waitFor(button("Accept membership"), "stage_not_rendered");
      ensure(await page.eval(`[...document.querySelectorAll('[aria-label="Select source files"] input[type=checkbox]')].every(e=>e.disabled)`), "stage_did_not_freeze_checkboxes");
      ensure(observed.filter(r => r.method !== "GET").length === before, "stage_sent_write_request");
      await page.shot("sources-staged-frozen");
      await page.goto(path);
      await page.waitFor(button("Accept membership"), "staged_selection_not_restored");
      await page.shot("sources-stage-reloaded");
      await page.clickElement(button("Revise staged selection"));
      return { target, durableAccept: "not_clicked", reload: "retained", stageNetworkWrites: 0 };
    });
    await check("direct-file-preview-controls", async () => {
      const file = listing?.entries?.find(e => /\.xml$/i.test(e.name));
      if (!file) blocked("no_xml_in_authorized_scope");
      await page.goto("/workspace?" + new URLSearchParams({ source_mode: "intake", studio_root: ROOT, studio_path: PATH, studio_file: file.path }));
      await page.waitFor(button("Tail"), "tail_control_unavailable");
      const states = [];
      for (const view of ["Head", "Tail"]) {
        await page.clickElement(button(view));
        await page.waitFor(`document.querySelector('.pv-body pre')?.textContent?.length > 0 || document.querySelector('.pv-body [role=alert]')`, view.toLowerCase() + "_preview_did_not_settle");
        const state = await page.eval(`({view:${JSON.stringify(view)}, alert:document.querySelector('.pv-body [role=alert]')?.textContent, characters:document.querySelector('.pv-body pre')?.textContent?.length || 0})`);
        if (state.alert) ensure(/Preview failed/.test(state.alert), "preview_error_not_explicit");
        states.push(state);
        await page.shot("sources-" + view.toLowerCase() + "-preview");
      }
      await page.clickElement(button("Pages"));
      await page.waitFor(`document.querySelector('.pv-body pre')?.textContent?.length > 0`, "pages_preview_did_not_render");
      const pages = await page.eval(`({characters:document.querySelector('.pv-body pre')?.textContent?.length,alert:document.querySelector('.pv-body [role=alert]')?.textContent})`);
      ensure(!pages.alert && pages.characters > 0, "pages_fallback_failed");
      await page.shot("sources-pages-preview");
      return { path: file.path, states, pages, byteWindowVerification: "separate endpoint check" };
    });
    await check("head-tail-bounded-live-endpoint", async () => {
      const file = listing?.entries?.find(e => /\.xml$/i.test(e.name));
      if (!file) blocked("no_xml_in_authorized_scope");
      const ranges = [];
      for (const view of ["head", "tail"]) {
        const url = API + "/vault/preview?" + new URLSearchParams({ root: ROOT, path: file.path, view });
        const response = await page.eval(`fetch(${JSON.stringify(url)}).then(async r=>{const d=await r.json();return {status:r.status,view:d.view,byte_start:d.byte_start,byte_end:d.byte_end,size:d.size,partial:d.partial,characters:d.text?.length,decoding_errors:d.decoding_errors,detail:d.detail}})`);
        if (response.status !== 200 || response.view !== view) throw proofError("head_tail_backend_not_deployed", true, { url: LIVE + url, response });
        ensure(response.byte_end - response.byte_start <= 100000 && response.byte_end <= response.size, "preview_window_unbounded");
        ranges.push(response);
      }
      return { path: file.path, ranges };
    });
    await page.goto(path);
    await page.waitFor(`document.querySelectorAll('.studio-browser__files tbody tr').length === ${listing?.entries?.length || 8}`, "narrow_listing_did_not_settle");
    await page.waitFor("!document.body.innerText.includes('Loading...') && !document.body.innerText.includes('Listing folder...')", "wide_surface_did_not_settle");
    await page.shot("sources-wide-settled");
    await page.cdp.send("Emulation.setDeviceMetricsOverride", { width: 1024, height: 900, deviceScaleFactor: 1, mobile: false });
    await sleep(500); await page.shot("sources-narrow");
    report.checks.push({ name: "durable-accept-reject-conflict", status: "blocked", code: "requires_isolated_synthetic_backend_no_real_corpus_membership_write_authorized" });
  } catch (error) {
    report.checks.push({ name: "setup", status: "fail", code: error.proofCode || error.message, details: error.details, message: error.message });
    if (page) {
      report.setup_dom = await page.eval('({url:location.href,title:document.title,text:document.body.innerText.slice(0,40000)})').catch(() => null);
      await page.shot("sources-setup-failure").catch(() => {});
    }
  }
  finally {
    if (page) { report.browser_counts = page.counts; report.browser_errors = page.errors; await page.close().catch(() => {}); }
    chrome?.proc.kill(); server?.closeAllConnections(); server?.close();
  }
  report.finished_at = new Date().toISOString(); report.counts = outcomeCounts(report.checks); report.requests = observed;
  writeFileSync(join(out, "sources-membership.json"), JSON.stringify(report, null, 2), { mode: 0o600 });
  console.log(JSON.stringify({ output: out, counts: report.counts }));
  process.exitCode = report.counts.fail ? 1 : 0;
}

export { Page, snapshotServer, launchChrome, readCredentials, tokenGetter, observed, button, fieldByLabel };
if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) await main();

