/** Exercise the actual SBV reader/editor with real loopback API and SurrealKV fixtures.
 * Inputs: this task's VPS Chrome profile and existing task directory. Outputs: assertions,
 * screenshots and network metadata. Effects: synthetic review writes only, no case data.
 * Run only inside the existing devbox; close only this script's owned browser process.
 */
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
const root = '/home/kasm-user/work/message-editor-01a1d85b';
mkdirSync(root + '/browser', { recursive: true });
let control;
for (let attempt = 0; attempt < 60; attempt++) {
  try {
    const [port, path] = readFileSync(root + '/chrome-static-profile/DevToolsActivePort', 'utf8').split('\n');
    const candidate = 'http://127.0.0.1:' + port;
    const version = await (await fetch(candidate + '/json/version', { signal: AbortSignal.timeout(1000) })).json();
    if (path && version.webSocketDebuggerUrl?.endsWith(path)) { control = candidate; break; }
  } catch { /* The owned browser can take time to initialize under shared devbox load. */ }
  await new Promise(resolve => setTimeout(resolve, 500));
}
if (!control) throw Error('Task-owned browser debugging endpoint did not become ready');
const exceptions = [], network = [], assertions = [];
const sockets = [];
async function tab() {
  const target = await (await fetch(control + '/json/new?about:blank', { method: 'PUT' })).json();
  const ws = new WebSocket(target.webSocketDebuggerUrl); sockets.push(ws);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
  let sequence = 0;
  const pending = new Map();
  function send(method, params = {}) {
    return new Promise((resolve, reject) => {
      const id = ++sequence;
      const timer = setTimeout(() => { pending.delete(id); reject(Error('CDP timeout: ' + method)); }, 20000);
      pending.set(id, { resolve: result => { clearTimeout(timer); resolve(result); }, reject });
      ws.send(JSON.stringify({ id, method, params }));
    });
  }
  ws.onmessage = event => {
    const message = JSON.parse(event.data);
    if (message.id) { const task = pending.get(message.id); if (task) { pending.delete(message.id); message.error ? task.reject(message.error) : task.resolve(message.result); } }
    else if (message.method === 'Runtime.exceptionThrown') exceptions.push(message.params.exceptionDetails.text);
    else if (message.method === 'Network.responseReceived') {
      const response = message.params.response;
      if (response.url.includes('/api/')) network.push({ path: new URL(response.url).pathname, status: response.status });
    }
  };
  async function evaluate(expression) {
    const response = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (response.exceptionDetails) throw Error(response.exceptionDetails.text);
    return response.result?.value;
  }
  async function wait(expression, label) {
    for (let attempt = 0; attempt < 100; attempt++) {
      if (await evaluate(expression)) { if (label) assertions.push(label); return; }
      await new Promise(resolve => setTimeout(resolve, 200));
    }
    throw Error('UI check timed out: ' + (label || expression));
  }
  const button = text => evaluate(`(()=>{const b=[...document.querySelectorAll('button')].find(e=>e.textContent.trim()===${JSON.stringify(text)});if(!b)throw Error('Button missing');b.click();})()`);
  const field = (label, value) => evaluate(`(()=>{const e=document.querySelector('[aria-label="${label}"]');if(!e)throw Error('Field missing');const p=e.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:e.tagName==='SELECT'?HTMLSelectElement.prototype:HTMLInputElement.prototype;Object.getOwnPropertyDescriptor(p,'value').set.call(e,${JSON.stringify(value)});e.dispatchEvent(new Event(e.tagName==='SELECT'?'change':'input',{bubbles:true}));})()`);
  async function open() {
    await send('Page.navigate', { url: 'http://127.0.0.1:8188/editor-fixture.html' });
    await wait(`!![...document.querySelectorAll('button')].find(b=>b.textContent==='Readable')`);
    await button('Readable');
    await wait(`document.querySelectorAll('[data-testid="message-bubble"]').length===2`, 'two actual SBV message bubbles rendered');
    await wait(`!![...document.querySelectorAll('button')].find(b=>b.textContent.trim()==='Edit message data')`);
  }
  await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1600, height: 1100, deviceScaleFactor: 1, mobile: false });
  return { send, evaluate, wait, button, field, open };
}
let first;
try {
  first = await tab(); await first.open();
  await first.button('Edit message data');
  await first.field('Sender', 'Corrected fixture sender');
  await first.field('Recipients', 'Corrected fixture recipient');
  await first.field('Direction', 'outgoing');
  await first.field('Validation', 'confirmed');
  await first.field('Review note / reason', 'Browser check: compared synthetic source participants.');
  const editing = await first.send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(root + '/browser/editing.png', Buffer.from(editing.data, 'base64'));
  await first.button('Save message data');
  await first.wait(`document.querySelector('[data-native-id="sms:0"]')?.textContent.includes('Corrected fixture sender')`, 'save updated the SBV bubble from API readback');
  await first.open();
  await first.wait(`document.querySelector('[aria-label="Message data editor"]')?.textContent.includes('Corrected fixture sender')`, 'reload retained saved sender');
  await first.evaluate(`document.querySelector('[aria-label="Message data editor"] details').open=true`);
  await first.wait(`document.querySelector('[aria-label="Message data editor"]')?.textContent.includes('fixture-operator')`, 'history displayed persisted actor and revision');
  const second = await tab(); await second.open(); await second.button('Edit message data');
  await second.field('Sender', 'Stale browser draft');
  await second.field('Review note / reason', 'This stale draft must not overwrite.');
  await first.button('Edit message data'); await first.field('Sender', 'Current fixture sender');
  await first.field('Review note / reason', 'Current browser revision.'); await first.button('Save message data');
  await first.wait(`document.querySelector('[data-native-id="sms:0"]')?.textContent.includes('Current fixture sender')`, 'second revision updated viewer');
  await second.button('Save message data');
  await second.wait(`document.querySelector('[role="alert"]')?.textContent.includes('Message data changed')`, 'stale browser save showed explicit conflict');
  await second.wait(`document.querySelector('[aria-label="Sender"]')?.value==='Stale browser draft'`, 'conflict retained unsaved draft');
  await first.button('Edit message data'); await first.button('Use source values');
  await first.field('Review note / reason', 'Restore synthetic source mapping.'); await first.button('Save message data');
  await first.wait(`document.querySelector('[data-native-id="sms:0"]')?.textContent.includes('Fixture sender')`, 'restore source values persisted and refreshed bubble');
  await first.evaluate(`document.querySelector('[aria-label="Message record preview"] button').click()`);
  await first.wait(`document.querySelector('[aria-label="Original message record"]')?.textContent.includes("fixture='true'")`, 'untouched retained original remained visible');
  await first.button('Edit message data'); await first.field('Sender', 'Unsaved switch draft');
  await first.evaluate(`document.querySelector('[data-native-id="sms:1"] button').click()`);
  await first.wait(`document.querySelector('[aria-label="Message data editor"]')?.textContent.includes('Fixture recipient')&&!document.querySelector('[aria-label="Sender"]')`, 'record switch discarded no saved values and did not carry draft across messages');
  const image = await first.send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(root + '/browser/reader-editor.png', Buffer.from(image.data, 'base64'));
  const state = await first.evaluate(`({overflow:document.documentElement.scrollWidth>innerWidth,editor:!!document.querySelector('[aria-label="Message data editor"]'),bubbles:document.querySelectorAll('[data-testid="message-bubble"]').length})`);
  if (state.overflow) throw Error('Page overflow at desktop width');
  assertions.push('no document overflow at 1600px');
  if (exceptions.length) throw Error('Browser runtime exception');
  console.log(JSON.stringify({ assertions, exceptions, state, network }, null, 2));
} finally {
  writeFileSync(root + '/browser/receipt.json', JSON.stringify({ assertions, exceptions, network }, null, 2));
  if (first) await first.send('Browser.close').catch(() => {});
  for (const ws of sockets) ws.close();
}
