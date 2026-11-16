/** Inspect the deployed reader in an owned tab of the existing VPS browser.
 * Inputs: existing devbox machine login and browser debugging-port file.
 * Outputs: metadata-only JSON receipt and local UI screenshots in this task directory.
 * Effects: login plus GET navigation; no source selection, ingestion or case mutation.
 * Run only inside the existing VPS devbox. Other browser targets are never selected.
 */
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';

const root = '/home/kasm-user/work/messaging-elt-01a1d85b/viewer';
mkdirSync(root, { recursive: true });
const env = Object.fromEntries(readFileSync('/run/secrets/devbox-keycloak.env', 'utf8').split(/\r?\n/)
  .map(line => /^([A-Z_]+)=(.*)$/.exec(line)).filter(Boolean)
  .map(match => [match[1], match[2].trim().replace(/^['"]|['"]$/g, '')]));
const grant = await fetch(env.KEYCLOAK_TOKEN_URL, { method: 'POST', signal: AbortSignal.timeout(30000),
  body: new URLSearchParams({ grant_type: 'client_credentials', client_id: env.KEYCLOAK_CLIENT_ID,
    client_secret: env.KEYCLOAK_CLIENT_SECRET }) });
if (!grant.ok) throw Error('Existing devbox login failed: ' + grant.status);
const token = (await grant.json()).access_token;
const port = readFileSync('/home/kasm-user/work/messaging-elt-01a1d85b/viewer-profile/DevToolsActivePort', 'utf8').split('\n')[0];
const control = 'http://127.0.0.1:' + port;
const target = await (await fetch(control + '/json/new?about:blank', { method: 'PUT' })).json();
if (!target.webSocketDebuggerUrl) throw Error('Could not create an independent browser target');
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
let seq = 0;
const pending = new Map();
const network = [];
const exceptions = [];
const send = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++seq;
  const timer = setTimeout(() => { pending.delete(id); reject(Error('CDP timeout: ' + method)); }, 20000);
  pending.set(id, { resolve: value => { clearTimeout(timer); resolve(value); }, reject });
  ws.send(JSON.stringify({ id, method, params }));
});
ws.onmessage = event => {
  const message = JSON.parse(event.data);
  if (message.id) {
    const entry = pending.get(message.id);
    if (entry) { pending.delete(message.id); message.error ? entry.reject(message.error) : entry.resolve(message.result); }
  } else if (message.method === 'Fetch.requestPaused') {
    const request = message.params;
    const headers = Object.entries(request.request.headers).filter(([key]) => key.toLowerCase() !== 'authorization')
      .map(([name, value]) => ({ name, value: String(value) }));
    if (new URL(request.request.url).origin === 'https://workbench.tilapia-skilift.ts.net') {
      headers.push({ name: 'Authorization', value: 'Bearer ' + token });
    }
    void send('Fetch.continueRequest', { requestId: request.requestId, headers });
  } else if (message.method === 'Network.responseReceived') {
    const response = message.params.response;
    const url = new URL(response.url);
    if (url.origin === 'https://workbench.tilapia-skilift.ts.net') network.push({ path: url.pathname, status: response.status });
  } else if (message.method === 'Runtime.exceptionThrown') exceptions.push(message.params.exceptionDetails.text);
};
const evaluate = async expression => {
  const response = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
  if (response.exceptionDetails) throw Error(response.exceptionDetails.text);
  return response.result?.value;
};
const receipt = { browser: 'installed VPS browser; task-owned process/profile and independent target', routes: [], network, exceptions };
try {
  await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable');
  await send('Fetch.enable', { patterns: [{ urlPattern: 'https://workbench.tilapia-skilift.ts.net/*' }] });
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false });
  for (const path of ['/read', '/workspace?view=messages', '/workspace?view=context']) {
    await send('Page.navigate', { url: 'https://workbench.tilapia-skilift.ts.net' + path });
    await new Promise(resolve => setTimeout(resolve, 7000));
    const state = await evaluate(`({url:location.href,title:document.title,
      headings:[...document.querySelectorAll('h1,h2,h3')].map(e=>e.textContent.trim()).slice(0,40),
      buttons:[...document.querySelectorAll('button')].filter(e=>e.getBoundingClientRect().width).map(e=>({text:e.textContent.trim(),aria:e.getAttribute('aria-label'),disabled:e.disabled})).slice(0,60),
      bubbles:document.querySelectorAll('[data-testid="message-bubble"]').length,
      alerts:[...document.querySelectorAll('[role="alert"]')].map(e=>e.textContent.trim()).slice(0,10),
      emptyState:document.body.innerText.match(/(?:No [^\\n]{0,120}|Select [^\\n]{0,120}|not connected[^\\n]{0,120}|not available[^\\n]{0,120})/gi)?.slice(0,15)??[]})`);
    const name = path.startsWith('/read') ? 'read' : path.includes('messages') ? 'workspace-messages' : 'workspace-context';
    const screenshot = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false });
    writeFileSync(root + '/' + name + '.png', Buffer.from(screenshot.data, 'base64'));
    receipt.routes.push({ path, ...state, screenshot: root + '/' + name + '.png' });
  }
} finally {
  writeFileSync(root + '/receipt.json', JSON.stringify(receipt, null, 2));
  await send('Fetch.disable').catch(() => {});
  // This process uses only this task's viewer-profile, never the other chat's browser.
  await send('Browser.close').catch(() => {}); ws.close();
}
console.log(JSON.stringify(receipt, null, 2));
