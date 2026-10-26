// Byline: Codex · GPT-6 · 2026-10-26.
/** Exercise the production Activity page against controlled, read-only HTTP responses.
 * Inputs: built dist, SMOKE_BROWSER on an authorized Linux devbox, optional U19_PROOF_DIR.
 * Output: assertions, request log, screenshots and a JSON receipt. Effects: loopback server,
 * a browser process and retained quarantine profile; no upstream requests or case mutations.
 * Choose this focused journey for list recovery; it does not establish live API acceptance.
 */
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import { extname, resolve, sep } from 'node:path';

if (process.platform !== 'linux' || !process.env.SMOKE_BROWSER) throw Error('Authorized Linux devbox and SMOKE_BROWSER required');
const root = resolve('dist');
const proof = resolve(process.env.U19_PROOF_DIR || 'u19-proof');
await mkdir(proof, { recursive: true });
await mkdir(resolve(proof, 'to_be_deleted'), { recursive: true });
const profile = await mkdtemp(resolve(proof, 'to_be_deleted/browser-'));
const handle = (name) => `u19_${name}_${'a'.repeat(40)}`;
const operation = (name, lifecycle, extra = {}) => ({
  preview_handle: handle(name), request_id: `request-${name}`, source_ref: `r2://synthetic/u19/${name}.json`,
  operating_mode: 'LIVE', service: 'proffer', created_at: '2026-10-26T12:00:00Z', lifecycle,
  active_stages: [], terminal: lifecycle !== 'running', completed_stage_count: 0,
  mutation_eligible: false, stages: [], ...extra,
});
const rows = [operation('complete', 'completed'), operation('partial', 'failed', { reason: 'Extraction partial: one stage failed; retained source remains available.' }),
  operation('failed', 'failed', { reason: 'Fixture failed attempt' }), operation('unknown', 'unavailable', { operating_mode: null, reason: 'No durable status available' }),
  operation('dryrun', 'completed', { operating_mode: 'DEV', reason: 'Simulated; no materialization receipt' })];
