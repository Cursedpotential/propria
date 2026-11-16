/** Prepare a loopback-only reader harness in this exact-source VPS task copy.
 * Inputs: existing task directory. Outputs: Vite fixture entry/config. Effects:
 * task-local files only; no production config, authentication or corpus changes.
 */
import { writeFileSync } from 'node:fs';
const root = '/home/kasm-user/work/message-editor-01a1d85b';
if (process.platform !== 'linux' || process.cwd() !== root) throw Error('Run only in the isolated VPS task directory');
const web = root + '/modules/Probata/probata/modules/workbench/web';
writeFileSync(web + '/editor-fixture.html', `<!doctype html><html class="propria-workspace-v1"><head><title>Message editor · synthetic devbox check</title></head><body><div id="root"></div><script type="module" src="/editor-fixture.tsx"></script></body></html>`);
writeFileSync(web + '/editor-fixture.tsx', `import React,{useState} from 'react';
import {createRoot} from 'react-dom/client';
import {ContextMessageReader} from './src/components/context/context-message-reader';
import './src/app/globals.css';
function Fixture(){const [ordinal,setOrdinal]=useState(0);return <><p style={{padding:12,color:'#9daac3'}}>SYNTHETIC DEVBOX CHECK · real reader, API and persistent SurrealKV · no case data</p><ContextMessageReader selection={{unit_id:'message-review-fixture',occurrence_id:'fixture-phone-a',version_id:'fixture-export-v1',generation_id:'parse-1'}} selectedOrdinal={ordinal} onSelectRecord={setOrdinal}/></>}
createRoot(document.getElementById('root')!).render(<Fixture/>);`);
writeFileSync(web + '/vite.editor-fixture.config.ts', `import {fileURLToPath,URL} from 'node:url';import react from '@vitejs/plugin-react';import {defineConfig} from 'vite';export default defineConfig({plugins:[react()],resolve:{alias:{'@':fileURLToPath(new URL('./src',import.meta.url))}},cacheDir:'${root}/vite-fixture-cache',build:{outDir:'${root}/fixture-dist',rollupOptions:{input:'editor-fixture.html'}},server:{host:'127.0.0.1',port:5188,strictPort:true,proxy:{'/api':'http://127.0.0.1:8188'}}});`);
console.log('Prepared isolated browser fixture');
