// Byline: Codex · GPT-6 · 2026-10-28. PREPARED ONLY; execution requires a fresh parent grant.
/** Exercise actual Sources/workspace/readers with synthetic same-origin HTTP responses.
 * Inputs: exact reviewed dist in cwd, authorized Linux runner with fixed Chrome binary.
 * Outputs: private screenshots, request/assertion/cleanup receipts and retained profile.
 * Effects: one loopback server and one owned browser child; no production service or case writes.
 * Pick for H06 modal/reader acceptance after matching build verification, not live backend acceptance.
 */
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { createHash } from 'node:crypto';
import { mkdir, mkdtemp, readFile, readdir, realpath, writeFile } from 'node:fs/promises';
import { extname, join, resolve, sep } from 'node:path';

const CHROME = '/opt/google/chrome/chrome';
const PRIVATE_ROOT = '/home/kasm-user/.private/wb-u02-h06-20261028';
const COMMAND_MS = 10_000, RUN_MS = 420_000, CLOSE_MS = 3_000, ABSENCE_MS = 6_000;
if (process.platform !== 'linux') throw Error('H06 requires a separately authorized Linux runner; never run on Windows');
const dist = await realpath(resolve('dist'));
await mkdir(PRIVATE_ROOT, { recursive: true, mode: 0o700 });
if (await realpath(PRIVATE_ROOT) !== PRIVATE_ROOT) throw Error('Private H06 root must not be a symlink');
const proof = await mkdtemp(join(PRIVATE_ROOT, 'attempt-'));
const profile = await mkdtemp(join(proof, 'chrome-'));
const args = ['--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
  '--disable-background-networking', '--disable-component-update', '--disable-sync',
  '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
  '--remote-debugging-pipe', `--user-data-dir=${profile}`, 'about:blank'];
const requests = [], results = [], blocked = [], browserErrors = [], limitations = [
  'Synthetic HTTP transport only; no production backend acceptance.',
  'PDF iframe DOM/URL/HTTP retention is checked; internal PDF plugin rendering and scroll require separate observation.',
  'Original/download URLs are inspected and fetched in the existing tab; new-tab and OS download UI are not exercised.',
  'Path-only decoded manifests and raw/decoded human-message readers remain separate acceptance gates.',
  'Route departure/Back/reload remains the existing source-navigation journey; this harness checks compact/full return and row reselection.',
];
const states = { inspection: false, provenance: false, runs: false, manifest: false };
const originalFailures = new Set();
const focusDiagnostics = [];
const browserInternalRequests = [];
let failureScreenshot = null, failureScreenshotBytes = null;
let browser, rootIdentity, server, session, origin, stopping = false, nextId = 1, buffer = Buffer.alloc(0);
let currentVersion = 'v1', navigation = 0, runError = null, cleanup = null, timer;
const pending = new Map();
const configuredTargets = new Map();
const navKey = 'sources-navigation-v1:' + JSON.stringify(['LIVE', 'synthetic-root', '', '']);
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const pause = ms => new Promise(done => setTimeout(done, ms));

/** Bound individual host-side observations without making receipt persistence a cleanup prerequisite. */
function bounded(promise, ms, label) {
  let timeout;
  return Promise.race([promise, new Promise((_, reject) => { timeout = setTimeout(() => reject(Error(`${label} timed out`)), ms); })])
    .finally(() => clearTimeout(timeout));
}

/** Read a Linux process identity; start ticks distinguish a reused PID without signalling it. */
async function identity(pid) {
  try {
    const stat = await readFile(`/proc/${pid}/stat`, 'utf8');
    const name = stat.slice(stat.indexOf('(') + 1, stat.lastIndexOf(')'));
    const fields = stat.slice(stat.lastIndexOf(')') + 2).trim().split(/\s+/);
    return { pid: Number(pid), parent: Number(fields[1]), start: fields[19],
      argv: /^(chrome|chromium)(?:_|$)/.test(name) ? (await readFile(`/proc/${pid}/cmdline`, 'utf8')).split('\0').filter(Boolean) : [] };
  } catch (error) { if (['ENOENT', 'ESRCH'].includes(error.code)) return null; throw error; }
}

/** Observe exact-profile processes and descendants; this census never grants permission to signal them. */
async function census() {
  const pids = (await readdir('/proc')).filter(value => /^\d+$/.test(value));
  if (pids.length > 8192) throw Error('Process census exceeded H06 bound');
  const rows = [];
  for (let offset = 0; offset < pids.length; offset += 32) rows.push(...await Promise.all(pids.slice(offset, offset + 32).map(identity)));
  return rows.filter(Boolean);
}

/** Verify the one returned child against the exact newly created H06 profile and arguments. */
function verifyOwnedBinding() {
  const expected = [CHROME, ...args];
  if (!/^\/home\/kasm-user\/\.private\/wb-u02-h06-20261028\/attempt-[A-Za-z0-9]{6}\/chrome-[A-Za-z0-9]{6}$/.test(profile)
    || browser?.spawnfile !== CHROME || browser.spawnargs.length !== expected.length
    || browser.spawnargs.some((arg, index) => arg !== expected[index])) throw Error('Owned H06 child binding differs');
}

/** Close/wait only the returned child, then prove exact-profile and observed descendant absence.
 * Inputs: closure-bound child/profile identity. Output: cleanup evidence. Effects: TERM/KILL to that child only.
 * Poll exact observed identities/profile for at most ABSENCE_MS after closure; census results never grant signal authority.
 * Pattern adapted from parent's browser-lifecycle-activity-v3; audit writes occur after this function.
 */
