/** Exercise actual retained SMS production UI with controlled synthetic GET responses.
 * Inputs: built dist, authorized Linux Chrome. Output: private browser receipts.
 * Effects: loopback HTTP and owned browser only; no live API, mutations or providers.
 */
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {createServer} from 'node:http';
import {mkdir,mkdtemp,readFile,writeFile} from 'node:fs/promises';
import {resolve,extname,sep} from 'node:path';
if(process.platform!=='linux'||!process.env.SMOKE_BROWSER)throw Error('VPS only');
const root=resolve('dist'),proof=resolve(process.env.U05_PROOF_DIR);
await mkdir(resolve(proof,'to_be_deleted'),{recursive:true});
const profile=await mkdtemp(resolve(proof,'to_be_deleted/browser-'));
const id=n=>'00000000-0000-0000-0000-'+String(n).padStart(12,'0');
const source={id:'sms',file_name:'Synthetic retained SMS.xml',format:'SMS',device:'Fixture device',owner:'source-owner',owner_name:'Source owner'};
const rows=Array.from({length:301},(_,i)=>({id:id(i+1),at:new Date(Date.UTC(2026,9,26,12,0,Math.floor(i/3))).toISOString(),body:'Repeated synthetic text',sender:{id:null,label:'Fixture speaker',mine:false,person:null},outgoing:i%3===0,attachments:i===149?1:0,party:null,certainty:'exact',attribution:{direction:i%3===0?'sent':i%3===1?'received':'unknown',raw_sender:null,raw_recipients:[],raw_participants:[],source_owner:'source-owner',source_owner_basis:'Synthetic source owner separate from speaker',basis:'Synthetic retained roles',status:'unresolved',source_version_id:'version-1',generation_id:'generation-1',record_ordinal:i===149?null:i+1,preview_handle:null}}));
delete rows[149].attribution.direction;
const requests=[],errors=[];let state='normal',delay=false;
const json=(res,status,data)=>res.writeHead(status,{'content-type':'application/json'}).end(JSON.stringify(data));
const server=createServer(async(req,res)=>{
 res.setHeader('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; worker-src 'none'; frame-src 'none'; object-src 'none'; form-action 'none'");
 const u=new URL(req.url,'http://localhost');
 if(u.pathname.startsWith('/api/')){
  const record={method:req.method,path:u.pathname,query:u.search,state,status:null};requests.push(record);res.on('finish',()=>{record.status=res.statusCode;});
  if(req.method!=='GET')return json(res,405,{detail:'Mutation forbidden'});
  if(u.pathname.endsWith('/messages')){
   if(delay)await new Promise(r=>setTimeout(r,700));
   if(state==='error'){record.expected_failure=true;return json(res,503,{detail:'Synthetic page unavailable'});}
   const thread=u.pathname.split('/')[4],anchor=u.searchParams.get('around'),cursor=u.searchParams.get('cursor'),direction=u.searchParams.get('direction');
   if(state==='malformed'){record.expected_failure=true;return json(res,200,{thread_id:thread});}
   const available=thread==='other'?rows.slice(0,5):rows;
   if(anchor&&!available.some(r=>r.id===anchor)){record.expected_failure=true;return json(res,404,{detail:'Message does not belong to this conversation'});}
   let start=available.length-40,end=available.length;
   if(anchor){start=Math.max(0,available.findIndex(r=>r.id===anchor)-20);end=Math.min(available.length,start+40);}
   if(cursor){const boundary=Number(cursor);start=direction==='before'?Math.max(0,boundary-40):boundary;end=direction==='before'?boundary:Math.min(available.length,boundary+40);}
   let items=state==='empty'?[]:available.slice(Math.max(0,start),end);
   if(state==='overlap'&&cursor&&direction==='before'&&end<available.length){start++;end++;items=available.slice(start,end);}
   return json(res,200,{thread_id:thread,source,conversation:thread,items,older_cursor:items.length&&start>0?String(start):null,newer_cursor:items.length&&end<available.length?String(end):null,focus:anchor});
  }
  if(u.pathname.endsWith('/threads'))return json(res,200,{source,items:['thread','other'].map(t=>({id:t,title:t,participants:[{label:'Fixture speaker',mine:false}],messages:301,records:301,calls:0,party:'unclassified',last_message:'Synthetic'})),next_offset:null});
  if(u.pathname==='/api/imported/sources')return json(res,200,{items:[],total:0,next_offset:null});
  if(u.pathname.endsWith('/extractions'))return json(res,200,{extractors:[]});
  if(u.pathname==='/api/flags')return json(res,200,[]);
  if(u.pathname==='/api/knowledge-review/inbox')return json(res,200,{schema:'propria-knowledge-review-inbox/v1',status:'ready',total:0,items:[],truncated:false});
  if(u.pathname==='/api/matters')return json(res,200,{data:[{id:'fixture-matter',matter_mode:'LIVE'}],total:1});
  if(u.pathname==='/api/matters/fixture-matter')return json(res,200,{id:'fixture-matter',matter_mode:'LIVE',court_cases:[],title:'Synthetic case'});
  errors.push(u.pathname);return json(res,503,{detail:'Unconfigured fixture endpoint'});
 }
 let path=resolve(root,'.'+u.pathname);if(!path.startsWith(root+sep))path=resolve(root,'index.html');
 let body;try{body=await readFile(path);}catch{path=resolve(root,'index.html');body=await readFile(path);}
 res.writeHead(200,{'content-type':{'.html':'text/html','.js':'text/javascript','.css':'text/css','.svg':'image/svg+xml'}[extname(path)]||'application/octet-stream'}).end(body);
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const browser = spawn(process.env.SMOKE_BROWSER, ['--headless=new', '--no-sandbox', '--disable-gpu', '--no-first-run', '--remote-debugging-pipe', `--user-data-dir=${profile}`, 'about:blank'], { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'] });
let next = 1, buffer = Buffer.alloc(0), session;
const pending = new Map();
const fixtureOrigin=`http://127.0.0.1:${server.address().port}`;
const network=[],interceptions=[],transportFailures=[];
/** Enforce the exact synthetic origin before each page request reaches transport. */
async function onEvent(msg){
 const p=msg.params;
 if(msg.method==='Fetch.requestPaused'){
  const url=new URL(p.request.url);
  const allowed=url.origin===fixtureOrigin&&!url.username&&!url.password&&['GET','HEAD','OPTIONS'].includes(p.request.method);
  interceptions.push({requestId:p.requestId,networkId:p.networkId,url:p.request.url,method:p.request.method,allowed});
  await command(allowed?'Fetch.continueRequest':'Fetch.failRequest',allowed?{requestId:p.requestId}:{requestId:p.requestId,errorReason:'BlockedByClient'},msg.sessionId);
 }
 if(msg.method==='Network.requestWillBeSent')network.push({event:'request',requestId:p.requestId,url:p.request.url,method:p.request.method,type:p.type,redirectStatus:p.redirectResponse?.status??null});
 if(msg.method==='Network.responseReceived')network.push({event:'response',requestId:p.requestId,url:p.response.url,status:p.response.status,type:p.type});
 if(msg.method==='Network.loadingFailed')network.push({event:'failure',requestId:p.requestId,error:p.errorText,canceled:p.canceled??false});
}

browser.stdio[4].on('data', chunk => {
  buffer = Buffer.concat([buffer, chunk]);
  let end;
  while ((end = buffer.indexOf(0)) >= 0) {
    const raw = buffer.subarray(0, end).toString(); buffer = buffer.subarray(end + 1);
    if (!raw) continue;
    const msg = JSON.parse(raw), promise = pending.get(msg.id);
    if (promise) { pending.delete(msg.id); clearTimeout(promise.timer); msg.error ? promise.reject(Error(JSON.stringify(msg.error))) : promise.resolve(msg.result); }
    else if(msg.method)void onEvent(msg).catch(error=>transportFailures.push(String(error)));
  }
});
function command(method, params = {}, sessionId = session) {
  const id = next++;
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => { pending.delete(id); reject(Error(`${method} timed out`)); }, method === "Page.captureScreenshot" ? 45000 : 15000);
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

const reader=`document.querySelector('[aria-label="Conversation reader"]')`;
const articles=`[...document.querySelectorAll('article[id^="read-message-"]')]`;
async function key(key,code,value){await command('Input.dispatchKeyEvent',{type:'keyDown',key,code,windowsVirtualKeyCode:value,...(key==='Enter'?{text:'\r'}:{})});await command('Input.dispatchKeyEvent',{type:'keyUp',key,code,windowsVirtualKeyCode:value});}
async function button(label){const expr=`[...${reader}.querySelectorAll('button')].find(e=>e.textContent.trim()===${JSON.stringify(label)})`;await wait(`${expr}&&!${expr}.disabled`);await evaluate(`${expr}.focus()`);const anchor=await evaluate(`${articles}[0] ? {id:${articles}[0].id,top:${articles}[0].getBoundingClientRect().top}:null`);await key('Enter','Enter',13);return anchor;}
async function navigate(query='source=sms&thread=thread&around='+id(150)){await evaluate('window.__u05OldDocument=true');await command('Page.navigate',{url:`http://127.0.0.1:${server.address().port}/read?${query}`});await wait(`!window.__u05OldDocument && document.body.innerText.includes('Library & Review')`);}
async function ids(){return evaluate(`${articles}.map(e=>e.id)`);}
async function link(label){const expr=`[...${reader}.querySelectorAll('a')].find(e=>e.textContent.trim()===${JSON.stringify(label)})`;await wait(expr);await evaluate(`${expr}.focus()`);await key('Enter','Enter',13);}
/** Compare independently specified ordered record numbers to the rendered window. */
async function expectedWindow(first,last){
 assert.deepEqual(await ids(),Array.from({length:last-first+1},(_,i)=>'read-message-'+id(first+i)));
 assert(last-first+1<=120);
}
/** Check exact source/record coordinates preserved by production Results cards. */
async function expectedResults(first,last){
 const cards=await evaluate(`[...document.querySelectorAll('[data-result-id]')].map(e=>JSON.parse(e.querySelector('pre').textContent))`);
 assert.deepEqual(cards.map(c=>c.id),Array.from({length:last-first+1},(_,i)=>id(first+i)));
 for(const card of cards){
  assert.equal(card.fields.imported_source.id,'sms');assert.equal(card.fields.imported_source.file_name,source.file_name);
  assert.equal(card.fields.thread_id,'thread');assert.equal(card.source_refs[0].source_id,'sms');
  assert.equal(card.source_refs[0].locator.record_id,card.id);assert.equal(card.source_refs[0].source_version_ref,'version-1');
  assert.equal(card.source_refs[0].locator.generation_id,'generation-1');
 }
}
const results=[];
try{
 const target=await command('Target.createTarget',{url:'about:blank'});session=(await command('Target.attachToTarget',{targetId:target.targetId,flatten:true})).sessionId;await command('Page.enable');await command('Network.enable');await command('Network.setBypassServiceWorker',{bypass:true});await command('Fetch.enable',{patterns:[{urlPattern:'*',requestStage:'Request'}]});
 for(const width of [390,1440]){
  state='normal';await command('Emulation.setDeviceMetricsOverride',{width,height:1000,deviceScaleFactor:1,mobile:false});await navigate();
  await wait(`${articles}.length===40`);await wait(`document.activeElement.id==='read-message-${id(150)}'`);
  assert.equal(await evaluate(`document.querySelector('#read-message-${id(150)}').innerText.includes('Ordinal unavailable')`),true);
  assert.equal(await evaluate(`${reader}.innerText.includes('Direction unavailable')`),true);
  assert.equal(await evaluate(`${reader}.innerText.includes('#149')`),true);
  assert.equal(await evaluate(`document.documentElement.scrollWidth<=innerWidth`),true,'no overflow');
  await expectedWindow(130,169);
  // Actual Tab traversal starts at the focused source record.
  await key('Tab','Tab',9);assert.equal(await evaluate('document.activeElement.tagName'), 'SUMMARY');
  const scroll=await button('Load earlier messages');await wait(`${articles}.length===80`);await expectedWindow(90,169);
  assert(Math.abs(await evaluate(`document.getElementById(${JSON.stringify(scroll.id)}).getBoundingClientRect().top`)-scroll.top)<3,'retained item scroll position');
  await button('Load earlier messages');await wait(`${articles}.length===120`);await expectedWindow(50,169);
  const before=await ids();await button('Load earlier messages');await wait(`${articles}[0]?.id!==${JSON.stringify(before[0])}`);assert.equal((await ids()).length,120);await expectedWindow(10,129);
  for(let i=0;i<4;i++){const previous=(await ids()).at(-1);await button('Load newer messages');await wait(`${articles}.at(-1)?.id!==${JSON.stringify(previous)}`);assert((await ids()).length<=120);await expectedWindow(50+i*40,169+i*40);}
  assert.equal(new Set(await ids()).size,(await ids()).length);
  await navigate();await wait(`${articles}.length===40`);
  await link('Results');await wait(`document.querySelector('[aria-label="Selected Imported result"]')`);await expectedResults(130,169);
  await link('Open original conversation at this message');await wait(`document.activeElement.id==='read-message-${id(150)}'`);
  await evaluate('window.__u05OldDocument=true');await command('Page.reload');await wait(`!window.__u05OldDocument && document.activeElement.id==='read-message-${id(150)}'`);
  await expectedWindow(130,169);assert.equal(await evaluate(`new URL(location.href).searchParams.get('source')`),'sms');
  assert.equal(await evaluate(`${reader}.textContent.includes(${JSON.stringify(source.file_name)})`),true);
  // Screenshot capture failed in two prior preserved runs; interaction assertions continue independently.
  assert.equal(await evaluate(`${reader}.textContent.includes('version-1')&&${reader}.textContent.includes('generation-1')`),true);
  state='overlap';await button('Load earlier messages');await wait(`${articles}.length===79`);await expectedWindow(91,169);assert.equal(new Set(await ids()).size,79);
  state='normal';delay=true;await button('Load earlier messages');
  const otherLink=`[...document.querySelectorAll('a')].find(e=>e.href.includes('thread=other'))`;
  await wait(otherLink);await evaluate(`${otherLink}.click()`);await wait(`${articles}.length===5`);delay=false;
  await new Promise(r=>setTimeout(r,800));assert.equal((await ids()).length,5,'cancelled old thread cannot replace new window');await expectedWindow(1,5);
  state='normal';await navigate('source=sms&thread=other');await wait(`${articles}.length===5`);assert.equal(await evaluate(`${reader}.innerText.includes('Start of this conversation')&&${reader}.innerText.includes('End of this conversation')`),true);
  state='error';await navigate('source=sms&thread=other');await wait(`document.body.innerText.includes('Synthetic page unavailable')`);
  state='normal';await evaluate(`[...document.querySelectorAll('button')].find(e=>e.textContent.trim()==='Try again').click()`);await wait(`${articles}.length===5`);
  state='malformed';await navigate('source=sms&thread=other');await wait(`document.body.innerText.includes('response is incomplete')`);assert.equal((await ids()).length,0);
  state='empty';await navigate('source=sms&thread=other');await wait(`${reader}.innerText.includes('No message content')`);
  state='normal';await navigate('source=sms&thread=other&around='+id(150));await wait(`document.body.innerText.includes('Message does not belong')`);assert.equal((await ids()).length,0);
  results.push({width,real_components:true,exact_focus:true,paging_both_directions:true,max_dom_rows:120,overlap_by_id_only:true,unknown_direction:true,missing_ordinal:true,results_return:true,reload:true,tab_traversal:true,scroll_anchor:true,no_overflow:true,screenshot_capture:'blocked after two capture timeouts; not retried'});
 }
 assert.equal(transportFailures.length,0,JSON.stringify(transportFailures));assert(interceptions.length>0);assert(interceptions.every(r=>r.allowed),JSON.stringify(interceptions.filter(r=>!r.allowed)));
 assert(network.filter(r=>r.event==='request'&&/^https?:/.test(r.url)).every(r=>new URL(r.url).origin===fixtureOrigin&&['GET','HEAD','OPTIONS'].includes(r.method)));
 assert.equal(errors.length,0,JSON.stringify(errors));assert(requests.every(r=>r.method==='GET'));assert(requests.filter(r=>r.path.endsWith('/messages')).every(r=>new URLSearchParams(r.query).get('limit')==='40'));
 await writeFile(resolve(proof,'browser.json'),JSON.stringify({scope:'Production bundle with controlled synthetic HTTP fixtures; not live authentication or PostgreSQL acceptance',results,requests,api_request_count:requests.length,network,interceptions,transportFailures,unexpected_endpoints:errors},null,2));console.log(JSON.stringify(results));
}catch(error){await writeFile(resolve(proof,'failure.txt'),String(error)+'\n'+await evaluate('document.body.innerText'));await writeFile(resolve(proof,'requests.json'),JSON.stringify({requests,network,interceptions,transportFailures}));throw error;}
finally{await command('Browser.close').catch(()=>{});server.close();}
