/** Exercise the real retained workspace through the actual Sources UI at two widths.
 * Inputs: one short-lived machine JWT over stdin and sealed synthetic receipt mounted read-only.
 * Outputs: private HTTP/DOM/screenshot/download/cleanup receipts. Effects: same-origin reads
 * and four fixed local outage markers only. No HTTP substitutions, POST, seed or dispatch.
 * Run only in a separately assigned, attested Linux container; this file grants no runtime slot.
 */
import {spawn} from 'node:child_process';
import {readFile, writeFile, mkdtemp, mkdir, stat} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
import {CHROME, ownedArgs, withOwnedCleanup} from './workspace_browser_lifecycle.mjs';

const ORIGIN = 'http://127.0.0.1:18800';
const UNIT = 'pivot-fixture-689b-source-v1';
const OPERATION = 'pivot-fixture-689b-operation-v1';
const RECEIPT = 'receipt:' + OPERATION;
const BASE = '/api/proffer/workspaces/units/' + UNIT + '/revisions/1';
const QUERY = new URLSearchParams({receipt_id: RECEIPT, mode: 'LIVE'}).toString();
const LANDING = ORIGIN + '/sources?mode=LIVE&root=fixture&unit=' + UNIT + '&operation=' + OPERATION;
const hash = value => createHash('sha256').update(value).digest('hex');
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
const assert = (value, message) => { if (!value) throw Error(message); };
const canonical = value => JSON.stringify(sort(value));
function sort(value) {
  if (Array.isArray(value)) return value.map(sort);
  if (value && typeof value === 'object') return Object.fromEntries(Object.keys(value).sort().map(key => [key, sort(value[key])]));
  return value;
}
async function save(path, value) {
  await writeFile(path, typeof value === 'string' || Buffer.isBuffer(value) ? value : JSON.stringify(value, null, 2), {flag: 'wx', mode: 0o600});
}

/** Receive an existing machine grant without mounting credentials or persisting the token.
 * Inputs: bounded stdin JSON from the owning composition. Output: token in process memory.
 * Effects: closes input after EOF; rejects malformed, oversized or late delivery.
 */
async function receiveToken() {
  const timer = setTimeout(() => process.stdin.destroy(Error('credential channel deadline')), 15000);
  let raw = '';
  try {
    for await (const chunk of process.stdin) {
      raw += chunk.toString('utf8');
      assert(Buffer.byteLength(raw) <= 32768, 'credential channel bound');
    }
    const input = JSON.parse(raw);
    assert(Object.keys(input).join(',') === 'token' && /^[A-Za-z0-9_.-]+$/.test(input.token) && input.token.length > 30, 'machine grant unavailable');
    return input.token;
  } finally { clearTimeout(timer); }
}

/** Execute one cold-profile browser journey with mandatory owned-child cleanup.
 * Inputs: width, short-lived token, retained successful API result. Output: scoped report.
 * Effects: actual Chrome navigation/input, exact original reads/downloads and local markers.
 */
