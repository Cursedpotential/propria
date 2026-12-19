import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {readFileSync} from 'node:fs';
import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import {createInterface} from 'node:readline';
import {fileURLToPath} from 'node:url';

const root = new URL('../../',import.meta.url);
const require = createRequire(new URL('qa/tiles/package.json',root));
const {chromium} = require('playwright');
const bridge = spawn(fileURLToPath(new URL('release/.venv/bin/python',root)),[
  fileURLToPath(new URL('bridge.py',import.meta.url))
],{stdio:['pipe','pipe','inherit']});
let requestId = 0;
const pending = new Map();
createInterface({input:bridge.stdout}).on('line',line => {
  const {id,result,error} = JSON.parse(line);
  const entry = pending.get(id);
  if (!entry) return;
  pending.delete(id);
  clearTimeout(entry.timer);
  if (error) entry.reject(Error(error));
  else entry.resolve(result);
});
const calls = [];
function call(name,args) {
  calls.push({name,args});
  return new Promise((resolve,reject) => {
    const id = ++requestId;
    const timer = setTimeout(()=>{
      pending.delete(id);
      reject(Error('Real MCP bridge timed out'));
    },45000);
    pending.set(id,{resolve,reject,timer});
    bridge.stdin.write(JSON.stringify({id,name,args})+String.fromCharCode(10));
  });
}
const host = `<!doctype html><style>body{margin:0}iframe{width:100%;height:1100px;border:0}</style>
<script>
addEventListener('message',async event=>{
  const frame=document.querySelector('iframe');
  const request=event.data;
  if(event.source!==frame.contentWindow || request?.jsonrpc!=='2.0' || request.id===undefined) return;
  let response={jsonrpc:'2.0',id:request.id};
  try {
    if(request.method==='ui/initialize') response.result={protocolVersion:'2026-01-26',hostInfo:{name:'Native MCP Browser Harness',version:'1'},hostCapabilities:{}};
    else if(request.method==='tools/call') {
      const result=await fetch('/tools',{method:'POST',body:JSON.stringify(request.params)});
      if (!result.ok) throw Error(await result.text());
      response.result=await result.json();
    } else throw Error('Unknown host request '+request.method);
  } catch(error) {response.error={code:-32000,message:error.message};}
  event.source.postMessage(response,'*');
});
</script><iframe title="Geo workspace" src="/workspace"></iframe>`;
const server = createServer(async (req,res)=>{
  try {
    if (req.url==='/') res.writeHead(200,{'content-type':'text/html'}).end(host);
    else if (req.url==='/workspace') res.writeHead(200,{'content-type':'text/html'}).end(readFileSync(new URL('release/workspace.html',root)));
    else if (req.method==='POST' && req.url==='/tools') {
      let text='';
      for await (const part of req) text += part;
      const request=JSON.parse(text);
      res.writeHead(200,{'content-type':'application/json'}).end(JSON.stringify(await call(request.name,request.arguments)));
    } else res.writeHead(404).end();
  } catch(error) {res.writeHead(500).end(error.message);}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
let browser;
try {
  browser = await chromium.launch();
  const page = await browser.newPage({viewport:{width:1100,height:900}});
  const failures=[];
  page.on('pageerror', error=>failures.push(error.message));
  await page.goto('http://127.0.0.1:'+server.address().port);
  const app=page.frameLocator('iframe');
  await app.getByText('Gap-limited coverage',{exact:true}).waitFor();
  assert.equal(await app.locator('#operation').inputValue(),'episodes');
  assert.match(await app.locator('#summary').innerText(),/240 s\s+Gap-limited coverage/);
  assert.match(await app.locator('#summary').innerText(),/86,520 s\s+First-to-last span/);
  assert.equal(await app.locator('.coverage').count(),4);
  assert.equal(await app.locator('.dot').count(),6);
  console.log('Default registered episodes example: 86,520 s span, 240 s coverage, two episodes, six observations rendered.');
  const args=JSON.parse(await app.getByLabel('Arguments (JSON)').inputValue());
  args.gap_s=30;
  await app.getByLabel('Arguments (JSON)').fill(JSON.stringify(args));
  await app.getByRole('button',{name:'Run operation',exact:true}).click();
  await app.getByText('Run completed',{exact:true}).waitFor();
  assert.match(await app.locator('#summary').innerText(),/0 s\s+Gap-limited coverage/);
  assert.equal(await app.locator('.coverage').count(),0);
  console.log('Edited gap to 30 seconds: runtime returned zero coverage, and the browser removed the support intervals.');
  await app.getByRole('button',{name:'Code Mode',exact:true}).click();
  const code='r = geo.episodes(points=vars.points, gap_s=vars.gap_s)' + String.fromCharCode(10) + 'r.clusters[0].supported_s';
  await app.getByLabel('Program',{exact:true}).fill(code);
  await app.getByRole('button',{name:'Run program',exact:true}).click();
  await app.getByText('Run completed',{exact:true}).waitFor();
  assert.equal(await app.locator('#result-json').innerText(),'240');
  console.log('Code Mode executed a bound program and rendered the projected scalar 240.');
  await app.getByRole('button',{name:'Skills & references',exact:true}).click();
  await app.locator('#skills button').first().waitFor();
  assert.equal(await app.locator('#skills button').count(),6);
  for (const button of await app.locator('#skills button').all()) {
    const name=await button.evaluate(element=>element.firstChild.textContent);
    await button.click();
    await app.locator('#document-text').waitFor({state:'visible'});
    assert((await app.locator('#document-text').innerText()).includes('name: '+name));
  }
  await app.locator('#files button').filter({hasText:'references/'}).first().click();
  await app.locator('#document-text').waitFor({state:'visible'});
  assert((await app.locator('#document-text').innerText()).length>30);
  await app.locator('#knowledge-query').fill('zzzz-no-matches');
  await app.getByText('No matching titles or paths.').waitFor();
  console.log('Opened all six registered skills and a live shared reference; no-match filtering verified.');
  const lookup = await call('geo_code_search',{operation:'deployments'});
  const deploymentsAvailable=lookup.structuredContent.operations.some(spec=>spec.name==='deployments');
  assert.equal(await app.locator('#deployments-card').isVisible(),deploymentsAvailable);
  if (deploymentsAvailable) {
    await app.getByRole('button',{name:'Load deployments'}).click();
    await app.getByRole('button',{name:'Load deployments'}).waitFor({state:'visible'});
    console.log('Private deployment selector exposed; no endpoint identities logged.');
  } else {
    console.log('Private deployment selector hidden against the live release catalog.');
  }
  await page.setViewportSize({width:390,height:844});
  await app.getByRole('button',{name:'Operations',exact:true}).click();
  const fits = await app.locator('body').evaluate(body=>body.scrollWidth<=390);
  assert(fits);
  assert.deepEqual(failures,[]);
  console.log('Chromium '+browser.version()+': responsive at 390 px, no browser exceptions, '+calls.length+' real MCP tool calls.');
} finally {
  await browser?.close();
  server.close();
  bridge.stdin.end();
}
