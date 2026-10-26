// VPS-only real application and Glide journey. Synthetic HTTP is the only fixture boundary.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import { extname, join, resolve, sep } from 'node:path';
if (process.platform === 'win32' || !process.env.SMOKE_BROWSER) throw Error('VPS browser required');
const root = resolve('dist');
const receiptRoot = resolve(process.env.U02_RECEIPTS || 'u02-receipts');
await mkdir(receiptRoot, {recursive:true});
await mkdir('test-browser-profiles', {recursive:true});
const profile = await mkdtemp(resolve('test-browser-profiles/u02-'));
const mime={'.html':'text/html','.js':'text/javascript','.css':'text/css','.svg':'image/svg+xml'};
const objects=Array.from({length:600},(_,i)=>({kind:'object',key:`folder-${i}/same.pdf`,name:'same.pdf',source_ref:`b2://synthetic/folder-${i}/same.pdf`,byte_length:100+i,etag:`etag-${i}`,last_modified:null,source_location:'b2',bucket:'synthetic',relative_parent:`folder-${i}/`,extension:'pdf',file_kind:'document'}));
const matter={id:'11111111-1111-4111-8111-111111111111',title:'Synthetic case',matter_mode:'LIVE',admitted_court_case_id:'22222222-2222-4222-8222-222222222222',court_cases:[{id:'22222222-2222-4222-8222-222222222222',case_number:'SYNTHETIC',is_primary:true}],counts:{}};
const http=[];
let scenario='normal';
let holdPages=false;
let allowStarts=false;
let mismatchVersion=false;
const server=createServer(async(req,res)=>{
 try {
  const url=new URL(req.url,'http://localhost');
  if(url.pathname.startsWith('/api/')) {
   const chunks=[];for await(const c of req) chunks.push(c);
   const body=Buffer.concat(chunks).toString();http.push({method:req.method,url:url.pathname+url.search,body});
   let data=null,status=200;
   if(url.pathname==='/api/matters')data={data:[matter],total:1};
   else if(url.pathname===`/api/matters/${matter.id}`)data=matter;
   else if(url.pathname==='/api/proffer/sources'){
    const token=url.searchParams.get('continuation_token');const page=token?Number(token):0;
    if(token && holdPages)await new Promise(r=>setTimeout(r,1000));
    if(token && scenario==='error'){status=503;data={detail:'Synthetic next page unavailable'};}
    else {const end=(page===2 && scenario!=='endless') || scenario==='exhausted';data={matter_mode:'LIVE',source:'casebible-raw',prefix:url.searchParams.get('prefix')||'',delimiter:'/',filter:'',filter_applied:false,filter_scope:'root',search_complete:end,scanned_count:200,scan_limit_reached:false,available_file_types:['pdf'],page_size:200,is_truncated:!end,continuation_token:end?null:scenario==='missing'?null:scenario==='repeated'?'1':String(page+1),objects:scenario==='endless'?[]:objects.slice(page*200,(page+1)*200),prefixes:[],available_roots:[{root_id:'synthetic-root',root_ref:'b2://synthetic/',label:'Synthetic files',source_location:'b2',bucket:'synthetic',temporary:false}],active_root_id:'synthetic-root'};}
   }
   else if(url.pathname==='/api/proffer/source-inspection'){const o=objects.find(o=>o.key===url.searchParams.get('key'));data={...o,matter_mode:'LIVE',active_root_id:'synthetic-root',provider_version_id:mismatchVersion?'unexpected-version':url.searchParams.get('expected_provider_version_id')||`provider-${o?.etag}`,preview_kind:'unsupported',sha256:null,digest_status:'not_computed',content_type:'application/pdf',parser_preflight:{declared_format:'pdf',route_label:'PDF',basis:'filename_extension',authoritative:false}};}
   else if(url.pathname==='/api/proffer/start' && allowStarts){status=202;data={matter_mode:'LIVE',preview_handle:'synthetic-preview',workflow_id:'synthetic-workflow',run_id:'synthetic-run'};}
   else if(url.pathname==='/api/proffer/decoded/exists')data={items:[]};
   else if(url.pathname==='/api/intake/discovery/unit-lookup')data={units:[],members:[]};
   else if(url.pathname==='/api/proffer/resources' || url.pathname.includes('unit-marks'))data={items:[]};
   else if(url.pathname.includes('case-identity'))data={people:[]};
   else {status=404;data={detail:'No synthetic record'};}
   res.writeHead(status,{'content-type':'application/json'}).end(JSON.stringify(data));return;
  }
  let path=resolve(root,`.${decodeURIComponent(url.pathname)}`);
  if(!path.startsWith(root+sep)){res.writeHead(403).end();return;}
  if(!extname(path))path=join(root,'index.html');
  const data=await readFile(path);res.writeHead(200,{'content-type':mime[extname(path)]||'application/octet-stream'}).end(data);
 }catch(e){res.writeHead(500).end(String(e));}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const browser=spawn(process.env.SMOKE_BROWSER,['--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check','--remote-debugging-pipe',`--user-data-dir=${profile}`,'about:blank'],{stdio:['ignore','ignore','pipe','pipe','pipe']});
// Same pipe protocol as the retained matter-flow.smoke.test.mjs sibling.
let nextId = 1;
let buffer = Buffer.alloc(0);
const pending = new Map();
const requests = [];
const browserErrors = [];
browser.stderr.on("data", (chunk) => browserErrors.push(chunk.toString()));
// Reject pending protocol requests if Chrome cannot start (e.g. wrong container user).
for (const stream of [browser.stdio[3], browser.stdio[4]]) {
  stream.on("error", (error) => {
    for (const waiter of pending.values()) {
      clearTimeout(waiter.timer);
      waiter.reject(new Error(`${error.message}\n${browserErrors.join("")}`));
    }
    pending.clear();
  });
}
browser.stdio[4].on("data", (chunk) => {
  buffer = Buffer.concat([buffer, chunk]);
  let end;
  while ((end = buffer.indexOf(0)) !== -1) {
    const raw = buffer.subarray(0, end).toString();
    buffer = buffer.subarray(end + 1);
    if (!raw) continue;
    const message = JSON.parse(raw);
    if (message.method === "Network.requestWillBeSent") requests.push({ method: message.params.request.method, url: message.params.request.url });
    const waiter = pending.get(message.id);
    if (waiter) {
      pending.delete(message.id);
      clearTimeout(waiter.timer);
      if (message.error) waiter.reject(new Error(JSON.stringify(message.error)));
      else waiter.accept(message.result);
    }
  }
});

/** Send one bounded browser command; returns its result and rejects timeout/protocol errors. */
function command(method, params = {}, sessionId) {
  const id = nextId++;
  return new Promise((accept, reject) => {
    const timer = setTimeout(() => { pending.delete(id); reject(new Error(`Timeout: ${method}`)); }, 15000);
    pending.set(id, { accept, reject, timer });
    browser.stdio[3].write(`${JSON.stringify({ id, method, params, sessionId })}\0`);
  });
}
let session;
/** Evaluate fixture DOM state in the VPS browser; exceptions fail the journey. */
async function evaluate(expression) {
  const result = await command("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true }, session);
  if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails));
  return result.result?.value;
}
/** Await a specific rendered condition without treating elapsed time as success. */
async function waitFor(expression) {
  const until = Date.now() + 15000;
  while (Date.now() < until) {
    try { if (await evaluate(`Boolean(document.body && (${expression}))`)) return; }
    catch (error) { if (!/navigated|context|closed/.test(String(error))) throw error; }
    await new Promise((done) => setTimeout(done, 75));
  }
  throw new Error(`Condition not met: ${expression}`);
}
/** Deliver an actual keyboard event to the focused control, including modifier state. */
async function key(key, code, virtualKey, modifiers = 0) {
  await command("Input.dispatchKeyEvent", { type: "keyDown", key, code, windowsVirtualKeyCode: virtualKey, nativeVirtualKeyCode: virtualKey, modifiers,
    ...(key === "Enter" ? { text: "\r", unmodifiedText: "\r" } : {}),
  }, session);
  await command("Input.dispatchKeyEvent", { type: "keyUp", key, code, windowsVirtualKeyCode: virtualKey, modifiers }, session);
}
/** Capture the actual viewport as a durable visual-check artifact. */
async function screenshot(name) {
  await evaluate(`Promise.allSettled(document.getAnimations().map(animation => animation.finished)).then(() => true)`);
  const image = await command("Page.captureScreenshot", { format: "png" }, session);
  await writeFile(join(receiptRoot, name), Buffer.from(image.data, "base64"));
}

const results=[];
const navKey='sources-navigation-v1:'+JSON.stringify(['LIVE','synthetic-root','', '']);
const saved=(refs,row=450)=>({selectedRef:objects[0].source_ref,selectedFolder:null,selectedFolders:[],checkedRefs:refs,selectedObject:objects[0],providerVersion:'retained-v1',query:'',appliedFilter:'',scrollRow:row});
const button=text=>`[...document.querySelectorAll('button')].find(e=>e.textContent.trim()===${JSON.stringify(text)})`;
async function activate(text){await waitFor(button(text));await evaluate(`${button(text)}.focus()`);await key('Enter','Enter',13);}
let navigationSequence=0;
async function navigate(state){
 const marker=++navigationSequence;
 const seed=await command('Page.addScriptToEvaluateOnNewDocument',{source:`sessionStorage.setItem(${JSON.stringify(navKey)},${JSON.stringify(JSON.stringify(state))});window.u02SeedReady=${marker};`},session);
 await command('Page.navigate',{url:`http://127.0.0.1:${server.address().port}/sources?root=synthetic-root&prefix=&mode=LIVE`},session);
 await waitFor(`window.u02SeedReady===${marker} && document.querySelector('[data-testid="sources-screen"]') && (document.querySelector('[data-testid="source-rows-grid"] canvas') || document.body.innerText.includes('No files on this page'))`);
 await command('Page.removeScriptToEvaluateOnNewDocument',{identifier:seed.identifier},session);
}

try{
 const target=await command('Target.createTarget',{url:'about:blank'});
 session=(await command('Target.attachToTarget',{targetId:target.targetId,flatten:true})).sessionId;
 await command('Page.enable',{},session);
 await command('Network.enable',{},session);
 await command('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false},session);
 await navigate(saved([objects[10].source_ref,objects[450].source_ref]));
 await new Promise(r=>setTimeout(r,500));
 const before=await evaluate(`({body:document.body.innerText,nav:JSON.parse(sessionStorage.getItem(${JSON.stringify(navKey)})),processDisabled:${button('Process')}.disabled})`);
 await screenshot('baseline.png');
 results.push({case:'restored-two-page-checks',...before});
 if(process.env.U02_BASELINE){
  assert.ok(before.body.includes('1 file(s)'), 'baseline silently reduces two checks to one loaded object');
  assert.ok(before.nav.scrollRow<450, 'baseline overwrites saved deep row before loaded');
  assert.equal(before.processDisabled,false,'baseline allows partial membership');
 }else{
  await waitFor(`document.body.innerText.includes('600 files')`);
  await waitFor(`JSON.parse(sessionStorage.getItem(${JSON.stringify(navKey)})).scrollRow >= 440`);
  assert.equal(await evaluate(`${button('Process')}.disabled`),false);
  assert.ok(await evaluate(`document.body.innerText.includes('2 selected; 2 loaded; 0 unresolved')`));
  await screenshot('restored-1440.png');
  results.push({case:'deep-restore',nav:await evaluate(`JSON.parse(sessionStorage.getItem(${JSON.stringify(navKey)}))`)});
  for(const width of [390,1440]){
   await command('Emulation.setDeviceMetricsOverride',{width,height:1000,deviceScaleFactor:1,mobile:false},session);
   scenario='error';
   const state=saved([objects[10].source_ref,objects[450].source_ref],450);
   await navigate(state);
   await waitFor(`document.body.innerText.includes('Restoration paused: listing failed')`);
   assert.equal(await evaluate(`${button('Process')}.disabled`),true);
   assert.equal(await evaluate(`JSON.parse(sessionStorage.getItem(${JSON.stringify(navKey)})).scrollRow`),450);
   assert.ok(await evaluate(`document.body.innerText.includes('2 selected; 1 loaded; 1 unresolved')`));
   // Exercise the actual parent's DocumentContextEntry without submitting or uploading.
   await waitFor(`document.querySelector('[data-testid="document-context-entry"] summary')`);
   const beforeEntry=await evaluate(`JSON.parse(sessionStorage.getItem(${JSON.stringify(navKey)}))`);
   await evaluate(`document.querySelector('[data-testid="document-context-entry"] summary').focus()`);
   await key('Enter','Enter',13);
   await waitFor(`document.querySelector('[data-testid="document-context-entry"]').open && document.querySelector('[data-testid="document-context-entry"] textarea')`);
   await evaluate(`document.querySelector('[data-testid="document-context-entry"] textarea').focus()`);
   await command('Input.insertText',{text:'Synthetic UI coexistence check; never submitted.'},session);
   await key('Tab','Tab',9);
   assert.equal(await evaluate(`document.activeElement.closest('label').textContent.trim()`),'Title (optional)');
   await command('Input.insertText',{text:'Synthetic unsubmitted title'},session);
   await evaluate(`document.querySelector('[data-testid="document-context-entry"] input[type="radio"]').focus()`);
   await key('ArrowRight','ArrowRight',39);
   await waitFor(`document.querySelector('[data-testid="document-context-entry"] input[type="file"]')`);
   await key('ArrowLeft','ArrowLeft',37);
   await waitFor(`document.querySelector('[data-testid="document-context-entry"] textarea')`);
   assert.equal(await evaluate(`document.querySelector('[data-testid="document-context-entry"] textarea').value`),'Synthetic UI coexistence check; never submitted.');
   assert.equal(await evaluate(`${button('Process')}.disabled`),true);
   assert.deepEqual((await evaluate(`JSON.parse(sessionStorage.getItem(${JSON.stringify(navKey)}))`)).checkedRefs,beforeEntry.checkedRefs);
   await screenshot(`document-entry-${width}.png`);
   await evaluate(`document.querySelector('[data-testid="document-context-entry"] summary').focus()`);
   await key('Enter','Enter',13);
   await waitFor(`!document.querySelector('[data-testid="document-context-entry"]').open`);
   results.push({case:'document-entry-keyboard-coexistence-no-submission',width});
   const requestsBefore=http.length;
   await evaluate(`${button('Process')}.click()`);
   assert.equal(http.slice(requestsBefore).filter(r=>r.method==='POST'&&!r.url.includes('/exists')&&!r.url.includes('unit-lookup')).length,0);
   await screenshot(`unresolved-${width}.png`);
   scenario='normal';await activate('Retry');
   await waitFor(`document.body.innerText.includes('2 selected; 2 loaded; 0 unresolved')`);
   await waitFor(`JSON.parse(sessionStorage.getItem(${JSON.stringify(navKey)})).scrollRow >= 440`);
   // Genuine router departure and history Back, retaining exact tab navigation state.
   if(!await evaluate(`[...document.querySelectorAll('a')].some(e=>new URL(e.href).pathname==='/activity')`)) await activate('Toggle Sidebar');
   await waitFor(`[...document.querySelectorAll('a')].some(e=>new URL(e.href).pathname==='/activity')`);
   await evaluate(`[...document.querySelectorAll('a')].find(e=>new URL(e.href).pathname==='/activity').click()`);
   await waitFor(`location.pathname==='/activity'`);
   await evaluate('history.back()');
   await waitFor(`document.body.innerText.includes('2 selected; 2 loaded; 0 unresolved')`);
   const reloadMarker=++navigationSequence;
   const reloadScript=await command('Page.addScriptToEvaluateOnNewDocument',{source:`window.u02SeedReady=${reloadMarker}`},session);
   await command('Page.reload',{},session);
   await waitFor(`window.u02SeedReady===${reloadMarker} && document.body.innerText.includes('2 selected;')`);
   await command('Page.removeScriptToEvaluateOnNewDocument',{identifier:reloadScript.identifier},session);
   await waitFor(`JSON.parse(sessionStorage.getItem(${JSON.stringify(navKey)})).scrollRow >= 440`);
   assert.ok(await evaluate(`document.querySelector('[data-testid="document-context-entry"] summary').textContent.includes('Add narrative or document')`));
   await evaluate(`document.querySelector('[data-testid="document-context-entry"] summary').focus()`);
   await key('Enter','Enter',13);
   await waitFor(`document.querySelector('[data-testid="document-context-entry"] textarea')`);
   assert.equal(await evaluate(`document.querySelector('[data-testid="document-context-entry"] textarea').value`),'');
   await key('Enter','Enter',13);
   await waitFor(`!document.querySelector('[data-testid="document-context-entry"]').open`);
   await activate('Clear selection');
   await waitFor(`JSON.parse(sessionStorage.getItem(${JSON.stringify(navKey)})).checkedRefs.length===0`);
   // An off-page retained old version and an absent legacy check must survive a real Glide click.
   scenario='exhausted';
   const missing='b2://synthetic/missing/same.pdf';
   const pinned=saved([objects[450].source_ref,missing],0);
   pinned.checkedSources=[{object:{...objects[450],etag:'retained-old-etag'},providerVersion:'retained-provider-450'}];
   await navigate(pinned);
   await waitFor(`document.body.innerText.includes('2 selected; 0 loaded; 1 unresolved')`);
   const rect=await evaluate(`(()=>{const r=document.querySelector('[data-testid="source-rows-grid"] canvas').getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height}})()`);
   for(const type of ['mouseMoved','mousePressed','mouseReleased'])await command('Input.dispatchMouseEvent',{type,x:rect.x+15,y:rect.y+47,button:type==='mouseMoved'?'none':'left',clickCount:type==='mouseMoved'?0:1},session);
   await waitFor(`JSON.parse(sessionStorage.getItem(${JSON.stringify(navKey)})).checkedRefs.length===3`);
   const afterGrid=await evaluate(`JSON.parse(sessionStorage.getItem(${JSON.stringify(navKey)}))`);
   assert.ok(afterGrid.checkedRefs.includes(missing));
   assert.equal(afterGrid.checkedSources.find(x=>x.object.source_ref===objects[450].source_ref)?.providerVersion,'retained-provider-450');
   await activate('Use accessible file list');
   await waitFor(`document.querySelector('ul[aria-label="Source files"]')`);
   await evaluate(`document.querySelector('ul[aria-label="Source files"] input').focus()`);await key(' ','Space',32);
   await waitFor(`JSON.parse(sessionStorage.getItem(${JSON.stringify(navKey)})).checkedRefs.length===2`);
   await screenshot(`retained-selection-${width}.png`);
   await activate('Clear selection');
   await waitFor(`!document.querySelector('[data-testid="source-selection-status"]')`);
   results.push({case:'retry-back-reload-grid-keyboard-clear',width,afterGrid});
  }
  scenario='exhausted';
  const exact=saved([objects[10].source_ref,objects[450].source_ref],0);
  exact.checkedSources=[10,450].map(i=>({object:objects[i],providerVersion:`retained-provider-${i}`}));
  await navigate(exact);
  await waitFor(`document.body.innerText.includes('2 selected; 1 loaded; 0 unresolved') && !${button('Process')}.disabled`);
  allowStarts=true;
  await activate('Process');
  await waitFor(`document.body.innerText.includes('2 of 2 files submitted')`);
  const starts=http.filter(r=>r.url.startsWith('/api/proffer/start?'));
  assert.equal(starts.length,2);
  assert.deepEqual(starts.map(r=>JSON.parse(r.body).source_ref),[10,450].map(i=>objects[i].source_ref+'?versionId=retained-provider-'+i));
  allowStarts=false;
  mismatchVersion=true;
  await navigate(exact);
  await waitFor(`!${button('Process')}.disabled`);
  await activate('Process');
  await waitFor(`document.body.innerText.includes('0 of 2 files submitted')`);
  assert.equal(http.filter(r=>r.url.startsWith('/api/proffer/start?')).length,2);
  results.push({case:'exact-checked-dispatch-and-mismatched-pin-refusal',starts});
  mismatchVersion=false;
  for(const failure of ['missing' ,'repeated','exhausted','endless']){
   scenario=failure;
   const beforeRequests=http.length;
   await navigate(saved(['b2://synthetic/not-present.pdf'],450));
   await waitFor(`document.body.innerText.includes(${JSON.stringify(failure==='exhausted'?'Listing exhausted':failure==='endless'?'Restoration paused after 5 pages':'Restoration stalled')})`);
   assert.equal(await evaluate(`${button('Process')}.disabled`),true);
   assert.equal(await evaluate(`JSON.parse(sessionStorage.getItem(${JSON.stringify(navKey)})).scrollRow`),450);
   const listingCalls=http.slice(beforeRequests).filter(r=>r.url.startsWith('/api/proffer/sources?'));
   assert.ok(listingCalls.length<=8,JSON.stringify(listingCalls));
   results.push({case:failure,listingCalls});
  }
 }
 const writes=http.filter(r=>r.method!=='GET'&&!['/api/proffer/decoded/exists','/api/intake/discovery/unit-lookup'].includes(r.url)&&!r.url.startsWith('/api/proffer/start?'));
 assert.equal(writes.length,0,JSON.stringify(writes));
 await writeFile(join(receiptRoot,'result.json'),JSON.stringify({results,http,browserErrors},null,2));
 console.log(JSON.stringify({ok:true,cases:results.map(r=>({case:r.case,width:r.width})),httpRequests:http.length},null,2));
}catch(e){await writeFile(join(receiptRoot,'failure.json'),JSON.stringify({error:String(e),body:await evaluate('document.body.innerText').catch(()=>null),storage:await evaluate('JSON.stringify(sessionStorage)').catch(()=>null),http,browserErrors},null,2));throw e;}
finally{browser.kill('SIGTERM');await new Promise(r=>server.close(r));}