async function stopOwnedBrowser() {
  if (!browser) return { spawned: false, closed: true, profileRetained: true };
  verifyOwnedBinding();
  const ended = () => browser.exitCode !== null || browser.signalCode !== null;
  const observations = [];
  let before = [];
  try { before = await bounded(census(), 4000, 'pre-close census'); } catch (error) { observations.push(String(error)); }
  const ids = new Set(browser.pid ? [browser.pid] : []);
  for (let pass = 0; pass < 20; pass++) {
    const size = ids.size;
    for (const row of before) if (ids.has(row.parent) || row.argv.includes(`--user-data-dir=${profile}`)) ids.add(row.pid);
    if (size === ids.size) break;
  }
  const observed = before.filter(row => ids.has(row.pid)).map(({ pid, start }) => ({ pid, start }));
  const waitExit = () => new Promise(done => {
    let finished = false;
    const finish = () => { if (finished) return; finished = true; clearTimeout(timeout); browser.off('exit', finish); browser.off('close', finish); done(ended()); };
    const timeout = setTimeout(finish, CLOSE_MS);
    browser.once('exit', finish); browser.once('close', finish);
    if (ended() || !browser.pid) finish();
  });
  const signalOwned = async signal => {
    if (!browser.pid || ended()) return;
    if (rootIdentity) {
      let now = null;
      try { now = await bounded(identity(browser.pid), 1500, 'owned PID identity'); }
      catch (error) { observations.push(`${signal} identity observation failed; retaining exact returned-child authority: ${error}`); }
      if (now && now.start !== rootIdentity.start) throw Error('Owned PID identity changed; refusing signal');
    }
    const waiting = waitExit();
    try { browser.kill(signal); } catch (error) { observations.push(`${signal} returned-child signal failed: ${error}`); }
    await waiting;
  };
  await signalOwned('SIGTERM');
  let forced = false;
  if (browser.pid && !ended()) { forced = true; await signalOwned('SIGKILL'); }
  const pollStarted = Date.now(), absencePolls = [];
  const tracked = new Map(observed.map(row => [`${row.pid}:${row.start}`, row]));
  let remaining = [...observed], censusOK = false;
  for (let attempt = 0; attempt < 25; attempt++) {
    const budget = ABSENCE_MS - (Date.now() - pollStarted);
    if (budget <= 0) break;
    try {
      const after = await bounded(census(), Math.min(4000, budget), 'post-close census');
      // Retain any exact-profile identity first seen after root exit, even if it later drops that argument.
      for (const row of after) if (row.argv.includes(`--user-data-dir=${profile}`)) {
        tracked.set(`${row.pid}:${row.start}`, { pid: row.pid, start: row.start });
      }
      remaining = after.filter(row => tracked.has(`${row.pid}:${row.start}`)).map(({ pid, start }) => ({ pid, start }));
      censusOK = true;
      absencePolls.push({ elapsedMs: Date.now() - pollStarted, remaining });
    } catch (error) {
      censusOK = false; observations.push(String(error));
      absencePolls.push({ elapsedMs: Date.now() - pollStarted, error: String(error) });
      break;
    }
    if (remaining.length === 0) break;
    const delay = Math.min(250, ABSENCE_MS - (Date.now() - pollStarted));
    if (delay <= 0) break;
    await pause(delay);
  }
  return { ownedChildOnly: true, pid: browser.pid ?? null, spawned: Boolean(browser.pid), closed: !browser.pid || ended(), forced,
    profile, profileRetained: true, observed, tracked: [...tracked.values()], remaining, observations, absencePolls,
    absenceDeadlineMs: ABSENCE_MS, absenceElapsedMs: Date.now() - pollStarted,
    absenceProven: censusOK && observations.length === 0 && remaining.length === 0 && (!browser.pid || ended()) };
}