async function journey(width, token, expected) {
  const root = await mkdtemp('/proof/journey-' + width + '-');
  const profile = await mkdtemp(join(root, 'chrome-'));
  const downloads = join(root, 'downloads');
  await mkdir(downloads, {mode: 0o700});
  const browser = spawn(CHROME, ownedArgs(profile), {
    env: {PATH: '/usr/bin:/bin', HOME: root, TMPDIR: root, LANG: 'C.UTF-8'},
    stdio: ['ignore', 'ignore', 'pipe', 'pipe', 'pipe'],
  });
  let fatal = null, closed = false, id = 0, session, buffer = Buffer.alloc(0), outage = false;
  const pending = new Map(), sessions = new Map(), requests = [], responses = [], blocked = [], tasks = new Set();
  const bodies = [], bodyIndex = new Map(), downloadsByGuid = new Map(), checks = [], transportErrors = [];
  let outcome = 'failed';
  let stderr = Buffer.alloc(0), stderrTruncated = false;
  browser.stderr.on('data', chunk => {
    const available = 65536 - stderr.length;
    if (chunk.length > available) stderrTruncated = true;
    if (available > 0) stderr = Buffer.concat([stderr, chunk.subarray(0, available)]);
  });
  const fail = message => { fatal ??= message; };
  const track = task => { tasks.add(task); task.catch(() => fail('browser event processing failed')).finally(() => tasks.delete(task)); };
  function command(method, params = {}, sid = session) {
    if (closed) return Promise.reject(Error('browser already closing'));
    if (fatal && /^(Input\.|Emulation\.|Page\.(navigate|reload))/.test(method)) return Promise.reject(Error(fatal));
    const call = ++id;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => { pending.delete(call); reject(Error('CDP command deadline')); }, 15000);
      pending.set(call, {resolve, reject, timer});
      browser.stdio[3].write(JSON.stringify({id: call, method, params, ...(sid ? {sessionId: sid} : {})}) + '\0');
    });
  }
  async function arm(sid, info) {
    await command('Network.enable', {}, sid);
    await command('Network.setCacheDisabled', {cacheDisabled: true}, sid);
    await command('Network.setBypassServiceWorker', {bypass: true}, sid);
    await command('Fetch.enable', {patterns: [{urlPattern: '*', requestStage: 'Request'}]}, sid);
    await command('Target.setAutoAttach', {autoAttach: true, waitForDebuggerOnStart: true, flatten: true}, sid);
    if (info.type === 'page' || info.type === 'iframe') await command('Page.enable', {}, sid);
    await command('Runtime.enable', {}, sid);
    await command('Runtime.runIfWaitingForDebugger', {}, sid);
  }
  async function paused(params, sid) {
    const request = params.request;
    const url = new URL(request.url);
    const allowed = url.origin === ORIGIN && !url.username && !url.password && ['GET', 'HEAD', 'OPTIONS'].includes(request.method);
    const row = {method: request.method, url: request.url, allowed};
    requests.push(row);
    if (!allowed) {
      blocked.push(row);
      fail('nonread or foreign-origin request blocked');
      await command('Fetch.failRequest', {requestId: params.requestId, errorReason: 'BlockedByClient'}, sid);
      return;
    }
    // Never use global extra headers: a redirected/OOPIF/worker request must pass this guard.
    const headers = Object.entries(request.headers).filter(([name]) => name.toLowerCase() !== 'authorization')
      .map(([name, value]) => ({name, value: String(value)}));
    headers.push({name: 'Authorization', value: 'Bearer ' + token});
    await command('Fetch.continueRequest', {requestId: params.requestId, headers}, sid);
  }
  function response(params, sid) {
    const r = params.response, url = new URL(r.url);
    if (url.origin !== ORIGIN) { fail('foreign-origin response'); return; }
    const row = {url: r.url, status: r.status, mimeType: r.mimeType,
      contentRange: r.headers['Content-Range'] ?? r.headers['content-range'] ?? null};
    const critical = url.pathname.startsWith('/api/proffer/workspaces/') || url.pathname.startsWith('/api/proffer/placement/');
    row.expectedOutage = outage && url.pathname === BASE && r.status === 503;
    row.critical = critical;
    responses.push(row);
    if (r.status >= 400 && critical && !row.expectedOutage) fail('critical application HTTP error');
    if (url.pathname.startsWith('/api/')) bodyIndex.set(sid + ':' + params.requestId, row);
  }
  async function body(params, sid) {
    const row = bodyIndex.get(sid + ':' + params.requestId);
    if (!row || !row.mimeType?.includes('json') || params.encodedDataLength > 2 * 1024 * 1024) return;
    try {
      const result = await command('Network.getResponseBody', {requestId: params.requestId}, sid);
      const raw = Buffer.from(result.body, result.base64Encoded ? 'base64' : 'utf8');
      assert(raw.length <= 2 * 1024 * 1024, 'API body bound');
      bodies.push({...row, sha256: hash(raw), value: JSON.parse(raw.toString('utf8'))});
    } catch { transportErrors.push({kind: 'body_read_unavailable', url: row.url}); }
  }
  browser.stdio[4].on('data', chunk => {
    buffer = Buffer.concat([buffer, chunk]);
    if (buffer.length > 8 * 1024 * 1024) { fail('CDP frame bound'); return; }
    let n;
    while ((n = buffer.indexOf(0)) >= 0) {
      const raw = buffer.subarray(0, n); buffer = buffer.subarray(n + 1);
      if (!raw.length) continue;
      let message;
      try { message = JSON.parse(raw); } catch { fail('invalid CDP frame'); continue; }
      const entry = pending.get(message.id);
      if (entry) {
        clearTimeout(entry.timer); pending.delete(message.id);
        message.error ? entry.reject(Error('CDP command rejected')) : entry.resolve(message.result);
      }
      const p = message.params, sid = message.sessionId;
      if (message.method === 'Target.attachedToTarget') {
        const task = arm(p.sessionId, p.targetInfo);
        sessions.set(p.targetInfo.targetId, {sid: p.sessionId, task}); track(task);
      }
      if (message.method === 'Fetch.requestPaused') track(paused(p, sid));
      if (message.method === 'Network.responseReceived') {
        try { response(p, sid); } catch { fail('invalid network response'); }
      }
      if (message.method === 'Network.loadingFinished') track(body(p, sid));
      if (message.method === 'Network.loadingFailed' && !p.canceled) transportErrors.push({kind: 'loading_failed', requestId: p.requestId, error: p.errorText});
      if (message.method === 'Browser.downloadWillBegin') downloadsByGuid.set(p.guid, {url: p.url, state: 'started'});
      if (message.method === 'Browser.downloadProgress') {
        const item = downloadsByGuid.get(p.guid);
        if (item) Object.assign(item, {state: p.state, bytes: p.receivedBytes});
      }
    }
  });
  for (const stream of [browser.stdio[3], browser.stdio[4]]) stream.on('error', () => fail('browser pipe failed'));
  browser.on('error', () => fail('browser launch failed'));
  browser.on('exit', () => { if (!closed) fail('browser exited during journey'); });
  async function evaluate(expression) {
    if (fatal) throw Error(fatal);
    const value = await command('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true});
    if (fatal) throw Error(fatal);
    assert(!value.exceptionDetails, 'browser expression failed');
    return value.result?.value;
  }
  async function until(check) {
    const deadline = Date.now() + 25000;
    while (Date.now() < deadline) {
      if (fatal) throw Error(fatal);
      if (await check()) return;
      await pause(150);
    }
    throw Error('expected real browser state unavailable');
  }
  async function key(key, code, vk) {
    await command('Input.dispatchKeyEvent', {type: 'keyDown', key, code, windowsVirtualKeyCode: vk,
      ...(key === 'Enter' ? {text: '\r', unmodifiedText: '\r'} : {})});
    await command('Input.dispatchKeyEvent', {type: 'keyUp', key, code, windowsVirtualKeyCode: vk});
  }
  async function activate(expression) {
    const ok = await evaluate(`(()=>{const e=${expression};if(!e||e.disabled)return false;e.scrollIntoView({block:'center'});e.focus();return document.activeElement===e})()`);
    assert(ok, 'real control unavailable');
    await key('Enter', 'Enter', 13);
  }
  const section = `document.querySelector('section[aria-label="Package workspace"]')`;
  const button = label => `[...${section}.querySelectorAll('button')].find(e=>e.textContent.trim()===${JSON.stringify(label)})`;
  const member = id => `[...${section}.querySelectorAll('li')].find(e=>e.querySelector('span')?.textContent===${JSON.stringify(id)})`;
  async function openPlacement() {
    await until(() => evaluate(`!!document.querySelector('input')&&!!${section}`));
    // The real Sources route nests two details elements with the same historical ID.
    const closedSummary = `(()=>{const s=${section};return [...document.querySelectorAll('details')].find(e=>e.contains(s)&&!e.open)?.querySelector(':scope > summary')})()`;
    while (await evaluate(`!!${closedSummary}`)) await activate(closedSummary);
  }
  async function openWorkspace() {
    const previous = bodies.filter(item => new URL(item.url).pathname === BASE && item.status === 200).length;
    await activate(button('Open / reopen workspace'));
    await until(() => bodies.filter(item => new URL(item.url).pathname === BASE && item.status === 200).length > previous);
    const current = bodies.filter(item => new URL(item.url).pathname === BASE && item.status === 200).at(-1);
    assert(canonical(current.value) === canonical(expected.workspace), 'workspace differs from retained API result');
    await until(() => evaluate(`${section}.textContent.includes('Verified Revision 1')`));
  }
  async function snapshot(name) {
    const state = await evaluate(`({url:location.href,width:innerWidth,focused:document.activeElement?.outerHTML,workspace:${section}?.innerText,iframe:${section}?.querySelector('iframe')?.getAttribute('src'),body:document.body.innerText})`);
    await save(join(root, name + '.json'), state);
    const image = await command('Page.captureScreenshot', {format: 'png', captureBeyondViewport: false});
    await save(join(root, name + '.png'), Buffer.from(image.data, 'base64'));
    return state;
  }
  async function handshake(action) {
    const name = action + '-' + width;
    await save('/proof/' + name + '.request.json', {action, width});
    await until(async () => {
      try { return (await readFile('/proof/' + name + '.ack.json', 'utf8')) === 'done'; }
      catch (error) { if (error.code === 'ENOENT') return false; throw error; }
    });
  }
  return withOwnedCleanup(browser, profile, async () => {
    try {
      await save(join(root, 'browser-identity.json'), {pid: browser.pid, profile, argv: browser.spawnargs});
      await command('Target.setAutoAttach', {autoAttach: true, waitForDebuggerOnStart: true, flatten: true}, null);
      const target = await command('Target.createTarget', {url: 'about:blank'}, null);
      await until(async () => sessions.has(target.targetId));
      session = sessions.get(target.targetId).sid;
      await sessions.get(target.targetId).task;
      await command('Emulation.setDeviceMetricsOverride', {width, height: 950, deviceScaleFactor: 1, mobile: false});
      await command('Browser.setDownloadBehavior', {behavior: 'allowAndName', downloadPath: downloads, eventsEnabled: true}, null);
      await save(join(root, 'browser-version.json'), await command('Browser.getVersion', {}, null));
      await command('Page.navigate', {url: LANDING});
      await openPlacement();
      const unitInput = `[...document.querySelectorAll('label')].find(e=>e.textContent.startsWith('Catalog unit ID'))?.querySelector('input')`;
      assert(await evaluate(`(()=>{const e=${unitInput};e.scrollIntoView({block:'center'});e.focus();return e.value===${JSON.stringify(UNIT)}&&document.activeElement===e})()`), 'catalog identity focus');
      await key('Tab', 'Tab', 9);
      assert(await evaluate(`document.activeElement?.value===${JSON.stringify(OPERATION)}`), 'keyboard operation tab order');
      await key('Tab', 'Tab', 9);
      assert(await evaluate(`document.activeElement?.textContent.trim()==='Load / recheck service and proof'`), 'keyboard recheck tab order');
      await key('Enter', 'Enter', 13);
      await until(() => evaluate(`!!${section}&&![...document.querySelectorAll('button')].find(e=>e.textContent.trim()==='Load / recheck service and proof')?.disabled`));
      await openWorkspace();
      checks.push({check: 'keyboard_catalog_operation_recheck', passed: true});
      for (const original of expected.unit.members) {
        const pinned = expected.workspace.members.find(item => item.member_id === original.member_id);
        assert(pinned?.originals.length === 1, 'single exact original required');
        const row = member(pinned.native_locator);
        assert(await evaluate(`${row}?.textContent.includes(${JSON.stringify(pinned.originals[0].provider_version_id)})`), 'provider version absent from member row');
        const before = responses.length;
        await activate(`${row}.querySelector('button')`);
        const originalPath = BASE + '/original?' + QUERY + '&member_id=' + encodeURIComponent(original.member_id);
        await until(() => evaluate(`${section}.querySelector('iframe')?.getAttribute('src')===${JSON.stringify(originalPath)}`));
        await until(async () => responses.slice(before).some(r => r.url === ORIGIN + originalPath && r.status === 200));
        const frame = await evaluate(`(()=>{const e=${section}.querySelector('iframe');return {title:e.title,sandbox:e.getAttribute('sandbox')}})()`);
        assert(frame.title === 'Original preview: ' + pinned.native_locator && frame.sandbox === '', 'exact sandboxed preview unavailable');
        // Real browser fetches supplement the actual iframe and anchor interactions with byte proof.
        const bytes = await evaluate(`(async()=>{const r=await fetch(${JSON.stringify(originalPath)});return {status:r.status,bytes:Array.from(new Uint8Array(await r.arrayBuffer()))}})()`);
        assert(bytes.status === 200 && bytes.bytes.length === original.bytes && hash(Buffer.from(bytes.bytes)) === original.sha256, 'original full byte mismatch');
        const range = await evaluate(`(async()=>{const r=await fetch(${JSON.stringify(originalPath)},{headers:{Range:'bytes=0-9'}});return {status:r.status,range:r.headers.get('content-range'),bytes:Array.from(new Uint8Array(await r.arrayBuffer()))}})()`);
        assert(range.status === 206 && range.range === 'bytes 0-9/' + original.bytes && canonical(range.bytes) === canonical(bytes.bytes.slice(0, 10)), 'original range mismatch');
        const oldDownloads = new Set(downloadsByGuid.keys());
        await activate(`${row}.querySelector('a')`);
        let download;
        await until(async () => {
          download = [...downloadsByGuid].find(([guid, item]) => !oldDownloads.has(guid) && item.state === 'completed' && item.url === ORIGIN + originalPath + '&download=true');
          // URLSearchParams appends download after member_id in the production component.
          return !!download;
        });
        assert(/^[0-9a-f-]{36}$/.test(download[0]), 'download GUID invalid');
        const downloaded = await readFile(join(downloads, download[0]));
        assert(downloaded.length === original.bytes && hash(downloaded) === original.sha256, 'download anchor byte mismatch');
        checks.push({check: 'preview_download_range', member: original.member_id, sha256: original.sha256, bytes: original.bytes, version: pinned.originals[0].provider_version_id});
      }
      const prior = await snapshot('before-outage');
      outage = true;
      await handshake('stop');
      const errorCount = responses.filter(r => r.expectedOutage).length;
      await activate(button('Open / reopen workspace'));
      await until(async () => responses.filter(r => r.expectedOutage).length > errorCount);
      await until(() => evaluate(`${section}.innerText.includes('Last verified view; current readback is unconfirmed.')`));
      const failed = await snapshot('service-unavailable');
      assert(failed.iframe === prior.iframe && failed.workspace.includes('conversation.json') && failed.workspace.includes('draft.md'), 'failed reopen lost selected original or member list');
      await handshake('start');
      outage = false;
      await openWorkspace();
      const restored = await snapshot('service-recovered');
      assert(restored.iframe === prior.iframe, 'recovery lost selected original');
      checks.push({check: 'owned_service_outage_reopen_preserves_selection', passed: true});
      await command('Page.reload', {ignoreCache: true});
      await openPlacement();
      await openWorkspace();
      await snapshot('cold-page-reload');
      assert(await evaluate(`location.href===${JSON.stringify(LANDING)}`), 'reload changed pinned navigation');
      checks.push({check: 'reload_same_unit_revision_receipt', passed: true});
      assert(!fatal && blocked.length === 0, 'request guard failed');
      outcome = 'passed';
      return {width, outcome, checks, directory: root};
    } catch (error) {
      await save(join(root, 'failure.json'), {error: error.message, fatal}).catch(() => {});
      throw error;
    } finally {
      await Promise.allSettled([...tasks]);
      if (fatal) outcome = 'failed';
      // Token/header values are deliberately absent from every retained transport record.
      await save(join(root, 'transport.json'), {requests, blocked, responses, transportErrors});
      await save(join(root, 'api-bodies.json'), bodies);
      await save(join(root, 'report.json'), {outcome, width, checks, fatal,
        actualUI: true, syntheticHTTP: false, requestsReadOnly: blocked.length === 0,
        ancillaryErrors: responses.filter(r => r.status >= 400 && !r.critical),
        fullApplicationAcceptance: false, productionDeployment: false});
      if (fatal) throw Error(fatal);
    }
  }, async cleanup => {
    closed = true;
    for (const entry of pending.values()) { clearTimeout(entry.timer); entry.reject(Error('owned browser closed')); }
    pending.clear();
    // Sandbox diagnostics are private/bounded; never repeat the in-memory bearer value.
    await save(join(root, 'chrome-stderr.json'), {truncated: stderrTruncated,
      text: stderr.toString('utf8').split(token).join('[redacted-machine-token]')});
    await save(join(root, 'cleanup.json'), {...cleanup, pid: browser.pid, profile});
  });
}