let state = { list: 'fail', page: 'fail', detail: 'ok', source: 'fail' };
const requests = [];
const results = [];
const json = (res, code, value) => res.writeHead(code, { 'content-type': 'application/json' }).end(JSON.stringify(value));
const mime = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml' };
const server = createServer(async (req, res) => {
  try {
    const url = new URL(req.url, 'http://localhost');
    if (url.pathname.startsWith('/api/')) {
      requests.push({ method: req.method, path: url.pathname, query: url.search, state: { ...state } });
      if (req.method !== 'GET') return json(res, 405, { detail: 'Writes forbidden in U19 fixture' });
      if (url.pathname === '/api/proffer/operations') {
        const page = url.searchParams.has('cursor');
        if ((page ? state.page : state.list) === 'fail') return json(res, 503, { detail: page ? 'U19 older-page unavailable' : 'U19 list unavailable' });
        const items = state.list === 'empty' ? [] : page ? [operation('older', 'completed')] : rows;
        return json(res, 200, { items: items.filter(row => !url.searchParams.has('status') || row.lifecycle === url.searchParams.get('status')), next_cursor: state.list === 'empty' || page ? null : 'u19-older-cursor' });
      }
      if (url.pathname.startsWith('/api/proffer/operations/')) return state.detail === 'fail'
        ? json(res, 503, { detail: 'U19 detail unavailable' })
        : json(res, 200, rows.find(row => url.pathname.endsWith(row.preview_handle)) || rows[0]);
      if (url.pathname.endsWith('/source-context')) return state.source === 'fail'
        ? json(res, 503, { detail: 'U19 source context unavailable' })
        : json(res, 200, { preview_handle: url.pathname.split('/')[4], matter_mode: url.searchParams.get('mode'), registration: { original_filename: 'Retained source name.json' } });
      if (url.pathname === '/api/knowledge-review/inbox') return json(res, 200, { schema: 'propria-knowledge-review-inbox/v1', status: 'ready', total: 0, items: [], truncated: false });
      if (url.pathname === '/api/flags') return json(res, 200, []);
      // Unrelated shell reads fail explicitly; no live service is contacted.
      return json(res, 503, { detail: 'Outside controlled U19 fixture' });
    }
    let path = resolve(root, '.' + url.pathname);
    if (path !== root && !path.startsWith(root + sep)) return res.writeHead(403).end();
    let bytes;
    try { bytes = await readFile(path); } catch { path = resolve(root, 'index.html'); bytes = await readFile(path); }
    res.writeHead(200, { 'content-type': mime[extname(path)] || 'application/octet-stream' }).end(bytes);
  } catch (error) { json(res, 500, { detail: String(error) }); }
});
await new Promise(done => server.listen(0, '127.0.0.1', done));
const browser = spawn(process.env.SMOKE_BROWSER, ['--headless=new', '--no-sandbox', '--disable-gpu', '--no-first-run', '--remote-debugging-pipe', `--user-data-dir=${profile}`, 'about:blank'], { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'] });
let next = 1, buffer = Buffer.alloc(0), session;
const pending = new Map();
browser.stdio[4].on('data', chunk => {
  buffer = Buffer.concat([buffer, chunk]);
  let end;
  while ((end = buffer.indexOf(0)) >= 0) {
    const raw = buffer.subarray(0, end).toString(); buffer = buffer.subarray(end + 1);
    if (!raw) continue;
    const msg = JSON.parse(raw), promise = pending.get(msg.id);
    if (promise) { pending.delete(msg.id); clearTimeout(promise.timer); msg.error ? promise.reject(Error(JSON.stringify(msg.error))) : promise.resolve(msg.result); }
  }
});
function command(method, params = {}, sessionId = session) {
  const id = next++;
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => { pending.delete(id); reject(Error(`${method} timed out`)); }, 15000);
    pending.set(id, { resolve, reject, timer });
    browser.stdio[3].write(JSON.stringify({ id, method, params, sessionId }) + '\0');
  });
}
async function evaluate(expression) {
  const value = await command('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
  if (value.exceptionDetails) throw Error(JSON.stringify(value.exceptionDetails));
  return value.result?.value;
}
async function wait(expression) {
  for (let i = 0; i < 150; i++) { if (await evaluate(`Boolean(document.body && (${expression}))`)) return; await new Promise(done => setTimeout(done, 100)); }
  throw Error(`Not rendered: ${expression}`);
}
const ledger = `document.querySelector('[aria-labelledby="activity-ledger-heading"]')`;
const text = `${ledger}?.innerText`;
async function contains(value) { await wait(`${text}?.includes(${JSON.stringify(value)})`); }
async function absent(pattern) { assert.doesNotMatch(await evaluate(`${text} || ''`), pattern); }
async function key(key, code, value) {
  await command('Input.dispatchKeyEvent', { type: 'keyDown', key, code, windowsVirtualKeyCode: value, ...(key === 'Enter' ? { text: '\r' } : {}) });
  await command('Input.dispatchKeyEvent', { type: 'keyUp', key, code, windowsVirtualKeyCode: value });
}
async function button(label) {
  const selector = `[...${ledger}.querySelectorAll('button')].find(e => e.textContent.trim() === ${JSON.stringify(label)})`;
  await wait(`${selector} && !${selector}.disabled`);
  await evaluate(`${selector}.focus()`);
  assert.equal(await evaluate(`document.activeElement === ${selector}`), true);
  await key('Enter', 'Enter', 13);
}
async function navigate(query = '') {
  await command('Page.navigate', { url: `http://127.0.0.1:${server.address().port}/activity${query}` });
  await wait(ledger);
}
async function screenshot(name) {
  const shot = await command('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false });
  await writeFile(resolve(proof, name + '.png'), Buffer.from(shot.data, 'base64'));
}
try {
  const target = await command('Target.createTarget', { url: 'about:blank' });
  session = (await command('Target.attachToTarget', { targetId: target.targetId, flatten: true })).sessionId;
  await command('Page.enable');
  for (const width of [390, 1440]) {
    await command('Emulation.setDeviceMetricsOverride', { width, height: 1000, deviceScaleFactor: 1, mobile: false });
    state = { list: 'fail', page: 'fail', detail: 'ok', source: 'fail' };
    await navigate();
    await contains('Imports unavailable');
    await absent(/No imports yet|No imports in|loaded imports shown|No older imports|All available/);
    await screenshot(`${width}-initial-failure`);
    state.list = 'empty';
    await button('Try again');
    await contains('No imports in the loaded snapshot');
    await contains('0 of 0 loaded imports shown');
    await contains('No older imports in the last loaded page');
    state.list = 'fail'; await button('Refresh');
    await contains('Showing the last loaded snapshot');
    await absent(/No older imports in the last loaded page/);
    state.list = 'populated';
    await button('Try again');
    await contains('5 of 5 loaded imports shown');
    await contains('Extraction partial'); await contains('Status unavailable'); await contains('Completed');
    await contains('verified operating-mode receipt'); await contains('Select that mode');
    await absent(/being imported|\b100%\b/);
    // URL-backed source filter and selected attempt are exercised through actual controls.
    await evaluate(`${ledger}.querySelector('input').focus()`);
    await command('Input.insertText', { text: 'complete' });
    await contains('1 of 5 loaded imports shown');
    await button('Details');
    await contains('The detailed record is for the selected attempt only.');
    await contains('Open this import in Review');
    const selectedUrl = await evaluate('location.href');
    assert.equal(new URL(selectedUrl).searchParams.get('preview_handle'), handle('complete'));
    state.list = 'fail'; await button('Refresh');
    await contains('Showing the last loaded snapshot'); await contains('1 of 5 loaded imports shown');
    assert.equal(await evaluate('location.href'), selectedUrl);
    assert.equal(await evaluate(`${ledger}.querySelector('input').value`), 'complete');
    await button('Load older imports'); await contains('U19 older-page unavailable');
    state.list = 'populated'; await button('Try again');
    await wait(`!${text}.includes('U19 list unavailable')`);
    await contains('U19 older-page unavailable'); // First-page success must not clear a page failure.
    await contains('Showing the last loaded snapshot');
    state.page = 'ok'; await button('Try older imports again');
    await contains('1 of 6 loaded imports shown'); await contains('No older imports in the last loaded page');
    await absent(/Showing the last loaded snapshot|U19 older-page unavailable/);
    assert.equal(await evaluate('location.href'), selectedUrl);
    await screenshot(`${width}-recovered-selection`);
    await command('Page.reload');
    await contains('1 of 5 loaded imports shown'); await contains('Open this import in Review');
    assert.equal(await evaluate('location.href'), selectedUrl);
    // Source-context failure above leaves detail and list usable; reverse the failed dependency.
    state.detail = 'fail'; state.source = 'ok';
    await command('Page.reload');
    await contains('U19 detail unavailable'); await contains('Retained source name.json');
    await contains('1 of 5 loaded imports shown');
    await button('Close'); await absent(/U19 detail unavailable/);
    // Changing server status remounts the ledger, so old success cannot certify the new filter.
    state.list = 'fail';
    await navigate('?status=failed'); await contains('Imports unavailable');
    await absent(/loaded imports shown|No older imports/);
    assert.equal(await evaluate(`${ledger}.querySelector('select').value`), 'failed');
    const overflow = await evaluate('document.documentElement.scrollWidth > innerWidth');
    assert.equal(overflow, false, `${width}px page overflow`);
    results.push({ width, initialFailure: true, emptySuccess: true, staleEmpty: true, refreshAndPageRecovery: true, selectionFilterReopen: true, keyboard: true, failureIsolation: true, lifecycleTruth: true, statusRemount: true, overflow });
  }
  assert.equal(requests.every(request => request.method === 'GET'), true, 'all fixture API requests must be GET');
  console.log(JSON.stringify({ status: 'passed', results, apiRequests: requests.length }));
} catch (error) {
  await writeFile(resolve(proof, 'failure.txt'), String(error.stack));
  await screenshot('failure');
  throw error;
} finally {
  await writeFile(resolve(proof, 'browser-receipt.json'), JSON.stringify({ results, requests, fixtureOnly: true, productionComponents: true, profile }, null, 2));
  await command('Browser.close').catch(() => browser.kill());
  server.close(); server.closeAllConnections();
}