/** Produce a valid, synthetic one-page PDF with byte-correct xref offsets. */
function pdfBytes() {
  const stream = 'BT /F1 18 Tf 40 700 Td (H06 SYNTHETIC PDF) Tj ET';
  const objects = ['<< /Type /Catalog /Pages 2 0 R >>', '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>', `<< /Length ${Buffer.byteLength(stream)} >>\nstream\n${stream}\nendstream`];
  let body = '%PDF-1.4\n'; const offsets = [0];
  objects.forEach((value, index) => { offsets.push(Buffer.byteLength(body)); body += `${index + 1} 0 obj\n${value}\nendobj\n`; });
  const xref = Buffer.byteLength(body);
  body += `xref\n0 6\n0000000000 65535 f \n${offsets.slice(1).map(n => String(n).padStart(10, '0') + ' 00000 n \n').join('')}trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(body);
}

/** Produce two seconds of mono PCM WAV; bytes never originate from case media. */
function wavBytes() {
  const rate = 8000, samples = rate * 2, out = Buffer.alloc(44 + samples * 2);
  out.write('RIFF'); out.writeUInt32LE(out.length - 8, 4); out.write('WAVEfmt ', 8);
  out.writeUInt32LE(16, 16); out.writeUInt16LE(1, 20); out.writeUInt16LE(1, 22); out.writeUInt32LE(rate, 24);
  out.writeUInt32LE(rate * 2, 28); out.writeUInt16LE(2, 32); out.writeUInt16LE(16, 34); out.write('data', 36); out.writeUInt32LE(samples * 2, 40);
  for (let i = 0; i < samples; i++) out.writeInt16LE(Math.round(Math.sin(i / rate * Math.PI * 440) * 1000), 44 + i * 2);
  return out;
}
const formats = new Map([
  ['text', { extension: 'txt', type: 'text/plain', bytes: Buffer.from(Array.from({ length: 300 }, (_, i) => `H06 synthetic original line ${i + 1}\n`).join('')) }],
  ['pdf', { extension: 'pdf', type: 'application/pdf', bytes: pdfBytes() }],
  ['image', { extension: 'svg', type: 'image/svg+xml', bytes: Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="640" height="480"><rect width="640" height="480" fill="#123456"/><text x="20" y="80" fill="white">H06 SYNTHETIC IMAGE</text></svg>') }],
  ['audio', { extension: 'wav', type: 'audio/wav', bytes: wavBytes() }],
]);
let objects = [];
const matter = { id: '11111111-1111-4111-8111-111111111111', title: 'H06 synthetic case', matter_mode: 'LIVE',
  admitted_court_case_id: '22222222-2222-4222-8222-222222222222', court_cases: [{ id: '22222222-2222-4222-8222-222222222222', case_number: 'SYNTHETIC', is_primary: true }], counts: {} };
const json = (res, status, value) => res.writeHead(status, { 'content-type': 'application/json' }).end(JSON.stringify(value));

/** Serve only exact fixture routes and built assets; every unexpected write is rejected and recorded. */
async function serve(req, res) {
  try {
    const url = new URL(req.url, 'http://127.0.0.1');
    const chunks = []; let size = 0;
    for await (const chunk of req) { size += chunk.length; if (size > 65536) throw Error('Request body exceeded fixture bound'); chunks.push(chunk); }
    const body = Buffer.concat(chunks).toString();
    const entry = { method: req.method, path: url.pathname, query: url.search, range: req.headers.range ?? null, body, state: { ...states, originalFailures: [...originalFailures] } };
    if (requests.length >= 5000) throw Error('H06 request bound exceeded');
    requests.push(entry);
    const readPost = ['/api/proffer/decoded/exists', '/api/intake/discovery/unit-lookup'].includes(url.pathname);
    if (!['GET', 'HEAD'].includes(req.method) && !(req.method === 'POST' && readPost)) {
      blocked.push({ reason: 'write', ...entry }); return json(res, 405, { detail: 'H06 forbids writes' });
    }
    if (url.pathname === '/api/proffer/source-content') {
      const object = objects.find(item => item.key === url.searchParams.get('key'));
      const format = object && formats.get(object.fixtureKind);
      if (!object || !format || url.searchParams.get('root_id') !== 'synthetic-root'
        || !['v1', 'v2'].includes(url.searchParams.get('version_id')) || url.searchParams.get('etag') !== object.etag
        || url.searchParams.get('expected_byte_length') !== String(format.bytes.length)) return json(res, 409, { detail: 'Synthetic original pin mismatch' });
      if (originalFailures.has(object.fixtureKind)) {
        Object.assign(entry, { status: 503, controlledOriginalFailure: object.fixtureKind, version: url.searchParams.get('version_id'), etag: object.etag });
        return json(res, 503, { detail: `H06 controlled ${object.fixtureKind} original unavailable` });
      }
      const bytes = format.bytes; let start = 0, end = bytes.length - 1, status = 200;
      if (req.headers.range) {
        const range = /^bytes=(\d+)-(\d*)$/.exec(req.headers.range);
        if (!range) return res.writeHead(416).end();
        start = Number(range[1]); end = range[2] ? Math.min(Number(range[2]), end) : end; status = 206;
        if (start > end || start < 0) return res.writeHead(416).end();
      }
      const part = bytes.subarray(start, end + 1);
      const headers = { 'content-type': format.type, 'content-length': String(part.length), ETag: object.etag,
        'X-Source-Version-Id': url.searchParams.get('version_id'), 'accept-ranges': 'bytes', 'cache-control': 'no-store' };
      if (status === 206) headers['content-range'] = `bytes ${start}-${end}/${bytes.length}`;
      if (url.searchParams.get('download') === 'true') headers['content-disposition'] = `attachment; filename="${object.name}"`;
      Object.assign(entry, { status, version: url.searchParams.get('version_id'), etag: object.etag, start, end, total: bytes.length, sha256: sha(part) });
      res.writeHead(status, headers).end(req.method === 'HEAD' ? undefined : part); return;
    }
    if (url.pathname.startsWith('/api/')) {
      if (url.pathname === '/api/matters') return json(res, 200, { data: [matter], total: 1 });
      if (url.pathname === `/api/matters/${matter.id}`) return json(res, 200, matter);
      if (url.pathname === '/api/proffer/sources') return json(res, 200, { matter_mode: 'LIVE', source: 'casebible-raw', prefix: '', delimiter: '/',
        filter: url.searchParams.get('filter') || '', filter_applied: true, filter_scope: 'root', search_complete: true, scanned_count: objects.length,
        scan_limit_reached: false, available_file_types: [...formats.values()].map(f => f.extension), page_size: objects.length, is_truncated: false,
        continuation_token: null, objects, prefixes: [], available_roots: [{ root_id: 'synthetic-root', root_ref: 'b2://h06-fixture/', label: 'H06 synthetic files', source_location: 'b2', bucket: 'h06-fixture', temporary: false }], active_root_id: 'synthetic-root' });
      if (url.pathname === '/api/proffer/source-inspection') {
        if (states.inspection) return json(res, 503, { detail: 'H06 inspection unavailable' });
        const object = objects.find(item => item.key === url.searchParams.get('key'));
        if (!object || url.searchParams.get('source_ref') !== object.source_ref || url.searchParams.get('root_id') !== 'synthetic-root'
          || url.searchParams.get('expected_etag') !== object.etag || url.searchParams.get('expected_byte_length') !== String(object.byte_length)) return json(res, 409, { detail: 'H06 inspection observation mismatch' });
        const version = url.searchParams.get('expected_provider_version_id') || currentVersion;
        if (!['v1', 'v2'].includes(version)) return json(res, 409, { detail: 'Unknown synthetic provider version' });
        const query = new URLSearchParams({ root_id: 'synthetic-root', key: object.key, version_id: version, etag: object.etag, expected_byte_length: String(object.byte_length) });
        return json(res, 200, { ...object, source: 'casebible-raw', root_id: 'synthetic-root', active_root_id: 'synthetic-root', matter_mode: 'LIVE',
          provider_version_id: version, content_type: formats.get(object.fixtureKind).type, sha256: null, digest_status: 'not_computed',
          preview_kind: object.fixtureKind, preview_text: '', preview_url: `/api/proffer/source-content?${query}`,
          parser_preflight: { declared_format: ['audio', 'video'].includes(object.fixtureKind) ? 'unknown_binary' : object.fixtureKind, route_label: object.fixtureKind, basis: 'filename_extension', authoritative: false } });
      }
      if (url.pathname === '/api/proffer/proposal-resources') return states.runs ? json(res, 503, { detail: 'H06 history unavailable' })
        : json(res, 200, { scope: 'context_review_resources', matter_mode: 'LIVE', items: [], next_cursor: null });
      if (url.pathname === '/api/intake/discovery/catalog/by-vault-key') return states.provenance ? json(res, 503, { detail: 'H06 provenance unavailable' })
        : json(res, 200, { backend: 'synthetic', vault_key: url.searchParams.get('vault_key'), occurrences: 2, items_truncated: true,
          freshness: { catalog_snapshot: 'synthetic', checked_at_is_source_update: false }, items: [{ rel: 'synthetic/fixture.txt', parent: 'synthetic', name: 'fixture.txt', size: null, modified_at: null, recorded_at: null, source: 'H06 fixture', scope: 'synthetic' }] });
      if (url.pathname === '/api/proffer/decoded/manifest') return json(res, states.manifest ? 503 : 404, { detail: states.manifest ? 'H06 manifest unavailable' : 'No synthetic decoded manifest' });
      if (url.pathname === '/api/proffer/decoded/exists') return json(res, 200, { items: [] });
      if (url.pathname === '/api/intake/discovery/unit-lookup') return json(res, 200, { units: [], members: [] });
      if (url.pathname === '/api/sources/unit-marks') return json(res, 200, { items: [] });
      if (url.pathname === '/api/flags') return json(res, 200, []);
      return json(res, 503, { detail: 'Outside controlled H06 fixture' });
    }
    const route = ['/', '/sources', '/activity'].includes(url.pathname);
    if (!route && !url.pathname.startsWith('/assets/')) return res.writeHead(404).end();
    const path = await realpath(route ? join(dist, 'index.html') : resolve(dist, '.' + decodeURIComponent(url.pathname)));
    if (!path.startsWith(dist + sep)) return res.writeHead(403).end();
    res.writeHead(200, { 'content-type': ({ '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml' })[extname(path)] || 'application/octet-stream' }).end(await readFile(path));
  } catch (error) { if (!res.headersSent) json(res, 500, { detail: String(error) }); else res.destroy(); }
}

/** Send one finite CDP command; stopping rejects further work rather than racing cleanup. */
function command(method, params = {}, sessionId = session) {
  if (stopping) return Promise.reject(Error('H06 stopping'));
  const id = nextId++;
  return new Promise((accept, reject) => {
    const timeout = setTimeout(() => { pending.delete(id); reject(Error(`${method} timed out`)); }, COMMAND_MS);
    pending.set(id, { accept, reject, timeout });
    browser.stdio[3].write(JSON.stringify({ id, method, params, sessionId }) + '\0', error => {
      if (error && pending.delete(id)) { clearTimeout(timeout); reject(error); }
    });
  });
}

/** Reject pending protocol work on process/pipe failure, preserving the outer finally cleanup. */
function rejectPending(error) {
  for (const item of pending.values()) { clearTimeout(item.timeout); item.reject(error); }
  pending.clear();
}

/** Enforce same-origin HTTP on every attached page/frame target before it may run. */
function configureTarget(id) {
  if (!configuredTargets.has(id)) configuredTargets.set(id, (async () => {
    await command('Fetch.enable', { patterns: [{ urlPattern: '*', requestStage: 'Request' }] }, id);
    await command('Network.enable', {}, id);
    await command('Network.setBypassServiceWorker', { bypass: true }, id);
    await command('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: true, flatten: true }, id);
  })());
  return configuredTargets.get(id);
}

/** Recognize read-only Chrome-bundled CSS/JS and two observed PDF viewer font resources.
 * Input: intercepted CDP request. Output: allowlist decision. Effects: none.
 * Use only for browser-internal resources; this cannot authorize HTTP, other Chrome pages or writes.
 */
function isBrowserInternalResource(request) {
  return request.method === 'GET'
    && (/^chrome:\/\/resources\/[A-Za-z0-9_./-]+\.(?:css|js)$/.test(request.url)
      || request.url === 'chrome://resources/roboto/roboto-regular.woff2'
      || request.url === 'chrome://resources/roboto/roboto-medium.woff2');
}

/** Handle protocol responses and guarded subtargets without performing any product substitution. */
function receive(chunk) {
  buffer = Buffer.concat([buffer, chunk]);
  if (buffer.length > 16 * 1024 * 1024) { rejectPending(Error('CDP frame exceeded bound')); return; }
  let end;
  while ((end = buffer.indexOf(0)) >= 0) {
    const raw = buffer.subarray(0, end).toString(); buffer = buffer.subarray(end + 1);
    if (!raw) continue;
    let event;
    try { event = JSON.parse(raw); } catch (error) { rejectPending(error); continue; }
    if (event.method === 'Fetch.requestPaused') {
      const url = event.params.request.url;
      const internal = url.startsWith('chrome:');
      const internalAllowed = internal && browserInternalRequests.length < 5000 && isBrowserInternalResource(event.params.request);
      if (internal && browserInternalRequests.length < 5000) browserInternalRequests.push({ ...event.params,
        sessionId: event.sessionId, classification: 'browser-internal-resource', allowed: internalAllowed });
      const permitted = internalAllowed || url.startsWith(origin + '/') || /^(data:|blob:|about:|chrome-extension:)/.test(url);
      if (!permitted) blocked.push({ reason: internal ? 'browser-internal-not-allowlisted-or-evidence-bound' : 'external-request', url });
      void command(permitted ? 'Fetch.continueRequest' : 'Fetch.failRequest', { requestId: event.params.requestId,
        ...(permitted ? {} : { errorReason: 'BlockedByClient' }) }, event.sessionId).catch(rejectPending);
    } else if (event.method === 'Target.attachedToTarget') {
      void configureTarget(event.params.sessionId).then(() => command('Runtime.runIfWaitingForDebugger', {}, event.params.sessionId)).catch(rejectPending);
    }
    const item = pending.get(event.id);
    if (item) { clearTimeout(item.timeout); pending.delete(event.id); event.error ? item.reject(Error(JSON.stringify(event.error))) : item.accept(event.result); }
  }
}

/** Evaluate DOM observations/setup; actual control activation uses trusted CDP keyboard input. */
async function evaluate(expression) {
  const value = await command('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
  if (value.exceptionDetails) throw Error(JSON.stringify(value.exceptionDetails));
  return value.result?.value;
}
/** Wait for an observable condition within a finite interval; elapsed time never implies success. */
async function wait(expression, ms = 12_000) {
  const until = Date.now() + ms;
  while (Date.now() < until) {
    if (await evaluate(`Boolean(document.body && (${expression}))`)) return;
    await pause(80);
  }
  throw Error(`Condition not met: ${expression}`);
}
/** Observe focus and trusted key delivery without changing focus, handling keys or substituting components.
 * Inputs: current page DOM. Output: bounded focus/modal snapshot and captured events, drained per read.
 * Effects: passive diagnostic listeners only. Use around trusted input to distinguish lost document focus.
 */
async function observeFocus() {
  return evaluate(`(()=>{
    if (!window.h06FocusProbe) {
      const events=[]; let dropped=0;
      const describe=e=>{
        if (!(e instanceof Element)) return {tag:e===window?'window':e===document?'document':null};
        const path=[]; for(let n=e;n&&path.length<12;n=n.parentElement){
          const siblings=n.parentElement?[...n.parentElement.children]:[];
          path.unshift(n.localName+':nth-child('+(siblings.indexOf(n)+1)+')');
        }
        return {tag:e.localName,id:e.id.slice(0,160),role:e.getAttribute('role'),label:e.getAttribute('aria-label')?.slice(0,160)??null,path:path.join(' > '),tabIndex:e.tabIndex};
      };
      const snapshot=()=>{
        const d=document.querySelector('dialog[open][data-workspace-dialog]');
        const active=document.activeElement;
        return {activeElement:describe(active),documentHasFocus:document.hasFocus(),visibility:document.visibilityState,
          contained:Boolean(d?.contains(active)),modal:d?{panel:d.dataset.workspaceDialog,open:d.open,matchesModal:d.matches(':modal')}:null,
          dialogs:[...document.querySelectorAll('dialog[data-workspace-dialog]')].slice(0,3).map(e=>({panel:e.dataset.workspaceDialog,open:e.open,matchesModal:e.matches(':modal')}))};
      };
      const record=e=>{
        if(events.length>=64){dropped++;return;}
        events.push({type:e.type,key:e.key??null,code:e.code??null,shiftKey:e.shiftKey??null,isTrusted:e.isTrusted,
          target:describe(e.target),eventPath:e.composedPath().slice(0,12).map(describe),...snapshot()});
      };
      for(const type of ['keydown','keyup','focusin','focusout']) document.addEventListener(type,record,{capture:true,passive:true});
      for(const type of ['focus','blur']) window.addEventListener(type,record,{passive:true});
      window.h06FocusProbe={read:()=>{const result={...snapshot(),events:events.splice(0),dropped};dropped=0;return result;}};
    }
    return window.h06FocusProbe.read();
  })()`);
}

/** Dispatch trusted keyboard input and retain bounded passive before/after observations.
 * Inputs: CDP key fields and optional journey step. Output: none. Effects: trusted input and diagnostics.
 * Use for existing activation/traversal; diagnostics never repair focus or relax assertions.
 */
async function key(value, code, virtualKey, modifiers = 0, step = null) {
  const diagnostic = { navigation, step, key: value, modifiers };
  if (focusDiagnostics.length < 2000) focusDiagnostics.push(diagnostic);
  try { diagnostic.before = await observeFocus(); } catch (error) { diagnostic.beforeError = String(error); }
  try {
    await command('Input.dispatchKeyEvent', { type: 'keyDown', key: value, code, windowsVirtualKeyCode: virtualKey, nativeVirtualKeyCode: virtualKey, modifiers,
      ...(value === 'Enter' ? { text: '\r', unmodifiedText: '\r' } : {}) });
    await command('Input.dispatchKeyEvent', { type: 'keyUp', key: value, code, windowsVirtualKeyCode: virtualKey, modifiers });
  } finally {
    try { diagnostic.after = await observeFocus(); } catch (error) { diagnostic.afterError = String(error); }
  }
}
const button = (text, scope = 'document') => `[...${scope}.querySelectorAll('button')].find(e => e.getClientRects().length && (e.textContent.trim() === ${JSON.stringify(text)} || e.getAttribute('aria-label') === ${JSON.stringify(text)}))`;
/** Refuse activation if a modal trap or hidden control prevented focus reaching the intended button. */
async function activate(selector) {
  await wait(`${selector} && !${selector}.disabled`);
  await evaluate(`${selector}.focus({preventScroll:true})`);
  assert.equal(await evaluate(`document.activeElement === ${selector}`), true, 'Intended control must actually own focus');
  await key('Enter', 'Enter', 13);
}
const workspace = `document.querySelector('[data-source-workspace-pin]')`;
const modal = `document.querySelector('dialog[open][data-workspace-dialog]')`;

/** Navigate the real Sources route using its existing tab-local selection contract. */
async function navigate(object, width) {
  await command('Emulation.setDeviceMetricsOverride', { width, height: 1000, deviceScaleFactor: 1, mobile: false });
  const seed = { selectedRef: object.source_ref, selectedFolder: null, selectedObject: object, providerVersion: 'v1',
    checkedRefs: [objects[0].source_ref], checkedSources: [{ object: objects[0], providerVersion: 'v1' }], query: 'fixture', appliedFilter: 'fixture', scrollRow: 60 };
  const token = ++navigation;
  const script = await command('Page.addScriptToEvaluateOnNewDocument', { source: `sessionStorage.setItem(${JSON.stringify(navKey)},${JSON.stringify(JSON.stringify(seed))});window.h06Navigation=${token};` });
  try {
    await command('Page.navigate', { url: origin + '/sources?root=synthetic-root&prefix=&mode=LIVE' });
    await wait(`window.h06Navigation === ${token} && ${workspace} ${states.inspection ? '' : `&& ${workspace}.dataset.sourceWorkspacePin.includes('v1')`}`);
    await wait(`document.querySelector('[data-testid="source-rows-grid"]')`);
    await stableNavigation();
  } finally { await command('Page.removeScriptToEvaluateOnNewDocument', { identifier: script.identifier }); }
}

/** Wait for the real navigation metadata to settle before taking a compact return snapshot. */
async function stableNavigation() {
  let previous = null, same = 0;
  for (let attempt = 0; attempt < 20; attempt++) {
    const value = await evaluate(`sessionStorage.getItem(${JSON.stringify(navKey)})`);
    same = value && value === previous ? same + 1 : 0;
    if (same >= 2) return;
    previous = value;
    await pause(150);
  }
  throw Error('Sources navigation did not settle within bound');
}

/** Record an actual viewport screenshot; the whole-run deadline still covers slow captures/writes. */
async function screenshot(name) {
  const shot = await command('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false });
  await writeFile(join(proof, `${name}.png`), Buffer.from(shot.data, 'base64'));
}

/** Capture a bounded failure viewport in memory before closure, leaving persistence until after cleanup.
 * Inputs: live owned CDP session. Output: screenshot metadata/bytes in closure state.
 * Effects: read-only capture, at most two seconds; skip when stopping. Use only on failed journeys.
 */
async function captureFailureScreenshot() {
  failureScreenshot = { status: 'SKIPPED', reason: 'No active session or cancellation already stopping', captureMs: 2000 };
  if (stopping || !session || !browser?.pid || browser.exitCode !== null || browser.signalCode !== null) return;
  try {
    const shot = await bounded(command('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false }), 2000, 'failure screenshot');
    if (typeof shot.data !== 'string' || shot.data.length > 12 * 1024 * 1024) throw Error('Failure screenshot exceeded encoded size bound');
    failureScreenshotBytes = Buffer.from(shot.data, 'base64');
    failureScreenshot = { status: 'CAPTURED', path: join(proof, 'failure-before-close.png'), bytes: failureScreenshotBytes.length,
      sha256: sha(failureScreenshotBytes), captureMs: 2000, persistedAfterCleanup: false };
  } catch (error) { failureScreenshot = { status: 'CAPTURE_FAILED', error: String(error), captureMs: 2000 }; }
}

/** Assert native modal containment, exact compact return, retained reader DOM and nested scrolling. */
async function cycle(id, title, readerSelector, width) {
  const trigger = button(`Expand ${title}`);
  await wait(trigger);
  await stableNavigation();
  await evaluate(`(()=>{const w=${workspace};w.scrollTop=35;window.h06Return={pin:w.dataset.sourceWorkspacePin,scroll:w.scrollTop,nav:sessionStorage.getItem(${JSON.stringify(navKey)}),ancestors:[]};for(let e=w.parentElement;e;e=e.parentElement)window.h06Return.ancestors.push({e,top:e.scrollTop,left:e.scrollLeft});})()`);
  await activate(trigger);
  await wait(`${modal}?.dataset.workspaceDialog === ${JSON.stringify(id)}`);
  assert.equal(await evaluate(`${modal}.contains(document.activeElement)`), true);
  const count = await evaluate(`[...${modal}.querySelectorAll('button,a[href],select,input,textarea,iframe,[tabindex="0"]')].filter(e=>e.getClientRects().length&&!e.disabled).length`);
  assert.ok(count > 0 && count < 60);
  const textReaderVisited = { forward: false, reverse: false };
  for (const modifiers of [0, 8]) for (let i = 0; i < count + 2; i++) {
    await key('Tab', 'Tab', 9, modifiers, `Tab containment ${id}/${width}/${modifiers}/${i}`);
    assert.equal(await evaluate(`${modal}.contains(document.activeElement)`), true, `Tab containment ${id}/${width}/${modifiers}/${i}`);
    assert.equal(await evaluate(`document.activeElement.hasAttribute('data-workspace-focus-guard')`), false, 'Boundary guards must not strand focus');
    if (readerSelector === 'pre' && await evaluate(`document.activeElement === ${modal}.querySelector('pre')`)) {
      textReaderVisited[modifiers ? 'reverse' : 'forward'] = true;
    }
  }
  if (readerSelector === 'pre') assert.deepEqual(textReaderVisited, { forward: true, reverse: true }, 'Both native traversal directions must reach the actual scrollable text reader');
  assert.equal(await evaluate(`(()=>{${trigger}.focus({preventScroll:true});return ${modal}.contains(document.activeElement)})()`), true, 'Native modality prevents background focus');
  const dimensions = await evaluate(`(()=>{const d=${modal};const r=d.getBoundingClientRect();return {left:r.left,right:r.right,width:innerWidth,overflow:d.scrollWidth-d.clientWidth}})()`);
  assert.ok(dimensions.left >= -1 && dimensions.right <= dimensions.width + 1 && dimensions.overflow <= 2, JSON.stringify(dimensions));
  await evaluate(`(()=>{const d=${modal};const r=d.querySelector(${JSON.stringify(readerSelector)});if(!r)throw Error('Missing retained reader');const viewport=d.querySelector('[data-workspace-reader]');viewport.scrollTop=45;r.scrollTop=180;window.h06Reader={node:r,top:r.scrollTop,viewport,viewportTop:viewport.scrollTop,src:r.getAttribute('src')};})()`);
  if (readerSelector === 'pre') assert.ok(await evaluate('window.h06Reader.top > 0'), 'Actual text reader must scroll');
  await screenshot(`${width}-${id}-${navigation}-expanded`);
  // Restore focus to the host dialog before trusted Escape, avoiding PDF plug-in key handling ambiguity.
  await evaluate(`${button('Back to workspace', modal)}.focus({preventScroll:true})`);
  assert.equal(await evaluate(`document.activeElement === ${button('Back to workspace', modal)}`), true, 'Escape target owns host-dialog focus');
  await key('Escape', 'Escape', 27);
  await wait(`!${modal}`);
  assert.equal(await evaluate(`document.activeElement === ${trigger}`), true, 'Escape returns focus');
  assert.equal(await evaluate(`window.h06Reader.node.isConnected && ${workspace}.dataset.sourceWorkspacePin===window.h06Return.pin && ${workspace}.scrollTop===window.h06Return.scroll && window.h06Return.ancestors.every(x=>x.e.scrollTop===x.top&&x.e.scrollLeft===x.left) && sessionStorage.getItem(${JSON.stringify(navKey)})===window.h06Return.nav`), true, 'Compact source/navigation/focus/scroll state must survive');
  await key('Enter', 'Enter', 13);
  await wait(modal);
  assert.equal(await evaluate(`${modal}.querySelector(${JSON.stringify(readerSelector)}) === window.h06Reader.node && window.h06Reader.node.scrollTop===window.h06Reader.top && window.h06Reader.viewport.scrollTop===window.h06Reader.viewportTop && window.h06Reader.node.getAttribute('src')===window.h06Reader.src`), true, 'Same DOM, source and reader scroll on reopen');
  await activate(button('Back to workspace', modal));
  await wait(`!${modal}`);
  assert.equal(await evaluate(`document.activeElement === ${trigger}`), true);
  results.push({ case: 'modal-return', id, width, readerSelector, dimensions, trustedKeys: ['Tab', 'Shift-Tab', 'Enter', 'Escape'] });
}

/** Fetch exactly the exposed original/download URL and verify bytes and transport headers in the browser. */
async function originalTransport(object) {
  const sample = await evaluate(`(async()=>{const a=[...document.querySelector('[data-workspace-card="original"] > div').querySelectorAll('a')];return await Promise.all(a.map(async link=>{const r=await fetch(link.href);const b=new Uint8Array(await r.arrayBuffer());const digest=[...new Uint8Array(await crypto.subtle.digest('SHA-256',b))].map(v=>v.toString(16).padStart(2,'0')).join('');return {href:link.href,status:r.status,bytes:b.length,sha256:digest,etag:r.headers.get('etag'),version:r.headers.get('x-source-version-id'),disposition:r.headers.get('content-disposition')};}));})()`);
  assert.equal(sample.length, 2);
  for (const [index, item] of sample.entries()) {
    const url = new URL(item.href);
    assert.equal(url.origin, origin); assert.equal(url.searchParams.get('key'), object.key);
    assert.equal(url.searchParams.get('version_id'), 'v1'); assert.equal(url.searchParams.get('etag'), object.etag);
    assert.equal(item.status, 200); assert.equal(item.version, 'v1'); assert.equal(item.etag, object.etag);
    assert.equal(item.bytes, object.byte_length); assert.equal(item.sha256, sha(formats.get(object.fixtureKind).bytes));
    if (index === 1) assert.match(item.disposition, /^attachment;/);
  }
  results.push({ case: 'original-and-download-transport', source: object.source_ref, sample });
}

/** Fail actual original delivery, then recover through the existing reader's own retry control.
 * Inputs: synthetic source and width. Output: request/pin recovery assertion receipt.
 * Effects: fixture failure state and trusted keyboard activation only; no product replacements.
 * Use for original delivery failures; query-card failures have their separate journey below.
 */
async function originalRecovery(object, width) {
  const kind = object.fixtureKind;
  if (kind === 'pdf') {
    results.push({ case: 'original-reader-retry', width, kind, status: 'NOT_COVERED', reason: 'Existing PDF iframe has no application retry control; plugin-specific recovery requires separate observation.' });
    return;
  }
  const start = requests.length;
  currentVersion = 'v1';
  Object.keys(states).forEach(key => { states[key] = false; });
  originalFailures.add(kind);
  await navigate(object, width);
  await activate(button('Expand Source Package / Original'));
  const retry = button(kind === 'text' ? 'Retry text preview' : 'Retry media', modal);
  await wait(`${modal}?.querySelector('[role="alert"]') && ${retry}`);
  const pin = await evaluate(`${workspace}.dataset.sourceWorkspacePin`);
  // Only original delivery fails: metadata and processing queries retain their actual successful state.
  await wait(`document.querySelector('[data-workspace-card="metadata"] > div').textContent.includes('catalog occurrence') && document.querySelector('[data-workspace-card="workflow"] > div').textContent.includes('No matching run in returned history')`);
  const healthy = await evaluate(`(()=>{const m=document.querySelector('[data-workspace-card="metadata"] > div');const w=document.querySelector('[data-workspace-card="workflow"] > div');return {metadata:m.textContent,workflow:w.textContent}})()`);
  assert.doesNotMatch(healthy.metadata, /H06 provenance unavailable/);
  assert.doesNotMatch(healthy.workflow, /H06 history unavailable/);
  assert.match(healthy.metadata, /catalog occurrence/);
  assert.match(healthy.workflow, /No matching run in returned history/);
  originalFailures.delete(kind);
  await activate(retry);
  const reader = ({ text: 'pre', image: 'img', audio: 'audio', video: 'video' })[kind];
  if (kind === 'text') await wait(`${modal}.querySelector('pre')?.textContent.includes('line 300')`);
  else if (kind === 'image') await wait(`${modal}.querySelector('img')?.complete && ${modal}.querySelector('img').naturalWidth > 0`);
  else await wait(`${modal}.querySelector(${JSON.stringify(reader)})?.readyState >= 1`);
  await wait(`!${modal}.querySelector('[role="alert"]')`);
  assert.equal(await evaluate(`${workspace}.dataset.sourceWorkspacePin`), pin);
  const contentRequests = requests.slice(start).filter(item => item.path === '/api/proffer/source-content' && new URLSearchParams(item.query).get('key') === object.key);
  assert.ok(contentRequests.some(item => item.controlledOriginalFailure === kind && item.status === 503));
  const recovered = contentRequests.filter(item => [200, 206].includes(item.status));
  assert.ok(recovered.length > 0, 'The actual retry must request successful original bytes');
  for (const item of contentRequests) {
    const query = new URLSearchParams(item.query);
    assert.equal(query.get('key'), object.key); assert.equal(query.get('version_id'), 'v1');
    assert.equal(query.get('etag'), object.etag); assert.equal(query.get('expected_byte_length'), String(object.byte_length));
  }
  if (kind !== 'text') assert.ok(recovered.some(item => new URLSearchParams(item.query).get('_preview_retry') === '1'), 'Real media retry advances cache-buster without changing identity');
  await originalTransport(object);
  await screenshot(`${width}-${kind}-original-recovery`);
  await activate(button('Back to workspace', modal));
  results.push({ case: 'original-reader-retry', width, kind, status: 'RECOVERED', source: object.source_ref, pin, contentRequests, healthy });
}

/** Generate small synthetic WebM bytes with the browser encoder, or report its concrete unsupported capability. */
async function prepareVideo() {
  const generated = await evaluate(`(async()=>{const mime='video/webm;codecs=vp8';if(!globalThis.MediaRecorder||!MediaRecorder.isTypeSupported(mime)||!HTMLCanvasElement.prototype.captureStream)return {supported:false,reason:'Browser lacks canvas VP8 MediaRecorder'};const canvas=document.createElement('canvas');canvas.width=64;canvas.height=64;const ctx=canvas.getContext('2d');ctx.fillStyle='#123456';ctx.fillRect(0,0,64,64);const stream=canvas.captureStream(10);let recorder,paint;try{const chunks=[];recorder=new MediaRecorder(stream,{mimeType:mime});const stopped=new Promise((resolve,reject)=>{recorder.ondataavailable=e=>chunks.push(e.data);recorder.onstop=resolve;recorder.onerror=e=>reject(Error(e.error?.message||'encoder failed'));});let frame=0;paint=setInterval(()=>{ctx.fillStyle=frame++%2?'#123456':'#345678';ctx.fillRect(0,0,64,64);},60);recorder.start();await new Promise(r=>setTimeout(r,600));recorder.stop();await stopped;const bytes=new Uint8Array(await new Blob(chunks,{type:mime}).arrayBuffer());let raw='';for(const byte of bytes)raw+=String.fromCharCode(byte);return {supported:true,data:btoa(raw)};}finally{clearInterval(paint);if(recorder&&recorder.state!=='inactive')recorder.stop();for(const track of stream.getTracks())track.stop();}})()`);
  if (generated.supported) {
    const bytes = Buffer.from(generated.data, 'base64');
    assert.ok(bytes.length > 0 && bytes.length < 1_000_000);
    formats.set('video', { extension: 'webm', type: 'video/webm', bytes });
  } else limitations.push(`Video successful-decoding coverage unavailable: ${generated.reason}`);
  results.push({ case: 'video-fixture-capability', supported: generated.supported, reason: generated.reason ?? null });
}

/** Run the real application journeys; no product component, hook or query client is replaced. */
async function journey() {
  const target = await command('Target.createTarget', { url: 'about:blank' }, undefined);
  session = (await command('Target.attachToTarget', { targetId: target.targetId, flatten: true }, undefined)).sessionId;
  await configureTarget(session); await command('Page.enable');
  await prepareVideo();
  for (const [kind, format] of formats) await writeFile(join(proof, `synthetic-original-${kind}.${format.extension}`), format.bytes);
  objects = [...formats].map(([kind, format]) => ({ fixtureKind: kind, kind: 'object', key: `original/${kind}/fixture.${format.extension}`, name: `fixture.${format.extension}`,
    byte_length: format.bytes.length, etag: `h06-${kind}`, last_modified: null, source_ref: `b2://h06-fixture/original/${kind}/fixture.${format.extension}`,
    source_location: 'b2', bucket: 'h06-fixture', relative_parent: `original/${kind}/`, extension: format.extension, file_kind: kind }));
  const originals = [...objects];
  objects.push(...Array.from({ length: 180 }, (_, index) => ({ ...objects[0], key: `copies/${index}/fixture.txt`, source_ref: `b2://h06-fixture/copies/${index}/fixture.txt`, relative_parent: `copies/${index}/` })));
  for (const width of [390, 1440]) {
    for (const object of originals) {
      currentVersion = 'v1'; Object.keys(states).forEach(key => { states[key] = false; });
      await navigate(object, width);
      const reader = ({ text: 'pre', image: 'img', pdf: 'iframe', audio: 'audio', video: 'video' })[object.fixtureKind];
      const scope = `document.querySelector('dialog[data-workspace-dialog="original"]')`;
      await wait(`${scope}.querySelector(${JSON.stringify(reader)})`);
      if (object.fixtureKind === 'text') await wait(`${scope}.querySelector('pre').textContent.includes('line 300')`);
      if (object.fixtureKind === 'image') await wait(`${scope}.querySelector('img').complete && ${scope}.querySelector('img').naturalWidth > 0`);
      if (['audio', 'video'].includes(object.fixtureKind)) {
        await wait(`${scope}.querySelector(${JSON.stringify(reader)}).readyState >= 1 || ${scope}.querySelector(${JSON.stringify(reader)}).error`);
        const error = await evaluate(`${scope}.querySelector(${JSON.stringify(reader)}).error?.code ?? null`);
        if (error) throw Error(`${object.fixtureKind} synthetic media decode failed: ${error}`);
        await evaluate(`${scope}.querySelector(${JSON.stringify(reader)}).currentTime=0.1`);
      }
      await originalTransport(object);
      await cycle('original', 'Source Package / Original', reader, width);
      if (['audio', 'video'].includes(object.fixtureKind)) assert.ok(await evaluate(`${scope}.querySelector(${JSON.stringify(reader)}).currentTime >= 0.09`), 'Media time retained');
      if (object.fixtureKind === 'text') {
        await cycle('metadata', 'Metadata / Provenance', 'dl', width);
        await cycle('workflow', 'Processing / Workflow', 'select', width);
      }
      await originalRecovery(object, width);
    }
    // Independent actual query failures/retry, with no runtime query-client injection.
    states.inspection = true; states.provenance = true; states.runs = true; states.manifest = true;
    await navigate(originals[0], width);
    const metadataCard = `document.querySelector('[data-workspace-card="metadata"] > div')`;
    const workflowCard = `document.querySelector('[data-workspace-card="workflow"] > div')`;
    await wait(`${metadataCard}.innerText.includes('H06 provenance unavailable') && ${workflowCard}.innerText.includes('H06 history unavailable')`);
    const originalCard = `document.querySelector('[data-workspace-card="original"] > div')`;
    await wait(`${originalCard}.innerText.includes('H06 inspection unavailable')`);
    states.inspection = false;
    await activate(button('Retry source inspection', originalCard));
    await wait(`${workspace}.dataset.sourceWorkspacePin.includes('v1') && !${originalCard}.innerText.includes('H06 inspection unavailable')`);
    assert.equal(await evaluate(`${metadataCard}.innerText.includes('H06 provenance unavailable') && ${workflowCard}.innerText.includes('H06 history unavailable')`), true);
    assert.equal(await evaluate(`${workflowCard}.innerText.includes('No matching run in returned history')`), false);
    states.provenance = false;
    await activate(button('Retry catalog provenance', metadataCard));
    await wait(`!${metadataCard}.innerText.includes('H06 provenance unavailable')`);
    assert.equal(await evaluate(`${workflowCard}.innerText.includes('H06 history unavailable')`), true);
    states.runs = false;
    await activate(button('Retry processing history', workflowCard));
    await wait(`${workflowCard}.innerText.includes('No matching run in returned history')`);
    await activate(button('Expand Processing / Workflow'));
    await wait(`${modal}?.innerText.includes('H06 manifest unavailable')`);
    states.manifest = false;
    await activate(button('Retry decoded source', modal));
    await wait(`${modal}?.innerText.includes('No synthetic decoded manifest')`);
    await activate(button('Back to workspace', modal));
    results.push({ case: 'independent-query-recovery', width, decode404: 'unavailable, not successful empty' });
    // Reselecting the same row clears restored pin; v2 is another provider version of identical bytes/ETag.
    await activate(button('Expand Source Package / Original'));
    // Keep DOM references in-page; setup must not return a node through CDP returnByValue.
    await evaluate(`(()=>{window.h06OldReader=${modal}.querySelector('pre');window.h06OldPin=${workspace}.dataset.sourceWorkspacePin;})()`);
    await activate(button('Back to workspace', modal));
    currentVersion = 'v2';
    await activate(button('Use accessible file list'));
    const row = `[...document.querySelectorAll('ul[aria-label="Source files"] li')].find(e=>e.textContent.includes(${JSON.stringify(originals[0].source_ref)})).querySelector('button')`;
    await activate(row);
    await wait(`${workspace}.dataset.sourceWorkspacePin.includes('v2')`);
    assert.equal(await evaluate('window.h06OldReader.isConnected'), false);
    assert.equal(await evaluate(`${workspace}.dataset.sourceWorkspacePin === window.h06OldPin`), false);
    assert.equal(await evaluate(`Boolean(${modal})`), false);
    const retained = await evaluate(`JSON.parse(sessionStorage.getItem(${JSON.stringify(navKey)}))`);
    assert.equal(retained.providerVersion, 'v2');
    assert.equal(retained.checkedSources[0].providerVersion, 'v1', 'A checked older version must not follow a new inspection');
    const image = originals.find(item => item.fixtureKind === 'image');
    await evaluate(`void (window.h06PreviousWorkspace=${workspace})`);
    await activate(`[...document.querySelectorAll('ul[aria-label="Source files"] li')].find(e=>e.textContent.includes(${JSON.stringify(image.source_ref)})).querySelector('button')`);
    await wait(`${workspace}.dataset.sourceWorkspacePin.includes(${JSON.stringify(image.source_ref)})`);
    assert.equal(await evaluate('window.h06PreviousWorkspace.isConnected'), false);
    results.push({ case: 'source-and-provider-reset', width, retained });
  }
  assert.equal(blocked.length, 0, JSON.stringify(blocked));
}