/** Verify retained proof, classify actual auth rejection and run two owned cold browsers.
 * Inputs: fixed mounts and stdin token. Output: exclusive overall receipt. Effects: bounded
 * reads only. Signal/outer container lifetime closure belongs to the reviewed composition.
 */
async function main() {
  assert(process.platform === 'linux' && process.getuid() === 1000, 'assigned Linux browser identity required');
  process.umask(0o077);
  const proof = await stat('/proof');
  assert(proof.uid === 1000 && (proof.mode & 0o077) === 0, 'private proof directory required');
  const raw = await readFile('/fixture/api-journey-receipt.json');
  assert(hash(raw) === 'f717eefb8a20c45967ff546142596a1f382502c624b511f2ab59c883e0d31215', 'retained API receipt changed');
  const expected = JSON.parse(raw);
  assert(expected.status === 'passed' && expected.unit.unit_id === UNIT && expected.unit.revision === '1' && expected.receipt.receipt_id === RECEIPT, 'retained selection changed');
  const token = await receiveToken();
  const endpoint = ORIGIN + '/api/proffer/placement/units/' + UNIT;
  const unauth = await fetch(endpoint, {redirect: 'manual', signal: AbortSignal.timeout(10000)});
  const denial = await unauth.json();
  assert(unauth.status === 403 && denial.detail === 'Authentication gateway not configured', 'frozen fixture unauthenticated denial changed');
  const auth = await fetch(endpoint, {headers: {Authorization: 'Bearer ' + token}, redirect: 'manual', signal: AbortSignal.timeout(10000)});
  const actual = await auth.json();
  assert(auth.status === 200 && canonical(actual) === canonical(expected.unit), 'normal signed identity or pinned catalog read failed');
  await save('/proof/auth-readback.json', {unauthenticatedStatus: unauth.status, denial, authenticatedStatus: auth.status, unitMatches: true});
  const results = [];
  try {
    for (const width of [1440, 390]) results.push(await journey(width, token, expected));
    await save('/proof/browser-receipt.json', {status: 'passed', results, scope: 'retained workspace browser reopening only; ancillary errors separate; no extraction/adoption/restore/deployment claim'});
  } catch (error) {
    await save('/proof/browser-receipt.json', {status: 'failed', results, error: error.message});
    throw error;
  }
}

const watchdog = setTimeout(() => { process.stderr.write('browser driver deadline reached\n'); process.exit(1); }, 600000);
main().then(() => { clearTimeout(watchdog); process.stdout.write('retained workspace browser completed\n'); })
  .catch(() => { clearTimeout(watchdog); process.stderr.write('retained workspace browser failed; private evidence retained\n'); process.exitCode = 1; });
