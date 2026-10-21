/** Verify directly selectable sync processes and unavailable-schema guards in a detached DOM.
 * Inputs: synthetic native process metadata. Outputs: assertions. No real sync or network calls.
 */
const {JSDOM}=require('jsdom');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'static/index.html'),'utf8');
const schema={type:'object',properties:{path:{type:'string'}},required:['path'],additionalProperties:false};
const plan={name:'docstore-op--docstore_index_plan',title:'Sync / indexing: plan',description:'Plan selected documentation paths without indexing.',inputSchema:schema,annotations:{readOnlyHint:true},_domain:'docstore',_operation_group:'index',_schema_pending:false};
const write={...plan,name:'docstore-op--docstore_index_full',title:'Sync / indexing: full',description:'Run selected indexing with existing native guards.',annotations:{readOnlyHint:false}};
const unavailable={...plan,name:'docstore-op--docstore_index_unavailable',title:'Sync / indexing: unavailable',_schema_pending:true,_unavailable_reason:'Input schema is unavailable; this process cannot run yet.'};
delete unavailable.inputSchema;
const other={...plan,name:'n8n-read',title:'n8n read',_domain:'n8n'};
let tools=[plan,write,unavailable,other];
const dom=new JSDOM(html,{url:'https://runner.example/runner/?domain=docstore&query=sync',runScripts:'outside-only'});
const win=dom.window,$=id=>win.document.getElementById(id),calls=[];
win.fetch=async(url,options)=>{
 if(url==='api/session')return{ok:true,json:async()=>({name:'Owner',csrf:'csrf'})};
 if(url==='api/tools')return{ok:true,json:async()=>({tools,coverage:[{domain:'docstore',state:'partial',warnings:[{operation:'docstore_index_unavailable'}]}]})};
 if(url==='api/run'){calls.push(JSON.parse(options.body));return{ok:true,json:async()=>({result:{run_id:'synthetic-sync-receipt'},elapsed_ms:1})};}
 throw new Error('Unexpected request '+url);
};
win.eval(fs.readFileSync(path.join(__dirname,'static/app.js'),'utf8'));
const tick=()=>new Promise(r=>setImmediate(r));
async function main(){
 for(let i=0;i<8;i++)await tick();
 assert.equal($('group').value,'docstore');assert.equal($('search').value,'sync');
 assert.equal($('tools').querySelectorAll('button').length,3);
 assert.equal(calls.length,0,'viewing descriptions cannot start sync');
 assert.match($('error').textContent,/Incomplete catalogs: docstore \(partial\)/);
 const missing=$('tools').querySelector('[data-tool="'+unavailable.name+'"]');
 assert.equal(missing.disabled,true);assert.match(missing.textContent,/cannot run yet/);
 const choose=$('tools').querySelector('[data-tool="'+write.name+'"]');
 assert.match(choose.querySelector('.tool-purpose').textContent,/native guards/);choose.click();
 $('field-0').value='docs/one.md';
 $('run-form').dispatchEvent(new win.Event('submit',{cancelable:true}));
 for(let i=0;i<3;i++)await tick();assert.equal(calls.length,0,'write requires explicit confirmation');
 $('confirm').checked=true;
 $('run-form').dispatchEvent(new win.Event('submit',{cancelable:true}));
 $('run-form').dispatchEvent(new win.Event('submit',{cancelable:true}));
 for(let i=0;i<8;i++)await tick();
 assert.equal(calls.length,1);assert.equal(calls[0].name,write.name);
 assert.equal(calls[0].confirmed,true);assert.deepEqual(calls[0].arguments,{path:'docs/one.md'});
 assert.match($('result').textContent,/synthetic-sync-receipt/);
 tools=[plan,{...write,_schema_pending:true,_unavailable_reason:'Schema changed; refresh again.'},unavailable,other];
 $('refresh').click();for(let i=0;i<8;i++)await tick();
 assert.equal($('run').disabled,true,'selected operation becomes non-executable if its schema is no longer verified');
 $('run-form').dispatchEvent(new win.Event('submit',{cancelable:true}));
 for(let i=0;i<3;i++)await tick();assert.equal(calls.length,1);
 console.log('Sync menu passed: direct descriptions, guarded manual execution, unavailable entries, refresh and one submit.');
 dom.window.close();
}
main().catch(e=>{console.error(e);process.exitCode=1;dom.window.close();});
