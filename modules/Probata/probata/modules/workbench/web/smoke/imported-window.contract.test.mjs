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
 const code=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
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
for(const [name,value] of [['foreign thread',{...page,thread_id:'foreign'}],['missing body',{...page,items:[{...message,body:undefined}]}],['missing items',{...page,items:null}],['unbounded',{...page,items:Array(101).fill(message)}]]){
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
