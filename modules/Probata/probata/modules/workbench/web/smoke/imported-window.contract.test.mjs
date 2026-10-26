/** Test the actual Imported HTTP client and retained-row adapter at their transport boundary. */
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import {runInNewContext} from 'node:vm';
import test from 'node:test';
import ts from 'typescript';
const require=createRequire(import.meta.url);
function load(path,dependencies={},globals={}){
 const module={exports:{}};
 const source=readFileSync(new URL(path,import.meta.url),'utf8').replace('import.meta.env.VITE_API_URL','undefined');
 const code=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.ReactJSX}}).outputText;
 runInNewContext(code,{module,exports:module.exports,URLSearchParams,DOMException,require:n=>dependencies[n]??require(n),...globals});return module.exports;
}
class ApiError extends Error{constructor(message,status){super(message);this.status=status;}}
const message={id:'record',at:null,body:'same text',sender:{label:'Unknown speaker',id:null},outgoing:false,attachments:0};
const page={thread_id:'thread',source:{id:'source',file_name:'retained.xml'},items:[message],older_cursor:'older',newer_cursor:'newer'};
function client(response){const calls=[];return {...load('../src/lib/imported-client.ts',{'@/lib/api-client':{ApiError}},{fetch:async(url,options)=>{calls.push({url,options});return {ok:true,json:async()=>response};}}),calls};}
test('before and after use issued cursors, same-origin GET and the caller AbortSignal',async()=>{
 const {importedApi,calls}=client(page);const signal=new AbortController().signal;
 await importedApi.messages('thread',{cursor:'newer',direction:'after'},signal);
 assert.equal(calls[0].url,'/api/imported/threads/thread/messages?limit=40&direction=after&cursor=newer');
 assert.equal(calls[0].options.signal,signal);assert.equal(calls[0].options.method,undefined);
});
for(const [name,value] of [['foreign thread',{...page,thread_id:'foreign'}],['missing body',{...page,items:[{...message,body:undefined}]}],['missing items',{...page,items:null}],['41 rows',{...page,items:Array.from({length:41},(_,i)=>({...message,id:String(i)}))}]]){
 test('reject '+name,async()=>{await assert.rejects(client(value).importedApi.messages('thread',{}),/incomplete|another thread/);});
}
test('a missing requested anchor fails without a fallback page',async()=>{await assert.rejects(client(page).importedApi.messages('thread',{around:'absent'}),/requested message/);});
const {toMessageRow}=load('../src/components/imported/record-rows.ts',{'@/components/mobile/mobile-format':{formatTime:()=>'',formatDuration:()=>''}});
test('unknown stays unknown and a loaded index never becomes an ordinal',()=>{
 const row=toMessageRow(message,99);assert.equal(row.direction,'unknown');assert.equal(row.message.ordinal,undefined);
 for(const ordinal of [null,-1,1.5,Number.MAX_SAFE_INTEGER+1])assert.equal(toMessageRow({...message,attribution:{record_ordinal:ordinal}}).message.ordinal,undefined);
});
test('retained direction and valid zero/nonzero ordinals survive verbatim',()=>{
 for(const [direction,want] of [['sent','out'],['received','in'],['unknown','unknown']])for(const ordinal of [0,149]){
  const row=toMessageRow({...message,attribution:{direction,record_ordinal:ordinal}},999);assert.equal(row.direction,want);assert.equal(row.message.ordinal,ordinal);
 }
});

test('accept exactly the requested 40 rows',async()=>{
 const value={...page,items:Array.from({length:40},(_,i)=>({...message,id:String(i)}))};
 assert.equal((await client(value).importedApi.messages('thread',{})).items.length,40);
});
const React=require('react');
const {renderToStaticMarkup}=require('react-dom/server');
const forbidden=()=>{throw Error('Unselected identity editor/link must not render');};
const {ReadAttribution}=load('../src/components/read/read-attribution.tsx',{
 '@tanstack/react-query':{useQuery:()=>({data:undefined,isError:false})},
 '@/components/case/identity-dialogs':{IdentifierDialog:forbidden},
 '@/components/ui/button':{Button:forbidden},
 '@/lib/case-identity-client':{getCaseIdentity:forbidden},
 '@/lib/router-compat':{AppLink:forbidden},
});
for(const [name,attribution] of [
 ['missing recipients',{raw_sender:null}],['missing sender',{raw_recipients:[]}],
 ['nonstring recipient',{raw_sender:null,raw_recipients:[{}]}],
 ['nonstring sender',{raw_sender:42,raw_recipients:[]}],
 ['object display field',{raw_sender:null,raw_recipients:[],basis:{}}],
])test('reject attribution '+name+' before rendering',async()=>{
 let rendered=false;
 await assert.rejects(async()=>{
  const result=await client({...page,items:[{...message,attribution}]}).importedApi.messages('thread',{});
  rendered=true;renderToStaticMarkup(React.createElement(ReadAttribution,{message:result.items[0]}));
 },/incomplete/);
 assert.equal(rendered,false);
});
test('actual attribution renderer accepts absent direction and ordinal',async()=>{
 for(const attribution of [undefined,{raw_sender:null,raw_recipients:[]}]){
  const result=await client({...page,items:[{...message,attribution}]}).importedApi.messages('thread',{});
  const html=renderToStaticMarkup(React.createElement(ReadAttribution,{message:result.items[0]}));
  assert.match(html,/direction unknown/);assert.match(html,/Not supplied/);assert.match(html,/Unknown \/ Unknown \/ Unknown/);
  const row=toMessageRow(result.items[0],99);assert.equal(row.direction,'unknown');assert.equal(row.message.ordinal,undefined);
 }
});