const inputProof = { harnessSha256: sha(await readFile(new URL(import.meta.url))), distIndexSha256: sha(await readFile(join(dist, 'index.html'))), dist };
let cancelRun, stopRequested = false, stopReason = null;
const cancellation = new Promise((_, reject) => { cancelRun = reject; });
// A stop during bounded setup is handled before the race is installed, without an unhandled rejection.
void cancellation.catch(() => {});
/** Route parent SIGTERM/SIGINT and the internal deadline through the same idempotent finally path.
 * Input: stop reason. Output: none. Effects: latch cancellation and reject pending protocol work.
 * Use for whole-run cancellation; ordinary journey failures propagate directly to the same finally.
 */
function requestStop(reason) {
  if (stopRequested) return;
  stopRequested = true; stopping = true; stopReason = String(reason);
  rejectPending(reason); cancelRun(reason);
}
const onTerm = () => requestStop(Error('Parent requested H06 cancellation: SIGTERM'));
const onInt = () => requestStop(Error('Parent requested H06 cancellation: SIGINT'));
process.on('SIGTERM', onTerm); process.on('SIGINT', onInt);
try {
  server = createServer((req, res) => { void serve(req, res); });
  server.requestTimeout = 10_000; server.headersTimeout = 10_000;
  await bounded(new Promise((done, reject) => { server.once('error', reject); server.listen(0, '127.0.0.1', done); }), 5000, 'fixture listen');
  if (stopRequested) throw Error('H06 cancelled during setup before browser spawn');
  origin = `http://127.0.0.1:${server.address().port}`;
  browser = spawn(CHROME, args, { stdio: ['ignore', 'ignore', 'pipe', 'pipe', 'pipe'] });
  verifyOwnedBinding();
  browser.on('error', rejectPending); browser.on('exit', () => rejectPending(Error('Owned H06 browser exited')));
  browser.stderr.on('data', chunk => { if (browserErrors.join('').length < 1_000_000) browserErrors.push(chunk.toString()); });
  browser.stdio[3].on('error', rejectPending); browser.stdio[4].on('error', rejectPending); browser.stdio[4].on('data', receive);
  rootIdentity = browser.pid ? await bounded(identity(browser.pid), 1500, 'initial child identity') : null;
  timer = setTimeout(() => requestStop(Error('H06 whole-run deadline exceeded')), RUN_MS);
  await Promise.race([journey(), cancellation]);
} catch (error) {
  runError = String(error.stack || error);
  await captureFailureScreenshot();
}
finally {
  stopping = true; clearTimeout(timer); rejectPending(Error('H06 run ended'));
  // Cleanup precedes every receipt write; failed evidence persistence cannot suppress child closure.
  try { cleanup = await stopOwnedBrowser(); } catch (error) { cleanup = { closed: false, absenceProven: false, error: String(error), profileRetained: true }; }
  // Release only our own pipe/ChildProcess event-loop handles after the closure attempt; never signal another PID.
  browser?.stdio[3]?.destroy(); browser?.stdio[4]?.destroy(); browser?.stderr?.destroy(); browser?.unref();
  if (server) { server.closeAllConnections(); try { await bounded(new Promise(done => server.close(done)), 3000, 'fixture close'); } catch (error) { runError ||= String(error); } }
  if (!cleanup?.absenceProven) runError ||= 'Owned browser absence was not proven';
  if (stopRequested) runError ||= stopReason;
  if (failureScreenshotBytes) {
    try {
      await bounded(writeFile(failureScreenshot.path, failureScreenshotBytes), 5000, 'failure screenshot persistence');
      failureScreenshot.persistedAfterCleanup = true;
    } catch (error) { failureScreenshot.persistenceError = String(error); }
  }
  const report = { status: runError ? 'FAIL' : 'PASS_BOUNDED_SYNTHETIC', runError, cancellationReason: stopReason, proof, profile, rootIdentity, inputProof,
    limits: { commandMs: COMMAND_MS, runMs: RUN_MS, closeMs: CLOSE_MS, absenceMs: ABSENCE_MS }, results, requests, blocked, browserInternalRequests, limitations, cleanup, browserErrors, focusDiagnostics, failureScreenshot,
    fixtures: [...formats].map(([kind, value]) => ({ kind, path: join(proof, `synthetic-original-${kind}.${value.extension}`), bytes: value.bytes.length, sha256: sha(value.bytes) })) };
  await bounded(writeFile(join(proof, 'result.json'), JSON.stringify(report, null, 2)), 5000, 'result persistence');
  await bounded(writeFile(join(proof, 'cleanup.json'), JSON.stringify(cleanup, null, 2)), 5000, 'cleanup persistence');
  console.log(JSON.stringify({ status: report.status, proof, profileRetained: true, cases: results.length, absenceProven: cleanup.absenceProven }));
  process.exitCode = runError ? 1 : 0;
  process.off('SIGTERM', onTerm); process.off('SIGINT', onInt);
}
