// VPS-only production bundle journey with recorded real-SQL GET responses.
// The HTTP fixture is explicit: this is not authenticated full-app acceptance.
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {createServer} from 'node:http';
import {readFile,writeFile,mkdir,mkdtemp} from 'node:fs/promises';
import {extname,resolve} from 'node:path';
if(process.platform==='win32') throw Error('VPS only');
const base='/home/kasm-user/wb-u11-release-20261025';
const root=base+'/modules/Probata/probata/modules/workbench/web/dist';
const receipts=base+'/receipts';
const fixtures=JSON.parse(await readFile(receipts+'/api-readback.json','utf8'));
const requests=[];
const mime={'.html':'text/html','.js':'text/javascript','.css':'text/css','.json':'application/json','.svg':'image/svg+xml'};
const server=createServer(async(req,res)=>{
  const url=new URL(req.url,'http://localhost');
  if(url.pathname.startsWith('/api/')) {
    requests.push({path:url.pathname,query:url.search,method:req.method});
    if(req.method!=='GET'){res.writeHead(405).end();return;}
    if(url.pathname==='/api/imported/unknown-numbers'){
      res.writeHead(200,{'content-type':'application/json'}).end(JSON.stringify(fixtures[url.searchParams.get('kind')||'all']));return;
    }
    res.writeHead(503,{'content-type':'application/json'}).end(JSON.stringify({detail:'Outside controlled U11 read fixture'}));return;
  }
  let path=resolve(root,'.'+url.pathname);if(!path.startsWith(root)){res.writeHead(403).end();return;}
  let bytes;try{bytes=await readFile(path);}catch{path=root+'/index.html';bytes=await readFile(path);}
  res.writeHead(200,{'content-type':mime[extname(path)]||'application/octet-stream'}).end(bytes);
});
await new Promise(done=>server.listen(0,'127.0.0.1',done));
await mkdir(base+'/to_be_deleted',{recursive:true});
const profile=await mkdtemp(base+'/to_be_deleted/browser-');
const browser=spawn('/opt/google/chrome/chrome',['--headless=new','--no-sandbox','--disable-gpu','--no-first-run','--remote-debugging-pipe',`--user-data-dir=${profile}`,'about:blank'],{stdio:['ignore','ignore','ignore','pipe','pipe']});
let next=1,buffer=Buffer.alloc(0);const pending=new Map();
browser.stdio[4].on('data',chunk=>{buffer=Buffer.concat([buffer,chunk]);let end;while((end=buffer.indexOf(0))>=0){const raw=buffer.subarray(0,end).toString();buffer=buffer.subarray(end+1);if(!raw)continue;const msg=JSON.parse(raw),p=pending.get(msg.id);if(p){pending.delete(msg.id);clearTimeout(p.timer);msg.error?p.reject(Error(JSON.stringify(msg.error))):p.resolve(msg.result);}}});
function command(method,params={},sessionId){const id=next++;return new Promise((resolve,reject)=>{const timer=setTimeout(()=>{pending.delete(id);reject(Error(method+' timed out'));},15000);pending.set(id,{resolve,reject,timer});browser.stdio[3].write(JSON.stringify({id,method,params,sessionId})+'\0');});}
let session;
async function evaluate(expression){const r=await command('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true},session);if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result?.value;}
async function wait(expression){for(let n=0;n<150;n++){if(await evaluate(`Boolean(document.body && (${expression}))`))return;await new Promise(r=>setTimeout(r,100));}throw Error('not rendered: '+expression);}
async function key(key,code,v){await command('Input.dispatchKeyEvent',{type:'keyDown',key,code,windowsVirtualKeyCode:v,...(key==='Enter'?{text:'\r',unmodifiedText:'\r'}:{})},session);await command('Input.dispatchKeyEvent',{type:'keyUp',key,code,windowsVirtualKeyCode:v},session);}
const results=[];
try{
 const target=await command('Target.createTarget',{url:'about:blank'});session=(await command('Target.attachToTarget',{targetId:target.targetId,flatten:true})).sessionId;await command('Page.enable',{},session);
 for(const width of [390,1440]){
  await command('Emulation.setDeviceMetricsOverride',{width,height:1000,deviceScaleFactor:1,mobile:false},session);
  const url=`http://127.0.0.1:${server.address().port}${width===390?'/m/unknown':'/unknown-numbers'}`;
  await command('Page.navigate',{url},session);
  await wait(`document.body.innerText.includes('5 to name')`);
  await wait(`document.body.innerText.includes('counts are occurrences')`);
  assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'),true,'no page overflow');
  await evaluate(`[...document.querySelectorAll('[role="tab"]')].find(e=>e.textContent==='No person yet').focus()`);
  await key('Enter','Enter',13);
  await wait(`document.body.innerText.includes('4 to name')`);
  const canvas=await evaluate(`!!document.querySelector('canvas')`);assert.equal(canvas,true,'production Glide grid rendered');
  await evaluate(`document.querySelector('input[placeholder="Find a number or name"]').focus()`);
  await command('Input.insertText',{text:'0100'},session);
  await wait(`document.querySelector('input[placeholder="Find a number or name"]').value==='0100'`);
  if(width===390){
   await evaluate(`document.querySelector('[aria-label="Choose columns"]').focus()`);await key('Enter','Enter',13);
   await wait(`document.querySelector('[role="menuitem"]')`);
   for(const title of ['Who','Messages','Calls']){
    await evaluate(`[...document.querySelectorAll('[role="menuitem"]')].find(e=>e.textContent.trim()==='${title}').focus()`);await key('Enter','Enter',13);
   }
   await key('Escape','Escape',27);
   await wait(`!document.querySelector('[role="menuitem"]')`);
  }
  const image=await command('Page.captureScreenshot',{format:'png'},session);await writeFile(receipts+`/unknown-${width}.png`,Buffer.from(image.data,'base64'));
  await command('Page.reload',{},session);await wait(`document.body.innerText.includes('5 to name')`);
  await evaluate(`[...document.querySelectorAll('[role="tab"]')].find(e=>e.textContent==='Unconfirmed').focus()`);await key('Enter','Enter',13);
  await wait(`document.body.innerText.includes('1 to name')`);
  assert.equal(await evaluate(`document.body.innerText.includes('counts are occurrences')`),false);
  results.push({width,route:url.split(String(server.address().port))[1],production_bundle:true,glide:true,keyboard_filter:true,reopen:true,no_overflow:true});
 }
 assert(requests.every(r=>r.method==='GET'));
 await writeFile(receipts+'/browser.json',JSON.stringify({scope:'Production UI + HTTP fixture recorded from real-SQL route; no live auth/full-app integration',results,requests},null,2));
 console.log(JSON.stringify(results));
}catch(error){await writeFile(receipts+'/browser-failure.txt',String(error)+'\n'+await evaluate('document.body.innerText'));const shot=await command('Page.captureScreenshot',{format:'png'},session);await writeFile(receipts+'/browser-failure.png',Buffer.from(shot.data,'base64'));throw error;}finally{await command('Browser.close').catch(()=>{});server.close();}
